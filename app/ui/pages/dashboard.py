from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QGridLayout, QLabel, QPushButton, QTableWidget, QVBoxLayout, QWidget

from app.analytics.comparison import best_price_summary, current_prices, price_changes
from app.ui.pages.common import card_layout, fill_table, page_header


class DashboardPage(QWidget):
    run_requested = Signal()
    brand_selected = Signal(int)

    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        header, header_layout = page_header("Price overview", "Clear answers first: the best valid price, retailer, and latest changes")
        self.brand_combo = QComboBox()
        self.brand_combo.setMinimumWidth(190)
        self.brand_combo.currentIndexChanged.connect(self._brand_changed)
        run = QPushButton("RUN QUICK ANALYSIS")
        run.setObjectName("primary")
        run.clicked.connect(self.run_requested)
        header_layout.addWidget(QLabel("Brand"))
        header_layout.addWidget(self.brand_combo)
        header_layout.addWidget(run)
        root.addWidget(header)

        quality_note = QLabel("✓  Prices of 0 RSD are treated as unavailable — PazarIQ automatically uses the next lowest valid price.")
        quality_note.setObjectName("infoBanner")
        root.addWidget(quality_note)

        self.kpis = {}
        grid = QGridLayout()
        for index, label in enumerate(("Products", "Retailers", "Promotions", "Best saving")):
            card, layout = card_layout()
            value = QLabel("—")
            value.setObjectName("kpiValue")
            caption = QLabel(label)
            caption.setObjectName("kpiLabel")
            layout.addWidget(value)
            layout.addWidget(caption)
            self.kpis[label] = value
            grid.addWidget(card, 0, index)
        root.addLayout(grid)

        best_card, best_layout = card_layout()
        best_title = QLabel("Best valid prices right now")
        best_title.setStyleSheet("font-size:17px;font-weight:700")
        best_note = QLabel("The lowest positive price for each product; missing and 0 RSD values are skipped")
        best_note.setObjectName("muted")
        self.best_table = QTableWidget(0, 4)
        self.best_table.setHorizontalHeaderLabels(["Product", "Best retailer", "Valid price", "Potential saving"])
        self.best_table.setAlternatingRowColors(True)
        best_layout.addWidget(best_title)
        best_layout.addWidget(best_note)
        best_layout.addWidget(self.best_table)
        root.addWidget(best_card, 3)

        changes_card, changes_layout = card_layout()
        changes_title = QLabel("Latest price changes")
        changes_title.setStyleSheet("font-size:17px;font-weight:700")
        self.changes_table = QTableWidget(0, 4)
        self.changes_table.setHorizontalHeaderLabels(["Product", "Retailer", "Before → Now", "Change"])
        self.changes_table.setAlternatingRowColors(True)
        changes_layout.addWidget(changes_title)
        changes_layout.addWidget(self.changes_table)
        root.addWidget(changes_card, 2)

    def set_brands(self, brands, selected_id: int) -> None:
        self.brand_combo.blockSignals(True)
        self.brand_combo.clear()
        for brand in brands:
            self.brand_combo.addItem(brand.name, brand.id)
        self.brand_combo.setCurrentIndex(max(0, self.brand_combo.findData(selected_id)))
        self.brand_combo.blockSignals(False)

    def _brand_changed(self, index: int) -> None:
        brand_id = self.brand_combo.itemData(index)
        if brand_id:
            self.brand_selected.emit(int(brand_id))

    def refresh(self, history: list[dict]) -> None:
        current = current_prices(history)
        changes = price_changes(history)
        best = best_price_summary(current)
        self.kpis["Products"].setText(str(len({row["product_id"] for row in current})))
        self.kpis["Retailers"].setText(str(len({row["retailer"] for row in current})))
        self.kpis["Promotions"].setText(str(sum(1 for row in current if row.get("promotion"))))
        maximum_saving = max((row["saving"] for row in best), default=0)
        self.kpis["Best saving"].setText(f"{maximum_saving:,.0f} RSD" if maximum_saving else "—")
        fill_table(self.best_table, [[row["product"], row["retailer"], f"{row['price']:,.2f} RSD", f"{row['saving']:,.2f} RSD" if row["saving"] else "—"] for row in best[:10]])
        largest = sorted(changes, key=lambda row: abs(float(row["percentage_change"])), reverse=True)[:7]
        fill_table(self.changes_table, [[row["product_name"], row["retailer"], f"{float(row['previous_price']):,.2f} → {float(row['effective_price']):,.2f}", f"{float(row['percentage_change']):+.1f}%"] for row in largest])
