from app.ingestion.csv_reader import detect_delimiter, inspect_csv, scan_brand_rows, validate_price_csv


def test_delimiter_detection():
    assert detect_delimiter("a;b;c\n1;2;3") == ";"
    assert detect_delimiter("a,b,c\n1,2,3") == ","
    assert detect_delimiter("a\tb\tc\n1\t2\t3") == "\t"


def test_header_validation(fixtures_dir):
    valid, reason, fmt = validate_price_csv(fixtures_dir / "prices_semicolon.csv")
    assert valid, reason
    assert fmt.separator == ";"
    assert fmt.mapping["Robna marka"] == "brand_raw"


def test_lazy_brand_filter(fixtures_dir):
    rows = scan_brand_rows(fixtures_dir / "prices_semicolon.csv", "Example")
    assert len(rows) == 1
    assert rows[0]["ean"] == "08600000000001"

