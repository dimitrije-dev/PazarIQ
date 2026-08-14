from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QPushButton, QTableWidget, QVBoxLayout, QWidget
from sqlalchemy import select

from app.database.models import Report
from app.ui.pages.common import fill_table, page_header


class ReportsPage(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)
        header, header_layout = page_header("Reports", "Generated Excel workbooks, HTML emails, and chart assets")
        open_folder = QPushButton("Open reports folder")
        open_folder.clicked.connect(self._open_selected)
        header_layout.addWidget(open_folder)
        root.addWidget(header)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Created", "Type", "File", "Analysis run"])
        self.table.setAlternatingRowColors(True)
        self.table.doubleClicked.connect(lambda _index: self._open_selected())
        root.addWidget(self.table, 1)
        self.paths: list[str] = []

    def refresh(self, _history=None) -> None:
        with self.db.session() as session:
            records = list(session.scalars(select(Report).order_by(Report.created_at.desc()).limit(250)))
        records = [record for record in records if Path(record.file_path).exists()]
        self.paths = [record.file_path for record in records]
        fill_table(self.table, [[record.created_at.strftime("%d.%m.%Y %H:%M"), record.report_type.upper(), Path(record.file_path).name, record.run_id] for record in records])

    def _open_selected(self) -> None:
        row = self.table.currentRow()
        if 0 <= row < len(self.paths):
            path = Path(self.paths[row])
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent if path.is_file() else path)))
