"""Small composable pieces shared by the pages.

Qt stylesheets cannot express a ranking bar or a metric tile, so the few visual
patterns that repeat live here as widgets instead of being rebuilt per page.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from app.ui.pages.common import card_shadow


def chip(text: str, tone: str = "neutral") -> QLabel:
    """A compact status pill: state the app already knows, stated quietly."""
    label = QLabel(text)
    label.setObjectName({"good": "chipGood", "warn": "chipWarn", "bad": "chipBad"}.get(tone, "chip"))
    label.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
    return label


class StatCard(QFrame):
    """One number with its label and a line of context under it."""

    def __init__(self, label: str, hint: str = ""):
        super().__init__()
        self.setObjectName("card")
        card_shadow(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(3)
        self.caption = QLabel(label.upper())
        self.caption.setObjectName("kpiLabel")
        self.value = QLabel("—")
        self.value.setObjectName("kpiValue")
        self.hint = QLabel(hint)
        self.hint.setObjectName("kpiHint")
        self.hint.setWordWrap(True)
        layout.addWidget(self.caption)
        layout.addWidget(self.value)
        layout.addWidget(self.hint)
        layout.addStretch()

    def set_value(self, value: str, hint: str | None = None) -> None:
        self.value.setText(value)
        if hint is not None:
            self.hint.setText(hint)


class MetricBar(QWidget):
    """A labelled proportional bar — a ranking is easier to read than a column of numbers."""

    def __init__(self, label: str, figure: str, ratio: float, highlight: bool = False):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        name = QLabel(label)
        name.setObjectName("barLabel")
        amount = QLabel(figure)
        amount.setObjectName("barFigure")
        top.addWidget(name)
        top.addStretch()
        top.addWidget(amount)
        layout.addLayout(top)
        track = QFrame()
        track.setObjectName("barTrack")
        track.setFixedHeight(9)
        track_layout = QHBoxLayout(track)
        track_layout.setContentsMargins(0, 0, 0, 0)
        track_layout.setSpacing(0)
        value = QFrame()
        value.setObjectName("barValue" if highlight else "barValueMuted")
        track_layout.addWidget(value, max(1, int(round(ratio * 100))))
        spacer = QWidget()
        spacer.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        track_layout.addWidget(spacer, max(0, 100 - int(round(ratio * 100))))
        layout.addWidget(track)


class EmptyState(QWidget):
    """What to do next, shown where the data would be."""

    def __init__(self, title: str, body: str, action: str = ""):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 18, 6, 18)
        layout.setSpacing(6)
        heading = QLabel(title)
        heading.setObjectName("emptyTitle")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        text = QLabel(body)
        text.setObjectName("emptyBody")
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        text.setWordWrap(True)
        layout.addWidget(heading)
        layout.addWidget(text)
        if action:
            hint = QLabel(action)
            hint.setObjectName("muted")
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(hint)
