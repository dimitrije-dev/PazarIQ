from datetime import date
from decimal import Decimal

from app.analytics.comparison import best_price_summary, current_prices, price_changes, retailer_comparison


def row(product, retailer, day, price):
    return {"product_id": product, "ean": str(product), "product_name": f"P{product}", "retailer": retailer, "price_list_date": day, "effective_price": Decimal(str(price))}


def test_current_price_selects_newest_per_product_retailer():
    rows = [row(1, "A", date(2026, 1, 1), 100), row(1, "A", date(2026, 2, 1), 90), row(1, "B", date(2026, 1, 1), 95)]
    current = current_prices(rows)
    assert len(current) == 2
    assert next(item for item in current if item["retailer"] == "A")["effective_price"] == Decimal("90")


def test_newer_zero_price_is_skipped_in_favor_of_latest_valid_price():
    rows = [row(1, "A", date(2026, 1, 1), 99), row(1, "A", date(2026, 2, 1), 0)]
    current = current_prices(rows)
    assert len(current) == 1
    assert current[0]["effective_price"] == Decimal("99")


def test_price_changes_uses_two_latest_dates():
    changes = price_changes([row(1, "A", date(2026, 1, 1), 100), row(1, "A", date(2026, 2, 1), 90)])
    assert changes[0]["absolute_change"] == Decimal("-10")
    assert changes[0]["percentage_change"] == Decimal("-10.0")


def test_retailer_comparison_uses_common_product_relative_index():
    rows = [row(1, "A", date(2026, 1, 1), 100), row(1, "B", date(2026, 1, 1), 110), row(2, "A", date(2026, 1, 1), 200), row(2, "B", date(2026, 1, 1), 180)]
    result = {item["retailer"]: item for item in retailer_comparison(rows)}
    assert result["A"]["common_products"] == 2
    assert result["A"]["cheapest_count"] == 1
    assert round(result["A"]["price_index"], 2) == 105.56


def test_best_price_summary_answers_where_and_how_much():
    rows = [row(1, "A", date(2026, 1, 1), 100), row(1, "B", date(2026, 1, 1), 125)]
    rows[0]["promotion"] = True
    result = best_price_summary(rows)
    assert result[0]["retailer"] == "A"
    assert result[0]["price"] == 100
    assert result[0]["saving"] == 25


def test_best_price_summary_uses_next_cheapest_when_zero_exists():
    rows = [row(1, "Invalid", date(2026, 1, 1), 0), row(1, "A", date(2026, 1, 1), 110), row(1, "B", date(2026, 1, 1), 125)]
    result = best_price_summary(rows)
    assert result[0]["retailer"] == "A"
    assert result[0]["price"] == 110
    assert result[0]["saving"] == 15
