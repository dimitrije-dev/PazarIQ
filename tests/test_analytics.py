from datetime import date
from decimal import Decimal

from app.analytics.comparison import (
    best_price_summary,
    current_prices,
    price_changes,
    price_trend,
    retailer_comparison,
    retailer_index_series,
    unit_price_summary,
)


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


def test_unit_price_summary_compares_per_unit_not_per_pack():
    """Different pack sizes make raw prices incomparable; the source unit price does not."""
    rows = [row(1, "A", date(2026, 1, 1), 100), row(1, "B", date(2026, 1, 1), 180)]
    rows[0].update({"unit_price": Decimal("500"), "unit": "kg"})
    rows[1].update({"unit_price": Decimal("450"), "unit": "kg"})
    result = unit_price_summary(rows)
    assert result[0]["retailer"] == "B"
    assert result[0]["unit_price"] == 450
    assert result[0]["saving"] == 50


def test_unit_price_summary_ignores_missing_and_zero_unit_prices():
    rows = [row(1, "A", date(2026, 1, 1), 100), row(1, "B", date(2026, 1, 1), 180)]
    rows[0]["unit_price"] = Decimal("0")
    assert unit_price_summary(rows) == []


def test_price_trend_measures_the_best_market_price_inside_the_window():
    rows = [
        row(1, "A", date(2026, 3, 1), 200), row(1, "B", date(2026, 3, 1), 210),
        row(1, "A", date(2026, 3, 20), 190), row(1, "B", date(2026, 3, 20), 180),
    ]
    trend = price_trend(rows, days=30)[0]
    assert trend["start_price"] == Decimal("200")
    assert trend["end_price"] == Decimal("180")
    assert round(float(trend["percentage_change"]), 1) == -10.0


def test_price_trend_skips_products_with_a_single_date_in_the_window():
    rows = [row(1, "A", date(2026, 1, 1), 200), row(1, "A", date(2026, 6, 1), 150)]
    assert price_trend(rows, days=30) == []


def test_retailer_index_series_scores_each_date_on_common_products():
    rows = [
        row(1, "A", date(2026, 1, 1), 100), row(1, "B", date(2026, 1, 1), 120),
        row(1, "A", date(2026, 2, 1), 100), row(1, "B", date(2026, 2, 1), 105),
    ]
    series = retailer_index_series(rows)
    assert [round(value, 1) for _day, value in series["A"]] == [100.0, 100.0]
    assert [round(value, 1) for _day, value in series["B"]] == [120.0, 105.0]


def test_retailer_index_series_ignores_dates_without_a_comparison():
    rows = [row(1, "A", date(2026, 1, 1), 100), row(1, "A", date(2026, 2, 1), 90)]
    assert retailer_index_series(rows) == {}
