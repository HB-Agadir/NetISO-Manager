"""Look of the window: colours, type and spacing, SVG icons recoloured on the fly, switch, shelf of covers, lines
and cards. The moving background and the glass panels are in netiso_scene.

Spacing goes by steps of 4: MARGIN around a page, GAP between panels, PAD inside a panel, 12 between controls, 8 between
the lines of a list. Type sizes: 9.5 details, 11 text, 14 panel titles, 18 the name, 24 big numbers.
"""

import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import shiboken6

from PySide6.QtCore import (QByteArray, QElapsedTimer, QPoint, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation,
                            Signal)
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient, QTransform)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel, QListWidget, QProgressBar, QPushButton,
                               QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from netiso_scene import GREEN, Panel, ToolButton, paint_glass, room_of, windows_animations

APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.join(APP_DIR, "ui")
XBOX = "#107c10"    # filled buttons, the Xbox green
ORANGE = "#f5a623"
RED = "#ff7a70"      # readable as small text on the dark glass
BLUE = "#5ab4ff"
MARGIN, GAP, PAD = 24, 16, 20
COVER = QSize(240, 336)          # covers are drawn this big; the grid shows them smaller (zoom)
COVER_BIG = QSize(440, 600)      # XboxUnity's own size: the shelf's middle cover is drawn this sharp
COVER_LAYOUT = QSize(120, 168)   # the size the cover drawings are laid out at
ICON_FONT = "Segoe Fluent Icons"
# Icon files in ui/icons: Lucide line icons (ISC licence, LICENSE-lucide.txt) under the kit's names.
G = {"folder": "folder", "add_folder": "add-folder", "pad": "gamepad", "search": "search", "sync": "sync",
     "gear": "settings", "wrench": "tools", "download": "download", "screen": "screen", "list": "list",
     "tiles": "tiles", "disc": "disc", "play": "play", "wifi": "network", "chevron": "chevron",
     "user": "user", "file": "journal", "bolt": "bolt", "power": "power", "info": "info",
     "globe": "globe", "help": "help", "heart": "heart", "destination": "destination",
     "remove": "remove", "refresh": "refresh", "fullscreen": "fullscreen",
     "fullscreen_exit": "fullscreen-exit", "zoom": "zoom", "coffee": "coffee", "star": "star", "share": "share",
     "bug": "bug", "code": "code", "drive": "hard-drive", "video": "video", "volume": "volume"}

