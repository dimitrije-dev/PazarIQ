from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

from app.database.models import Report
from app.database.session import Database
from app.services.analysis_service import AnalysisOptions, AnalysisResult, AnalysisService


def slugify(value: str) -> str:
    text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-") or "brand"


class ReportService:
    def __init__(self, db: Database, analysis_service: AnalysisService, reports_root: Path):
        self.db, self.analysis_service, self.reports_root = db, analysis_service, reports_root

    def generate(self, result: AnalysisResult, options: AnalysisOptions, report_date: date | None = None) -> list[Path]:
        # Reporting is deliberately lazy: opening the desktop app must not import
        # Matplotlib/NumPy or build a font cache.
        report_date = report_date or date.today()
        output = self.reports_root / report_date.isoformat() / slugify(result.brand_name)
        output.mkdir(parents=True, exist_ok=True)
        for legacy_name in ("retailer_price_index.png", "top_decreases.png", "top_increases.png", "price_history.png", "retailer_comparison.png", "best_savings.png", "price_changes.png", "price_trend.png", "email_report.html"):
            (output / legacy_name).unlink(missing_ok=True)
        history = self.analysis_service.history_rows(self._brand_id(result.run_id))
        if options.generate_charts:
            from app.analytics.charts import generate_charts
            charts = generate_charts(result.current, result.changes, result.retailers, output, history)
        else:
            charts = {}
        files: list[Path] = list(charts.values())
        if options.generate_excel:
            from app.reporting.excel_report import generate_excel_report
            files.append(generate_excel_report(output / "price_report.xlsx", result.brand_name, report_date, result.current, result.changes, result.retailers, history, result.warnings, charts))
        if options.generate_html:
            from app.reporting.html_report import generate_html_report
            # Two renders of one template: the saved copy embeds its charts so it opens
            # correctly from disk, while mail clients need cid: references instead.
            files.append(generate_html_report(output / "report.html", result.brand_name, report_date, result.current, result.changes, result.retailers, charts, embed_images=True))
            if options.send_email:
                generate_html_report(output / "email_report.html", result.brand_name, report_date, result.current, result.changes, result.retailers, charts, embed_images=False)
        with self.db.session() as session:
            for path in files:
                session.add(Report(run_id=result.run_id, report_type=path.suffix.lstrip("."), file_path=str(path), created_at=datetime.utcnow()))
        result.report_files = files
        result.email_html = (output / "email_report.html") if options.generate_html and options.send_email else None
        return files

    def _brand_id(self, run_id: int) -> int:
        from app.database.models import AnalysisRun
        with self.db.session() as session:
            run = session.get(AnalysisRun, run_id)
            if not run:
                raise ValueError("Analysis run not found")
            return run.brand_id
