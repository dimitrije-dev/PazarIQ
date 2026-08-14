from datetime import date
from decimal import Decimal

from app.ingestion.normalizer import brand_matches, effective_price, map_columns, normalize_ean, normalize_text, parse_decimal, parse_price


def test_column_normalization_handles_dash_and_star():
    mapping = map_columns(["Naziv trgovca – formata*", "Snižena cena", "KATEGORIJA"])
    assert mapping["Naziv trgovca – formata*"] == "retailer_format"
    assert mapping["Snižena cena"] == "discount_price"


def test_brand_normalization_and_generic_matching():
    assert normalize_text("  NESTLÉ®  ") == "nestle"
    assert brand_matches("Nestlé", "NESTLÉ FOOD")
    assert brand_matches("Example", "Example Foods")
    assert not brand_matches("Example", "Unrelated")


def test_ean_normalization_preserves_leading_zeroes():
    assert normalize_ean(" 08600000000001 ") == "08600000000001"
    assert normalize_ean("86000000.0") == "86000000"
    assert normalize_ean("not-a-code") is None


def test_serbian_decimal_parsing():
    assert parse_decimal("1.299,95") == Decimal("1299.95")
    assert parse_decimal("1,299.95") == Decimal("1299.95")
    assert parse_decimal("") is None


def test_zero_price_is_unavailable_but_generic_zero_decimal_is_preserved():
    assert parse_decimal("0,00") == Decimal("0.00")
    assert parse_price("0") is None
    assert parse_price("0,00 RSD") is None
    assert parse_price("1.249,90 RSD") == Decimal("1249.90")


def test_promotion_logic_with_and_without_dates():
    day = date(2026, 8, 10)
    assert effective_price(Decimal("200"), Decimal("150"), day, date(2026, 8, 1), date(2026, 8, 15)) == Decimal("150")
    assert effective_price(Decimal("200"), Decimal("150"), day, None, None) == Decimal("150")
    assert effective_price(Decimal("200"), Decimal("150"), day, date(2026, 8, 11), None) == Decimal("200")
    assert effective_price(Decimal("200"), Decimal("0"), day, None, None) == Decimal("200")
    assert effective_price(Decimal("0"), Decimal("150"), day, None, None) == Decimal("150")
    assert effective_price(Decimal("0"), Decimal("0"), day, None, None) is None