STYLE = """
* { font-family: 'Segoe UI'; font-size: 11pt; color: #e8ede9; }
QDialog, QMessageBox, QWidget#logwindow { background: #121614; }
#dock, #dock QDialog { background: transparent; }
QToolTip { background: #1a211c; color: #e8ede9; border: 1px solid #3a463d; padding: 6px 8px; font-size: 10pt; }
QLabel:disabled { color: #6d776f; }
#brand { font-size: 18pt; font-weight: 300; }
#hero { font-size: 24pt; font-weight: 300; }
#card_title { font-size: 14pt; font-weight: 600; }
#label { color: #a3ada5; font-size: 11pt; font-weight: 600; }
#hint { color: #a3ada5; font-size: 10.5pt; }
#sub { color: #a3ada5; font-size: 9.5pt; }
#ok { color: %(green)s; font-size: 9.5pt; font-weight: 600; }
#warn { color: %(red)s; font-size: 9.5pt; font-weight: 600; }
#todo { color: %(orange)s; font-size: 9.5pt; font-weight: 600; }
#big { font-size: 24pt; font-weight: 300; }
#bigwarn { font-size: 24pt; font-weight: 300; color: %(red)s; }

QPushButton { background: rgba(255, 255, 255, 20); border: 1px solid rgba(255, 255, 255, 34); border-radius: 10px;
              padding: 8px 16px; min-height: 20px; qproperty-iconSize: 18px 18px; }
QPushButton:hover { background: rgba(255, 255, 255, 38); border-color: rgba(255, 255, 255, 60); }
QPushButton:pressed { background: rgba(255, 255, 255, 12); }
QPushButton:focus { border-color: #c4f5b6; }
QPushButton:disabled { color: #6d776f; background: rgba(255, 255, 255, 8); border-color: rgba(255, 255, 255, 14); }
#sync, #play { background: %(xbox)s; border: 1px solid #2c9a2c; color: white; font-weight: 600; padding: 8px 24px; }
#sync:hover, #play:hover { background: #158a15; border-color: #56c656; }
#sync:pressed, #play:pressed { background: #0c640c; }
#sync:focus, #play:focus { border-color: white; }
#sync:disabled, #play:disabled { background: #22301f; border-color: #22301f; color: #8b958d; }
#view { padding: 6px 12px; border-radius: 17px; }
#small { font-size: 10pt; padding: 4px 12px; border-radius: 8px; }
#smallgo { font-size: 10pt; padding: 4px 12px; border-radius: 8px; background: %(xbox)s; border-color: #2c9a2c; color: white; }
#smallgo:hover { background: #158a15; }
#pivot { background: transparent; border: 1px solid transparent; border-radius: 17px; padding: 2px 22px; min-height: 28px; font-size: 12pt;
         color: #b4beb6; }
#pivot:hover { color: white; }
#pivot:checked { background: %(xbox)s; border-color: #2c9a2c; color: white; }
#pivot:focus { border-color: #c4f5b6; }
#segbtn { background: transparent; border: 1px solid transparent; border-radius: 14px; padding: 2px 14px; min-height: 22px; font-size: 10.5pt;
          color: #a3ada5; }
#segbtn:hover { color: white; }
#segbtn:checked { background: rgba(255, 255, 255, 40); color: white; }
#segbtn:focus { border-color: #c4f5b6; }
#chip { background: transparent; border: 1px solid transparent; padding: 3px 8px; color: #b4beb6; font-size: 10.5pt; }
#chip:hover { color: white; background: rgba(255, 255, 255, 20); }
#chip:focus { border-color: #c4f5b6; }
#tool { padding: 0; min-height: 84px; }
#tool QLabel { font-size: 10pt; }

#line { background: rgba(255, 255, 255, 12); border: 1px solid rgba(255, 255, 255, 20); border-radius: 12px; }
#line[free="true"] { background: transparent; border: 1px dashed rgba(255, 255, 255, 56); }
#key { background: rgba(255, 255, 255, 26); border-radius: 8px; font-weight: 600; font-size: 10.5pt; }
#key[hub="true"] { background: %(xbox)s; color: white; }
#row { background: transparent; border: 1px solid transparent; border-radius: 10px; text-align: left; padding: 0; min-height: 42px; }
#row:hover { background: rgba(255, 255, 255, 18); }
#row:checked { background: rgba(16, 124, 16, 90); border-color: rgba(94, 200, 70, 130); }
#row:focus { border-color: #c4f5b6; }
#section { background: rgba(255, 255, 255, 14); border: 1px solid rgba(255, 255, 255, 24); border-radius: 10px; padding: 0; min-height: 40px; }
#section:hover { background: rgba(255, 255, 255, 26); }
QProgressBar#meter, QProgressBar#meterwarn { background: rgba(255, 255, 255, 30); border: none; border-radius: 3px; max-height: 6px; }
QProgressBar#meter::chunk { background: %(green)s; border-radius: 3px; }
QProgressBar#meterwarn::chunk { background: %(red)s; border-radius: 3px; }

QLineEdit { background: rgba(0, 0, 0, 70); border: 1px solid rgba(255, 255, 255, 40); border-radius: 10px;
            padding: 8px 12px; min-height: 20px; }
QLineEdit#search { border-radius: 17px; padding: 6px 12px; }
QLineEdit:focus { border-color: %(green)s; }
QComboBox { background: #1b221d; border: 1px solid rgba(255, 255, 255, 40); border-radius: 8px; padding: 6px 12px;
            font-size: 10pt; min-width: 150px; }
QHeaderView::section:vertical { padding: 0 10px; }
QComboBox:focus { border-color: %(green)s; }
QComboBox QAbstractItemView { background: #1b221d; selection-background-color: #1d4a1d; }
QListWidget { background: transparent; border: 1px solid transparent; border-radius: 10px; outline: none; }
QListWidget:focus { border-color: rgba(196, 245, 182, 90); }
QListWidget::item { padding: 8px; border-radius: 8px; }
QListWidget::item:hover { background: rgba(255, 255, 255, 14); }
QListWidget::item:selected { background: rgba(16, 124, 16, 150); border: 1px solid %(green)s; color: white; }
QTableWidget { background: rgba(10, 14, 11, 150); border: 1px solid rgba(255, 255, 255, 26); border-radius: 14px; outline: none; }
QTableWidget::item { padding-left: 10px; border-bottom: 1px solid rgba(255, 255, 255, 14); }
QTableWidget::item:selected { background: rgba(16, 124, 16, 170); color: white; }
QTableCornerButton::section { background: transparent; border: none; }
QHeaderView { background: transparent; }
QHeaderView::section { background: rgba(255, 255, 255, 12); border: none; border-bottom: 1px solid rgba(255, 255, 255, 22);
                       padding: 10px; color: #b4beb6; font-size: 10.5pt; }
#journal, #choices { background: rgba(0, 0, 0, 80); border: 1px solid rgba(255, 255, 255, 22); border-radius: 10px; font-size: 10.5pt; }
QPlainTextEdit, QTextBrowser { background: rgba(0, 0, 0, 80); border: 1px solid rgba(255, 255, 255, 22); border-radius: 10px;
                               padding: 8px; font-size: 10pt; color: #c7d0c9; }
QScrollArea, #transparent { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0 0 0 4px; }
QScrollBar::handle:vertical { background: rgba(255, 255, 255, 50); border-radius: 3px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: rgba(255, 255, 255, 100); }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QMenu { background: #1b221d; border: 1px solid rgba(255, 255, 255, 40); border-radius: 10px; padding: 6px; }
QMenu::item { padding: 8px 20px; border-radius: 6px; }
QMenu::item:selected { background: %(xbox)s; }
QMenu::separator { height: 1px; background: rgba(255, 255, 255, 26); margin: 6px 8px; }
QSlider::groove:horizontal { height: 4px; background: rgba(255, 255, 255, 40); border-radius: 2px; }
QSlider::sub-page:horizontal { background: %(green)s; border-radius: 2px; }
QSlider::handle:horizontal { width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; background: white; }
QCheckBox::indicator { width: 18px; height: 18px; border: 1px solid #8b958d; border-radius: 4px; background: #1b221d; }
QCheckBox::indicator:hover { border-color: %(green)s; }
QCheckBox::indicator:checked { background: %(xbox)s; border-color: %(green)s; image: url(%(check)s); }
""" % {"green": GREEN, "xbox": XBOX, "red": RED, "orange": ORANGE, "check": os.path.join(KIT, "icons", "check.svg").replace("\\", "/")}


