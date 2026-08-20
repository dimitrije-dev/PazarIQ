from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea, QTextEdit, QVBoxLayout, QWidget

from app.services.analysis_service import AnalysisOptions
from app.ui.pages.common import card_layout, page_header


class AnalysisPage(QWidget):
    run_requested = Signal(int, object, object)
    cancel_requested = Signal()

    def __init__(self):
        super().__init__()
        self.datasets = []
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(20)
        header, _ = page_header("Run Analysis", "Quick mode chooses a small practical set; select all only when you need a national refresh")
        root.addWidget(header)
        body = QHBoxLayout()
        left, left_layout = card_layout()
        left_layout.addWidget(QLabel("Brand"))
        self.brand_combo = QComboBox()
        self.brand_combo.setMinimumWidth(230)
        left_layout.addWidget(self.brand_combo)
        row = QHBoxLayout()
        title = QLabel("Retailers")
        title.setStyleSheet("font-size:16px;font-weight:700")
        row.addWidget(title)
        row.addStretch()
        quick = QPushButton("Quick selection")
        quick.clicked.connect(self._select_quick)
        all_button = QPushButton("All")
        all_button.clicked.connect(lambda: self._toggle_all(True))
        clear_button = QPushButton("Clear")
        clear_button.clicked.connect(lambda: self._toggle_all(False))
        row.addWidget(quick)
        row.addWidget(all_button)
        row.addWidget(clear_button)
        left_layout.addLayout(row)
        self.retailer_container = QWidget()
        self.retailer_layout = QVBoxLayout(self.retailer_container)
        self.retailer_layout.setContentsMargins(2, 2, 2, 2)
        self.retailer_layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.retailer_container)
        left_layout.addWidget(scroll, 1)
        self.estimate = QLabel("Discovering resource sizes…")
        self.estimate.setObjectName("muted")
        left_layout.addWidget(self.estimate)
        body.addWidget(left, 3)
        right, right_layout = card_layout()
        heading = QLabel("Simple options")
        heading.setStyleSheet("font-size:16px;font-weight:700")
        right_layout.addWidget(heading)
        self.options = {}
        for label, checked, hint in (
            ("Use promotion prices", True, "Count a valid promotional price as the current price."),
            ("Create report after analysis", True, "Excel workbook, readable HTML summary, and charts."),
            ("Email the report to me", False, "Uses the address configured in Settings → Email."),
            ("Download fresh files", False, "Ignore the cache and re-download every selected file."),
        ):
            checkbox = QCheckBox(label)
            checkbox.setChecked(checked)
            self.options[label] = checkbox
            right_layout.addWidget(checkbox)
            note = QLabel(hint)
            note.setObjectName("muted")
            note.setWordWrap(True)
            note.setContentsMargins(25, 0, 0, 6)
            right_layout.addWidget(note)
        self.options["Email the report to me"].toggled.connect(self._email_toggled)
        self.email_hint = QLabel("")
        self.email_hint.setObjectName("muted")
        self.email_hint.setWordWrap(True)
        right_layout.addWidget(self.email_hint)
        right_layout.addStretch()
        self.run_button = QPushButton("RUN ANALYSIS")
        self.run_button.setObjectName("primary")
        self.run_button.clicked.connect(self._emit_run)
        right_layout.addWidget(self.run_button)
        body.addWidget(right, 2)
        root.addLayout(body, 1)
        self.progress_frame, progress_layout = card_layout()
        progress_row = QHBoxLayout()
        self.progress_label = QLabel("Ready")
        self.progress_label.setStyleSheet("font-weight:650")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setVisible(False)
        self.cancel_button.clicked.connect(self.cancel_requested)
        progress_row.addWidget(self.progress_label)
        progress_row.addStretch()
        progress_row.addWidget(self.cancel_button)
        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.logs = QTextEdit()
        self.logs.setReadOnly(True)
        self.logs.setMaximumHeight(100)
        self.logs.setVisible(False)
        progress_layout.addLayout(progress_row)
        progress_layout.addWidget(self.progress)
        progress_layout.addWidget(self.logs)
        root.addWidget(self.progress_frame)

    def set_brands(self, brands, selected_id: int) -> None:
        self.brand_combo.clear()
        for brand in brands:
            self.brand_combo.addItem(brand.name, brand.id)
        self.brand_combo.setCurrentIndex(max(0, self.brand_combo.findData(selected_id)))

    def set_datasets(self, datasets) -> None:
        self.datasets = list(datasets)
        while self.retailer_layout.count() > 1:
            item = self.retailer_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for index, dataset in enumerate(self.datasets):
            size = sum(resource.size_bytes or 0 for resource in dataset.resources)
            label = dataset.organization_name + (f"  ·  {self._size(size)}" if size else "")
            checkbox = QCheckBox(label)
            checkbox.setChecked(False)
            checkbox.setProperty("dataset_index", index)
            checkbox.toggled.connect(self._update_estimate)
            self.retailer_layout.insertWidget(self.retailer_layout.count() - 1, checkbox)
        self._select_quick()
        self._update_estimate()

    @staticmethod
    def _size(value: int) -> str:
        for unit in ("B", "KB", "MB", "GB"):
            if value < 1024 or unit == "GB":
                return f"{value:.1f} {unit}"
            value /= 1024
        return ""

    def _toggle_all(self, checked: bool) -> None:
        for index in range(self.retailer_layout.count() - 1):
            widget = self.retailer_layout.itemAt(index).widget()
            if isinstance(widget, QCheckBox):
                widget.setChecked(checked)

    def _select_quick(self) -> None:
        """Choose up to four bounded resources so the default action stays practical."""
        chosen = 0
        for index in range(self.retailer_layout.count() - 1):
            widget = self.retailer_layout.itemAt(index).widget()
            if not isinstance(widget, QCheckBox):
                continue
            dataset = self.datasets[int(widget.property("dataset_index"))]
            size = sum(resource.size_bytes or 0 for resource in dataset.resources)
            suitable = chosen < 4 and (size == 0 or size <= 110 * 1024 * 1024)
            widget.setChecked(suitable)
            if suitable:
                chosen += 1

    def _selected(self) -> list:
        result = []
        for index in range(self.retailer_layout.count() - 1):
            widget = self.retailer_layout.itemAt(index).widget()
            if isinstance(widget, QCheckBox) and widget.isChecked():
                result.append(self.datasets[int(widget.property("dataset_index"))])
        return result

    def _update_estimate(self) -> None:
        selected = self._selected()
        total = sum(sum(resource.size_bytes or 0 for resource in dataset.resources) for dataset in selected)
        self.estimate.setText(f"{len(selected)} retailers selected   •   Up to {self._size(total) if total else 'unknown size'} on first run   •   unchanged files use cache")

    @staticmethod
    def _email_configured() -> bool:
        from app.email.delivery import is_configured
        return is_configured()

    def _email_toggled(self, checked: bool) -> None:
        """Emailing needs a report, so keep the two options consistent and warn early."""
        if checked:
            self.options["Create report after analysis"].setChecked(True)
            self.email_hint.setText(
                "" if self._email_configured()
                else "⚠  No email address is configured yet — open Settings → Email, fill in the form, and press Send test email."
            )
        else:
            self.email_hint.setText("")

    def _emit_run(self) -> None:
        selected = self._selected()
        if not selected:
            self.progress_label.setText("Select at least one retailer")
            return
        send_email = self.options["Email the report to me"].isChecked()
        if send_email and not self._email_configured():
            self.progress_label.setText("Configure Settings → Email before sending a report")
            return
        create_report = self.options["Create report after analysis"].isChecked() or send_email
        options = AnalysisOptions(
            include_promotions=self.options["Use promotion prices"].isChecked(), compare_history=True,
            force_refresh=self.options["Download fresh files"].isChecked(), generate_excel=create_report,
            generate_charts=create_report, generate_html=create_report, send_email=send_email,
        )
        self.run_requested.emit(int(self.brand_combo.currentData()), selected, options)

    def set_running(self, running: bool) -> None:
        self.run_button.setEnabled(not running)
        self.cancel_button.setVisible(running)
        if running:
            self.logs.clear()
            self.logs.setVisible(True)
            self.progress.setValue(1)

    def update_progress(self, value: int, message: str) -> None:
        self.progress.setValue(value)
        self.progress_label.setText(message)
        self.logs.append(f"{value:>3}%  {message}")
