from __future__ import annotations

import logging

from PySide6.QtCore import QSize, Qt, QThread, QTimer
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from app.services.alert_service import AlertService
from app.sources.catalog_cache import load_catalog, save_catalog
from app.ui.assets import logo_pixmap
from app.ui.icons import nav_icon
from app.ui.pages import AlertsPage, AnalysisPage, DashboardPage, HistoryPage, ProductsPage, ReportsPage, RetailersPage, SettingsPage
from app.ui.workers import AnalysisWorker, DiscoveryWorker

log = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    NAV = ("Overview", "Run Analysis", "Products", "Retailers", "History", "Alerts", "Reports", "Settings")
    NAV_SECTIONS = (
        ("MONITOR", ("Overview", "Alerts")),
        ("COLLECT", ("Run Analysis",)),
        ("ANALYSE", ("Products", "Retailers", "History")),
        ("OUTPUT", ("Reports", "Settings")),
    )
    NAV_IDLE = "#BCCBDC"
    NAV_ACTIVE = "#FFFFFF"

    def __init__(self, context):
        super().__init__()
        self.context = context
        self.datasets = []
        self.catalog_path = context.settings.cache_dir / "source_catalog.json"
        self._thread: QThread | None = None
        self._worker = None
        self._history: list[dict] | None = None
        self._history_brand_id: int | None = None
        self.setWindowTitle("PazarIQ — Brand Price Monitor")
        self.resize(1440, 900)
        self.setMinimumSize(1100, 720)
        root_widget = QWidget()
        root_widget.setObjectName("root")
        root = QHBoxLayout(root_widget)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._sidebar())
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(34, 28, 34, 28)
        self.stack = QStackedWidget()
        self.alert_service = AlertService(context.db)
        self.dashboard = DashboardPage()
        self.analysis = AnalysisPage()
        self.products = ProductsPage()
        self.retailers = RetailersPage()
        self.history = HistoryPage()
        self.alerts = AlertsPage(self.alert_service, self._current_brand)
        self.reports = ReportsPage(context.db)
        self.settings = SettingsPage(context.brand_service, context.settings, context.db)
        self.pages = [self.dashboard, self.analysis, self.products, self.retailers, self.history, self.alerts, self.reports, self.settings]
        for page in self.pages:
            self.stack.addWidget(page)
        content_layout.addWidget(self.stack)
        root.addWidget(content, 1)
        self.setCentralWidget(root_widget)
        self.dashboard.run_requested.connect(lambda: self.navigate(self.NAV.index("Run Analysis")))
        self.dashboard.brand_selected.connect(self._select_brand)
        self.dashboard.page_requested.connect(self._navigate_by_name)
        self.analysis.run_requested.connect(self.run_analysis)
        self.analysis.cancel_requested.connect(self.cancel_analysis)
        self.settings.brands_changed.connect(self.refresh_brands)
        self._install_shortcuts()
        self.refresh_brands()
        self.refresh_data_pages()
        cached, fresh = load_catalog(self.catalog_path)
        if cached:
            self._apply_catalog(cached, "Cached catalog")
        if not fresh:
            QTimer.singleShot(400, self.discover_sources)

    def _sidebar(self) -> QWidget:
        """Eight destinations read as a list; grouped into four jobs they read as a map."""
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(248)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 20, 14, 16)
        layout.setSpacing(3)
        title = QLabel()
        title.setObjectName("brandLogo")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setPixmap(logo_pixmap(180, 58))
        title.setFixedHeight(68)
        layout.addWidget(title)
        descriptor = QLabel("RETAIL PRICE INTELLIGENCE")
        descriptor.setObjectName("brandDescriptor")
        descriptor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(8)
        layout.addWidget(descriptor)
        layout.addSpacing(10)
        mode = QLabel("●  LIVE OFFICIAL DATA" if self.context.settings.mode == "live" else "●  DEMO / OFFLINE")
        mode.setObjectName("modeBadge")
        mode.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(mode)
        self.nav_buttons: dict[int, QPushButton] = {}
        for section, entries in self.NAV_SECTIONS:
            heading = QLabel(section)
            heading.setObjectName("navSection")
            layout.addWidget(heading)
            for label in entries:
                index = self.NAV.index(label)
                button = QPushButton(f"  {label}")
                button.setObjectName("navButton")
                button.setIcon(nav_icon(label, self.NAV_IDLE))
                button.setIconSize(QSize(18, 18))
                button.setCheckable(True)
                button.setAutoExclusive(True)
                button.setToolTip(f"{label}   ⌘{index + 1}")
                button.clicked.connect(lambda _checked=False, value=index: self.navigate(value))
                layout.addWidget(button)
                self.nav_buttons[index] = button
        self.nav_buttons[0].setChecked(True)
        self.nav_buttons[0].setIcon(nav_icon(self.NAV[0], self.NAV_ACTIVE))
        layout.addStretch()
        status_frame = QFrame()
        status_frame.setObjectName("sidebarStatus")
        status_layout = QVBoxLayout(status_frame)
        status_layout.setContentsMargins(13, 11, 13, 12)
        status_layout.setSpacing(4)
        status_title = QLabel("DATA STATUS")
        status_title.setObjectName("sidebarEyebrow")
        status_layout.addWidget(status_title)
        self.source_status = QLabel("Checking official sources…")
        self.source_status.setObjectName("mutedDark")
        self.source_status.setWordWrap(True)
        status_layout.addWidget(self.source_status)
        layout.addWidget(status_frame)
        footer = QLabel(f"PazarIQ {self.context.settings.app_version}  •  local database")
        footer.setObjectName("mutedDark")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(8)
        layout.addWidget(footer)
        return sidebar

    def _install_shortcuts(self) -> None:
        """⌘1…⌘8 reach every page without the mouse."""
        for index in range(len(self.NAV)):
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index + 1}"), self)
            shortcut.activated.connect(lambda value=index: self.navigate(value))

    def _update_nav_badges(self) -> None:
        """The count belongs where the user decides whether to look."""
        try:
            brand = self._current_brand()
            pending = len(self.alert_service.recent_events(brand.id, limit=50)) if brand else 0
        except Exception:
            pending = 0
        index = self.NAV.index("Alerts")
        self.nav_buttons[index].setText(f"  Alerts    ({pending})" if pending else "  Alerts")

    def navigate(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        for position, button in self.nav_buttons.items():
            button.setIcon(nav_icon(self.NAV[position], self.NAV_ACTIVE if position == index else self.NAV_IDLE))
        if self.NAV[index] != "Run Analysis":
            self.refresh_data_pages()

    def refresh_brands(self) -> None:
        brands = self.context.brand_service.list_brands()
        selected = self.context.brand_service.get_selected_brand()
        self.dashboard.set_brands(brands, selected.id)
        self.analysis.set_brands(brands, selected.id)
        self.settings.refresh()
        self.refresh_data_pages()

    def _select_brand(self, brand_id: int) -> None:
        try:
            self.context.brand_service.select_brand(brand_id)
            self.refresh_brands()
        except ValueError as exc:
            QMessageBox.warning(self, "Brand", str(exc))

    def _navigate_by_name(self, name: str) -> None:
        if name in self.NAV:
            self.navigate(self.NAV.index(name))

    def _overview_context(self, brand) -> dict:
        """Facts the overview states about itself: source, freshness, coverage, alerts."""
        from sqlalchemy import select

        from app.database.models import AnalysisRun

        last_run = None
        with self.context.db.session() as session:
            run = session.scalar(
                select(AnalysisRun).where(AnalysisRun.brand_id == brand.id).order_by(AnalysisRun.started_at.desc()).limit(1)
            )
            if run:
                last_run = {
                    "completed_at": run.completed_at or run.started_at,
                    "status": run.status,
                    "retailers": run.retailers_processed,
                    "warnings": run.warning_count,
                }
        try:
            alerts = self.alert_service.recent_events(brand.id, limit=6)
        except Exception:
            alerts = []
        return {
            "brand": brand.name, "mode": self.context.settings.mode, "last_run": last_run,
            "catalog": len(self.datasets), "alerts": alerts,
        }

    def _current_brand(self):
        try:
            return self.context.brand_service.get_selected_brand()
        except Exception:
            return None

    def refresh_data_pages(self, force: bool = False) -> None:
        """Reload the price history once per brand instead of on every navigation."""
        try:
            selected = self.context.brand_service.get_selected_brand()
            if force or self._history_brand_id != selected.id or self._history is None:
                self._history = self.context.analysis_service.history_rows(selected.id)
                self._history_brand_id = selected.id
            for page in (self.products, self.retailers, self.history, self.alerts):
                page.refresh(self._history)
            self.dashboard.refresh(self._history, self._overview_context(selected))
            self.reports.refresh()
            self._update_nav_badges()
        except Exception:
            log.exception("Refreshing the data pages failed")
            return

    def discover_sources(self) -> None:
        if self._thread and self._thread.isRunning():
            return
        self.source_status.setText("Discovering official datasets…")
        thread = QThread(self)
        worker = DiscoveryWorker(self.context.provider)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(lambda value, message: self.source_status.setText(message))
        worker.finished.connect(self._discovery_finished)
        worker.failed.connect(self._discovery_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._clear_thread)
        self._thread, self._worker = thread, worker
        thread.start()

    def _discovery_finished(self, datasets) -> None:
        self._apply_catalog(list(datasets), "Ready")
        try:
            save_catalog(self.catalog_path, self.datasets)
        except OSError:
            pass

    def _apply_catalog(self, datasets, status: str) -> None:
        self.datasets = list(datasets)
        self.analysis.set_datasets(self.datasets)
        total_size = sum(resource.size_bytes or 0 for dataset in self.datasets for resource in dataset.resources)
        self.source_status.setText(f"{status}  •  {len(self.datasets)} retailers\nCatalog: {total_size / 1024**3:,.1f} GB")

    def _discovery_failed(self, message: str) -> None:
        self.source_status.setText("Offline  •  cached data available")
        QMessageBox.warning(self, "Official data source", f"Dataset discovery could not complete. Cached analysis data remains available.\n\n{message}")

    def run_analysis(self, brand_id: int, datasets: list, options) -> None:
        if self._thread and self._thread.isRunning():
            return
        self.analysis.set_running(True)
        self.analysis.update_progress(1, "Starting analysis")
        thread = QThread(self)
        worker = AnalysisWorker(self.context, brand_id, datasets, options)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(self.analysis.update_progress)
        worker.finished.connect(self._analysis_finished)
        worker.failed.connect(self._analysis_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._clear_thread)
        self._thread, self._worker = thread, worker
        thread.start()

    def cancel_analysis(self) -> None:
        if isinstance(self._worker, AnalysisWorker):
            self._worker.cancel()
            self.analysis.update_progress(self.analysis.progress.value(), "Cancellation requested—finishing current file")

    def _analysis_finished(self, result) -> None:
        self.analysis.set_running(False)
        self.analysis.update_progress(100, f"{result.status.replace('_', ' ').title()} • {result.products_found} products • {result.retailers_processed} retailers")
        self.refresh_data_pages(force=True)
        lines = [f"Analysis complete — {result.products_found} products across {result.retailers_processed} retailers."]
        hits = getattr(result, "alerts", [])
        if hits:
            lines.append("\n" + "\n".join(f"⚠  {hit.message}" for hit in hits[:5]))
            if len(hits) > 5:
                lines.append(f"…and {len(hits) - 5} more on the Alerts page.")
        if result.report_files:
            lines.append(f"\nReport saved to:\n{result.report_files[0].parent}")
        if result.email_status == "sent":
            lines.append("\nThe report was emailed successfully.")
        elif result.email_status:
            lines.append(f"\nThe report could not be emailed.\n{result.email_status.removeprefix('failed: ')}")
        QMessageBox.information(self, "PazarIQ", "\n".join(lines))

    def _analysis_failed(self, message: str) -> None:
        self.analysis.set_running(False)
        self.analysis.update_progress(self.analysis.progress.value(), "Analysis failed")
        QMessageBox.critical(self, "Analysis error", f"The analysis could not finish. Technical details were written to the application log.\n\n{message}")

    def _clear_thread(self) -> None:
        if self._thread:
            self._thread.deleteLater()
        self._thread, self._worker = None, None

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._thread and self._thread.isRunning():
            answer = QMessageBox.question(self, "Quit", "An operation is still running. Request cancellation and quit?")
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore(); return
            self.cancel_analysis()
            self._thread.quit()
            self._thread.wait(3000)
        close = getattr(self.context.provider, "close", None)
        if close:
            close()
        event.accept()
