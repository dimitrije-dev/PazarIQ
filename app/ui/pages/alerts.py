from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.alert_service import RULES, AlertService
from app.ui.pages.common import attach_table_tools, card_layout, fill_table, page_header


class AlertDialog(QDialog):
    """One rule: what to watch, and the number that makes it worth knowing."""

    def __init__(self, parent, products: list[tuple[str, int | None]], retailers: list[str]):
        super().__init__(parent)
        self.setWindowTitle("New price alert")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.rule = QComboBox()
        for key, label in RULES.items():
            self.rule.addItem(label, key)
        self.product = QComboBox()
        self.product.addItem("Any product of this brand", None)
        for name, product_id in products:
            self.product.addItem(name, product_id)
        self.retailer = QComboBox()
        self.retailer.addItem("Any retailer", "")
        for name in retailers:
            self.retailer.addItem(name, name)
        self.threshold = QDoubleSpinBox()
        self.threshold.setRange(0.01, 1_000_000)
        self.threshold.setDecimals(2)
        self.threshold.setValue(100.0)
        self.suffix = QLabel("RSD")
        threshold_row = QHBoxLayout()
        threshold_row.addWidget(self.threshold)
        threshold_row.addWidget(self.suffix)
        form.addRow("Rule", self.rule)
        form.addRow("Product", self.product)
        form.addRow("Retailer", self.retailer)
        form.addRow("Threshold", threshold_row)
        layout.addLayout(form)
        note = QLabel("Alerts are checked after every analysis, including scheduled headless runs. The same fact is never reported twice.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.rule.currentIndexChanged.connect(self._rule_changed)
        self._rule_changed()

    def _rule_changed(self) -> None:
        percentage = self.rule.currentData() in {"drop_percent", "rise_percent"}
        self.suffix.setText("%" if percentage else "RSD")
        self.threshold.setValue(5.0 if percentage else 100.0)

    def values(self) -> dict:
        return {
            "rule": self.rule.currentData(),
            "product_id": self.product.currentData(),
            "retailer": self.retailer.currentData() or None,
            "threshold": self.threshold.value(),
        }


class AlertsPage(QWidget):
    """Rules the user cares about, plus what they have caught so far."""

    alerts_changed = Signal()

    def __init__(self, alert_service: AlertService, brand_provider):
        super().__init__()
        self.alert_service = alert_service
        self.brand_provider = brand_provider
        self.history: list[dict] = []
        self.alerts = []
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        header, header_layout = page_header("Alerts", "Rules checked automatically after every analysis, manual or scheduled")
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter triggered alerts…")
        self.filter.setMinimumWidth(240)
        self.filter.textChanged.connect(self._render_events)
        add = QPushButton("NEW ALERT")
        add.setObjectName("primary")
        add.clicked.connect(self._add_alert)
        header_layout.addWidget(self.filter)
        header_layout.addWidget(add)
        root.addWidget(header)

        rules_card, rules_layout = card_layout()
        rules_title = QLabel("Alert rules")
        rules_title.setObjectName("cardTitle")
        rules_layout.addWidget(rules_title)
        self.rules_table = QTableWidget(0, 6)
        self.rules_table.setHorizontalHeaderLabels(["Rule", "Product", "Retailer", "Threshold", "Status", "Last triggered"])
        self.rules_table.setAlternatingRowColors(True)
        attach_table_tools(self.rules_table, "pazariq-alert-rules")
        rules_layout.addWidget(self.rules_table)
        buttons = QHBoxLayout()
        toggle = QPushButton("Pause / resume")
        toggle.clicked.connect(self._toggle_alert)
        remove = QPushButton("Remove")
        remove.setObjectName("danger")
        remove.clicked.connect(self._remove_alert)
        buttons.addWidget(toggle)
        buttons.addWidget(remove)
        buttons.addStretch()
        rules_layout.addLayout(buttons)
        root.addWidget(rules_card, 2)

        events_card, events_layout = card_layout()
        events_title = QLabel("Triggered alerts")
        events_title.setObjectName("cardTitle")
        events_note = QLabel("Recorded once per product, retailer, and price, so a repeated analysis stays quiet.")
        events_note.setObjectName("cardNote")
        self.events_table = QTableWidget(0, 4)
        self.events_table.setHorizontalHeaderLabels(["Recorded", "Product", "Retailer", "What happened"])
        self.events_table.setAlternatingRowColors(True)
        attach_table_tools(self.events_table, "pazariq-alerts")
        events_layout.addWidget(events_title)
        events_layout.addWidget(events_note)
        events_layout.addWidget(self.events_table)
        root.addWidget(events_card, 3)

    def refresh(self, history: list[dict] | None = None) -> None:
        if history is not None:
            self.history = history
        brand = self.brand_provider()
        if brand is None:
            return
        self.alerts = self.alert_service.list_alerts(brand.id)
        self.events = self.alert_service.recent_events(brand.id)
        fill_table(self.rules_table, [[
            RULES.get(alert.rule, alert.rule),
            self._product_label(alert),
            alert.retailer or "Any retailer",
            f"{float(alert.threshold):,.2f}{' %' if alert.rule.endswith('_percent') else ' RSD'}",
            "Active" if alert.active else "Paused",
            alert.last_triggered_at.strftime("%d.%m.%Y %H:%M") if alert.last_triggered_at else "—",
        ] for alert in self.alerts], empty_text="No alert rules yet — create one with NEW ALERT.")
        self._render_events()

    def _product_label(self, alert) -> str:
        if alert.product_id:
            match = next((row for row in self.history if row["product_id"] == alert.product_id), None)
            return match["product_name"] if match else f"Product #{alert.product_id}"
        return alert.ean or "Any product"

    def _render_events(self) -> None:
        query = self.filter.text().lower().strip()
        rows = [event for event in getattr(self, "events", []) if not query or query in f"{event.product_name} {event.retailer} {event.message}".lower()]
        fill_table(self.events_table, [[
            event.created_at.strftime("%d.%m.%Y %H:%M"), event.product_name, event.retailer, event.message,
        ] for event in rows], empty_text="Nothing has triggered yet — alerts are checked after every analysis.")

    def _products(self) -> list[tuple[str, int | None]]:
        seen: dict[int, str] = {}
        for row in self.history:
            seen.setdefault(row["product_id"], row["product_name"])
        return sorted(((name, product_id) for product_id, name in seen.items()), key=lambda item: item[0].casefold())

    def _retailers(self) -> list[str]:
        return sorted({row["retailer"] for row in self.history})

    def _add_alert(self) -> None:
        brand = self.brand_provider()
        if brand is None:
            return
        dialog = AlertDialog(self, self._products(), self._retailers())
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        try:
            self.alert_service.add_alert(brand.id, values["rule"], values["threshold"], product_id=values["product_id"], retailer=values["retailer"])
        except ValueError as exc:
            QMessageBox.warning(self, "Alert", str(exc))
            return
        self.refresh()
        self.alerts_changed.emit()

    def _selected_alert(self):
        row = self.rules_table.currentRow()
        return self.alerts[row] if 0 <= row < len(self.alerts) else None

    def _toggle_alert(self) -> None:
        alert = self._selected_alert()
        if alert:
            self.alert_service.set_active(alert.id, not alert.active)
            self.refresh()

    def _remove_alert(self) -> None:
        alert = self._selected_alert()
        if not alert:
            return
        confirm = QMessageBox.question(self, "Remove alert", "Remove this alert rule and its recorded triggers?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if confirm == QMessageBox.StandardButton.Yes:
            self.alert_service.delete_alert(alert.id)
            self.refresh()
            self.alerts_changed.emit()
