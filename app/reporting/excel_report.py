from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import xlsxwriter

from app.analytics.comparison import best_price_summary


def _value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    return value


def generate_excel_report(
    path: Path,
    brand: str,
    analysis_date: date,
    current: list[dict],
    changes: list[dict],
    retailers: list[dict],
    history: list[dict],
    warnings: list[str],
    charts: dict[str, Path] | None = None,
) -> Path:
    """Generate a deliberately short workbook: answers first, raw current prices second."""
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook = xlsxwriter.Workbook(path)
    workbook.set_properties({"title": f"PazarIQ — {brand}", "company": "PazarIQ"})
    title = workbook.add_format({"bold": True, "font_size": 22, "font_color": "#17201C"})
    subtitle = workbook.add_format({"font_size": 11, "font_color": "#66736D"})
    label = workbook.add_format({"bold": True, "font_color": "#66736D", "bg_color": "#F1F4F3"})
    metric = workbook.add_format({"bold": True, "font_size": 16, "font_color": "#17201C", "bg_color": "#E9F6EF"})
    header = workbook.add_format({"bold": True, "font_color": "#17201C", "bg_color": "#DDF1E7", "bottom": 1, "bottom_color": "#C8D8D0"})
    money = workbook.add_format({"num_format": '#,##0.00 "RSD"'})
    date_fmt = workbook.add_format({"num_format": "dd.mm.yyyy"})
    percent = workbook.add_format({"num_format": '0.0"%"'})
    increase = workbook.add_format({"bg_color": "#FBECEC", "font_color": "#A53E43"})
    decrease = workbook.add_format({"bg_color": "#E9F6EF", "font_color": "#317C57"})

    best = best_price_summary(current)
    promotions = sum(1 for row in current if row.get("promotion"))
    best_saving = max((row["saving"] for row in best), default=0)

    overview = workbook.add_worksheet("Overview")
    overview.hide_gridlines(2)
    overview.set_column("A:A", 22)
    overview.set_column("B:B", 20)
    overview.set_column("D:L", 14)
    overview.write("A1", "PazarIQ", title)
    overview.write("A2", f"Simple price summary • {brand} • {analysis_date:%d.%m.%Y}", subtitle)
    metrics = [
        ("Products", len({row["product_id"] for row in current})),
        ("Retailers", len({row["retailer"] for row in current})),
        ("Promotions", promotions),
        ("Best saving", best_saving),
    ]
    for row_no, (name, value) in enumerate(metrics, start=4):
        overview.write(row_no, 0, name, label)
        overview.write(row_no, 1, value, money if name == "Best saving" else metric)
    chart_row = 3
    for chart_path in (charts or {}).values():
        overview.insert_image(chart_row, 3, str(chart_path), {"x_scale": .68, "y_scale": .68})
        chart_row += 18

    def write_table(name: str, headers: list[str], rows: list[list[Any]], widths: list[int], money_columns: set[int] = set(), date_columns: set[int] = set(), percent_columns: set[int] = set()) -> None:
        sheet = workbook.add_worksheet(name)
        sheet.hide_gridlines(2)
        sheet.freeze_panes(1, 0)
        for column, (heading, width) in enumerate(zip(headers, widths)):
            sheet.write(0, column, heading, header)
            cell_format = money if column in money_columns else date_fmt if column in date_columns else percent if column in percent_columns else None
            sheet.set_column(column, column, width, cell_format)
        for row_number, values in enumerate(rows, start=1):
            for column, value in enumerate(values):
                sheet.write(row_number, column, _value(value))
        if rows:
            sheet.autofilter(0, 0, len(rows), len(headers) - 1)

    best_rows = [[row.get("ean"), row["product"], row["retailer"], row["price"], row["highest_price"], row["saving"], "Yes" if row["promotion"] else "No"] for row in best]
    write_table("Best Prices", ["EAN", "Product", "Cheapest Retailer", "Cheapest Price", "Highest Price", "Possible Saving", "Promotion"], best_rows, [18, 44, 28, 18, 18, 18, 14], {3, 4, 5})

    current_rows = [[row.get("ean"), row["product_name"], row["retailer"], row.get("regular_price"), row.get("discount_price"), row["effective_price"], row["price_list_date"]] for row in current]
    write_table("All Current Prices", ["EAN", "Product", "Retailer", "Regular", "Promotion", "Effective", "Price Date"], current_rows, [18, 44, 28, 17, 17, 17, 14], {3, 4, 5}, {6})

    change_rows = [[row.get("ean"), row["product_name"], row["retailer"], row["previous_price"], row["effective_price"], row["absolute_change"], row["percentage_change"], row["price_list_date"]] for row in changes]
    write_table("Price Changes", ["EAN", "Product", "Retailer", "Before", "Now", "Difference", "Change", "Date"], change_rows, [18, 44, 28, 16, 16, 16, 14, 14], {3, 4, 5}, {7}, {6})
    change_sheet = workbook.get_worksheet_by_name("Price Changes")
    if change_rows and change_sheet:
        change_sheet.conditional_format(1, 5, len(change_rows), 6, {"type": "cell", "criteria": ">", "value": 0, "format": increase})
        change_sheet.conditional_format(1, 5, len(change_rows), 6, {"type": "cell", "criteria": "<", "value": 0, "format": decrease})

    retailer_rows = [[row["retailer"], row["common_products"], row["cheapest_count"], row["cheapest_share"], row["price_index"], row["average_difference"]] for row in retailers]
    write_table("Retailer Comparison", ["Retailer", "Compared Products", "Cheapest Count", "Cheapest Share", "Price Index", "Avg. Above Cheapest"], retailer_rows, [28, 20, 18, 18, 16, 22], {5}, set(), {3, 4})

    notes = [[warning] for warning in warnings]
    if not notes:
        notes = [["No source warnings in this analysis."]]
    notes.append([f"Historical observations remain stored in SQLite ({len(history)} rows for this brand); this simple workbook shows only current answers and changes."])
    write_table("Source Notes", ["Message"], notes, [115])
    workbook.close()
    return path
