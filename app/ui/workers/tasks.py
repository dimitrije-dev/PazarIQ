from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal, Slot

from app.email.delivery import send_report
from app.services.alert_service import AlertService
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
            if result.status != "cancelled":
                result.alerts = AlertService(self.context.db).evaluate(self.brand_id, result.current, result.changes, result.run_id)
            if result.status != "cancelled" and create_report:
                self.progress.emit(94, "Generating charts and reports")
                self.context.report_service.generate(result, self.options)
                if self.options.send_email:
                    self.progress.emit(98, "Sending email report")
                    try:
                        send_report(result)
                        result.email_status = "sent"
                    except Exception as exc:  # a delivery problem must not discard a finished analysis
                        logging.exception("Sending the email report failed")
                        result.email_status = f"failed: {exc}"
                        result.warnings.append(f"Email not sent: {exc}")
            self.progress.emit(100, "Completed")
            self.finished.emit(result)
        except Exception as exc:
            logging.exception("Analysis failed")
            self.failed.emit(str(exc))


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