def picture(name, color="#edf1f2", size=20):
    """An icon as a pixmap: the kit's SVG drawn in `color` (its strokes use
    currentColor), or a Windows icon-font character when the kit has none."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    path = os.path.join(KIT, "icons", name + ".svg")
    if len(name) > 1 and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            QSvgRenderer(QByteArray(f.read().replace("currentColor", color).encode())).render(painter)
    else:
        painter.setPen(QColor(color))
        painter.setFont(QFont(ICON_FONT, int(size * 0.62)))
        painter.drawText(pixmap.rect(), Qt.AlignCenter, name)
    painter.end()
    return pixmap


def icon(name, color="#edf1f2", size=20):
    return QIcon(picture(name, color, size))


def glyph(name, kind="glyph", down=False):
    """An icon in a label: green for titles and tools, grey for rows, small for chevrons."""
    color, size = {"glyph": (GREEN, 22), "row": ("#d6dcd8", 20),
                   "chevron": ("#a3adb0", 16)}[kind]
    pixmap = picture(name, color, size)
    if down:
        pixmap = pixmap.transformed(QTransform().rotate(90))
    label = QLabel()
    label.setPixmap(pixmap)
    return label


class Toggle(QAbstractButton):
    """On/off switch; the knob slides, and carries a tick when on, so the state does not rest on colour alone."""

    def __init__(self, text="", checked=False):
        super().__init__(checkable=True, checked=checked, text=text)
        self.setCursor(Qt.PointingHandCursor)
        self.place = float(checked)          # the knob, from 0 (off) to 1 (on)
        self.slide = QVariantAnimation(self, duration=140)
        self.slide.valueChanged.connect(self._moved)
        self.toggled.connect(self._go)

    def _go(self, on):
        self.slide.stop()
        if not self.isVisible():
            self._moved(float(on))
            return
        self.slide.setStartValue(self.place)
        self.slide.setEndValue(float(on))
        self.slide.start()

    def _moved(self, place):
        self.place = place
        self.update()

    def sizeHint(self):
        return QSize(48 + (self.fontMetrics().horizontalAdvance(self.text()) + 12 if self.text() else 0), 28)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rtl = self.layoutDirection() == Qt.RightToLeft
        track = QRectF(self.width() - 47 if rtl else 1, (self.height() - 26) / 2, 46, 26)
        if not self.isEnabled():
            p.setOpacity(0.45)
        off, on = QColor("#3a433d"), QColor(XBOX)
        p.setBrush(QColor(*(int(a + (b - a) * self.place) for a, b in
                            zip(off.getRgb()[:3], on.getRgb()[:3]))))
        p.setPen(QPen(QColor("#c4f5b6" if self.hasFocus() else GREEN if self.isChecked() else "#7d877f"),
                      2 if self.hasFocus() else 1))
        p.drawRoundedRect(track, 13, 13)
        knob = QRectF(track.left() + 4 + self.place * (track.width() - 26), track.top() + 4, 18, 18)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("white"))
        p.drawEllipse(knob)
        if self.isChecked():
            p.setPen(QPen(QColor(XBOX), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            x, y = knob.center().x(), knob.center().y()
            p.drawPolyline([QPointF(x - 3.6, y + 0.2), QPointF(x - 1.0, y + 2.8), QPointF(x + 3.8, y - 2.6)])
        if self.text():
            p.setPen(QColor("#e8ede9"))
            area = QRectF(0, 0, self.width() - 58, self.height()) if rtl else QRectF(58, 0, self.width() - 58, self.height())
            p.drawText(area, Qt.AlignVCenter | (Qt.AlignRight if rtl else Qt.AlignLeft), self.text())


class Elided(QLabel):
    """A label on one line that shortens with "..." when there is no room, the full text on hover."""

    def __init__(self, text="", objectName=""):
        super().__init__(text, objectName=objectName)
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def minimumSizeHint(self):
        return QSize(40, super().minimumSizeHint().height())

    def paintEvent(self, _event):
        shown = self.fontMetrics().elidedText(self.text(), Qt.ElideRight, self.width())
        self.setToolTip(self.text() if shown != self.text() else "")
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        p.setFont(self.font())
        p.drawText(self.rect(), Qt.AlignVCenter | (Qt.AlignRight if self.layoutDirection() == Qt.RightToLeft
                                                   else Qt.AlignLeft), shown)


class Picture(QWidget):
    """A picture that takes the width it is given and keeps its shape, with round corners; or a line of text."""

    def __init__(self, shape=9 / 16):
        super().__init__()
        self.shape, self.pixmap, self.scaled, self.text = shape, QPixmap(), QPixmap(), ""
        policy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.setMinimumSize(320, 180)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return int(width * self.shape)

    def sizeHint(self):
        return QSize(640, int(640 * self.shape))

    def show_picture(self, pixmap, text=""):
        self.pixmap, self.scaled, self.text = pixmap, QPixmap(), text
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        size = QSize(1600, int(1600 * self.shape)).scaled(self.size(), Qt.KeepAspectRatio)
        box = QRectF((self.width() - size.width()) / 2, 0, size.width(), size.height())
        path = QPainterPath()
        path.addRoundedRect(box, 12, 12)
        p.fillPath(path, QColor(0, 0, 0, 130))
        if self.pixmap.isNull():
            p.setPen(QColor("#a3ada5"))
            p.drawText(box.adjusted(24, 24, -24, -24), Qt.AlignCenter | Qt.TextWordWrap, self.text)
        else:
            ratio = self.devicePixelRatioF()
            if self.scaled.size() != size * ratio:
                self.scaled = self.pixmap.scaled(size * ratio, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            p.setClipPath(path)
            p.drawPixmap(box, self.scaled, QRectF(self.scaled.rect()))
            p.setClipping(False)
        p.setPen(QColor(255, 255, 255, 46))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)


class CoverGrid(QListWidget):
    """The games as covers. Cells widen so the columns fill the whole width (no empty
    strip on the right), the view scrolls by pixels rather than by rows, and the
    covers can be made bigger or smaller (Ctrl + wheel, or set_cover_width)."""

    MIN_WIDTH, MAX_WIDTH = 90, COVER.width()

    def __init__(self, cover_width=120, on_zoom=None):
        super().__init__()
        self.on_zoom = on_zoom
        self.setViewMode(QListWidget.IconMode)
        self.setResizeMode(QListWidget.Adjust)
        self.setMovement(QListWidget.Static)
        self.setWordWrap(True)
        self.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.verticalScrollBar().setSingleStep(24)
        self.set_cover_width(cover_width)

    def set_cover_width(self, width):
        self.cover = QSize(width, round(width * COVER.height() / COVER.width()))
        self.setIconSize(self.cover)
        self._fit()

    def _fit(self):
        width = self.viewport().width() - 2
        columns = max(1, width // (self.cover.width() + 22))
        self.setGridSize(QSize(width // columns, self.cover.height() + 60))   # two lines of title

    def resizeEvent(self, event):
        self._fit()
        super().resizeEvent(event)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            step = 10 if event.angleDelta().y() > 0 else -10
            width = max(self.MIN_WIDTH, min(self.MAX_WIDTH, self.cover.width() + step))
            self.set_cover_width(width)
            if self.on_zoom:
                self.on_zoom(width)
            return
        super().wheelEvent(event)


def _pose_arc(d, near, u):
    return 0.78 * near + 0.42 * (d - near), 0, 1 / (1 + 0.28 * u), -48 * near, 0, 1 - 0.2 * u, 0.17 * u, -u


def _pose_row(d, near, u):
    scale = 1 - 0.24 * min(1, u)
    return near + 0.84 * (d - near), (1 - scale) / 2, scale, 0, 0, 5 - u, 0.32 * min(1, u) + 0.05 * u, -u


def _pose_wheel(d, near, u):
    turn = math.radians(17 * d)
    return 3.64 * math.sin(turn), 2.6 * (1 - math.cos(turn)), 1 - 0.2 * min(1, u), 0, 17 * d, 5 - u, 0.17 * u, -u


def _pose_orbit(d, near, u):
    turn = math.radians(36 * d)
    depth = math.cos(turn)
    return (2.0 * math.sin(turn), -0.10 * (1 - depth), 0.68 + 0.32 * depth, 0, 0, 5 - u, 0.34 * (1 - depth), depth)


def _pose_cards(d, near, u):
    if d >= 0:                                     # the pack, under the chosen card
        return 0.21 * d, -0.025 * d, 1 - 0.06 * d, 0, 3 * d, 4.5 - d, 0.14 * d, -d
    more = u - min(1, u)                           # played: thrown on the pile at the left, the last one on top
    return -1.35 * min(1, u) - 0.10 * more, 0.05 * min(1, u), 1 - 0.18 * min(1, u), 0, -11 * min(1, u) + 5 * more, \
        4 - u, 0.30 * min(1, u) + 0.12 * more, u if u < 1 else 2 - u


def _pose_wave(d, near, u):
    return (near + 0.80 * (d - near), 0.13 * (1 - math.cos(1.5 * d)), 1 - 0.28 * min(1, u), 0, 8 * math.sin(1.5 * d),
            5 - u, 0.22 * min(1, u) + 0.05 * u, -u)


# How the shelf arranges the covers. For the cover d places from the middle (near: d held to -1..1, u: its distance):
# (x in cover widths, y in cover heights, scale, turn, tilt, opacity, darkness, order: the highest is in front).
# The turn must stay the same from one place on: those covers are drawn from a picture made once (see _turned).
SHELF_STYLES = {"arc": _pose_arc, "row": _pose_row, "wheel": _pose_wheel, "orbit": _pose_orbit, "cards": _pose_cards,
                "wave": _pose_wave}
STANDING = ("arc", "row", "orbit")       # on the floor, so with a reflection


class CoverCarousel(QWidget):
    """The games as a shelf: the chosen cover big in the middle, the others arranged by the style
    (SHELF_STYLES). It draws the items of a CoverGrid, so the covers, the
    search filter and the chosen game stay the grid's; picking here sets the grid's current row."""

    menu_requested = Signal(int, QPoint)   # row, global position

    def __init__(self, source):
        super().__init__()
        self.source = source
        self.pos = self.target = self.speed = 0.0   # position along the visible covers, where it heads, its speed
        self.style_name = "arc"
        self.wheel = 0                       # wheel delta not turned into a step yet (touchpads send small ones)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumHeight(260)
        self.big, self.sharp = None, {}   # big(title_id, disc) -> QPixmap or None, set by the window
        self.dressed = {}                 # pixmap cacheKey -> (rounded cover, its reflection), built once, not every frame
        self.turned = {}                  # (cacheKey, side, height) -> side cover already turned, see _turned
        # a spring follows the target: a new step while moving keeps the speed, so holding an arrow glides instead of stuttering
        self.tick = QTimer(self, interval=15, timerType=Qt.PreciseTimer)
        self.tick.timeout.connect(self._glide)
        self.clock = QElapsedTimer()
        self.still = self.still_key = None    # the shelf at rest, drawn once: the background moves behind it 12 times a second
        # bound methods, not lambdas: Qt drops them when this widget is deleted (the window is rebuilt on a language change)
        source.selectionModel().currentRowChanged.connect(self._follow)
        model = source.model()
        for signal in (model.dataChanged, model.rowsInserted, model.rowsRemoved, model.modelReset):
            signal.connect(self._reset)

    def _follow(self, *_):
        self.sync()

    def _reset(self, *_):
        self.sharp.clear()          # a cover may have changed
        self.dressed.clear()
        self.turned.clear()
        self.sync(animate=False)

    def _pixmap(self, item):
        """The sharp cover when big() gives one (kept for the few covers on screen), else the grid's."""
        key = item.data(Qt.UserRole)
        if self.big and key is not None:
            if key not in self.sharp:
                if len(self.sharp) > 40:
                    self.sharp.clear()
                self.sharp[key] = self.big(*key)
            if self.sharp[key] is not None:
                return self.sharp[key]
        return item.icon().pixmap(COVER)

    def _visible(self):
        if not shiboken6.isValid(self.source):   # the model still talks while the grid is being deleted
            return []
        return [r for r in range(self.source.count()) if not self.source.item(r).isHidden()]

    def _redraw(self):
        self.still = None
        self.update()

    def _glide(self):
        """One frame of a critically damped spring towards the target (no overshoot, settles in about 0.4 s)."""
        dt = min(0.05, self.clock.restart() / 1000)
        stiff = 18.0
        away, fade = self.pos - self.target, math.exp(-stiff * dt)
        push = (self.speed + stiff * away) * dt
        self.speed = (self.speed - stiff * push) * fade
        self.pos = self.target + (away + push) * fade
        if abs(self.pos - self.target) < 0.002 and abs(self.speed) < 0.02:
            self.pos, self.speed = self.target, 0.0
            self.tick.stop()
        self._redraw()

    def sync(self, animate=True):
        """Follows the grid's current row (call it after the filter changes too)."""
        rows = self._visible()
        if not rows:
            self._redraw()
            return
        current = self.source.currentRow()
        self.target = float(min(range(len(rows)), key=lambda i: abs(rows[i] - current)))
        if not (animate and self.isVisible()):
            self.pos, self.speed = self.target, 0.0
            self.tick.stop()
            self._redraw()
            return
        if abs(self.target - self.pos) > 8:      # a long jump (Home, End, search) slides in over the last few covers only
            self.pos = self.target - math.copysign(8, self.target - self.pos)
        if not self.tick.isActive():
            self.clock.start()
            self.tick.start()

    def step(self, delta):
        rows = self._visible()
        if rows:
            index = max(0, min(len(rows) - 1, round(self.target) + delta))
            self.source.setCurrentRow(rows[index])

    def _cover_height(self):
        return max(120.0, min(self.height() * 0.68, self.width() * 0.26 * COVER.height() / COVER.width()))

    def set_style(self, name):
        """One of SHELF_STYLES; the covers then slide in, to show how it moves."""
        self.style_name = name if name in SHELF_STYLES else "arc"
        self.turned.clear()
        if self.isVisible() and windows_animations():
            self.pos = self.target + (3 if self.target < 3 else -3)
            self.speed = 0.0
            self.clock.start()
            self.tick.start()
        self._redraw()

    def _layout(self, d):
        """Centre of the cover d places from the middle, then the rest of its pose (see SHELF_STYLES)."""
        h = self._cover_height()
        x, y, scale, turn, tilt, opacity, dark, order = SHELF_STYLES[self.style_name](d, max(-1.0, min(1.0, d)), abs(d))
        return (self.width() / 2 + x * h * COVER.width() / COVER.height(), (self.height() - h) * 0.32 + h / 2 + y * h,
                scale, turn, tilt, max(0.0, min(1.0, opacity)), max(0.0, min(0.7, dark)), order)

    def _poses(self, rows):
        """(index, pose) of the covers to show, the furthest back first."""
        centre = round(self.pos)
        poses = [(i, self._layout(i - self.pos)) for i in range(max(0, centre - 6), min(len(rows), centre + 7))]
        return sorted((pose for pose in poses if pose[1][5] > 0), key=lambda pose: pose[1][7])

    def paintEvent(self, _event):
        p = QPainter(self)
        if self.tick.isActive():
            self._draw(p)
            return
        room = room_of(self)
        key = (self.size(), self.devicePixelRatioF(), room.frost().cacheKey() if room else 0)
        if self.still is None or self.still_key != key:
            self.still_key = key
            self.still = QPixmap(self.size() * self.devicePixelRatioF())
            self.still.setDevicePixelRatio(self.devicePixelRatioF())
            self.still.fill(Qt.transparent)
            q = QPainter(self.still)
            q.setFont(self.font())
            self._draw(q)
            q.end()
        p.drawPixmap(0, 0, self.still)

    def _draw(self, p):
        p.setLayoutDirection(Qt.LeftToRight)       # the arrows point to real sides, in Arabic too
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rows = self._visible()
        if not rows:
            return
        h = self._cover_height()
        w = h * COVER.width() / COVER.height()
        top = (self.height() - h) * 0.32
        floor = QRadialGradient(QPointF(self.width() / 2, top + h * 1.04), w * 1.6)
        floor.setColorAt(0, QColor(79, 195, 58, 46))
        floor.setColorAt(1, QColor(79, 195, 58, 0))
        p.fillRect(self.rect(), floor)
        centre = round(self.pos)
        reflect = self.style_name in STANDING
        beside = max(self._layout(1)[2], self._layout(-1)[2])     # the size of the nearest side covers
        for i, (x, y, scale, angle, tilt, opacity, dim, _order) in self._poses(rows):
            if not -w < x < self.width() + w:
                continue
            item = self.source.item(rows[i])
            pixmap, mirror = self._dress(self._pixmap(item))
            if abs(i - self.pos) >= 1:                 # a side cover: its turn never changes, only a plain scale
                sprite, shade, corner = self._turned(pixmap, mirror if reflect else None, angle, w * beside, h * beside)
                p.save()
                p.translate(x, y)
                p.rotate(tilt)
                p.scale(scale / beside, scale / beside)
                p.setOpacity(opacity)
                p.drawPixmap(corner, sprite)
                if dim > 0.01:
                    p.setOpacity(opacity * dim)
                    p.drawPixmap(corner, shade)
                p.restore()
                continue
            cw, ch = w * scale, h * scale
            turn = QTransform().translate(x, y).rotate(tilt).rotate(angle, Qt.YAxis).translate(-cw / 2, -ch / 2)
            p.save()
            p.setTransform(turn)
            p.setOpacity(opacity)
            target = QRectF(0, 0, cw, ch)
            p.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
            if dim > 0.01:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, int(255 * dim)))
                p.setRenderHint(QPainter.Antialiasing, False)   # 4x faster under the turn; the cover's own edge stays smooth
                p.drawRoundedRect(target, 9, 9)
                p.setRenderHint(QPainter.Antialiasing)
            if reflect:                               # on the floor, fading out
                p.setOpacity(opacity * 0.22)
                p.drawPixmap(QRectF(0, ch + 4, cw, ch * 0.35), mirror, QRectF(mirror.rect()))
            glow = 1 - 2.5 * abs(i - self.pos)        # the green frame fades in as the cover reaches the middle
            if glow > 0:
                p.setOpacity(glow)
                p.setBrush(Qt.NoBrush)
                for width, alpha in ((10, 34), (4, 90), (2, 255)):
                    p.setPen(QPen(QColor(79, 195, 58, alpha), width))
                    p.drawRoundedRect(target.adjusted(-1, -1, 1, 1), 10, 10)
            p.restore()
        item = self.source.item(rows[max(0, min(len(rows) - 1, centre))])
        swap = max(0.0, 1 - 2 * abs(self.pos - centre))   # the name fades out and the next fades in halfway
        # the name in a glass pill, with the previous / next arrows (clickable, see mousePressEvent)
        title = QFont(self.font())
        title.setPointSizeF(title.pointSizeF() * 1.3)
        name = " ".join(item.text().split())
        pill_w = min(self.width() - 40, max(380.0, p.fontMetrics().horizontalAdvance(name) * 1.4 + 200))
        below = min(top + h + h * 0.30, self.height() - 52)
        pill = QRectF((self.width() - pill_w) / 2, below, pill_w, 44)
        room = room_of(self)
        paint_glass(p, pill, 22, room, self.mapTo(room, QPoint(0, 0)) if room else None)
        self.arrows = (QRectF(pill.left() + 5, pill.top() + 5, 34, 34), QRectF(pill.right() - 39, pill.top() + 5, 34, 34))
        p.setBrush(QColor(255, 255, 255, 16))
        p.setPen(Qt.NoPen)
        for box in self.arrows:
            p.drawEllipse(box)
        p.setPen(QColor("#e8ede9"))
        p.drawText(self.arrows[0], Qt.AlignCenter, "\u2039")
        p.drawText(self.arrows[1], Qt.AlignCenter, "\u203a")
        count = "%d / %d" % (centre + 1, len(rows))
        p.setPen(QColor("#a3ada5"))
        p.drawText(pill.adjusted(0, 0, -50, 0), Qt.AlignRight | Qt.AlignVCenter, count)
        p.setFont(title)
        p.setPen(QColor("#e8ede9"))
        p.setOpacity(0.25 + 0.75 * swap)
        p.drawText(pill.adjusted(50, 0, -50 - p.fontMetrics().horizontalAdvance(count) - 30, 0), Qt.AlignCenter,
                   p.fontMetrics().elidedText(name, Qt.ElideRight, int(pill_w - 200)))

    def _turned(self, pixmap, mirror, angle, cw, ch):
        """A side cover drawn once in its pose one place from the middle (turned, with its reflection), and a black
        copy of it for the dimming. Further covers only scale it, which is far cheaper than the 3D turn every frame."""
        key = (pixmap.cacheKey(), angle, int(ch))
        if key not in self.turned:
            if len(self.turned) > 60:
                self.turned.clear()
            turn = QTransform().rotate(angle, Qt.YAxis).translate(-cw / 2, -ch / 2)
            box = turn.mapRect(QRectF(0, 0, cw, ch * 1.35 + 4)).toAlignedRect()
            ratio = self.devicePixelRatioF()
            sprite = QPixmap(box.size() * ratio)
            sprite.setDevicePixelRatio(ratio)
            sprite.fill(Qt.transparent)
            p = QPainter(sprite)
            p.setRenderHint(QPainter.Antialiasing)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.setTransform(turn * QTransform.fromTranslate(-box.x(), -box.y()))
            p.drawPixmap(QRectF(0, 0, cw, ch), pixmap, QRectF(pixmap.rect()))
            if mirror:
                p.setOpacity(0.22)
                p.drawPixmap(QRectF(0, ch + 4, cw, ch * 0.35), mirror, QRectF(mirror.rect()))
            p.end()
            shade = QPixmap(sprite.size())
            shade.setDevicePixelRatio(ratio)
            shade.fill(Qt.transparent)
            p = QPainter(shade)
            p.drawPixmap(0, 0, sprite)
            p.setCompositionMode(QPainter.CompositionMode_SourceIn)
            p.fillRect(QRectF(0, 0, box.width(), box.height()), Qt.black)
            p.end()
            self.turned[key] = (sprite, shade, QPointF(box.topLeft()))
        return self.turned[key]

    def _dress(self, pixmap):
        """The cover with round corners and its reflection (the bottom 35 % upside down, fading out), made once per cover."""
        key = pixmap.cacheKey()
        if key not in self.dressed:
            if len(self.dressed) > 60:
                self.dressed.clear()
            rounded = QPixmap(pixmap.size())
            rounded.fill(Qt.transparent)
            p = QPainter(rounded)
            p.setRenderHint(QPainter.Antialiasing)
            corner = pixmap.width() * 0.03
            path = QPainterPath()
            path.addRoundedRect(QRectF(rounded.rect()), corner, corner)
            p.setClipPath(path)
            p.drawPixmap(0, 0, pixmap)
            p.end()
            part = int(pixmap.height() * 0.35)
            mirror = rounded.copy(0, pixmap.height() - part, pixmap.width(), part).transformed(QTransform().scale(1, -1))
            p = QPainter(mirror)
            p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            gradient = QLinearGradient(0, 0, 0, part)
            gradient.setColorAt(0, QColor(0, 0, 0, 255))
            gradient.setColorAt(1, QColor(0, 0, 0, 0))
            p.fillRect(mirror.rect(), gradient)
            p.end()
            self.dressed[key] = (rounded, mirror)
        return self.dressed[key]

    def _row_at(self, point):
        """The visible cover under a point, nearest the front first."""
        rows = self._visible()
        h = self._cover_height()
        w = h * COVER.width() / COVER.height()
        for i, (x, y, scale, _turn, tilt, *_rest) in reversed(self._poses(rows)):
            at = QTransform().rotate(-tilt).map(point - QPointF(x, y))
            if abs(at.x()) < w * scale / 2 and abs(at.y()) < h * scale / 2:
                return rows[i]
        return -1

    def mousePressEvent(self, event):
        for delta, box in zip((-1, 1), getattr(self, "arrows", ())):
            if box.contains(event.position()):
                self.step(delta)
                return
        row = self._row_at(event.position())
        if row >= 0:
            self.source.setCurrentRow(row)
        self.setFocus()

    def contextMenuEvent(self, event):
        row = self._row_at(QPointF(event.pos()))
        if row >= 0:
            self.source.setCurrentRow(row)
            self.menu_requested.emit(row, event.globalPos())

    def wheelEvent(self, event):
        delta = event.angleDelta()
        self.wheel += delta.y() or delta.x()
        while abs(self.wheel) >= 120:            # one notch of a mouse wheel, or a full swipe on a touchpad
            self.step(-1 if self.wheel > 0 else 1)
            self.wheel -= math.copysign(120, self.wheel)

    def keyPressEvent(self, event):
        moves = {Qt.Key_Left: -1, Qt.Key_Right: 1, Qt.Key_PageUp: -5, Qt.Key_PageDown: 5,
                 Qt.Key_Home: -10 ** 6, Qt.Key_End: 10 ** 6}
        if event.key() in moves:
            self.step(moves[event.key()])
        else:
            super().keyPressEvent(event)

    def showEvent(self, event):
        self.sync(animate=False)
        super().showEvent(event)


