from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QPixmap


def asset_path(name: str) -> Path:
    """Resolve bundled visual assets in source and packaged builds."""
    bundle_root = getattr(sys, "_MEIPASS", None)
    root = Path(bundle_root) if bundle_root else Path(__file__).resolve().parents[2]
    return root / "assets" / name


def _cropped(name: str, relative_rect: tuple[float, float, float, float]) -> QPixmap:
    pixmap = QPixmap(str(asset_path(name)))
    if pixmap.isNull():
        return pixmap
    x, y, width, height = relative_rect
    rect = QRect(
        round(pixmap.width() * x),
        round(pixmap.height() * y),
        round(pixmap.width() * width),
        round(pixmap.height() * height),
    ).intersected(pixmap.rect())
    return pixmap.copy(rect)


def logo_pixmap(width: int = 196, height: int = 65) -> QPixmap:
    pixmap = _cropped("pazariq_logo.png", (0.09, 0.35, 0.82, 0.30))
    return pixmap.scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def icon_pixmap(width: int = 128, height: int = 128) -> QPixmap:
    pixmap = _cropped("pazariq_icon.png", (0.23, 0.20, 0.56, 0.58))
    return pixmap.scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
