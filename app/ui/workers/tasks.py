from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal, Slot

from app.services.analysis_service import AnalysisOptions


class DiscoveryWorker(QObject):
    progress = Signal(int, str)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, provider):
        super().__init__()
        self.provider = provider

    @Slot()
    def run(self) -> None:
        try:
            def report(done, total, label):
                self.progress.emit(int(done / max(total, 1) * 100), f"Discovering retailer {done} of {total}")
            self.finished.emit(self.provider.discover(progress=report))
        except Exception as exc:
            logging.exception("Dataset discovery failed")
            self.failed.emit(str(exc))


class AnalysisWorker(QObject):
    progress = Signal(int, str)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, context, brand_id: int, datasets: list, options: AnalysisOptions):
        super().__init__()
        self.context, self.brand_id, self.datasets, self.options = context, brand_id, datasets, options
        self._cancelled = False

    @Slot()
    def cancel(self) -> None:
        self._cancelled = True

    @Slot()
    def run(self) -> None:
        try:
            result = self.context.analysis_service.run(self.brand_id, self.datasets, self.options, lambda value, message: self.progress.emit(value, message), lambda: self._cancelled, self.context.settings.mode)
            create_report = self.options.generate_charts or self.options.generate_excel or self.options.generate_html or self.options.send_email
            if result.status != "cancelled" and create_report:
                self.progress.emit(94, "Generating charts and reports")
                self.context.report_service.generate(result, self.options)
                if self.options.send_email:
                    self.progress.emit(98, "Sending email report")
                    self._send_email(result)
            self.progress.emit(100, "Completed")
            self.finished.emit(result)
        except Exception as exc:
            logging.exception("Analysis failed")
            self.failed.emit(str(exc))

    def _send_email(self, result) -> None:
        from datetime import date
        from pathlib import Path
        from PySide6.QtCore import QSettings
        from app.email.smtp_sender import EmailSettings, SmtpSender
        settings = QSettings("BrandPriceMonitor", "BrandPriceMonitor")
        email = EmailSettings(
            host=str(settings.value("email/host", "")), port=int(settings.value("email/port", 587)),
            email=str(settings.value("email/email", "")), recipient=str(settings.value("email/recipient", "")),
            use_tls=str(settings.value("email/use_tls", "true")).lower() in {"1", "true"}, preset=str(settings.value("email/preset", "Custom")),
        )
        html = next((path for path in result.report_files if path.suffix == ".html"), None)
        excel = next((path for path in result.report_files if path.suffix == ".xlsx"), None)
        if not html:
            raise ValueError("Enable HTML report generation to send email")
        images = {path.stem: path for path in result.report_files if path.suffix == ".png"}
        SmtpSender().send(email, f"PazarIQ • {result.brand_name} • {date.today():%d.%m.%Y}", html, [excel] if excel else [], images)


class BrandDiscoveryWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, brand_service):
        super().__init__()
        self.brand_service = brand_service

    @Slot()
    def run(self) -> None:
        try:
            self.finished.emit(self.brand_service.discover_cached_brand_values())
        except Exception as exc:
            logging.exception("Cached brand discovery failed")
            self.failed.emit(str(exc))
