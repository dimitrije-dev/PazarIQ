from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import polars as pl

from app.ingestion.normalizer import brand_matches, map_columns, validate_column_mapping


@dataclass(slots=True)
class CsvFormat:
    separator: str
    encoding: str
    columns: list[str]
    mapping: dict[str, str]


def detect_encoding(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    try:
        raw.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "cp1250"


def detect_delimiter(text: str) -> str:
    first_lines = "\n".join(line for line in text.splitlines()[:8] if line.strip())
    try:
        return csv.Sniffer().sniff(first_lines, delimiters=";,\t").delimiter
    except csv.Error:
        header = first_lines.splitlines()[0] if first_lines else ""
        return max((";", ",", "\t"), key=header.count)


def inspect_csv(path: Path) -> CsvFormat:
    raw = path.read_bytes()[:256_000]
    encoding = detect_encoding(raw)
    text = raw.decode(encoding, errors="replace")
    delimiter = detect_delimiter(text)
    columns = next(csv.reader(text.splitlines(), delimiter=delimiter), [])
    columns = [column.strip().lstrip("\ufeff") for column in columns]
    mapping = map_columns(columns)
    return CsvFormat(delimiter, encoding, columns, mapping)


def validate_price_csv(path: Path) -> tuple[bool, str, CsvFormat]:
    fmt = inspect_csv(path)
    valid, reason = validate_column_mapping(fmt.mapping)
    return valid, reason, fmt


def _scan_path(path: Path, fmt: CsvFormat) -> tuple[Path, str]:
    if fmt.encoding != "cp1250":
        return path, "utf8-lossy"
    converted = path.with_suffix(path.suffix + ".utf8.csv")
    if not converted.exists() or converted.stat().st_mtime < path.stat().st_mtime:
        with path.open("r", encoding="cp1250", errors="replace", newline="") as source, converted.open("w", encoding="utf-8", newline="") as destination:
            while chunk := source.read(1024 * 1024):
                destination.write(chunk)
    return converted, "utf8"


def scan_brand_rows(path: Path, selected_brand: str, aliases: list[str] | None = None) -> list[dict[str, Any]]:
    valid, reason, fmt = validate_price_csv(path)
    if not valid:
        raise ValueError(reason)
    scan_path, polars_encoding = _scan_path(path, fmt)
    lazy = pl.scan_csv(
        scan_path,
        separator=fmt.separator,
        encoding=polars_encoding,
        infer_schema_length=0,
        ignore_errors=True,
        truncate_ragged_lines=True,
        null_values=["", "NULL", "null", "N/A", "nan"],
    ).rename(fmt.mapping)
    wanted = list(dict.fromkeys(fmt.mapping.values()))
    lazy = lazy.select([pl.col(name).cast(pl.String, strict=False) for name in wanted])
    originals = [selected_brand, *(aliases or [])]
    patterns = []
    for value in originals:
        value = unicodedata.normalize("NFC", value).strip().lower()
        if value:
            patterns.append(re.escape(value))
    if not patterns:
        return []
    source_filter = pl.col("brand_raw").fill_null("").str.to_lowercase().str.contains("|".join(patterns), literal=False)
    frame = lazy.filter(source_filter).collect(engine="streaming")
    return [row for row in frame.iter_rows(named=True) if brand_matches(selected_brand, row.get("brand_raw", "")) or any(brand_matches(alias, row.get("brand_raw", "")) for alias in aliases or [])]


def distinct_brand_values(path: Path) -> list[str]:
    """Collect distinct non-empty brand values from an already cached compatible file."""
    valid, reason, fmt = validate_price_csv(path)
    if not valid:
        raise ValueError(reason)
    raw_brand = next(raw for raw, canonical in fmt.mapping.items() if canonical == "brand_raw")
    scan_path, polars_encoding = _scan_path(path, fmt)
    frame = (
        pl.scan_csv(scan_path, separator=fmt.separator, encoding=polars_encoding, infer_schema_length=0, ignore_errors=True, truncate_ragged_lines=True)
        .select(pl.col(raw_brand).cast(pl.String, strict=False).str.strip_chars().alias("brand"))
        .filter(pl.col("brand").is_not_null() & (pl.col("brand") != ""))
        .unique()
        .collect(engine="streaming")
    )
    return frame["brand"].to_list()
