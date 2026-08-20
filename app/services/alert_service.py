from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select

from app.analytics.comparison import has_valid_price
from app.database.models import AlertEvent, PriceAlert
from app.database.session import Database
from app.ingestion.normalizer import normalize_text

log = logging.getLogger(__name__)

RULES: dict[str, str] = {
    "price_below": "Price falls below",
    "price_above": "Price rises above",
    "drop_percent": "Price drops by at least (%)",
    "rise_percent": "Price rises by at least (%)",
}


@dataclass(slots=True)
class AlertHit:
    alert_id: int
    rule: str
    product_name: str
    retailer: str
    message: str
    value: Decimal | None
    observed_on: date | None

    @property
    def fingerprint(self) -> str:
        parts = (str(self.alert_id), self.product_name, self.retailer, str(self.value), str(self.observed_on))
        return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def _matches_scope(alert: PriceAlert, row: dict[str, Any]) -> bool:
    if alert.product_id and row.get("product_id") != alert.product_id:
        return False
    if alert.ean and str(row.get("ean") or "") != alert.ean:
        return False
    if alert.retailer and normalize_text(row.get("retailer")) != normalize_text(alert.retailer):
        return False
    return True


class AlertService:
    """User-defined rules evaluated after every analysis, live or scheduled."""

    def __init__(self, db: Database):
        self.db = db

    def list_alerts(self, brand_id: int) -> list[PriceAlert]:
        with self.db.session() as session:
            return list(session.scalars(select(PriceAlert).where(PriceAlert.brand_id == brand_id).order_by(PriceAlert.created_at.desc())))

    def add_alert(self, brand_id: int, rule: str, threshold: Decimal | float | str, product_id: int | None = None, ean: str | None = None, retailer: str | None = None) -> PriceAlert:
        if rule not in RULES:
            raise ValueError(f"Unknown alert rule: {rule}")
        value = Decimal(str(threshold))
        if value <= 0:
            raise ValueError("The threshold must be a positive number")
        with self.db.session() as session:
            alert = PriceAlert(brand_id=brand_id, rule=rule, threshold=value, product_id=product_id, ean=(ean or None), retailer=(retailer or None))
            session.add(alert)
            session.flush()
            session.expunge(alert)
            return alert

    def delete_alert(self, alert_id: int) -> None:
        with self.db.session() as session:
            alert = session.get(PriceAlert, alert_id)
            if alert:
                session.delete(alert)

    def set_active(self, alert_id: int, active: bool) -> None:
        with self.db.session() as session:
            alert = session.get(PriceAlert, alert_id)
            if alert:
                alert.active = active

    def recent_events(self, brand_id: int, limit: int = 200) -> list[AlertEvent]:
        with self.db.session() as session:
            records = list(session.scalars(
                select(AlertEvent).join(PriceAlert, AlertEvent.alert_id == PriceAlert.id)
                .where(PriceAlert.brand_id == brand_id).order_by(AlertEvent.created_at.desc()).limit(limit)
            ))
            for record in records:
                session.expunge(record)
            return records

    def evaluate(self, brand_id: int, current: list[dict], changes: list[dict], run_id: int | None = None) -> list[AlertHit]:
        """Return only hits that were not recorded before, so nothing is reported twice."""
        alerts = [alert for alert in self.list_alerts(brand_id) if alert.active]
        if not alerts:
            return []
        hits: list[AlertHit] = []
        for alert in alerts:
            if alert.rule in {"price_below", "price_above"}:
                hits.extend(self._level_hits(alert, current))
            else:
                hits.extend(self._change_hits(alert, changes))
        return self._record(hits, run_id)

    def _level_hits(self, alert: PriceAlert, current: list[dict]) -> list[AlertHit]:
        threshold = Decimal(str(alert.threshold))
        hits = []
        for row in current:
            if not has_valid_price(row) or not _matches_scope(alert, row):
                continue
            price = Decimal(str(row["effective_price"]))
            below = alert.rule == "price_below" and price < threshold
            above = alert.rule == "price_above" and price > threshold
            if not (below or above):
                continue
            direction = "below" if below else "above"
            hits.append(AlertHit(
                alert.id, alert.rule, row["product_name"], row["retailer"],
                f"{row['product_name']} is {price:,.2f} RSD at {row['retailer']} — {direction} the {threshold:,.2f} RSD threshold",
                price, row.get("price_list_date"),
            ))
        return hits

    def _change_hits(self, alert: PriceAlert, changes: list[dict]) -> list[AlertHit]:
        threshold = Decimal(str(alert.threshold))
        hits = []
        for row in changes:
            if not _matches_scope(alert, row):
                continue
            percentage = Decimal(str(row.get("percentage_change") or 0))
            dropped = alert.rule == "drop_percent" and percentage <= -threshold
            risen = alert.rule == "rise_percent" and percentage >= threshold
            if not (dropped or risen):
                continue
            hits.append(AlertHit(
                alert.id, alert.rule, row["product_name"], row["retailer"],
                f"{row['product_name']} at {row['retailer']} moved {percentage:+.1f}% "
                f"({float(row['previous_price']):,.2f} → {float(row['effective_price']):,.2f} RSD)",
                Decimal(str(row["effective_price"])), row.get("price_list_date"),
            ))
        return hits

    def _record(self, hits: list[AlertHit], run_id: int | None) -> list[AlertHit]:
        if not hits:
            return []
        fresh: list[AlertHit] = []
        with self.db.session() as session:
            fingerprints = [hit.fingerprint for hit in hits]
            known = set()
            for start in range(0, len(fingerprints), 500):
                chunk = fingerprints[start:start + 500]
                known.update(session.scalars(select(AlertEvent.fingerprint).where(AlertEvent.fingerprint.in_(chunk))))
            triggered: set[int] = set()
            for hit in hits:
                if hit.fingerprint in known:
                    continue
                known.add(hit.fingerprint)
                fresh.append(hit)
                triggered.add(hit.alert_id)
                session.add(AlertEvent(
                    alert_id=hit.alert_id, run_id=run_id, product_name=hit.product_name, retailer=hit.retailer,
                    message=hit.message, value=hit.value, observed_on=hit.observed_on, fingerprint=hit.fingerprint,
                ))
            for alert_id in triggered:
                alert = session.get(PriceAlert, alert_id)
                if alert:
                    alert.last_triggered_at = datetime.utcnow()
        return fresh
