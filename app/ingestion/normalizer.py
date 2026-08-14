from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any


CANONICAL_COLUMNS = {
    "kategorija": "category_code",
    "sifra kategorije": "category_code",
    "naziv kategorije": "category_name",
    "naziv proizvoda": "product_name",
    "proizvod": "product_name",
    "robna marka": "brand_raw",
    "brend": "brand_raw",
    "barkod proizvoda": "ean",
    "barkod": "ean",
    "ean": "ean",
    "jedinica mere": "unit",
    "naziv trgovca formata": "retailer_format",
    "naziv trgovca i formata": "retailer_format",
    "trgovac format": "retailer_format",
    "datum cenovnika": "price_list_date",
    "redovna cena": "regular_price",
    "cena po jedinici mere": "unit_price",
    "snizena cena": "discount_price",
    "datum pocetka snizenja": "discount_start",
    "datum kraja snizenja": "discount_end",
    "stopa pdv": "vat_rate",
}

REQUIRED_COLUMNS = {"product_name", "brand_raw", "retailer_format", "price_list_date", "regular_price"}


def normalize_text(value: Any) -> str:
    text = "" if value is None else str(value)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.lower().strip()
    text = re.sub(r"[\u2010-\u2015*_]+", " ", text)
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def normalize_column(value: str) -> str | None:
    normalized = normalize_text(value)
    return CANONICAL_COLUMNS.get(normalized)


def map_columns(columns: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for raw in columns:
        canonical = normalize_column(raw)
        if canonical and canonical not in mapping.values():
            mapping[raw] = canonical
    return mapping


def validate_column_mapping(mapping: dict[str, str]) -> tuple[bool, str]:
    present = set(mapping.values())
    missing = sorted(REQUIRED_COLUMNS - present)
    return (not missing, "" if not missing else f"Missing required columns: {', '.join(missing)}")


def normalize_ean(value: Any) -> str | None:
    if value is None:
        return None
    raw = str(value).strip().replace(" ", "")
    if raw.endswith(".0"):
        raw = raw[:-2]
    raw = raw.replace("'", "")
    if not raw.isdigit() or not 8 <= len(raw) <= 18:
        return None
    return raw


def parse_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    raw = str(value).strip().replace("\u00a0", "").replace(" ", "")
    if not raw or raw.lower() in {"nan", "null", "none", "-", "/"}:
        return None
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    else:
        raw = raw.replace(",", ".")
    raw = re.sub(r"[^0-9.\-]", "", raw)
    try:
        result = Decimal(raw)
        return result if result >= 0 else None
    except (InvalidOperation, ValueError):
        return None


def parse_price(value: Any) -> Decimal | None:
    """Parse a retail price and reject zero/negative placeholders as unavailable."""
    result = parse_decimal(value)
    return result if result is not None and result > 0 else None


def parse_date(value: Any) -> date | None:
    if value is None or str(value).strip().lower() in {"", "nan", "null", "none"}:
        return None
    raw = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def effective_price(
    regular: Decimal | None,
    discount: Decimal | None,
    price_date: date,
    discount_start: date | None,
    discount_end: date | None,
) -> Decimal | None:
    regular = regular if regular is not None and regular > 0 else None
    discount = discount if discount is not None and discount > 0 else None
    if discount is None:
        return regular
    starts = discount_start is None or price_date >= discount_start
    ends = discount_end is None or price_date <= discount_end
    return discount if starts and ends else regular


def brand_matches(selected: str, source: str) -> bool:
    selected_n = normalize_text(selected)
    source_n = normalize_text(source)
    if not selected_n or not source_n:
        return False
    if selected_n == source_n:
        return True
    selected_tokens = set(selected_n.split())
    source_tokens = set(source_n.split())
    return selected_tokens <= source_tokens or (len(selected_n) >= 4 and selected_n in source_n)


def observation_fingerprint(*values: Any) -> str:
    stable = "|".join("" if value is None else str(value) for value in values)
    return hashlib.sha256(stable.encode("utf-8")).hexdigest()
