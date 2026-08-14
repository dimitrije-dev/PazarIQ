from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QVBoxLayout, QWidget


def page_header(title: str, subtitle: str) -> tuple[QWidget, QHBoxLayout]:
    widget = QWidget()
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    text = QVBoxLayout()
    heading = QLabel(title)
    heading.setObjectName("pageTitle")
    note = QLabel(subtitle)
    note.setObjectName("pageSubtitle")
    text.addWidget(heading)
    text.addWidget(note)
    layout.addLayout(text)
    layout.addStretch()
    return widget, layout


def card_layout() -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(10)
    return frame, layout


def fill_table(table, rows: list[list[object]]) -> None:
    from PySide6.QtWidgets import QTableWidgetItem
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(38)
    table.setShowGrid(False)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.horizontalHeader().setStretchLastSection(True)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    table.clearSpans()
    if not rows:
        table.setRowCount(1)
        empty = QTableWidgetItem("No valid price data yet — run an analysis to load results.")
        empty.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setFlags(Qt.ItemFlag.ItemIsEnabled)
        table.setItem(0, 0, empty)
        table.setSpan(0, 0, 1, max(1, table.columnCount()))
        table.setRowHeight(0, 64)
        return
    table.setRowCount(len(rows))
    for row_no, values in enumerate(rows):
        for col, value in enumerate(values):
            item = QTableWidgetItem("—" if value is None else str(value))
            if isinstance(value, (int, float)):
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row_no, col, item)
    table.resizeColumnsToContents()
