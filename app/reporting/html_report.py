from __future__ import annotations

import base64
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.analytics.comparison import best_price_summary


def _rsd(value) -> str:
    """Money is easier to scan with a thousands separator and a fixed decimal count."""
    try:
        return f"{float(value):,.2f} RSD"
    except (TypeError, ValueError):
        return "—"


def _data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def _headline(current: list[dict], changes: list[dict], best: list[dict]) -> str:
    """One plain sentence so the reader knows the answer before reading any table."""
    products = len({row["product_id"] for row in current})
    retailers = len({row["retailer"] for row in current})
    if not products:
        return "No valid prices were found for this brand in the selected retailers."
    total_saving = sum(row["saving"] for row in best)
    down = sum(1 for row in changes if float(row.get("percentage_change") or 0) < 0)
    up = sum(1 for row in changes if float(row.get("percentage_change") or 0) > 0)
    sentence = f"{products} products were compared across {retailers} retailers."
    if total_saving > 0:
        sentence += f" Always buying at the cheapest retailer would save {total_saving:,.0f} RSD in total."
    if down or up:
        sentence += f" Since the previous analysis {down} prices went down and {up} went up."
    return sentence


def generate_html_report(
    path: Path,
    brand: str,
    analysis_date: date,
    current: list[dict],
    changes: list[dict],
    retailers: list[dict],
    charts: dict[str, Path] | None = None,
    embed_images: bool = True,
) -> Path:
    """Render the readable price summary.

    ``embed_images`` controls how charts are referenced. Embedded base64 keeps a
    saved file self-contained so it opens correctly in a browser; ``cid:`` links
    are what mail clients need, so the emailed copy is rendered separately.
    """
    template_dir = Path(__file__).parent / "templates"
    env = Environment(loader=FileSystemLoader(template_dir), autoescape=select_autoescape(["html"]))
    env.filters["rsd"] = _rsd
    template = env.get_template("email_report.html")
    best = best_price_summary(current)
    charts = charts or {}

    movements = sorted(
        (row for row in changes if row.get("percentage_change") is not None),
        key=lambda row: abs(float(row["percentage_change"])),
        reverse=True,
    )[:12]

    html = template.render(
        subject=f"PazarIQ • {brand} • {analysis_date:%d.%m.%Y}",
        brand=brand,
        analysis_date=f"{analysis_date:%d.%m.%Y}",
        headline=_headline(current, changes, best),
        metrics=[
            ("Products", str(len({row["product_id"] for row in current}))),
            ("Retailers", str(len({row["retailer"] for row in current}))),
            ("On promotion", str(sum(1 for row in current if row.get("promotion")))),
            ("Largest saving", f"{max((row['saving'] for row in best), default=0):,.0f} RSD"),
        ],
        best_prices=[{
            "product": row["product"],
            "retailer": row["retailer"],
            "price": row["price"],
            "highest": row["highest_price"],
            "saving": row["saving"],
            "promotion": row["promotion"],
        } for row in sorted(best, key=lambda row: row["saving"], reverse=True)[:15]],
        movements=[{
            "product": row["product_name"],
            "retailer": row["retailer"],
            "before": row["previous_price"],
            "now": row["effective_price"],
            "percent": float(row["percentage_change"]),
        } for row in movements],
        retailer_rows=[{
            "retailer": row["retailer"],
            "compared": row["common_products"],
            "share": row["cheapest_share"],
            "index": row["price_index"],
            "above": row["average_difference"],
        } for row in retailers],
        charts=[
            {"src": _data_uri(chart) if embed_images else f"cid:{name}", "title": name.replace("_", " ").capitalize()}
            for name, chart in charts.items()
        ],
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path
