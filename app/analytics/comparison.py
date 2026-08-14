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
