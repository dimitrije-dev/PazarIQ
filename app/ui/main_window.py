from __future__ import annotations

from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from app.sources.catalog_cache import load_catalog, save_catalog
from app.ui.assets import logo_pixmap
from app.ui.pages import AnalysisPage, DashboardPage, ProductsPage, ReportsPage, SettingsPage
from app.ui.workers import AnalysisWorker, DiscoveryWorker


class MainWindow(QMainWindow):
    NAV = ("Overview", "Run Analysis", "Products", "Reports", "Settings")

    def __init__(self, context):
        super().__init__()
        self.context = context
        self.datasets = []
        self.catalog_path = context.settings.cache_dir / "source_catalog.json"
        self._thread: QThread | None = None
        self._worker = None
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
        self.dashboard = DashboardPage()
        self.analysis = AnalysisPage()
        self.products = ProductsPage()
        self.reports = ReportsPage(context.db)
        self.settings = SettingsPage(context.brand_service)
        self.pages = [self.dashboard, self.analysis, self.products, self.reports, self.settings]
        for page in self.pages:
            self.stack.addWidget(page)
        content_layout.addWidget(self.stack)
        root.addWidget(content, 1)
        self.setCentralWidget(root_widget)
        self.dashboard.run_requested.connect(lambda: self.navigate(1))
        self.dashboard.brand_selected.connect(self._select_brand)
        self.analysis.run_requested.connect(self.run_analysis)
        self.analysis.cancel_requested.connect(self.cancel_analysis)
        self.settings.brands_changed.connect(self.refresh_brands)
        self.refresh_brands()
        self.refresh_data_pages()
        cached, fresh = load_catalog(self.catalog_path)
        if cached:
            self._apply_catalog(cached, "Cached catalog")
        if not fresh:
            QTimer.singleShot(400, self.discover_sources)

    def _sidebar(self) -> QWidget:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(252)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(18, 22, 18, 20)
        layout.setSpacing(8)
        title = QLabel()
        title.setObjectName("brandLogo")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setPixmap(logo_pixmap())
        title.setFixedHeight(76)
        layout.addWidget(title)
        descriptor = QLabel("RETAIL PRICE INTELLIGENCE")
        descriptor.setObjectName("brandDescriptor")
        descriptor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(descriptor)
        mode = QLabel("●  LIVE OFFICIAL DATA" if self.context.settings.mode == "live" else "●  DEMO / OFFLINE")
        mode.setObjectName("modeBadge")
        mode.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(mode)
        self.nav_buttons = []
        for index, label in enumerate(self.NAV):
            button = QPushButton(label)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.clicked.connect(lambda _checked=False, value=index: self.navigate(value))
            layout.addWidget(button)
            self.nav_buttons.append(button)
        self.nav_buttons[0].setChecked(True)
        layout.addStretch()
        status_frame = QFrame()
        status_frame.setObjectName("sidebarStatus")
        status_layout = QVBoxLayout(status_frame)
        status_layout.setContentsMargins(12, 11, 12, 11)
        status_title = QLabel("DATA STATUS")
        status_title.setObjectName("sidebarEyebrow")
        status_layout.addWidget(status_title)
        self.source_status = QLabel("Checking official sources…")
        self.source_status.setObjectName("mutedDark")
        self.source_status.setWordWrap(True)
        status_layout.addWidget(self.source_status)
        layout.addWidget(status_frame)
        database = QLabel(f"Local database  •  Ready\nVersion {self.context.settings.app_version}")
        database.setObjectName("mutedDark")
        layout.addWidget(database)
        return sidebar

    def navigate(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        if index in {0, 2, 3}:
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

    def refresh_data_pages(self) -> None:
        try:
            selected = self.context.brand_service.get_selected_brand()
            history = self.context.analysis_service.history_rows(selected.id)
            for page in (self.dashboard, self.products):
                page.refresh(history)
            self.reports.refresh()
        except Exception:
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
        self.refresh_data_pages()
        if result.report_files:
            message = f"Analysis complete. {result.products_found} products found across {result.retailers_processed} retailers.\n\nReports: {result.report_files[0].parent}"
        else:
            message = f"Analysis complete. {result.products_found} products found."
        QMessageBox.information(self, "PazarIQ", message)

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