class StatusRing(QWidget):
    """The console's ring of light: four quarters, one per link (server, plugin, FTP, xbdm).
    Lit green when the link answers, dark when it does not, dim when not known yet."""

    def __init__(self, size=40):
        super().__init__()
        self.states = [None] * 4
        self.setFixedSize(size, size)

    def set_states(self, states):
        self.states = list(states)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        box = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        for quarter, state in enumerate(self.states):
            colour = {True: QColor(GREEN), False: QColor("#5a2a26"), None: QColor("#2b332e")}[state]
            p.setPen(QPen(colour, 4.5, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(box, (90 - quarter * 90 - 6) * 16, -78 * 16)   # clockwise from the top, a gap between quarters
        p.setPen(QPen(QColor("#2b332e"), 1))
        p.setBrush(QColor("#1a201c"))
        p.drawEllipse(box.adjusted(9, 9, -9, -9))


def seg(labels, checked=0):
    """A segmented choice in a glass pill: returns (frame, [buttons])."""
    frame = Panel(17)
    line = QHBoxLayout(frame)
    line.setContentsMargins(3, 3, 3, 3)
    line.setSpacing(2)
    buttons = []
    for index, label in enumerate(labels):
        button = QPushButton(label, objectName="segbtn", checkable=True, autoExclusive=True, checked=index == checked)
        line.addWidget(button)
        buttons.append(button)
    return frame, buttons


def start():
    """The side a line of text starts from. Said outright for the labels holding only figures or Latin names: Qt would
    send those to the left even in an Arabic window."""
    return Qt.AlignVCenter | Qt.AlignAbsolute | (Qt.AlignRight if QGuiApplication.layoutDirection() == Qt.RightToLeft
                                                 else Qt.AlignLeft)


def with_icon(button, name, color="#e8ede9"):
    """Puts an icon on a button, with room before the text (Qt draws them touching)."""
    button.setIcon(icon(name, color, 18))
    if button.text():
        button.setText("\u2002" + button.text().lstrip("\u2002"))
    return button


def item_line(key, title, sub="", end=None, free=False, hub=False):
    """A line of a list: a small badge, a title with a grey line under it, and a state or a button."""
    frame = QFrame(objectName="line")
    frame.setProperty("free", free)
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(12, 8, 12, 8)
    layout.setSpacing(12)
    if isinstance(key, QPixmap):
        badge = QLabel()
        badge.setPixmap(key.scaled(26, 36, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    elif key in G.values():
        badge = QLabel(objectName="key", alignment=Qt.AlignCenter)
        badge.setPixmap(picture(key, "#e8ede9", 16))
        badge.setFixedSize(28, 28)
    else:
        badge = QLabel(key, objectName="key", alignment=Qt.AlignCenter)
        badge.setProperty("hub", hub)
        badge.setFixedSize(28, 28)
    layout.addWidget(badge)
    texts = QVBoxLayout()
    texts.setSpacing(0)
    texts.addWidget(Elided(title))
    if sub:
        texts.addWidget(Elided(sub, objectName="sub"))
    layout.addLayout(texts, 1)
    if end is not None:
        layout.addWidget(end)
    return frame


def meter(name, big, small, used, warn=""):
    """A drive: its name, the free space in big, and a bar of the used share. warn: what to say when nearly full."""
    box = QFrame(objectName="line")
    column = QVBoxLayout(box)
    column.setContentsMargins(16, 12, 16, 16)
    column.setSpacing(4)
    head = QHBoxLayout()
    head.addWidget(QLabel(name, objectName="label", alignment=start()), 1)
    if warn:
        head.addWidget(QLabel("! " + warn, objectName="warn"))
    column.addLayout(head)
    line = QHBoxLayout()
    line.setSpacing(8)
    line.addWidget(QLabel(big, objectName="bigwarn" if warn else "big"))
    line.addWidget(QLabel(small, objectName="sub"), 1, Qt.AlignBottom)
    column.addLayout(line)
    bar = QProgressBar(objectName="meterwarn" if warn else "meter", textVisible=False, maximum=1000)
    bar.setValue(int(used * 1000))
    column.addSpacing(4)
    column.addWidget(bar)
    return box


def scrolled(widget, name=""):
    """A vertical scroll area showing the window behind it. QScrollArea.setWidget turns
    on background filling, which paints the widget white."""
    scroll = QScrollArea(objectName=name)
    scroll.setWidgetResizable(True)
    scroll.setWidget(widget)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.viewport().setAutoFillBackground(False)
    widget.setAutoFillBackground(False)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return scroll


def card(icon_name, title, extra=None):
    """A glass panel with an icon and a title; returns (panel, layout to fill)."""
    box = Panel()
    column = QVBoxLayout(box)
    column.setContentsMargins(PAD, PAD, PAD, PAD)
    column.setSpacing(12)
    head = QHBoxLayout()
    head.setSpacing(12)
    if icon_name:
        head.addWidget(glyph(icon_name))
    head.addWidget(QLabel(title, objectName="card_title"), 1)
    if extra is not None:
        head.addWidget(extra)
    column.addLayout(head)
    return box, column


def tool(icon_name, text):
    """A tool of the console page: an icon over a short name."""
    button = ToolButton(objectName="tool")
    button.setAccessibleName(text)
    column = QVBoxLayout(button)
    column.setContentsMargins(8, 10, 8, 10)
    column.setSpacing(4)
    column.addWidget(glyph(icon_name), 0, Qt.AlignHCenter)
    column.addWidget(QLabel(text, alignment=Qt.AlignCenter, wordWrap=True), 1)
    button.setMinimumWidth(90)
    button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    return button


def row(icon_name, text, end=None):
    """A line of a settings section: icon, text, and a chevron or a control. A click anywhere on the line works the
    switch at its end."""
    line = QPushButton(objectName="row")
    layout = QHBoxLayout(line)
    layout.setContentsMargins(12, 4, 12, 4)
    layout.setSpacing(12)
    layout.addWidget(glyph(icon_name, "row"))
    label = QLabel(text)
    layout.addWidget(label, 1)
    layout.addWidget(end if end is not None else glyph(G["chevron"], "chevron"))
    line.setAccessibleName(text)
    line.label = label
    if end is not None:
        end.setAccessibleName(text)
        line.setProperty("holds_control", True)      # the control takes the keyboard, not the line around it
        if isinstance(end, Toggle):
            line.clicked.connect(end.click)
    return line


def collapsible(icon_name, title, rows, opened=True):
    """A row that opens and closes the rows under it."""
    box = QWidget()
    column = QVBoxLayout(box)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(0)
    arrow = glyph(G["chevron"], "chevron", down=opened)
    head = row(icon_name, "<b>%s</b>" % title, arrow)
    head.setObjectName("section")
    column.addWidget(head)
    body = QWidget()
    inner = QVBoxLayout(body)
    inner.setContentsMargins(12, 4, 0, 0)
    inner.setSpacing(0)
    for item in rows:
        inner.addWidget(item)
    body.setVisible(opened)
    column.addWidget(body)
    head.clicked.connect(lambda: (body.setVisible(not body.isVisible()), arrow.setPixmap(
        glyph(G["chevron"], "chevron", down=body.isVisible()).pixmap())))
    return box


def scaled_cover(path, size=COVER):
    """The picture of a saved cover at that size, null when there is none. Works from any thread."""
    image = QImage(path)
    return image if image.isNull() else image.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def scaled_covers(paths):
    """The same for a whole library, on several cores: 0.15 s instead of 0.9 s for 170 games."""
    with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        return list(pool.map(scaled_cover, paths))


def saved_cover(image, disc=""):
    """A cover from scaled_cover, with the disc number on it."""
    if image.isNull():
        return None
    size = image.size()
    pixmap = QPixmap(size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.drawImage(0, 0, image)
    painter.scale(size.width() / COVER_LAYOUT.width(), size.height() / COVER_LAYOUT.height())
    if disc:
        painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
        badge = QRectF(COVER_LAYOUT.width() - 30, 3, 27, 15)   # on the green band: the bottom holds the logos
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 190))
        painter.drawRoundedRect(badge, 4, 4)
        painter.setPen(QColor("white"))
        painter.drawText(badge, Qt.AlignCenter, disc)
    painter.end()
    return QIcon(pixmap)


def front_cover(image):
    """The front of a box picture, at most 600 pixels high. A full box (back, spine and
    front side by side, wider than tall, as on CoverCentury) keeps its right part."""
    if image.width() > image.height():
        # shortcut: assumes the front is the right side at the usual 440x600 shape; crop by hand otherwise.
        width = min(image.width(), round(image.height() * 440 / 600))
        image = image.copy(image.width() - width, 0, width, image.height())
    return image.scaledToHeight(600, Qt.SmoothTransformation) if image.height() > 600 else image


def placeholder_cover(name, title_id, disc=""):
    """Cover stand-in until the real covers (XboxUnity, through Aurora) are wired in."""
    pixmap = QPixmap(COVER)
    painter = QPainter(pixmap)
    painter.scale(COVER.width() / COVER_LAYOUT.width(), COVER.height() / COVER_LAYOUT.height())
    area = QRectF(0, 0, COVER_LAYOUT.width(), COVER_LAYOUT.height())
    hue = (title_id * 37) % 360
    gradient = QLinearGradient(0, 0, 0, COVER_LAYOUT.height())
    gradient.setColorAt(0, QColor.fromHsv(hue, 120, 90))
    gradient.setColorAt(1, QColor.fromHsv(hue, 160, 30))
    painter.fillRect(area, gradient)
    painter.fillRect(0, 0, COVER_LAYOUT.width(), 20, QColor("#5ea617"))
    painter.setPen(QColor("white"))
    painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
    painter.drawText(8, 14, "XBOX 360")
    if disc:
        painter.drawText(area.adjusted(0, 3, -8, 0), Qt.AlignRight | Qt.AlignTop, disc)
    painter.setFont(QFont("Segoe UI", 10, QFont.Bold))
    painter.drawText(area.adjusted(8, 28, -8, -8), Qt.AlignCenter | Qt.TextWordWrap, name)
    painter.end()
    return QIcon(pixmap)
