from __future__ import annotations

from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.analytics.comparison import best_price_summary


def generate_html_report(path: Path, brand: str, analysis_date: date, current: list[dict], changes: list[dict], retailers: list[dict], embedded_charts: list[str] | None = None) -> Path:
    template_dir = Path(__file__).parent / "templates"
    env = Environment(loader=FileSystemLoader(template_dir), autoescape=select_autoescape(["html"]))
    template = env.get_template("email_report.html")
    best = best_price_summary(current)
    decreases_raw = sorted([r for r in changes if float(r.get("absolute_change") or 0) < 0], key=lambda r: float(r["percentage_change"]))[:8]
    increases_raw = sorted([r for r in changes if float(r.get("absolute_change") or 0) > 0], key=lambda r: float(r["percentage_change"]), reverse=True)[:8]
    html = template.render(
        subject=f"PazarIQ • {brand} • {analysis_date:%d.%m.%Y}", brand=brand, analysis_date=f"{analysis_date:%d.%m.%Y}",
        metrics=[("Products", len({r["product_id"] for r in current})), ("Retailers", len({r["retailer"] for r in current})), ("Promotions", sum(1 for r in current if r.get("promotion"))), ("Best saving", f"{max((r['saving'] for r in best), default=0):,.0f} RSD")],
        best_prices=best[:12],
        decreases=[{"label": f"{r['product_name']} · {r['retailer']}", "value": f"{float(r['percentage_change']):.1f}%"} for r in decreases_raw],
        increases=[{"label": f"{r['product_name']} · {r['retailer']}", "value": f"+{float(r['percentage_change']):.1f}%"} for r in increases_raw],
        retailer_rows=[{"label": r["retailer"], "value": f"Index {r['price_index']:.1f}" if r.get("price_index") else "—"} for r in retailers],
        embedded_charts=embedded_charts or [],
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path
