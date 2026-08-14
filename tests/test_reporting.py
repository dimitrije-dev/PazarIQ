from datetime import date
from decimal import Decimal
from zipfile import ZipFile

from app.reporting.excel_report import generate_excel_report
from app.reporting.html_report import generate_html_report


def sample():
    current = [{"product_id": 1, "ean": "8600000000001", "product_name": "Product", "brand": "Example", "retailer": "Market", "regular_price": Decimal("200"), "discount_price": Decimal("180"), "effective_price": Decimal("180"), "price_list_date": date(2026, 8, 14), "promotion": True}]
    changes = [{**current[0], "previous_price": Decimal("190"), "absolute_change": Decimal("-10"), "percentage_change": Decimal("-5.263") }]
    return current, changes


def test_excel_generation(tmp_path):
    current, changes = sample()
    target = generate_excel_report(tmp_path / "report.xlsx", "Example", date(2026, 8, 14), current, changes, [], current, [])
    assert target.exists() and target.stat().st_size > 5000
    with ZipFile(target) as archive:
        workbook_xml = archive.read("xl/workbook.xml").decode()
    assert "Best Prices" in workbook_xml
    assert "All Current Prices" in workbook_xml
    assert "History" not in workbook_xml


def test_html_generation_escapes_content(tmp_path):
    current, changes = sample()
    target = generate_html_report(tmp_path / "report.html", "Example <Brand>", date(2026, 8, 14), current, changes, [])
    text = target.read_text()
    assert "PazarIQ" in text
    assert "Example &lt;Brand&gt;" in text
