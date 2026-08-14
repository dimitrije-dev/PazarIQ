from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Callable

from sqlalchemy import select

from app.analytics.comparison import current_prices, price_changes, retailer_comparison
from app.database.models import (
    AnalysisRetailerResult,
    AnalysisRun,
    Brand,
    BrandAlias,
    DatasetSource,
    PriceObservation,
    Product,
    ResourceSource,
    RetailFormat,
    RetailOrganization,
    RetailerProduct,
)
from app.database.session import Database
from app.ingestion.csv_reader import scan_brand_rows, validate_price_csv
from app.ingestion.downloader import ResourceDownloader
from app.ingestion.normalizer import effective_price, normalize_ean, normalize_text, observation_fingerprint, parse_date, parse_decimal, parse_price
from app.ingestion.resource_selector import select_price_resources
from app.sources.base import DatasetInfo, ResourceInfo

log = logging.getLogger(__name__)


@dataclass(slots=True)
class AnalysisOptions:
    include_promotions: bool = True
    compare_history: bool = True
    force_refresh: bool = False
    generate_excel: bool = True
    generate_html: bool = True
    generate_charts: bool = True
    send_email: bool = False


@dataclass(slots=True)
class AnalysisResult:
    run_id: int
    brand_name: str
    status: str
    products_found: int
    retailers_processed: int
    observations_added: int
    warnings: list[str] = field(default_factory=list)
    current: list[dict] = field(default_factory=list)
    changes: list[dict] = field(default_factory=list)
    retailers: list[dict] = field(default_factory=list)
    report_files: list[Path] = field(default_factory=list)


ProgressCallback = Callable[[int, str], None]


