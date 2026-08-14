from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "brand-price-monitor-matplotlib"))

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.bootstrap import bootstrap
from app.config.settings import get_settings
from app.ui.assets import icon_pixmap
from app.ui.main_window import MainWindow
from app.ui.theme import APP_STYLE


def _icon() -> QIcon:
    return QIcon(icon_pixmap())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PazarIQ — Brand Price Monitor")
    parser.add_argument("--demo", action="store_true", help="Use the bundled offline demonstration datasets")
    parser.add_argument("--portable", action="store_true", help="Store database and cache inside the project folder")
    args = parser.parse_args(argv)
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    app = QApplication(sys.argv[:1])
    app.setApplicationName("PazarIQ")
    app.setOrganizationName("PazarIQ")
    app.setWindowIcon(_icon())
    app.setStyleSheet(APP_STYLE)
    context = bootstrap(get_settings("demo" if args.demo else "live", args.portable))
    window = MainWindow(context)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
