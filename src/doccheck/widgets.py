# Copyright 2026 emirzhan
# SPDX-License-Identifier: Apache-2.0
"""Reusable Qt controls and virtual, sortable grids."""

from html import escape

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableView,
    QVBoxLayout,
)

from . import ROOT

LANGS = {"ru": "Русский", "kk": "Қазақша", "en": "English"}
NAV = {
    "home": "M3 11 12 3 21 11V21H15V14H9V21H3Z",
    "org": "M4 21V4H15V21M15 10H21V21H3M8 8H11M8 12H11M8 16H11",
    "rule": "M5 5H3V21H21V5H18M8 3H16V7H8ZM7 12L9 14L12 10M15 12H17M7 18H17",
    "documents": "M2 6H9L11 8H22V20H2ZM2 11H22",
    "review": "M4 3H18V9M4 3V21H10M8 7H13M8 11H10M19 15A4 4 0 1 1 11 15A4 4 0 1 1 19 15M19 18L22 21",
    "matrix": "M3 4H21V20H3ZM9 4V20M15 4V20M3 10H21M3 15H21",
    "missing": "M6 3H14L19 8V21H6ZM10 12L15 17M15 12L10 17",
    "duplicates": "M3 8H16V21H3ZM8 5V3H21V16H19",
    "expiry": "M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12M12 6V12L16 14",
    "reminders": "M2 5H22V19H2ZM2 6L12 14L22 6",
    "template": "M4 3H20V21H4ZM4 9H20M10 9V21",
    "reports": "M4 3V20H21M9 16V10M14 16V6M19 16V12",
    "history": "M3 5V10H8M3 10A9 9 0 1 1 5 18M12 7V13L16 15",
    "settings": "M3 6H8M13 6H21M3 17H13M18 17H21M13 6A2.5 2.5 0 1 1 8 6A2.5 2.5 0 1 1 13 6M18 17A2.5 2.5 0 1 1 13 17A2.5 2.5 0 1 1 18 17",
}
COLORS = {
    "received": ("#14775d", "✓"),
    "manual": ("#14775d", "✓"),
    "expiring": ("#ae5709", "◷"),
    "expired": ("#b63849", "!"),
    "wrong_period": ("#ad570f", "↺"),
    "wrong_org": ("#b63849", "!"),
    "duplicate": ("#7946ae", "≡"),
    "possible": ("#7946ae", "≈"),
    "error": ("#b63849", "!"),
    "review": ("#976204", "?"),
    "missing": ("#b63849", "–"),
    "na": ("#727e88", "·"),
    "unknown": ("#976204", "?"),
    "rejected": ("#b63849", "×"),
    "pending": ("#53677e", "◷"),
}


def icon(name, color):
    data = f'<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="{NAV[name]}"/></svg>'
    pix = QPixmap(40, 40)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(data.encode()).render(painter)
    painter.end()
    return QIcon(pix)


