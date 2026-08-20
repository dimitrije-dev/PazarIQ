"""Visual language for the desktop application.

One palette, one spacing rhythm, and one type scale, so a new page inherits the
look instead of inventing it. Qt stylesheets have no variables, so the palette
lives in Python and the sheet is composed from it.
"""

from __future__ import annotations

PALETTE = {
    "navy": "#0A1D39",
    "navy_deep": "#061529",
    "navy_soft": "#12304F",
    "navy_line": "#1B3D62",
    "green": "#1BAA6D",
    "green_dark": "#158A58",
    "green_light": "#E7F7EF",
    "mint": "#3DDB94",
    "canvas": "#F1F5F3",
    "surface": "#FFFFFF",
    "border": "#E4EBE7",
    "ink": "#0A1D39",
    "body": "#2C3A4B",
    "muted": "#6B7A73",
    "muted_dark": "#93A7BE",
    "red": "#C4494D",
    "red_light": "#FBECEC",
    "amber": "#B7791F",
    "amber_light": "#FDF3E2",
}

APP_STYLE = """
* { font-family: 'SF Pro Text', Inter, 'Segoe UI', Arial; font-size: 13px; color: %(body)s; }
QMainWindow, QWidget#root { background: %(canvas)s; }
QToolTip { background: %(navy)s; color: #FFFFFF; border: none; padding: 7px 9px; border-radius: 6px; }

/* ---------- sidebar ---------- */
QFrame#sidebar { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 %(navy)s, stop:1 %(navy_deep)s); border: none; }
QFrame#sidebar QLabel { color: #FFFFFF; background: transparent; }
QLabel#brandLogo { background: #FFFFFF; border-radius: 14px; padding: 8px 10px; }
QLabel#brandDescriptor { color: #7F96B4; font-size: 9px; font-weight: 700; letter-spacing: 1.5px; }
QLabel#modeBadge { color: %(mint)s; background: rgba(61, 219, 148, 0.10); border: 1px solid %(navy_line)s; border-radius: 9px; padding: 6px 9px; font-size: 10px; font-weight: 750; letter-spacing: .6px; }
QLabel#navSection { color: #64809F; font-size: 9px; font-weight: 750; letter-spacing: 1.3px; padding: 14px 12px 4px 12px; }
QLabel#mutedDark { color: %(muted_dark)s; font-size: 11px; }
QLabel#sidebarEyebrow { color: %(mint)s; font-size: 9px; font-weight: 750; letter-spacing: 1px; }
QFrame#sidebarStatus { background: rgba(255, 255, 255, 0.05); border: 1px solid %(navy_line)s; border-radius: 12px; }
QFrame#sidebarDivider { background: %(navy_line)s; max-height: 1px; border: none; }

QPushButton#navButton {
    color: #BCCBDC; background: transparent; border: none;
    border-left: 3px solid transparent; border-radius: 10px;
    padding: 11px 12px; text-align: left; font-size: 13px; font-weight: 550;
}
QPushButton#navButton:hover { background: rgba(255, 255, 255, 0.07); color: #FFFFFF; }
QPushButton#navButton:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 rgba(27, 170, 109, 0.28), stop:1 rgba(27, 170, 109, 0.06));
    border-left: 3px solid %(green)s; color: #FFFFFF; font-weight: 700;
}

/* ---------- page furniture ---------- */
QLabel#pageTitle { color: %(ink)s; font-size: 28px; font-weight: 780; }
QLabel#pageSubtitle, QLabel#muted { color: %(muted)s; font-size: 12px; }
QLabel#infoBanner { color: %(green_dark)s; background: %(green_light)s; border: 1px solid #C7EADB; border-radius: 10px; padding: 10px 13px; font-size: 12px; font-weight: 600; }

QFrame#card { background: %(surface)s; border: 1px solid %(border)s; border-radius: 16px; }
QFrame#heroCard { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 %(navy)s, stop:1 #123A63); border: none; border-radius: 16px; }
QFrame#heroCard QLabel { background: transparent; }
QLabel#heroLabel { color: #7FE3B4; font-size: 10px; font-weight: 750; letter-spacing: 1.3px; }
QLabel#heroValue { color: #FFFFFF; font-size: 38px; font-weight: 800; }
QLabel#heroNote { color: #A9BBD2; font-size: 12px; }
QLabel#heroFoot { color: #7E96B3; font-size: 11px; }

QLabel#cardTitle { color: %(ink)s; font-size: 15px; font-weight: 730; }
QLabel#cardNote { color: %(muted)s; font-size: 11px; }
QLabel#kpiValue { color: %(ink)s; font-size: 27px; font-weight: 760; }
QLabel#kpiLabel { color: %(muted)s; font-size: 10px; font-weight: 750; letter-spacing: .9px; }
QLabel#kpiHint { color: %(muted)s; font-size: 11px; }
QLabel#emptyTitle { color: %(ink)s; font-size: 16px; font-weight: 730; }
QLabel#emptyBody { color: %(muted)s; font-size: 12px; }

/* ---------- chips ---------- */
QLabel#chip { background: #EDF3F0; color: %(muted)s; border-radius: 9px; padding: 5px 11px; font-size: 11px; font-weight: 650; }
QLabel#chipGood { background: %(green_light)s; color: %(green_dark)s; border-radius: 9px; padding: 5px 11px; font-size: 11px; font-weight: 650; }
QLabel#chipWarn { background: %(amber_light)s; color: %(amber)s; border-radius: 9px; padding: 5px 11px; font-size: 11px; font-weight: 650; }
QLabel#chipBad { background: %(red_light)s; color: %(red)s; border-radius: 9px; padding: 5px 11px; font-size: 11px; font-weight: 650; }

/* ---------- ranking bars ---------- */
QFrame#barTrack { background: #EDF3F0; border: none; border-radius: 5px; }
QFrame#barValue { background: %(green)s; border: none; border-radius: 5px; }
QFrame#barValueMuted { background: #B7CFC3; border: none; border-radius: 5px; }
QLabel#barLabel { color: %(ink)s; font-size: 12px; font-weight: 620; }
QLabel#barFigure { color: %(muted)s; font-size: 11px; font-weight: 650; }

/* ---------- controls ---------- */
QPushButton { background: %(surface)s; border: 1px solid #D8E2DD; border-radius: 9px; padding: 9px 15px; font-weight: 650; color: %(ink)s; }
QPushButton:hover { background: #F2F7F4; border-color: #C2D2CA; }
QPushButton:pressed { background: #E9F1ED; }
QPushButton:disabled { color: #A9B6AF; background: #F4F7F5; border-color: #E4EBE7; }
QPushButton#primary { background: %(green)s; border-color: %(green)s; color: #FFFFFF; padding: 10px 18px; font-weight: 750; }
QPushButton#primary:hover { background: %(green_dark)s; border-color: %(green_dark)s; }
QPushButton#primary:disabled { background: #A6D9C1; border-color: #A6D9C1; color: #FFFFFF; }
QPushButton#ghost { background: transparent; border: 1px solid #D8E2DD; }
QPushButton#danger { color: %(red)s; }

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox { background: %(surface)s; border: 1px solid #D8E2DD; border-radius: 9px; padding: 8px 11px; min-height: 18px; selection-background-color: %(green)s; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus { border: 1px solid %(green)s; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: %(surface)s; border: 1px solid %(border)s; selection-background-color: %(green_light)s; selection-color: %(ink)s; outline: none; }

/* ---------- tables ---------- */
QTableWidget, QTableView { background: transparent; border: none; gridline-color: transparent; alternate-background-color: #FAFCFB; selection-background-color: #DDF4E9; selection-color: %(ink)s; }
QHeaderView { background: transparent; border: none; }
QHeaderView::section { background: transparent; border: none; border-bottom: 1px solid %(border)s; padding: 8px 10px; font-size: 10px; font-weight: 750; color: #8A9891; letter-spacing: .8px; }
QTableWidget::item { padding: 8px; border-bottom: 1px solid #EFF4F1; }
QTableWidget::item:selected { color: %(ink)s; }

QProgressBar { background: #E1EBE6; border: none; border-radius: 5px; height: 9px; text-align: center; color: transparent; }
QProgressBar::chunk { background: %(green)s; border-radius: 5px; }

QScrollArea { border: none; background: transparent; }
/* the viewport paints the window colour unless its child is made transparent too */
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 2px; }
QScrollBar::handle:vertical { background: #CBD8D2; border-radius: 4px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: #AFC1B9; }
QScrollBar:horizontal { background: transparent; height: 9px; margin: 2px; }
QScrollBar::handle:horizontal { background: #CBD8D2; border-radius: 4px; min-width: 28px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

QListWidget { background: #FBFDFC; border: 1px solid %(border)s; border-radius: 11px; padding: 5px; outline: none; }
QListWidget::item { padding: 8px 10px; border-radius: 8px; color: %(body)s; }
QListWidget::item:hover { background: #F1F6F3; }
QListWidget::item:selected { background: %(green_light)s; color: %(ink)s; font-weight: 650; }
QTextEdit { background: #FBFDFC; border: 1px solid %(border)s; border-radius: 11px; padding: 8px; color: %(muted)s; font-size: 11px; }

QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 17px; height: 17px; }
QTabWidget::pane { border: none; }
QTabBar::tab { background: transparent; padding: 9px 15px; color: %(muted)s; font-weight: 620; }
QTabBar::tab:selected { color: %(ink)s; border-bottom: 2px solid %(green)s; font-weight: 720; }
QMenu { background: %(surface)s; border: 1px solid %(border)s; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 7px 14px; border-radius: 7px; }
QMenu::item:selected { background: %(green_light)s; color: %(ink)s; }
""" % PALETTE
