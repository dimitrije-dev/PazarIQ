"""Navigation icons drawn at runtime.

Unicode dingbats arrive from whatever font happens to carry them, so they never
share a weight or an optical size. Eighteen pixels of QPainter gives one set
that does, in any colour the sidebar needs.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

BOX = 18.0
SUPERSAMPLE = 3


def _grid(painter: QPainter) -> None:
    for x, y in ((3, 3), (10.5, 3), (3, 10.5), (10.5, 10.5)):
        painter.drawRoundedRect(QRectF(x, y, 4.5, 4.5), 1.2, 1.2)


def _play(painter: QPainter) -> None:
    path = QPainterPath(QPointF(5.5, 3.4))
    path.lineTo(14.2, 9)
    path.lineTo(5.5, 14.6)
    path.closeSubpath()
    painter.drawPath(path)


def _list(painter: QPainter) -> None:
    for y in (4.5, 9, 13.5):
        painter.drawEllipse(QPointF(4.2, y), 0.9, 0.9)
        painter.drawLine(QPointF(7.2, y), QPointF(14.2, y))


def _compare(painter: QPainter) -> None:
    """Three bars of different height: the comparison itself, not a scale prop."""
    painter.drawLine(QPointF(3, 15), QPointF(15, 15))
    for x, top in ((5.2, 9.5), (8.9, 5.4), (12.6, 7.6)):
        painter.drawLine(QPointF(x, top), QPointF(x, 14.2))


def _clock(painter: QPainter) -> None:
    painter.drawEllipse(QRectF(3, 3, 12, 12))
    painter.drawLine(QPointF(9, 5.8), QPointF(9, 9.4))
    painter.drawLine(QPointF(9, 9.4), QPointF(11.6, 11))


def _bell(painter: QPainter) -> None:
    path = QPainterPath(QPointF(4.3, 12.4))
    path.lineTo(5.6, 10.6)
    path.lineTo(5.6, 8.1)
    path.arcTo(QRectF(5.6, 3.2, 6.8, 6.8), 180, -180)
    path.lineTo(12.4, 10.6)
    path.lineTo(13.7, 12.4)
    path.closeSubpath()
    painter.drawPath(path)
    painter.drawArc(QRectF(7.4, 12.9, 3.2, 2.6), 180 * 16, 180 * 16)


def _document(painter: QPainter) -> None:
    path = QPainterPath(QPointF(4.4, 2.8))
    path.lineTo(10.6, 2.8)
    path.lineTo(13.8, 6)
    path.lineTo(13.8, 15.2)
    path.lineTo(4.4, 15.2)
    path.closeSubpath()
    painter.drawPath(path)
    painter.drawLine(QPointF(10.4, 2.9), QPointF(10.4, 6.2))
    painter.drawLine(QPointF(10.4, 6.2), QPointF(13.7, 6.2))
    for y in (9.4, 12.2):
        painter.drawLine(QPointF(6.8, y), QPointF(11.4, y))


def _sliders(painter: QPainter) -> None:
    for y, knob in ((5.6, 11.4), (12.4, 6.6)):
        painter.drawLine(QPointF(3.2, y), QPointF(14.8, y))
        painter.drawEllipse(QPointF(knob, y), 1.9, 1.9)


ICONS = {
    "Overview": _grid,
    "Run Analysis": _play,
    "Products": _list,
    "Retailers": _compare,
    "History": _clock,
    "Alerts": _bell,
    "Reports": _document,
    "Settings": _sliders,
}


def nav_icon(name: str, color: str, size: int = 18) -> QIcon:
    """Draw one navigation icon; unknown names fall back to a neutral dot."""
    canvas = QPixmap(int(size * SUPERSAMPLE), int(size * SUPERSAMPLE))
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(size * SUPERSAMPLE / BOX, size * SUPERSAMPLE / BOX)
    pen = QPen(QColor(color))
    pen.setWidthF(1.45)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    ICONS.get(name, lambda p: p.drawEllipse(QRectF(6, 6, 6, 6)))(painter)
    painter.end()
    return QIcon(canvas.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