def theme(app, dark, scale):
    global DARK
    DARK = dark
    fg, sub, bg, panel, line, soft = (
        ("#e7f1ef", "#a8bcbc", "#112021", "#182d2e", "#334849", "#234444")
        if dark
        else ("#1a3037", "#5a7079", "#f3f6f7", "#ffffff", "#dfE7E8", "#e4f3ed")
    )
    green = "#82e0bb" if dark else "#106654"
    app.setStyle("Fusion")
    pal = app.style().standardPalette()
    for key, color in [
        ("Window", bg),
        ("WindowText", fg),
        ("Text", fg),
        ("ButtonText", fg),
        ("Button", panel),
        ("Base", panel),
        ("PlaceholderText", sub),
        ("Highlight", "#297f71"),
        ("HighlightedText", "#ffffff"),
    ]:
        pal.setColor(getattr(QPalette, key), QColor(color))
    app.setPalette(pal)
    font = app.font()
    font.setPixelSize(round(14 * scale / 100))
    app.setFont(font)
    app.setStyleSheet(f"""
    QMainWindow,QDialog,QWidget#main{{background:{bg}}}
    QWidget{{color:{fg}}}
    QFrame#panel,QFrame#head,QFrame#side{{background:{panel};border:1px solid {line};border-radius:12px}}
    QFrame#head{{border-radius:0;border:0;border-bottom:1px solid {line}}}
    QFrame#side{{border-radius:0;border:0;border-right:1px solid {line}}}
    QLabel#title{{font-size:{int(26 * scale / 100)}px;font-weight:700}}
    QLabel#heading{{font-weight:600;font-size:{int(16 * scale / 100)}px}}
    QLabel#sub,QLabel#group{{color:{sub}}}
    QLabel#group{{font-size:11px;font-weight:600;padding:9px 8px 3px 8px;letter-spacing:1px}}
    QPushButton,QComboBox,QLineEdit,QSpinBox,QDateEdit,QTextEdit,QPlainTextEdit{{background:{panel};border:1px solid {line};border-radius:7px;padding:7px 10px;min-height:18px}}
    QPushButton{{font-weight:500;padding:7px 13px}}
    QPushButton:hover,QPushButton:focus,QLineEdit:focus,QComboBox:focus{{border-color:{green};background:{soft}}}
    QPushButton:disabled{{color:{sub};background:{bg}}}
    QPushButton#primary{{background:#126e59;color:white;border:1px solid #126e59;font-weight:600}}
    QPushButton#primary:hover,QPushButton#primary:focus{{background:#0e5746;border-color:#6bbca8}}
    QPushButton#nav{{text-align:left;border:0;padding:9px 12px;background:transparent;color:{sub};border-radius:7px}}
    QPushButton#nav:hover,QPushButton#nav:focus,QPushButton#nav:checked{{background:{soft};color:{green}}}
    QPushButton#nav:checked{{font-weight:600}}
    QPushButton#metric{{background:{panel};border-radius:12px;border:1px solid {line};text-align:left;padding:0;min-height:88px}}
    QComboBox::drop-down{{border:0;width:22px}}
    QComboBox::down-arrow{{image:url("{(ROOT / "assets/arrow.svg").as_posix()}");width:12px;height:10px}}
    QPushButton#metric:hover{{border-color:{green}}}
    QTableView,QListWidget{{background:{panel};border-radius:9px;border:1px solid {line};selection-background-color:{soft};selection-color:{green};outline:none;gridline-color:{line}}}
    QTableView::item{{border-bottom:1px solid {line};padding:5px}}
    QHeaderView::section{{background:{bg};color:{sub};font-weight:600;border:none;border-bottom:1px solid {line};padding:10px 7px;text-align:left}}
    QScrollArea{{border:0;background:transparent}}
    QProgressBar{{background:{soft};border:0;border-radius:4px;height:8px;max-height:8px;color:transparent}}
    QProgressBar::chunk{{background:#28967b;border-radius:4px}}
    QStatusBar{{color:{sub};background:{bg}}}
    """)


def label(text, kind="", wrap=False):
    x = QLabel()
    x.setTextFormat(Qt.PlainText)
    x.setObjectName(kind)
    x.setText(str(text))
    x.setWordWrap(wrap)
    return x


def btn(text, callback, kind=""):
    x = QPushButton(text)
    x.setObjectName(kind)
    x.setCursor(Qt.PointingHandCursor)
    x.clicked.connect(lambda: callback())
    x.setAutoDefault(False)
    return x


def combo(values, current=None):
    c = QComboBox()
    for k, v in values.items():
        c.addItem(str(v), k)
    if c.findData(current) >= 0:
        c.setCurrentIndex(c.findData(current))
    c.setMaxVisibleItems(16)
    return c


def spin(n, low=0, high=100000):
    w = QSpinBox()
    w.setRange(low, high)
    w.setValue(n)
    return w


