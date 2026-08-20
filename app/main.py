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


def _headless(args) -> int:
    """Unattended entry point: no window, no dialogs, exit code carries the outcome."""
    from app.headless import HeadlessRequest, run_headless

    context = bootstrap(get_settings("demo" if args.demo else "live", args.portable))
    request = HeadlessRequest(
        brand=args.brand, all_retailers=args.all_retailers, limit=args.limit,
        email=args.email, force_refresh=args.refresh, reports=not args.no_reports,
    )
    try:
        return run_headless(context, request)
    finally:
        close = getattr(context.provider, "close", None)
        if close:
            close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PazarIQ — Brand Price Monitor")
    parser.add_argument("--demo", action="store_true", help="Use the bundled offline demonstration datasets")
    parser.add_argument("--portable", action="store_true", help="Store database and cache inside the project folder")
    headless = parser.add_argument_group("unattended run (cron, launchd, Task Scheduler)")
    headless.add_argument("--headless", action="store_true", help="Run one analysis without opening a window and exit")
    headless.add_argument("--brand", help="Brand to analyse; defaults to the brand selected in the application")
    headless.add_argument("--all-retailers", action="store_true", help="Analyse every discovered retailer instead of a bounded set")
    headless.add_argument("--limit", type=int, default=4, help="Maximum retailers for a bounded headless run (default: 4)")
    headless.add_argument("--email", action="store_true", help="Email the report using the configured SMTP settings")
    headless.add_argument("--no-reports", action="store_true", help="Update the price history only, without Excel, HTML, or charts")
    headless.add_argument("--refresh", action="store_true", help="Ignore the cache and re-download every selected file")
    args = parser.parse_args(argv)
    if args.headless:
        return _headless(args)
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
