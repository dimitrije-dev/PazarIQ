from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QLineEdit, QTableWidget, QVBoxLayout, QWidget

from app.ui.pages.common import attach_table_tools, fill_table, page_header


class HistoryPage(QWidget):
    def __init__(self):
        super().__init__()
        self.history = []
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        header, header_layout = page_header("Price History", "Every unique official price-list observation, stored idempotently")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter history…")
        self.search.textChanged.connect(self._render)
        header_layout.addWidget(self.search)
        root.addWidget(header)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(["Date", "Product", "EAN", "Retailer", "Regular", "Discount", "Effective", "Promotion"])
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        attach_table_tools(self.table, "pazariq-history")
        root.addWidget(self.table, 1)

    def refresh(self, history: list[dict]) -> None:
        self.history = sorted(history, key=lambda row: row["price_list_date"], reverse=True)
        self._render()

    def _render(self) -> None:
        query = self.search.text().lower().strip()
        rows = [row for row in self.history if not query or query in " ".join([row["product_name"], row.get("ean") or "", row["retailer"]]).lower()]
        fill_table(self.table, [[row["price_list_date"], row["product_name"], row.get("ean"), row["retailer"], row.get("regular_price"), row.get("discount_price"), row["effective_price"], "Yes" if row.get("promotion") else "No"] for row in rows])