def box(*items, vertical=False, name="", pad=0, spacing=10):
    w = QFrame()
    w.setObjectName(name)
    row = (QVBoxLayout if vertical else QHBoxLayout)(w)
    row.setContentsMargins(pad, pad, pad, pad)
    row.setSpacing(spacing)
    for x in items:
        if x is None:
            row.addStretch()
        elif isinstance(x, tuple):
            row.addWidget(*x)
        else:
            row.addWidget(x)
    return w


def panel(*items):
    return box(*items, name="panel", vertical=True, pad=18, spacing=12)


def scroll(widget):
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setWidget(widget)
    return s


class DataModel(QAbstractTableModel):
    def __init__(self, headers, rows, parent):
        super().__init__(parent)
        self.headers = headers
        self.rows = rows
        self.order = list(range(len(rows)))

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return len(self.headers)

    def headerData(self, i, orientation, role):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.headers[i]

    def data(self, index, role):
        if not index.isValid():
            return
        v = self.rows[self.order[index.row()]][index.column()]
        status = None
        if isinstance(v, tuple):
            v, status = v
        if role == Qt.ToolTipRole:
            return "<p>" + escape(str(v if v is not None else "")) + "</p>"
        if role == Qt.DisplayRole:
            return str(v if v is not None else "")
        if status in COLORS:
            color = QColor(COLORS[status][0])
            if role == Qt.DecorationRole:
                return badge(status, DARK)
            if role == Qt.ForegroundRole:
                return color.lighter(190) if DARK else color
            if role == Qt.BackgroundRole:
                color.setAlpha(34 if DARK else 15)
                return color

    def sort(self, column, order):
        if column < 0:
            return
        self.layoutAboutToBeChanged.emit()

        def key(i):
            x = self.rows[i][column]
            if isinstance(x, tuple):
                x = x[0]
            if isinstance(x, (float, int)):
                return (0, x)
            if str(x).endswith("%") and str(x)[:-1].isdigit():
                return (0, int(str(x)[:-1]))
            return (1, str(x or "").casefold())

        self.order.sort(key=key, reverse=order == Qt.DescendingOrder)
        self.layoutChanged.emit()


from functools import lru_cache


@lru_cache(maxsize=48)
def badge(status, dark):
    color = QColor(COLORS[status][0])
    if dark:
        color = color.lighter(190)
    pix = QPixmap(18, 18)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawEllipse(1, 1, 16, 16)
    p.setPen(QPen(QColor("#132b2b" if dark else "white"), 1.65, Qt.SolidLine, Qt.RoundCap))
    if status in ("received", "manual"):
        p.drawLine(5, 9, 8, 12)
        p.drawLine(8, 12, 13, 6)
    elif status in ("pending", "expiring", "wrong_period"):
        p.drawLine(9, 5, 9, 9)
        p.drawLine(9, 9, 12, 10)
    elif status in ("duplicate", "possible"):
        for y in (7, 11):
            p.drawLine(5, y, 13, y)
    else:
        p.drawLine(5, 9, 13, 9)
        if status in ("review", "error", "expired", "unknown"):
            p.drawLine(9, 5, 9, 13)
    p.end()
    return pix


