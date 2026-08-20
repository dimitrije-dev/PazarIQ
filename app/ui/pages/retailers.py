from __future__ import annotations

from PySide6.QtWidgets import QLabel, QTableWidget, QVBoxLayout, QWidget

from app.analytics.comparison import current_prices, retailer_comparison
from app.ui.pages.common import attach_table_tools, fill_table, page_header


class RetailersPage(QWidget):
    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        header, _ = page_header("Retailers", "Comparison on common products—never a misleading raw basket average")
        root.addWidget(header)
        note = QLabel("Price index = retailer price ÷ cheapest price for the same EAN, averaged across common products. 100 is best.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        root.addWidget(note)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Retailer", "Common products", "Cheapest count", "Cheapest share", "Price index", "Avg. from cheapest"])
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        attach_table_tools(self.table, "pazariq-retailers")
        root.addWidget(self.table, 1)

    def refresh(self, history: list[dict]) -> None:
        rows = retailer_comparison(current_prices(history))
        fill_table(self.table, [[row["retailer"], row["common_products"], row["cheapest_count"], f"{row['cheapest_share']:.1f}%", f"{row['price_index']:.1f}", f"{row['average_difference']:.2f} RSD"] for row in rows])

