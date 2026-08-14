from __future__ import annotations

from PySide6.QtCore import QSettings, QThread, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget

from app.email.smtp_sender import EmailSettings, SmtpSender
from app.ui.pages.common import card_layout, page_header
from app.ui.workers import BrandDiscoveryWorker


class SettingsPage(QWidget):
    brands_changed = Signal()

    def __init__(self, brand_service):
        super().__init__()
        self.brand_service = brand_service
        self.settings = QSettings("BrandPriceMonitor", "BrandPriceMonitor")
        self.discovery_thread = None
        self.discovery_worker = None
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        header, _ = page_header("Settings", "Manage brands, aliases, and optional email delivery without editing code")
        root.addWidget(header)
        tabs = QTabWidget()
        tabs.addTab(self._brand_tab(), "Brands & aliases")
        tabs.addTab(self._email_tab(), "Email")
        root.addWidget(tabs, 1)
        self.refresh()

    def _brand_tab(self):
        tab = QWidget()
        layout = QHBoxLayout(tab)
        brands_card, brands_layout = card_layout()
        brands_layout.addWidget(QLabel("Configured brands"))
        self.brand_list = QListWidget()
        self.brand_list.currentRowChanged.connect(self._load_aliases)
        brands_layout.addWidget(self.brand_list)
        buttons = QHBoxLayout()
        for label, slot in (("Add", self._add_brand), ("Rename", self._rename_brand), ("Remove", self._remove_brand), ("Select", self._select_brand)):
            button = QPushButton(label)
            button.clicked.connect(slot)
            buttons.addWidget(button)
        brands_layout.addLayout(buttons)
        self.discover_button = QPushButton("Discover Brands in Cached Data")
        self.discover_button.setToolTip("Scans only files already downloaded; it never downloads national datasets.")
        self.discover_button.clicked.connect(self._discover_brands)
        brands_layout.addWidget(self.discover_button)
        layout.addWidget(brands_card)
        aliases_card, aliases_layout = card_layout()
        aliases_layout.addWidget(QLabel("Source aliases learned from official data"))
        self.alias_list = QListWidget()
        aliases_layout.addWidget(self.alias_list)
        alias_buttons = QHBoxLayout()
        add_alias = QPushButton("Add alias")
        add_alias.clicked.connect(self._add_alias)
        remove_alias = QPushButton("Remove alias")
        remove_alias.clicked.connect(self._remove_alias)
        alias_buttons.addWidget(add_alias)
        alias_buttons.addWidget(remove_alias)
        aliases_layout.addLayout(alias_buttons)
        layout.addWidget(aliases_card)
        return tab

    def _email_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        card, card_layout_ = card_layout()
        form = QFormLayout()
        self.preset = QComboBox()
        self.preset.addItems(["Gmail", "Outlook", "Custom"])
        self.preset.currentTextChanged.connect(self._preset_changed)
        self.host = QLineEdit()
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(587)
        self.email = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Stored securely in the system keyring")
        self.recipient = QLineEdit()
        self.tls = QCheckBox("Use STARTTLS")
        self.tls.setChecked(True)
        for label, widget in (("Preset", self.preset), ("SMTP host", self.host), ("SMTP port", self.port), ("Email address", self.email), ("App / SMTP password", self.password), ("Recipient", self.recipient), ("Security", self.tls)):
            form.addRow(label, widget)
        card_layout_.addLayout(form)
        buttons = QHBoxLayout()
        save = QPushButton("Save settings")
        save.setObjectName("primary")
        save.clicked.connect(self._save_email)
        test = QPushButton("TEST EMAIL")
        test.clicked.connect(self._test_email)
        buttons.addWidget(save)
        buttons.addWidget(test)
        buttons.addStretch()
        card_layout_.addLayout(buttons)
        card_layout_.addWidget(QLabel("Email is optional. Analysis and all local reports work without SMTP configuration."))
        layout.addWidget(card)
        layout.addStretch()
        self._load_email()
        return tab

    def refresh(self, *_args) -> None:
        selected = self.brand_list.currentRow() if hasattr(self, "brand_list") else 0
        self.brands = self.brand_service.list_brands()
        self.brand_list.clear()
        for brand in self.brands:
            self.brand_list.addItem(f"{brand.name}{'  • selected' if brand.selected else ''}")
        if self.brands:
            self.brand_list.setCurrentRow(min(max(selected, 0), len(self.brands) - 1))

    def _current_brand(self):
        row = self.brand_list.currentRow()
        return self.brands[row] if 0 <= row < len(self.brands) else None

    def _load_aliases(self, _row: int) -> None:
        self.alias_list.clear()
        brand = self._current_brand()
        if brand:
            for alias in brand.aliases:
                self.alias_list.addItem(alias.source_value)

    def _add_brand(self) -> None:
        value, ok = QInputDialog.getText(self, "Add brand", "Brand name")
        if ok and value.strip():
            try:
                self.brand_service.add_brand(value)
                self.refresh(); self.brands_changed.emit()
            except ValueError as exc:
                QMessageBox.warning(self, "Brand", str(exc))

    def _rename_brand(self) -> None:
        brand = self._current_brand()
        if not brand: return
        value, ok = QInputDialog.getText(self, "Rename brand", "Brand name", text=brand.name)
        if ok:
            try:
                self.brand_service.rename_brand(brand.id, value)
                self.refresh(); self.brands_changed.emit()
            except ValueError as exc: QMessageBox.warning(self, "Brand", str(exc))

    def _remove_brand(self) -> None:
        brand = self._current_brand()
        if not brand: return
        try:
            self.brand_service.delete_brand(brand.id)
            self.refresh(); self.brands_changed.emit()
        except ValueError as exc: QMessageBox.warning(self, "Brand", str(exc))

    def _select_brand(self) -> None:
        brand = self._current_brand()
        if brand:
            self.brand_service.select_brand(brand.id)
            self.refresh(); self.brands_changed.emit()

    def _add_alias(self) -> None:
        brand = self._current_brand()
        if not brand: return
        value, ok = QInputDialog.getText(self, "Add source alias", "Alias as it appears in source data")
        if ok and value.strip():
            self.brand_service.add_alias(brand.id, value)
            self.refresh(); self.brands_changed.emit()

    def _remove_alias(self) -> None:
        brand, row = self._current_brand(), self.alias_list.currentRow()
        if brand and 0 <= row < len(brand.aliases):
            self.brand_service.remove_alias(brand.aliases[row].id)
            self.refresh(); self.brands_changed.emit()

    def _discover_brands(self) -> None:
        if self.discovery_thread and self.discovery_thread.isRunning():
            return
        self.discover_button.setEnabled(False)
        self.discover_button.setText("Scanning cached files…")
        thread = QThread(self)
        worker = BrandDiscoveryWorker(self.brand_service)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._brands_discovered)
        worker.failed.connect(lambda message: QMessageBox.warning(self, "Discover Brands", message))
        worker.finished.connect(thread.quit); worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater); thread.finished.connect(self._brand_discovery_done)
        self.discovery_thread, self.discovery_worker = thread, worker
        thread.start()

    def _brands_discovered(self, values) -> None:
        if not values:
            QMessageBox.information(self, "Discover Brands", "No compatible cached price files are available yet. Run an analysis first.")
            return
        choice, ok = QInputDialog.getItem(self, "Discover Brands", f"Found {len(values)} distinct source brands. Select one to add:", list(values), 0, False)
        if ok and choice:
            try:
                self.brand_service.add_brand(choice)
                self.refresh(); self.brands_changed.emit()
            except ValueError as exc:
                QMessageBox.information(self, "Discover Brands", str(exc))

    def _brand_discovery_done(self) -> None:
        self.discover_button.setEnabled(True)
        self.discover_button.setText("Discover Brands in Cached Data")
        if self.discovery_thread: self.discovery_thread.deleteLater()
        self.discovery_thread = self.discovery_worker = None

    def _preset_changed(self, preset: str) -> None:
        if preset == "Gmail": self.host.setText("smtp.gmail.com"); self.port.setValue(587)
        elif preset == "Outlook": self.host.setText("smtp.office365.com"); self.port.setValue(587)

    def _email_settings(self) -> EmailSettings:
        return EmailSettings(host=self.host.text().strip(), port=self.port.value(), email=self.email.text().strip(), recipient=self.recipient.text().strip(), use_tls=self.tls.isChecked(), preset=self.preset.currentText())

    def _save_email(self) -> None:
        try:
            value = self._email_settings()
            for key, data in value.model_dump().items(): self.settings.setValue(f"email/{key}", data)
            if self.password.text(): SmtpSender.save_password(value.email, self.password.text())
            self.password.clear()
            QMessageBox.information(self, "Email", "SMTP settings saved.")
        except Exception as exc: QMessageBox.warning(self, "Email settings", str(exc))

    def _load_email(self) -> None:
        self.preset.setCurrentText(self.settings.value("email/preset", "Gmail"))
        self.host.setText(self.settings.value("email/host", "smtp.gmail.com"))
        self.port.setValue(int(self.settings.value("email/port", 587)))
        self.email.setText(self.settings.value("email/email", ""))
        self.recipient.setText(self.settings.value("email/recipient", ""))
        self.tls.setChecked(str(self.settings.value("email/use_tls", "true")).lower() in {"true", "1"})

    def _test_email(self) -> None:
        try:
            value = self._email_settings()
            if self.password.text(): SmtpSender.save_password(value.email, self.password.text())
            SmtpSender().send_test(value, self.password.text() or None)
            QMessageBox.information(self, "Test email", "Test email sent successfully.")
        except Exception as exc: QMessageBox.warning(self, "Test email", str(exc))