class Grid(QTableView):
    def __init__(self, headers, rows, action=None, freeze=False, widths=None):
        super().__init__()
        self.setModel(DataModel(headers, rows, self))
        self.setSelectionBehavior(QTableView.SelectRows)
        self.setSelectionMode(QTableView.ExtendedSelection)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(max(43, self.fontMetrics().height() + 18))
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.horizontalHeader().setSortIndicator(-1, Qt.AscendingOrder)
        self.horizontalHeader().setStretchLastSection(True)
        self.setSortingEnabled(True)
        self.model().layoutAboutToBeChanged.connect(self.clearSelection)
        self.frozen = None
        for j, h in enumerate(headers):
            base = max(
                (self.fontMetrics().horizontalAdvance(part) + 34 for part in str(h).splitlines()),
                default=110,
            )
            values = [row[j] for row in rows[:60]]
            size = max(
                (
                    self.fontMetrics().horizontalAdvance(str(x[0] if isinstance(x, tuple) else x))
                    + (55 if isinstance(x, tuple) else 22)
                    for x in values
                ),
                default=0,
            )
            limit = 209 if freeze else 325
            self.setColumnWidth(
                j, (widths or {}).get(str(j), max(132 if j == 0 else 100, min(limit, max(size, base))))
            )
        if action:

            def trigger(idx):
                if idx.isValid():
                    action(self.model().order[idx.row()], idx.column())

            self.activated.connect(trigger)
            if freeze:
                self.clicked.connect(trigger)
            self.setContextMenuPolicy(Qt.CustomContextMenu)

            def menu(p):
                idx = self.indexAt(p)
                if not idx.isValid():
                    return
                m = QMenu(self)
                a = m.addAction(headers[idx.column()] + " …")
                selected = m.exec(self.viewport().mapToGlobal(p))
                m.deleteLater()
                if selected == a:
                    trigger(idx)

            self.customContextMenuRequested.connect(menu)
        if freeze:
            f = self.frozen = QTableView(self)
            f.setModel(self.model())
            f.setSelectionModel(self.selectionModel())
            f.setSelectionBehavior(self.selectionBehavior())
            f.setSelectionMode(self.selectionMode())
            f.setFocusPolicy(Qt.NoFocus)
            f.verticalHeader().hide()
            f.verticalHeader().setDefaultSectionSize(self.verticalHeader().defaultSectionSize())
            f.setShowGrid(False)
            f.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            f.horizontalHeader().setSortIndicator(-1, Qt.AscendingOrder)
            f.setSortingEnabled(True)
            for j in range(1, len(headers)):
                f.hideColumn(j)
            for orient in ("Horizontal", "Vertical"):
                getattr(f, "set" + orient + "ScrollBarPolicy")(Qt.ScrollBarAlwaysOff)
            f.verticalScrollBar().valueChanged.connect(self.verticalScrollBar().setValue)
            self.verticalScrollBar().valueChanged.connect(f.verticalScrollBar().setValue)
            self.horizontalHeader().sectionResized.connect(self.place)
            f.horizontalHeader().sectionResized.connect(
                lambda i, _, w: self.setColumnWidth(0, w) if i == 0 and w else None
            )
            if action:
                f.clicked.connect(trigger)
            self.place()
            f.show()

    def place(self, *_):
        if getattr(self, "frozen", None):
            self.frozen.horizontalHeader().setFixedHeight(self.horizontalHeader().height())
            self.frozen.setColumnWidth(0, self.columnWidth(0))
            self.frozen.setGeometry(
                0,
                0,
                self.columnWidth(0) + 2,
                self.viewport().height() + self.horizontalHeader().height() + 2,
            )

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.place()

    def selected(self):
        return [self.model().order[i.row()] for i in self.selectionModel().selectedRows()]


class Ring(QPushButton):
    def __init__(self, value, callback):
        super().__init__()
        self.value = value
        self.setMinimumSize(145, 145)
        self.setStyleSheet("border:0;background:transparent;min-height:145px;min-width:145px;padding:0")
        self.clicked.connect(callback)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0, 0, 122, 122)
        r.moveCenter(QRectF(self.rect()).center())
        for n, c in [(100, "#30494a" if DARK else "#e7efed"), (self.value or 0, "#27a482")]:
            p.setPen(QPen(QColor(c), 14, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(r, 1440, -int(n * 57.6))
        p.setPen(self.palette().windowText().color())
        font = p.font()
        font.setPixelSize(28)
        font.setBold(True)
        p.setFont(font)
        p.drawText(self.rect(), Qt.AlignCenter, "—" if self.value is None else f"{self.value}%")
        p.end()
