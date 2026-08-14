from __future__ import annotations

from collections import defaultdict
from statistics import mean

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QTableWidget, QVBoxLayout, QWidget

from app.analytics.comparison import current_prices, price_changes, product_metrics
from app.ui.pages.common import fill_table, page_header


class ProductsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.history: list[dict] = []
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        header, header_layout = page_header("Products", "Canonical products matched by EAN across retailers")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search product, EAN, retailer…")
        self.search.setMinimumWidth(280)
        self.search.textChanged.connect(self._render)
        header_layout.addWidget(self.search)
        root.addWidget(header)
        self.table = QTableWidget(0, 10)
        self.table.setHorizontalHeaderLabels(["Product", "EAN", "Brand", "Retailers", "Lowest", "Highest", "Average", "Spread", "Latest change", "Promotion"])
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.doubleClicked.connect(self._details)
        root.addWidget(self.table, 1)

    def refresh(self, history: list[dict]) -> None:
        self.history = history
        self._render()

    def _render(self) -> None:
        current = current_prices(self.history)
        changes = price_changes(self.history)
        latest_changes = {row["product_id"]: row for row in changes}
        grouped: dict[int, list[dict]] = defaultdict(list)
        for row in current:
            grouped[row["product_id"]].append(row)
        query = self.search.text().lower().strip()
        rows = []
        ids = []
        for product_id, values in grouped.items():
            first = values[0]
            haystack = " ".join([first["product_name"], first.get("ean") or "", *[v["retailer"] for v in values]]).lower()
            if query and query not in haystack:
                continue
            metrics = product_metrics(values)
            change = latest_changes.get(product_id)
            rows.append([first["product_name"], first.get("ean"), first["brand"], len(values), f"{metrics['minimum']:.2f} RSD", f"{metrics['maximum']:.2f} RSD", f"{metrics['average']:.2f} RSD", f"{metrics['spread']:.2f} RSD", f"{float(change['percentage_change']):+.1f}%" if change else "—", "Yes" if any(v.get("promotion") for v in values) else "No"])
            ids.append(product_id)
        self.table.setSortingEnabled(False)
        fill_table(self.table, rows)
        for index, product_id in enumerate(ids):
            if self.table.item(index, 0):
                self.table.item(index, 0).setData(Qt.ItemDataRole.UserRole, product_id)
        self.table.setSortingEnabled(True)

    def _details(self, index) -> None:
        item = self.table.item(index.row(), 0)
        product_id = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not product_id:
            return
        history = [row for row in self.history if row["product_id"] == product_id]
        current = current_prices(history)
        first = history[0]
        dialog = QDialog(self)
        dialog.setWindowTitle(first["product_name"])
        dialog.resize(760, 480)
        layout = QVBoxLayout(dialog)
        title = QLabel(first["product_name"])
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        layout.addWidget(QLabel(f"{first['brand']}   •   EAN {first.get('ean') or 'unavailable'}"))
        metrics = product_metrics(current)
        layout.addWidget(QLabel(f"Minimum {metrics['minimum']:.2f} RSD   •   Maximum {metrics['maximum']:.2f} RSD   •   Average {metrics['average']:.2f} RSD   •   Median {metrics['median']:.2f} RSD"))
        table = QTableWidget(0, 6)
        table.setHorizontalHeaderLabels(["Retailer", "Regular", "Promotion", "Effective", "Date", "From cheapest"])
        minimum = metrics["minimum"] or 0
        fill_table(table, [[row["retailer"], row["regular_price"], row.get("discount_price"), row["effective_price"], row["price_list_date"], f"+{float(row['effective_price']) - minimum:.2f} RSD"] for row in sorted(current, key=lambda r: r["effective_price"])])
        layout.addWidget(table)
        dialog.exec()

