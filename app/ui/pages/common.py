from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QAbstractItemView, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QHeaderView, QLabel, QVBoxLayout, QWidget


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


def card_shadow(widget) -> None:
    """Qt stylesheets have no box-shadow, so lift comes from an effect instead."""
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(24)
    shadow.setOffset(0, 3)
    shadow.setColor(QColor(10, 29, 57, 20))
    widget.setGraphicsEffect(shadow)


def card_layout(object_name: str = "card") -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName(object_name)
    card_shadow(frame)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(10)
    return frame, layout


def _fill_width(table) -> None:
    """Use the whole card width without ever squeezing a column to nothing.

    A narrow table gives its slack to the first column, where the long names are.
    A wide one has no slack to give — stretching there would collapse that column —
    so the last section absorbs whatever is left instead.
    """
    table.resizeColumnsToContents()
    header = table.horizontalHeader()
    if table.columnCount() <= 6:
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        return
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
    # Toggling is what makes Qt re-run the section layout after a content resize.
    header.setStretchLastSection(False)
    header.setStretchLastSection(True)


def fill_table(table, rows: list[list[object]], empty_text: str = "No valid price data yet — run an analysis to load results.") -> None:
    from PySide6.QtWidgets import QTableWidgetItem
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(38)
    table.setShowGrid(False)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    table.clearSpans()
    if not rows:
        table.setRowCount(1)
        empty = QTableWidgetItem(empty_text)
        empty.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setFlags(Qt.ItemFlag.ItemIsEnabled)
        table.setItem(0, 0, empty)
        table.setSpan(0, 0, 1, max(1, table.columnCount()))
        table.setRowHeight(0, 64)
        _fill_width(table)  # an empty table still has to fill its card
        return
    table.setRowCount(len(rows))
    for row_no, values in enumerate(rows):
        for col, value in enumerate(values):
            item = QTableWidgetItem("—" if value is None else str(value))
            if isinstance(value, (int, float)):
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row_no, col, item)
    _fill_width(table)


def table_rows_as_text(table) -> list[list[str]]:
    headers = [table.horizontalHeaderItem(column).text() if table.horizontalHeaderItem(column) else "" for column in range(table.columnCount())]
    rows = [headers]
    for row in range(table.rowCount()):
        if table.isRowHidden(row):
            continue
        values = [table.item(row, column).text() if table.item(row, column) else "" for column in range(table.columnCount())]
        rows.append(values)
    return rows


def _copy_table(table) -> None:
    from PySide6.QtWidgets import QApplication
    rows = table_rows_as_text(table)
    QApplication.clipboard().setText("\n".join("\t".join(value for value in row) for row in rows))


def _export_table(table, suggested_name: str) -> None:
    import csv
    from datetime import date
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    default = f"{suggested_name}-{date.today().isoformat()}.csv"
    path, _filter = QFileDialog.getSaveFileName(table, "Export table to CSV", default, "CSV files (*.csv)")
    if not path:
        return
    try:
        # Excel on a Serbian locale reads the file only with a BOM and semicolons,
        # which is also how the official price lists themselves are published.
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            csv.writer(handle, delimiter=";").writerows(table_rows_as_text(table))
    except OSError as exc:
        QMessageBox.warning(table, "Export", f"The table could not be written.\n\n{exc}")


def attach_table_tools(table, suggested_name: str = "pazariq-table") -> None:
    """Right-click export and copy, so a single table never needs a full report."""
    from PySide6.QtGui import QAction, QKeySequence
    from PySide6.QtWidgets import QMenu

    def show_menu(position) -> None:
        menu = QMenu(table)
        menu.addAction("Copy table", lambda: _copy_table(table))
        menu.addAction("Export to CSV…", lambda: _export_table(table, suggested_name))
        menu.exec(table.viewport().mapToGlobal(position))

    table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    table.customContextMenuRequested.connect(show_menu)
    copy_action = QAction("Copy table", table)
    copy_action.setShortcut(QKeySequence.StandardKey.Copy)
    copy_action.triggered.connect(lambda: _copy_table(table))
    table.addAction(copy_action)
