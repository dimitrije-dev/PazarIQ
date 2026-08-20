from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from statistics import mean, median
from typing import Any


def has_valid_price(row: dict[str, Any]) -> bool:
    value = row.get("effective_price")
    try:
        return value is not None and Decimal(str(value)) > 0
    except Exception:
        return False


def current_prices(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    newest: dict[tuple[Any, Any], dict[str, Any]] = {}
    for row in rows:
        if not has_valid_price(row):
            continue
        key = (row.get("product_id") or row.get("ean") or row.get("product_name"), row.get("retailer"))
        existing = newest.get(key)
        if existing is None or row["price_list_date"] > existing["price_list_date"]:
            newest[key] = row
    return list(newest.values())


def price_changes(history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[Any, Any], list[dict[str, Any]]] = defaultdict(list)
    for row in history:
        if not has_valid_price(row):
            continue
        grouped[(row.get("product_id") or row.get("ean") or row.get("product_name"), row.get("retailer"))].append(row)
    changes: list[dict[str, Any]] = []
    for group in grouped.values():
        ordered = sorted(group, key=lambda row: row["price_list_date"])
        if len(ordered) < 2:
            continue
        old, new = ordered[-2], ordered[-1]
        old_price, new_price = Decimal(str(old["effective_price"])), Decimal(str(new["effective_price"]))
        item = dict(new)
        item["previous_price"] = old_price
        item["absolute_change"] = new_price - old_price
        item["percentage_change"] = ((new_price - old_price) / old_price * 100)
        changes.append(item)
    return changes


def retailer_comparison(current: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_product: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in current:
        identity = str(row.get("ean") or row.get("product_id") or row.get("product_name"))
        if has_valid_price(row):
            by_product[identity].append(row)
    accumulator: dict[str, dict[str, Any]] = defaultdict(lambda: {"indices": [], "differences": [], "common_products": 0, "cheapest_count": 0})
    for rows in by_product.values():
        if len({row["retailer"] for row in rows}) < 2:
            continue
        cheapest = min(Decimal(str(row["effective_price"])) for row in rows)
        if cheapest <= 0:
            continue
        for row in rows:
            retailer = row["retailer"]
            price = Decimal(str(row["effective_price"]))
            data = accumulator[retailer]
            data["common_products"] += 1
            data["indices"].append(float(price / cheapest * 100))
            data["differences"].append(float(price - cheapest))
            if price == cheapest:
                data["cheapest_count"] += 1
    results = []
    for retailer, data in accumulator.items():
        common = data["common_products"]
        results.append({
            "retailer": retailer,
            "common_products": common,
            "cheapest_count": data["cheapest_count"],
            "cheapest_share": (data["cheapest_count"] / common * 100) if common else 0,
            "price_index": mean(data["indices"]) if data["indices"] else None,
            "average_difference": mean(data["differences"]) if data["differences"] else None,
        })
    return sorted(results, key=lambda row: (row["price_index"] is None, row["price_index"] or 0))


def product_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    values = [float(row["effective_price"]) for row in rows if has_valid_price(row)]
    if not values:
        return {"minimum": None, "maximum": None, "average": None, "median": None, "spread": None}
    return {"minimum": min(values), "maximum": max(values), "average": mean(values), "median": median(values), "spread": max(values) - min(values)}


def best_price_summary(current: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One concrete answer per product: cheapest retailer, price, and possible saving."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in current:
        grouped[str(row.get("ean") or row.get("product_id") or row.get("product_name"))].append(row)
    results = []
    for rows in grouped.values():
        valid = [row for row in rows if has_valid_price(row)]
        if not valid:
            continue
        ordered = sorted(valid, key=lambda row: float(row["effective_price"]))
        cheapest, highest = ordered[0], ordered[-1]
        results.append({
            "product_id": cheapest.get("product_id"), "ean": cheapest.get("ean"), "product": cheapest["product_name"],
            "retailer": cheapest["retailer"], "price": float(cheapest["effective_price"]),
            "highest_price": float(highest["effective_price"]),
            "saving": float(highest["effective_price"]) - float(cheapest["effective_price"]),
            "promotion": bool(cheapest.get("promotion")),
        })
    return sorted(results, key=lambda row: (row["saving"], row["product"]), reverse=True)


def _valid_unit_price(row: dict[str, Any]) -> Decimal | None:
    value = row.get("unit_price")
    if value in (None, ""):
        return None
    try:
        price = Decimal(str(value))
    except Exception:
        return None
    return price if price > 0 else None


def unit_price_summary(current: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Comparison per unit of measure, the only fair answer when pack sizes differ."""
    grouped: dict[str, list[tuple[dict[str, Any], Decimal]]] = defaultdict(list)
    for row in current:
        unit_price = _valid_unit_price(row)
        if unit_price is not None:
            grouped[str(row.get("ean") or row.get("product_id") or row.get("product_name"))].append((row, unit_price))
    results = []
    for entries in grouped.values():
        ordered = sorted(entries, key=lambda entry: entry[1])
        cheapest, cheapest_price = ordered[0]
        highest, highest_price = ordered[-1]
        results.append({
            "product_id": cheapest.get("product_id"), "ean": cheapest.get("ean"), "product": cheapest["product_name"],
            "unit": cheapest.get("unit") or "", "retailer": cheapest["retailer"],
            "unit_price": float(cheapest_price), "highest_unit_price": float(highest_price),
            "saving": float(highest_price - cheapest_price),
            "saving_percent": float((highest_price - cheapest_price) / highest_price * 100) if highest_price else 0.0,
            "retailers": len(entries), "highest_retailer": highest["retailer"],
        })
    return sorted(results, key=lambda row: (row["saving"], row["product"]), reverse=True)


def _best_price_by_date(history: list[dict[str, Any]]) -> dict[Any, dict[Any, Decimal]]:
    series: dict[Any, dict[Any, Decimal]] = defaultdict(dict)
    for row in history:
        if not has_valid_price(row):
            continue
        identity = row.get("product_id") or row.get("ean") or row.get("product_name")
        price = Decimal(str(row["effective_price"]))
        day = row["price_list_date"]
        known = series[identity].get(day)
        if known is None or price < known:
            series[identity][day] = price
    return series


def price_trend(history: list[dict[str, Any]], days: int = 30) -> list[dict[str, Any]]:
    """Movement of the best market price per product inside a time window.

    The window ends at the newest price-list date for that product rather than
    today, so a source that publishes weekly still produces a usable trend.
    """
    from datetime import timedelta

    names = {}
    for row in history:
        names[row.get("product_id") or row.get("ean") or row.get("product_name")] = row
    trends = []
    for identity, points in _best_price_by_date(history).items():
        if len(points) < 2:
            continue
        newest = max(points)
        cutoff = newest - timedelta(days=days)
        window = {day: price for day, price in points.items() if day >= cutoff}
        if len(window) < 2:
            continue
        start_day, end_day = min(window), max(window)
        start_price, end_price = window[start_day], window[end_day]
        if start_price <= 0:
            continue
        source = names.get(identity, {})
        trends.append({
            "product_id": source.get("product_id"), "ean": source.get("ean"),
            "product_name": source.get("product_name", str(identity)),
            "days": days, "start_date": start_day, "end_date": end_day,
            "start_price": start_price, "end_price": end_price,
            "absolute_change": end_price - start_price,
            "percentage_change": (end_price - start_price) / start_price * 100,
            "observations": len(window),
        })
    return sorted(trends, key=lambda row: abs(float(row["percentage_change"])), reverse=True)


def retailer_index_series(history: list[dict[str, Any]]) -> dict[str, list[tuple[Any, float]]]:
    """Price index per retailer over time, rebuilt per date from common products only.

    Averaging raw prices would move with the product mix instead of with the
    prices, so each date is scored the same way the retailer table is.
    """
    by_date: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for row in history:
        if has_valid_price(row):
            by_date[row["price_list_date"]].append(row)
    series: dict[str, list[tuple[Any, float]]] = defaultdict(list)
    for day in sorted(by_date):
        rows = by_date[day]
        newest: dict[tuple[Any, Any], dict[str, Any]] = {}
        for row in rows:
            newest[(row.get("product_id") or row.get("ean") or row.get("product_name"), row["retailer"])] = row
        by_product: dict[Any, list[dict[str, Any]]] = defaultdict(list)
        for (identity, _retailer), row in newest.items():
            by_product[identity].append(row)
        collected: dict[str, list[float]] = defaultdict(list)
        for entries in by_product.values():
            if len({entry["retailer"] for entry in entries}) < 2:
                continue
            cheapest = min(Decimal(str(entry["effective_price"])) for entry in entries)
            if cheapest <= 0:
                continue
            for entry in entries:
                collected[entry["retailer"]].append(float(Decimal(str(entry["effective_price"])) / cheapest * 100))
        for retailer, values in collected.items():
            series[retailer].append((day, mean(values)))
    return {retailer: points for retailer, points in series.items() if len(points) >= 2}
