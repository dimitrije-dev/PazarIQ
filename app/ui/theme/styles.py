APP_STYLE = """
* { font-family: Inter, 'SF Pro Text', 'Segoe UI', Arial; font-size: 13px; color: #102238; }
QMainWindow, QWidget#root { background: #F3F7F5; }
QFrame#sidebar { background: #081C3A; border: none; }
QFrame#sidebar QLabel { color: #FFFFFF; }
QLabel#brandLogo { background: #FFFFFF; border: 1px solid #DDE8E3; border-radius: 15px; padding: 4px 8px; }
QLabel#brandDescriptor { color: #7F96B4; font-size: 9px; font-weight: 700; letter-spacing: 1.4px; margin: 0 0 8px 0; }
QLabel#modeBadge { color: #3DDB94; background: #0E2A4D; border: 1px solid #173B62; border-radius: 10px; padding: 7px 8px; font-size: 10px; font-weight: 750; margin-bottom: 10px; }
QLabel#mutedDark { color: #94A9C2; font-size: 11px; line-height: 1.35; }
QLabel#sidebarEyebrow { color: #40D796; font-size: 9px; font-weight: 750; letter-spacing: 1px; }
QFrame#sidebarStatus { background: #0D294B; border: 1px solid #173D65; border-radius: 12px; }
QPushButton#navButton { color: #B8C6D8; background: transparent; border: none; border-radius: 10px; padding: 12px 14px; text-align: left; font-weight: 550; }
QPushButton#navButton:hover { background: #102E52; color: #FFFFFF; }
QPushButton#navButton:checked { background: #1BAA6D; color: #FFFFFF; font-weight: 720; }
QLabel#pageTitle { color: #0A1D39; font-size: 29px; font-weight: 780; }
QLabel#pageSubtitle, QLabel#muted { color: #65756E; }
QLabel#infoBanner { color: #176B4A; background: #E7F7EF; border: 1px solid #C7EADB; border-radius: 10px; padding: 10px 13px; font-size: 12px; font-weight: 600; }
QFrame#card { background: #FFFFFF; border: 1px solid #DEE8E3; border-radius: 15px; }
QLabel#kpiValue { color: #0A1D39; font-size: 28px; font-weight: 780; }
QLabel#kpiLabel { color: #718079; font-size: 11px; font-weight: 650; text-transform: uppercase; letter-spacing: .5px; }
QPushButton { background: #FFFFFF; border: 1px solid #D6E1DC; border-radius: 9px; padding: 9px 15px; font-weight: 650; }
QPushButton:hover { background: #F0F6F3; border-color: #BDCEC5; }
QPushButton:pressed { background: #E7F0EC; }
QPushButton#primary { background: #1BAA6D; border-color: #1BAA6D; color: #FFFFFF; padding: 10px 18px; font-weight: 750; }
QPushButton#primary:hover { background: #168F5C; border-color: #168F5C; }
QPushButton#danger { color: #B7474B; }
QLineEdit, QComboBox, QSpinBox { background: #FFFFFF; border: 1px solid #D6E1DC; border-radius: 9px; padding: 8px 10px; min-height: 18px; selection-background-color: #1BAA6D; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border: 1px solid #1BAA6D; }
QComboBox::drop-down { border: none; width: 24px; }
QTableWidget, QTableView { background: #FFFFFF; border: 1px solid #DEE8E3; border-radius: 11px; gridline-color: transparent; alternate-background-color: #F7FAF8; selection-background-color: #DDF4E9; selection-color: #102238; }
QHeaderView::section { background: #F0F5F2; border: none; border-bottom: 1px solid #DEE8E3; padding: 10px; font-weight: 700; color: #53655C; }
QTableWidget::item { padding: 8px; border-bottom: 1px solid #EAF0ED; }
QProgressBar { background: #DFEAE5; border: none; border-radius: 5px; height: 9px; text-align: center; color: transparent; }
QProgressBar::chunk { background: #1BAA6D; border-radius: 5px; }
QScrollArea { border: none; background: transparent; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 17px; height: 17px; }
QTabWidget::pane { border: none; }
QTabBar::tab { background: transparent; padding: 9px 14px; color: #65756E; }
QTabBar::tab:selected { color: #0A1D39; border-bottom: 2px solid #1BAA6D; font-weight: 700; }
QToolTip { background: #081C3A; color: #FFFFFF; border: none; padding: 7px; }
"""
