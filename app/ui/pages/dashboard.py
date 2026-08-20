from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, QVBoxLayout, QWidget

from app.analytics.comparison import best_price_summary, current_prices, price_changes, retailer_comparison
from app.ui.pages.common import attach_table_tools, card_layout, fill_table, page_header
from app.ui.pages.widgets import EmptyState, MetricBar, StatCard, chip


class DashboardPage(QWidget):
    """The home page answers three questions before anything else: what is the
    saving worth, who is cheapest, and what changed since the last run."""

    run_requested = Signal()
    brand_selected = Signal(int)
    page_requested = Signal(str)

    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)
        header, header_layout = page_header("Price overview", "Where the money is: the best valid price, who holds it, and what moved")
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

        # Status the user would otherwise have to hunt for: source, freshness, coverage.
        self.chip_row = QHBoxLayout()
        self.chip_row.setSpacing(8)
        self.chip_row.addStretch()
        chips = QWidget()
        chips.setLayout(self.chip_row)
        root.addWidget(chips)

        grid = QGridLayout()
        grid.setSpacing(14)
        hero, hero_layout = card_layout("heroCard")
        hero_caption = QLabel("BIGGEST SAVING PER PRODUCT")
        hero_caption.setObjectName("heroLabel")
        self.hero_value = QLabel("—")
        self.hero_value.setObjectName("heroValue")
        self.hero_note = QLabel("Run an analysis to see where comparing retailers pays off")
        self.hero_note.setObjectName("heroNote")
        self.hero_note.setWordWrap(True)
        self.hero_foot = QLabel("")
        self.hero_foot.setObjectName("heroFoot")
        self.hero_foot.setWordWrap(True)
        hero_layout.addWidget(hero_caption)
        hero_layout.addWidget(self.hero_value)
        hero_layout.addWidget(self.hero_note)
        hero_layout.addStretch()
        hero_layout.addWidget(self.hero_foot)
        grid.addWidget(hero, 0, 0, 1, 2)
        self.kpis = {
            "Products": StatCard("Products", "matched across retailers"),
            "Retailers": StatCard("Retailers", "with a valid price"),
            "Promotions": StatCard("Promotions", "valid promotional prices"),
        }
        for index, card in enumerate(self.kpis.values()):
            grid.addWidget(card, 0, 2 + index)
        for column in range(5):
            grid.setColumnStretch(column, 1)
        root.addLayout(grid)

        body = QHBoxLayout()
        body.setSpacing(14)
        left = QVBoxLayout()
        left.setSpacing(14)
        best_card, best_layout = card_layout()
        best_title = QLabel("Best valid prices right now")
        best_title.setObjectName("cardTitle")
        best_note = QLabel("Lowest positive price per product — missing and 0 RSD values are skipped")
        best_note.setObjectName("cardNote")
        self.best_table = QTableWidget(0, 4)
        self.best_table.setHorizontalHeaderLabels(["Product", "Best retailer", "Valid price", "Potential saving"])
        self.best_table.setAlternatingRowColors(True)
        attach_table_tools(self.best_table, "pazariq-best-prices")
        best_layout.addWidget(best_title)
        best_layout.addWidget(best_note)
        best_layout.addWidget(self.best_table)
        left.addWidget(best_card, 3)

        changes_card, changes_layout = card_layout()
        changes_header = QHBoxLayout()
        changes_title = QLabel("Latest price changes")
        changes_title.setObjectName("cardTitle")
        history_link = QPushButton("Open history")
        history_link.setObjectName("ghost")
        history_link.clicked.connect(lambda: self.page_requested.emit("History"))
        changes_header.addWidget(changes_title)
        changes_header.addStretch()
        changes_header.addWidget(history_link)
        self.changes_table = QTableWidget(0, 4)
        self.changes_table.setHorizontalHeaderLabels(["Product", "Retailer", "Before → Now", "Change"])
        self.changes_table.setAlternatingRowColors(True)
        attach_table_tools(self.changes_table, "pazariq-price-changes")
        changes_layout.addLayout(changes_header)
        changes_layout.addWidget(self.changes_table)
        left.addWidget(changes_card, 3)
        body.addLayout(left, 2)

        right = QVBoxLayout()
        right.setSpacing(14)
        ranking_card, ranking_layout = card_layout()
        ranking_header = QHBoxLayout()
        ranking_title = QLabel("Cheapest retailer")
        ranking_title.setObjectName("cardTitle")
        ranking_link = QPushButton("Compare all")
        ranking_link.setObjectName("ghost")
        ranking_link.clicked.connect(lambda: self.page_requested.emit("Retailers"))
        ranking_header.addWidget(ranking_title)
        ranking_header.addStretch()
        ranking_header.addWidget(ranking_link)
        ranking_note = QLabel("Price index on common products — a full bar is the cheapest basket")
        ranking_note.setObjectName("cardNote")
        ranking_note.setWordWrap(True)
        self.ranking_body = QVBoxLayout()
        self.ranking_body.setSpacing(13)
        ranking_layout.addLayout(ranking_header)
        ranking_layout.addWidget(ranking_note)
        ranking_layout.addLayout(self.ranking_body)
        ranking_layout.addStretch()
        right.addWidget(ranking_card, 3)

        alerts_card, alerts_layout = card_layout()
        alerts_header = QHBoxLayout()
        alerts_title = QLabel("Recent alerts")
        alerts_title.setObjectName("cardTitle")
        alerts_link = QPushButton("Manage")
        alerts_link.setObjectName("ghost")
        alerts_link.clicked.connect(lambda: self.page_requested.emit("Alerts"))
        alerts_header.addWidget(alerts_title)
        alerts_header.addStretch()
        alerts_header.addWidget(alerts_link)
        self.alerts_body = QVBoxLayout()
        self.alerts_body.setSpacing(9)
        alerts_layout.addLayout(alerts_header)
        alerts_layout.addLayout(self.alerts_body)
        alerts_layout.addStretch()
        right.addWidget(alerts_card, 3)
        body.addLayout(right, 1)
        root.addLayout(body, 1)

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

    def refresh(self, history: list[dict], context: dict | None = None) -> None:
        context = context or {}
        current = current_prices(history)
        changes = price_changes(history)
        best = best_price_summary(current)
        retailers = retailer_comparison(current)
        self._render_chips(current, context)
        self._render_hero(best, current)
        self._render_kpis(history, current, retailers)
        fill_table(self.best_table, [[
            row["product"], row["retailer"], f"{row['price']:,.2f} RSD",
            f"{row['saving']:,.2f} RSD" if row["saving"] else "—",
        ] for row in best[:8]])
        largest = sorted(changes, key=lambda row: abs(float(row["percentage_change"])), reverse=True)[:7]
        fill_table(self.changes_table, [[
            row["product_name"], row["retailer"],
            f"{float(row['previous_price']):,.2f} → {float(row['effective_price']):,.2f}",
            f"{float(row['percentage_change']):+.1f}%",
        ] for row in largest])
        self._render_ranking(retailers)
        self._render_alerts(context.get("alerts") or [])

    def _render_chips(self, current: list[dict], context: dict) -> None:
        self._clear(self.chip_row, keep_stretch=True)
        mode = context.get("mode", "live")
        self.chip_row.insertWidget(0, chip("Live official data" if mode == "live" else "Demo / offline", "good" if mode == "live" else "warn"))
        position = 1
        last_run = context.get("last_run")
        if last_run and last_run.get("completed_at"):
            moment: datetime = last_run["completed_at"]
            days = (datetime.utcnow() - moment).days
            freshness = "today" if days == 0 else ("yesterday" if days == 1 else f"{days} days ago")
            tone = "good" if days <= 3 else ("warn" if days <= 10 else "bad")
            self.chip_row.insertWidget(position, chip(f"Last analysis {freshness}", tone))
            position += 1
            if last_run.get("warnings"):
                self.chip_row.insertWidget(position, chip(f"{last_run['warnings']} source warnings", "warn"))
                position += 1
        else:
            self.chip_row.insertWidget(position, chip("No analysis yet", "warn"))
            position += 1
        if context.get("catalog"):
            self.chip_row.insertWidget(position, chip(f"{context['catalog']} retailers discovered"))
            position += 1
        self.chip_row.insertWidget(position, chip("0 RSD treated as unavailable"))

    def _render_hero(self, best: list[dict], current: list[dict]) -> None:
        top = max(best, key=lambda row: row["saving"], default=None)
        if top and top["saving"]:
            comparable = sum(1 for row in best if row["saving"] > 0)
            total = sum(row["saving"] for row in best)
            self.hero_value.setText(f"{top['saving']:,.0f} RSD")
            self.hero_note.setText(f"{top['product']} — cheapest at {top['retailer']}")
            self.hero_foot.setText(f"{comparable} products are cheaper somewhere  •  {total:,.0f} RSD across the basket")
        else:
            self.hero_value.setText("—")
            self.hero_note.setText("Run an analysis to see where comparing retailers pays off" if not current else "Every product costs the same at every retailer right now")
            self.hero_foot.setText("")

    def _render_kpis(self, history: list[dict], current: list[dict], retailers: list[dict]) -> None:
        products = len({row["product_id"] for row in current})
        promotions = sum(1 for row in current if row.get("promotion"))
        self.kpis["Products"].set_value(str(products), f"{len(history):,} stored observations")
        leader = retailers[0]["retailer"] if retailers else None
        self.kpis["Retailers"].set_value(
            str(len({row["retailer"] for row in current})),
            f"{leader} leads on price" if leader else "with a valid price",
        )
        share = promotions / len(current) * 100 if current else 0
        self.kpis["Promotions"].set_value(str(promotions), f"{share:.0f}% of current prices")

    def _render_ranking(self, retailers: list[dict]) -> None:
        self._clear(self.ranking_body)
        scored = [row for row in retailers if row.get("price_index")][:5]
        if not scored:
            self.ranking_body.addWidget(EmptyState(
                "No comparison yet",
                "A ranking needs the same product at two or more retailers.",
                "Run an analysis across several retailers to build one.",
            ))
            return
        best_index = min(float(row["price_index"]) for row in scored)
        for position, row in enumerate(scored):
            index = float(row["price_index"])
            name = str(row["retailer"])
            self.ranking_body.addWidget(MetricBar(
                name if len(name) <= 24 else f"{name[:23]}…",
                f"{index:.1f}  •  cheapest {row['cheapest_share']:.0f}%",
                best_index / index,
                highlight=position == 0,
            ))

    def _render_alerts(self, alerts: list) -> None:
        self._clear(self.alerts_body)
        if not alerts:
            self.alerts_body.addWidget(EmptyState(
                "Nothing triggered",
                "Alerts watch a price threshold or a percentage move and report each fact once.",
                "Create one on the Alerts page.",
            ))
            return
        for event in alerts[:4]:
            row = QVBoxLayout()
            row.setSpacing(2)
            message = QLabel(event.message)
            message.setWordWrap(True)
            message.setObjectName("barLabel")
            moment = QLabel(event.created_at.strftime("%d.%m.%Y %H:%M"))
            moment.setObjectName("cardNote")
            container = QWidget()
            container.setLayout(row)
            row.addWidget(message)
            row.addWidget(moment)
            self.alerts_body.addWidget(container)

    @staticmethod
    def _clear(layout, keep_stretch: bool = False) -> None:
        while layout.count() > (1 if keep_stretch else 0):
            item = layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