class AnalysisService:
    def __init__(self, db: Database, downloader: ResourceDownloader):
        self.db = db
        self.downloader = downloader

    def run(
        self,
        brand_id: int,
        datasets: list[DatasetInfo],
        options: AnalysisOptions | None = None,
        progress: ProgressCallback | None = None,
        cancelled: Callable[[], bool] | None = None,
        mode: str = "live",
    ) -> AnalysisResult:
        options = options or AnalysisOptions()
        cancelled = cancelled or (lambda: False)
        with self.db.session() as session:
            brand = session.get(Brand, brand_id)
            if not brand:
                raise ValueError("Selected brand was not found")
            alias_values = [alias.source_value for alias in brand.aliases]
            run = AnalysisRun(brand_id=brand.id, mode=mode, status="running")
            session.add(run)
            session.flush()
            run_id, brand_name = run.id, brand.name
        observations_added = 0
        retailers_processed = 0
        warnings: list[str] = []
        for index, dataset in enumerate(datasets):
            if cancelled():
                self._finish_run(run_id, "cancelled", 0, retailers_processed, warnings)
                return AnalysisResult(run_id, brand_name, "cancelled", 0, retailers_processed, observations_added, warnings)
            percent = 10 + int(65 * index / max(1, len(datasets)))
            if progress:
                progress(percent, f"Processing {dataset.organization_name}")
            dataset_db_id = self._upsert_dataset(dataset)
            resources = select_price_resources(dataset.resources)
            if not resources:
                warning = f"{dataset.organization_name}: no price CSV candidate"
                warnings.append(warning)
                self._retailer_result(run_id, dataset_db_id, dataset.organization_name, "warning", 0, warning)
                continue
            matched_for_dataset = 0
            messages: list[str] = []
            for resource in resources:
                try:
                    resource_id = self._upsert_resource(dataset_db_id, resource)
                    cached = self.downloader.download(resource, force=options.force_refresh)
                    valid, reason, _fmt = validate_price_csv(cached.path)
                    self._mark_resource(resource_id, cached.path, valid, reason, cached)
                    if not valid:
                        messages.append(f"{resource.filename}: {reason}")
                        continue
                    rows = scan_brand_rows(cached.path, brand_name, alias_values)
                    if rows:
                        discovered_aliases = {str(row.get("brand_raw") or "").strip() for row in rows}
                        for source_value in discovered_aliases:
                            if source_value:
                                self._save_alias(brand_id, source_value)
                    added = self._persist_rows(brand_id, dataset.organization_name, resource_id, rows, options.include_promotions)
                    observations_added += added
                    matched_for_dataset += len(rows)
                except Exception as exc:  # one source must never abort the complete run
                    log.exception("Retailer resource failed: %s", resource.filename)
                    messages.append(f"{resource.filename}: {exc}")
            if matched_for_dataset:
                retailers_processed += 1
                self._retailer_result(run_id, dataset_db_id, dataset.organization_name, "success", matched_for_dataset, "; ".join(messages) or None)
            else:
                note = "; ".join(messages) or "Selected brand not present"
                self._retailer_result(run_id, dataset_db_id, dataset.organization_name, "no_match" if not messages else "warning", 0, note)
                if messages:
                    warnings.append(f"{dataset.organization_name}: {note}")
        if progress:
            progress(80, "Calculating current prices and history")
        history = self.history_rows(brand_id)
        current = current_prices(history)
        changes = price_changes(history) if options.compare_history else []
        retailers = retailer_comparison(current)
        products_found = len({row["product_id"] for row in current})
        status = "completed_with_warnings" if warnings else "completed"
        self._finish_run(run_id, status, products_found, retailers_processed, warnings)
        if progress:
            progress(90, "Analysis complete")
        return AnalysisResult(run_id, brand_name, status, products_found, retailers_processed, observations_added, warnings, current, changes, retailers)

    def _upsert_dataset(self, info: DatasetInfo) -> int:
        with self.db.session() as session:
            record = session.scalar(select(DatasetSource).where(DatasetSource.url == info.url))
            if not record:
                record = DatasetSource(url=info.url)
                session.add(record)
            record.title = info.title
            record.organization_name = info.organization_name
            record.portal_id = info.portal_id
            record.last_checked_at = datetime.utcnow()
            session.flush()
            return record.id

    def _upsert_resource(self, dataset_id: int, info: ResourceInfo) -> int:
        with self.db.session() as session:
            record = session.scalar(select(ResourceSource).where(ResourceSource.dataset_id == dataset_id, ResourceSource.url == info.url))
            if not record:
                record = ResourceSource(dataset_id=dataset_id, url=info.url, filename=info.filename)
                session.add(record)
            record.filename, record.mime_type, record.size_bytes = info.filename, info.mime_type, info.size_bytes
            record.sha1, record.permalink = info.sha1, info.permalink
            session.flush()
            return record.id

    def _mark_resource(self, resource_id: int, path: Path, compatible: bool, note: str, cached) -> None:
        with self.db.session() as session:
            record = session.get(ResourceSource, resource_id)
            if record:
                record.cached_path = str(path)
                record.compatible = compatible
                record.compatibility_note = note or None
                record.downloaded_at = datetime.utcnow()
                record.etag, record.last_modified = cached.etag, cached.last_modified

    def _save_alias(self, brand_id: int, source_value: str) -> None:
        normalized = normalize_text(source_value)
        with self.db.session() as session:
            if not session.scalar(select(BrandAlias).where(BrandAlias.brand_id == brand_id, BrandAlias.normalized_value == normalized)):
                session.add(BrandAlias(brand_id=brand_id, source_value=source_value, normalized_value=normalized))

    def _persist_rows(self, brand_id: int, organization_name: str, resource_id: int, rows: list[dict], include_promotions: bool) -> int:
        added = 0
        with self.db.session() as session:
            organization = session.scalar(select(RetailOrganization).where(RetailOrganization.name == organization_name))
            if not organization:
                organization = RetailOrganization(name=organization_name)
                session.add(organization)
                session.flush()
            for row in rows:
                price_date = parse_date(row.get("price_list_date"))
                regular = parse_price(row.get("regular_price"))
                if price_date is None:
                    continue
                discount = parse_price(row.get("discount_price")) if include_promotions else None
                discount_start, discount_end = parse_date(row.get("discount_start")), parse_date(row.get("discount_end"))
                effective = effective_price(regular, discount, price_date, discount_start, discount_end)
                if effective is None:
                    continue
                retailer_name = str(row.get("retailer_format") or organization_name).strip() or organization_name
                retailer_n = normalize_text(retailer_name)
                retailer = session.scalar(select(RetailFormat).where(RetailFormat.organization_id == organization.id, RetailFormat.normalized_name == retailer_n))
                if not retailer:
                    retailer = RetailFormat(organization_id=organization.id, name=retailer_name, normalized_name=retailer_n)
                    session.add(retailer)
                    session.flush()
                name = str(row.get("product_name") or "").strip()
                if not name:
                    continue
                ean = normalize_ean(row.get("ean"))
                product = session.scalar(select(Product).where(Product.brand_id == brand_id, Product.ean == ean)) if ean else session.scalar(select(Product).where(Product.brand_id == brand_id, Product.normalized_name == normalize_text(name), Product.unit == (row.get("unit") or None)))
                if not product:
                    product = Product(brand_id=brand_id, ean=ean, name=name, normalized_name=normalize_text(name), unit=row.get("unit") or None, category_code=row.get("category_code") or None, category_name=row.get("category_name") or None)
                    session.add(product)
                    session.flush()
                source_product = session.scalar(select(RetailerProduct).where(RetailerProduct.product_id == product.id, RetailerProduct.retailer_id == retailer.id, RetailerProduct.source_name == name))
                if not source_product:
                    session.add(RetailerProduct(product_id=product.id, retailer_id=retailer.id, source_name=name, source_brand=str(row.get("brand_raw") or ""), source_ean=str(row.get("ean") or "") or None))
                fingerprint = observation_fingerprint(product.id, retailer.id, price_date, regular, discount, discount_start, discount_end, resource_id)
                if session.scalar(select(PriceObservation.id).where(PriceObservation.source_fingerprint == fingerprint)):
                    continue
                session.add(PriceObservation(
                    product_id=product.id, retailer_id=retailer.id, resource_id=resource_id,
                    price_list_date=price_date, regular_price=regular, unit_price=parse_price(row.get("unit_price")),
                    discount_price=discount, discount_start=discount_start, discount_end=discount_end,
                    effective_price=effective, vat_rate=parse_decimal(row.get("vat_rate")), source_fingerprint=fingerprint,
                    raw_json=json.dumps(row, ensure_ascii=False, default=str),
                ))
                added += 1
        return added

    def history_rows(self, brand_id: int) -> list[dict]:
        with self.db.session() as session:
            records = session.execute(
                select(PriceObservation, Product, RetailFormat)
                .join(Product, PriceObservation.product_id == Product.id)
                .join(RetailFormat, PriceObservation.retailer_id == RetailFormat.id)
                .where(Product.brand_id == brand_id, PriceObservation.effective_price > 0)
            ).all()
            return [{
                "observation_id": obs.id, "product_id": product.id, "ean": product.ean, "product_name": product.name,
                "brand": product.brand.name, "retailer": retailer.name, "regular_price": obs.regular_price,
                "discount_price": obs.discount_price, "effective_price": obs.effective_price,
                "price_list_date": obs.price_list_date, "promotion": obs.discount_price is not None,
            } for obs, product, retailer in records]

    def _retailer_result(self, run_id: int, dataset_id: int, name: str, status: str, rows: int, message: str | None) -> None:
        with self.db.session() as session:
            session.add(AnalysisRetailerResult(run_id=run_id, dataset_id=dataset_id, retailer_name=name, status=status, rows_matched=rows, message=message))

    def _finish_run(self, run_id: int, status: str, products: int, retailers: int, warnings: list[str]) -> None:
        with self.db.session() as session:
            run = session.get(AnalysisRun, run_id)
            if run:
                run.status, run.completed_at = status, datetime.utcnow()
                run.products_found, run.retailers_processed, run.warning_count = products, retailers, len(warnings)
