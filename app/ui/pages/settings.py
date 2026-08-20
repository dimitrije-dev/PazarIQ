from __future__ import annotations

from PySide6.QtCore import QSettings, QThread, Signal
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget

from app.email.smtp_sender import EmailSettings, SmtpSender
from app.ui.pages.common import card_layout, page_header
from app.ui.workers import BrandDiscoveryWorker


class SettingsPage(QWidget):
    brands_changed = Signal()

    def __init__(self, brand_service, app_settings=None, db=None):
        super().__init__()
        self.brand_service = brand_service
        self.app_settings = app_settings
        self.db = db
        self.settings = QSettings("BrandPriceMonitor", "BrandPriceMonitor")
        self.discovery_thread = None
        self.discovery_worker = None
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        header, _ = page_header("Settings", "Manage brands, aliases, and optional email delivery without editing code")
        root.addWidget(header)
        tabs = QTabWidget()
        tabs.addTab(self._brand_tab(), "Brands && aliases")
        tabs.addTab(self._email_tab(), "Email")
        if self.app_settings is not None:
            tabs.addTab(self._maintenance_tab(), "Storage && automation")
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
        self.email.setPlaceholderText("you@gmail.com — the account that sends the report")
        self.recipient.setPlaceholderText("Where the report should arrive (usually the same address)")
        self.email.editingFinished.connect(self._mirror_recipient)
        self.email.editingFinished.connect(self._show_password_state)
        self.password.setPlaceholderText("16-character Google app password — leave empty to keep the stored one")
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
        forget = QPushButton("Forget stored password")
        forget.setObjectName("danger")
        forget.clicked.connect(self._forget_password)
        buttons.addWidget(save)
        buttons.addWidget(test)
        buttons.addWidget(forget)
        buttons.addStretch()
        card_layout_.addLayout(buttons)
        self.password_state = QLabel("")
        self.password_state.setObjectName("muted")
        self.password_state.setWordWrap(True)
        card_layout_.addWidget(self.password_state)
        card_layout_.addWidget(QLabel("Email is optional. Analysis and all local reports work without SMTP configuration."))
        layout.addWidget(card)
        layout.addStretch()
        self._load_email()
        return tab

    def _maintenance_tab(self):
        """Disk use and the unattended run, the two things that are invisible in the UI."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        storage_card, storage_layout = card_layout()
        storage_title = QLabel("Local storage")
        storage_title.setObjectName("cardTitle")
        storage_layout.addWidget(storage_title)
        self.storage_label = QLabel("")
        self.storage_label.setWordWrap(True)
        storage_layout.addWidget(self.storage_label)
        note = QLabel("Downloaded price files are a cache: deleting them frees disk space and never touches the price history in the database.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        storage_layout.addWidget(note)
        buttons = QHBoxLayout()
        purge_old = QPushButton("Delete files older than 7 days")
        purge_old.clicked.connect(lambda: self._purge(7))
        purge_all = QPushButton("Delete all cached files")
        purge_all.setObjectName("danger")
        purge_all.clicked.connect(lambda: self._purge(None))
        open_folder = QPushButton("Open data folder")
        open_folder.clicked.connect(self._open_data_folder)
        buttons.addWidget(purge_old)
        buttons.addWidget(purge_all)
        buttons.addWidget(open_folder)
        buttons.addStretch()
        storage_layout.addLayout(buttons)
        layout.addWidget(storage_card)

        automation_card, automation_layout = card_layout()
        automation_title = QLabel("Unattended runs")
        automation_title.setObjectName("cardTitle")
        automation_layout.addWidget(automation_title)
        command = QLineEdit(self._headless_command())
        command.setReadOnly(True)
        automation_layout.addWidget(QLabel("Run one full analysis without opening the application:"))
        automation_layout.addWidget(command)
        hint = QLabel(
            "Add --email to send the report, --all-retailers for a national refresh. "
            "Schedule it with cron or launchd on macOS and Linux, or Task Scheduler on Windows; "
            "alerts are evaluated on every scheduled run."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        automation_layout.addWidget(hint)
        copy_command = QPushButton("Copy command")
        copy_command.clicked.connect(lambda: QApplication.clipboard().setText(command.text()))
        row = QHBoxLayout()
        row.addWidget(copy_command)
        row.addStretch()
        automation_layout.addLayout(row)
        layout.addWidget(automation_card)
        layout.addStretch()
        self._refresh_storage()
        return tab

    def _headless_command(self) -> str:
        import shlex
        import sys
        from pathlib import Path as _Path
        script = _Path(self.app_settings.project_root) / "run.py"
        parts = [sys.executable, str(script), "--headless"]
        if self.app_settings.mode == "demo":
            parts.append("--demo")
        return " ".join(shlex.quote(part) for part in parts)

    def _refresh_storage(self) -> None:
        from app.ingestion.cache_maintenance import cache_usage
        usage = cache_usage(self.app_settings.cache_dir)
        database = self.app_settings.database_path
        database_size = database.stat().st_size / 1024**2 if database.exists() else 0
        self.storage_label.setText(
            f"Cache: {usage.readable} in {usage.files:,} files\n"
            f"Database: {database_size:,.1f} MB — {database}\n"
            f"Reports: {self.app_settings.reports_dir}"
        )

    def _purge(self, older_than_days) -> None:
        from app.ingestion.cache_maintenance import clear_cached_paths, purge_cache
        scope = f"older than {older_than_days} days" if older_than_days else "in the cache"
        confirm = QMessageBox.question(self, "Delete cached files", f"Delete every downloaded price file {scope}?\n\nThe price history and reports are not affected.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if confirm != QMessageBox.StandardButton.Yes:
            return
        removed = purge_cache(self.app_settings.cache_dir, older_than_days)
        if self.db is not None:
            clear_cached_paths(self.db)
        self._refresh_storage()
        QMessageBox.information(self, "Cache", f"Removed {removed.files:,} files and freed {removed.readable}.")

    def _open_data_folder(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.app_settings.data_dir)))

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

    def _show_password_state(self) -> None:
        """The stored password is invisible, so say what is in the keyring without revealing it."""
        try:
            self.password_state.setText(SmtpSender.describe_password(self.email.text().strip()))
        except Exception:
            self.password_state.setText("")

    def _forget_password(self) -> None:
        address = self.email.text().strip()
        if not address:
            return
        SmtpSender.forget_password(address)
        self.password.clear()
        self._show_password_state()
        QMessageBox.information(self, "Email", f"The stored password for {address} was removed from the keyring.")

    def _mirror_recipient(self) -> None:
        """Sending the report to yourself is the common case, so offer it visibly."""
        if not self.recipient.text().strip():
            self.recipient.setText(self.email.text().strip())

    @staticmethod
    def _readable(exc: Exception) -> str:
        errors = getattr(exc, "errors", None)
        if not callable(errors):
            return str(exc)
        return "\n".join(str(error.get("msg", "")).removeprefix("Value error, ") for error in errors())

    def _email_settings(self) -> EmailSettings:
        return EmailSettings(host=self.host.text().strip(), port=self.port.value(), email=self.email.text().strip(), recipient=self.recipient.text().strip(), use_tls=self.tls.isChecked(), preset=self.preset.currentText())

    def _save_email(self) -> None:
        try:
            value = self._email_settings()
            for key, data in value.model_dump().items(): self.settings.setValue(f"email/{key}", data)
            if self.password.text(): SmtpSender.save_password(value.email, self.password.text())
            self.password.clear()
            QMessageBox.information(self, "Email", "SMTP settings saved.")
        except Exception as exc: QMessageBox.warning(self, "Email settings", self._readable(exc))

    def _load_email(self) -> None:
        self.preset.setCurrentText(self.settings.value("email/preset", "Gmail"))
        self.host.setText(self.settings.value("email/host", "smtp.gmail.com"))
        self.port.setValue(int(self.settings.value("email/port", 587)))
        self.email.setText(self.settings.value("email/email", ""))
        self.recipient.setText(self.settings.value("email/recipient", ""))
        self.tls.setChecked(str(self.settings.value("email/use_tls", "true")).lower() in {"true", "1"})
        self._show_password_state()

    def _test_email(self) -> None:
        try:
            value = self._email_settings()
            if self.password.text(): SmtpSender.save_password(value.email, self.password.text())
            SmtpSender().send_test(value, self.password.text() or None)
            QMessageBox.information(self, "Test email", f"Test email sent successfully to {value.recipient}.")
        except Exception as exc: QMessageBox.warning(self, "Test email", self._readable(exc))
