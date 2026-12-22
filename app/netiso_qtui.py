"""Look of the 2.0 window: HB's UI kit (app/ui, from design/NetISO-360-UI-Kit).

Metal background with green curves, SVG icons recoloured on the fly, switch,
panels, setting rows. Icons the kit lacks come from the icon font built into
Windows (Segoe Fluent Icons): nothing to download, no brand logo.
"""

import math
import os
import sys

import shiboken6

from PySide6.QtCore import (QByteArray, QElapsedTimer, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer,
                            Signal)
from PySide6.QtGui import (QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient, QRegion, QTransform)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel, QListWidget, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.join(APP_DIR, "ui")
GREEN = "#4fc33a"   # accents and glow on the dark background
XBOX = "#107c10"    # filled buttons, the Xbox green
ORANGE = "#f5a623"
RED = "#ff5a52"
BLUE = "#5ab4ff"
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
     "fullscreen_exit": "fullscreen-exit", "zoom": "zoom"}

STYLE = """
* { font-family: 'Segoe UI'; font-size: 11pt; color: #e8ede9; }
QDialog, QMessageBox, QWidget#logwindow { background: #121614; }
#card_title { font-size: 15pt; font-weight: 400; }
#hint, #subtitle { color: #8c978f; font-size: 10.5pt; }
#subtitle { font-size: 11.5pt; }
#link { background: transparent; border: none; padding: 6px 12px; font-size: 11pt; color: #b9c2bb; }
#link:hover { color: %(green)s; }
#link::menu-indicator { subcontrol-position: right center; }
QPushButton { background: rgba(255, 255, 255, 18); border: 1px solid rgba(255, 255, 255, 28); border-radius: 10px;
              padding: 9px 16px; qproperty-iconSize: 20px 20px; }
QPushButton:hover { background: rgba(255, 255, 255, 34); }
QPushButton:pressed { background: rgba(255, 255, 255, 10); }
QPushButton:disabled { color: #5f6862; border-color: rgba(255, 255, 255, 12); }
#sync { background: %(xbox)s; border: 1px solid %(xbox)s; border-radius: 10px; color: white; font-size: 14pt;
        font-weight: 600; padding: 13px; }
#sync:hover { background: #138a13; }
#sync:disabled { background: #22301f; border-color: #22301f; color: #7d877f; }
#view { padding: 6px 14px; border-radius: 15px; }
#pill { background: rgba(255, 255, 255, 16); border: 1px solid rgba(255, 255, 255, 28); border-radius: 21px; }
#pivot { background: transparent; border: none; border-radius: 17px; padding: 7px 22px; font-size: 12.5pt; color: #8c978f; }
#pivot:hover { color: #e8ede9; }
#pivot:checked { background: %(xbox)s; color: white; }
#statusbar { background: rgba(0, 0, 0, 115); border-top: 1px solid rgba(255, 255, 255, 22); }
#brand { font-size: 17pt; font-weight: 300; }
#seg { background: rgba(255, 255, 255, 16); border: 1px solid rgba(255, 255, 255, 28); border-radius: 16px; }
#segbtn { background: transparent; border: none; border-radius: 13px; padding: 4px 14px; font-size: 10.5pt; color: #8c978f; }
#segbtn:hover { color: #e8ede9; }
#segbtn:checked { background: rgba(255, 255, 255, 34); color: #e8ede9; }
#act { padding: 9px 16px; font-size: 11pt; }
#play { background: %(xbox)s; border: 1px solid %(xbox)s; color: white; font-weight: 600; padding: 9px 24px; font-size: 11pt; }
#play:hover { background: #138a13; }
#line { background: rgba(22, 28, 24, 225); border: 1px solid rgba(255, 255, 255, 24); border-radius: 12px; }
#line[free="true"] { background: transparent; border: 1px dashed rgba(255, 255, 255, 40); }
#key { background: rgba(255, 255, 255, 22); border-radius: 8px; font-weight: 600; font-size: 10.5pt; }
#key[hub="true"] { background: %(xbox)s; color: white; }
#sub { color: #8c978f; font-size: 9.5pt; }
#ok { color: %(green)s; font-size: 9.5pt; }
#warn { color: #d9453b; font-size: 9.5pt; }
#small { font-size: 9.5pt; padding: 5px 12px; border-radius: 8px; }
#smallgo { font-size: 9.5pt; padding: 5px 12px; border-radius: 8px; background: %(xbox)s; border-color: %(xbox)s; color: white; }
#label { color: #8c978f; font-size: 10.5pt; }
#big { font-size: 24pt; font-weight: 300; }
#bigwarn { font-size: 24pt; font-weight: 300; color: #d9453b; }
#chip { background: transparent; border: none; padding: 2px 6px; color: #8c978f; font-size: 10.5pt; }
#chip:hover { color: #e8ede9; }
QProgressBar#meter { background: rgba(255, 255, 255, 26); border: none; border-radius: 3px; max-height: 6px; }
QProgressBar#meter::chunk { background: %(green)s; border-radius: 3px; }
QProgressBar#meterwarn { background: rgba(255, 255, 255, 26); border: none; border-radius: 3px; max-height: 6px; }
QProgressBar#meterwarn::chunk { background: #d9453b; border-radius: 3px; }
#view:checked { background: %(xbox)s; border-color: %(xbox)s; color: white; }
QLineEdit { background: rgba(255, 255, 255, 14); border: 1px solid rgba(255, 255, 255, 28); border-radius: 18px;
            padding: 8px 14px; font-size: 11pt; }
QLineEdit:focus { border-color: %(green)s; }
QComboBox { background: #161b18; color: #e8ede9; border: 1px solid rgba(255, 255, 255, 28); border-radius: 8px; padding: 6px 10px; font-size: 10pt; min-width: 150px; }
QComboBox QAbstractItemView { background: #161b18; color: #e8ede9; selection-background-color: #1d4a1d; }
QListWidget { background: transparent; border: none; outline: none; }
QListWidget::item { padding: 6px 8px; border-radius: 8px; }
QListWidget::item:selected { background: rgba(16, 124, 16, 150); border: 1px solid %(green)s; color: white; }
QTableWidget { background: rgba(14, 18, 16, 200); border: 1px solid rgba(255, 255, 255, 22); border-radius: 12px; outline: none; }
QTableWidget::item { padding-left: 10px; border-bottom: 1px solid rgba(255, 255, 255, 14); }
QTableWidget::item:selected { background: rgba(16, 124, 16, 170); color: white; }
QTableCornerButton::section { background: rgba(255, 255, 255, 10); border: none; }
QHeaderView::section { background: rgba(255, 255, 255, 10); border: none; border-bottom: 1px solid rgba(255, 255, 255, 22);
                       padding: 10px; color: #b9c2bb; font-size: 10.5pt; }
#row { background: transparent; border: none; border-bottom: 1px solid rgba(255, 255, 255, 16); border-radius: 0; text-align: left; }
#row:hover { background: rgba(79, 195, 58, 22); }
#section { background: rgba(255, 255, 255, 12); border: 1px solid rgba(255, 255, 255, 22); border-radius: 10px; }
#journal, #choices { background: rgba(10, 13, 11, 210); border: 1px solid rgba(255, 255, 255, 18); border-radius: 10px; font-size: 10.5pt; }
QPlainTextEdit, QTextBrowser { background: #0e1210; border: 1px solid rgba(255, 255, 255, 18); border-radius: 8px;
                               font-size: 10pt; color: #b9c2bb; }
QScrollArea, #transparent { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 10px; }
QScrollBar::handle:vertical { background: rgba(255, 255, 255, 40); border-radius: 5px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QMenu { background: #161b18; border: 1px solid rgba(255, 255, 255, 30); border-radius: 8px; }
QMenu::item { padding: 6px 18px; border-radius: 6px; }
QMenu::item:selected { background: %(xbox)s; }
QSlider::groove:horizontal { height: 4px; background: rgba(255, 255, 255, 30); border-radius: 2px; }
QSlider::sub-page:horizontal { background: %(green)s; border-radius: 2px; }
QSlider::handle:horizontal { width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; background: white; }
QCheckBox::indicator { width: 18px; height: 18px; border: 1px solid #77848a; border-radius: 4px; background: #161b18; }
QCheckBox::indicator:hover { border-color: %(green)s; }
QCheckBox::indicator:checked { background: %(xbox)s; border-color: %(green)s; image: url(%(check)s); }
""" % {"green": GREEN, "xbox": XBOX, "check": os.path.join(KIT, "icons", "check.svg").replace("\\", "/")}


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
    """An icon in a label: green for titles, grey for rows, small for chevrons."""
    color, size = {"glyph": (GREEN, 24), "title": (GREEN, 30), "row": ("#d6dcd8", 22),
                   "chevron": ("#a3adb0", 16)}[kind]
    pixmap = picture(name, color, size)
    if down:
        pixmap = pixmap.transformed(QTransform().rotate(90))
    label = QLabel()
    label.setPixmap(pixmap)
    return label


def art(name):
    """A picture HB drops into app/ui (name.png, made with an image generator), or None."""
    path = os.path.join(KIT, name + ".png")
    return QPixmap(path) if os.path.exists(path) else None


def svg_pixmap(file_name, width, height):
    """One of the kit's drawings (console link) at a given size."""
    pixmap = QPixmap(width, height)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(os.path.join(KIT, file_name)).render(painter)
    painter.end()
    return pixmap


class Background(QWidget):
    """The dark room behind the window: the chosen game's cover blurred into the
    background, and slow green waves along the bottom (set_waves(False) stops them)."""

    # (height of the band as a share of the window, amplitude, wave length, wave lengths per second, width, colour, alpha)
    WAVES = ((0.34, 34, 900, 0.03, 70, "#107c10", 26), (0.27, 24, 700, -0.045, 36, "#1e9e1e", 40),
             (0.21, 16, 560, 0.06, 16, "#4fc33a", 52))
    FPS = 12   # slow waves: 12 frames a second look smooth and cost about a tenth of one core

    def __init__(self, waves=True):
        super().__init__()
        self.mood = self.room = self.strips = None
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self, interval=1000 // self.FPS)
        self.timer.timeout.connect(self._tick)
        self.set_waves(waves)

    def set_waves(self, on):
        self.waves = on
        self.timer.start() if on else self.timer.stop()
        self.update()

    def set_cover(self, pixmap):
        """The chosen game's cover, shrunk then stretched back: a cheap, soft blur."""
        if pixmap is None or pixmap.isNull():
            self.mood = None
        else:
            small = pixmap.scaled(12, 17, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self.mood = small.scaled(240, 340, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        self.room = None
        self.update()

    def _tick(self):
        """Repaints only the gaps between the panels: repainting under them would repaint
        every widget they hold (the carousel above all) 20 times a second."""
        if not self.isVisible():
            return
        band = int(self.height() * 0.45)
        gaps = QRegion(0, self.height() - band, self.width(), band)
        for panel in self.findChildren(Panel):
            if panel.isVisible():
                gaps -= QRegion(QRect(panel.mapTo(self, QPoint(0, 0)), panel.size()).adjusted(2, 2, -2, -2))
        self.update(gaps)

    def resizeEvent(self, event):
        self.strips = self.room = None   # drawn again for the new size
        super().resizeEvent(event)

    def _strips(self):
        """Each wave drawn once into a strip one wave length wider than the window; a frame
        then only slides the strips sideways (drawing thick soft strokes each frame costs a CPU core)."""
        if getattr(self, "strips", None) is None:
            self.strips = []
            for share, amp, length, speed, width, colour, alpha in self.WAVES:
                pad = int(width * 1.2 + amp)
                strip = QPixmap(self.width() + length + 40, 2 * pad)
                strip.fill(Qt.transparent)
                p = QPainter(strip)
                p.setRenderHint(QPainter.Antialiasing)
                path = QPainterPath(QPointF(-20, pad))
                for x in range(-20, strip.width() + 20, 10):
                    path.lineTo(x, pad + amp * math.sin(x / length * 2 * math.pi))
                c = QColor(colour)
                for grow, part in ((2.2, 0.35), (1.0, 0.7), (0.06, 2.6)):   # soft halo, body, bright thread
                    c.setAlpha(min(255, int(alpha * part)))
                    p.setPen(QPen(c, max(1.2, width * grow), Qt.SolidLine, Qt.RoundCap))
                    p.drawPath(path)
                p.end()
                self.strips.append((strip, self.height() * (1 - share) + amp - pad, length, speed))
        return self.strips

    def paintEvent(self, event):
        p = QPainter(self)
        p.setClipRegion(event.region())
        p.drawPixmap(0, 0, self._room())
        seconds = self.clock.elapsed() / 1000 if self.waves else 0
        for strip, top, length, speed in self._strips():
            shift = (seconds * speed * length) % length
            p.drawPixmap(QPointF(-shift, top), strip)

    def _room(self):
        """The still part (dark fill, blurred cover, vignette), drawn once per size and per cover."""
        if getattr(self, "room", None) is not None and self.room.size() == self.size():
            return self.room
        self.room = QPixmap(self.size())
        p = QPainter(self.room)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        p.fillRect(self.room.rect(), QColor("#0c0f0d"))
        if self.mood:
            p.setOpacity(0.42)
            size = self.mood.size().scaled(self.size(), Qt.KeepAspectRatioByExpanding)
            p.drawPixmap(QRectF((w - size.width()) / 2, (h - size.height()) / 2, size.width(), size.height()),
                         self.mood, QRectF(self.mood.rect()))
            p.setOpacity(1)
        shade = QRadialGradient(QPointF(w / 2, h * 0.42), max(w, h) * 0.75)
        shade.setColorAt(0, QColor(8, 10, 9, 60))
        shade.setColorAt(0.6, QColor(8, 10, 9, 170))
        shade.setColorAt(1, QColor(8, 10, 9, 245))
        p.fillRect(self.room.rect(), shade)
        p.end()
        return self.room


class Toggle(QAbstractButton):
    """On/off switch with its round knob, the kit's sizes and colours."""

    def __init__(self, text="", checked=False):
        super().__init__(checkable=True, checked=checked, text=text)
        self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        return QSize(56 + (self.fontMetrics().horizontalAdvance(self.text()) + 10 if self.text() else 0), 32)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rtl = self.layoutDirection() == Qt.RightToLeft
        track = QRectF(self.width() - 55 if rtl else 1, 1, 54, 30)
        if self.isChecked():
            fill = QLinearGradient(0, track.top(), 0, track.bottom())
            fill.setColorAt(0, QColor("#91ff25"))
            fill.setColorAt(1, QColor("#42b800"))
            p.setBrush(fill)
            p.setPen(QColor("#baff82"))
        else:
            p.setBrush(QColor("#485154"))
            p.setPen(QColor("#829094"))
        p.drawRoundedRect(track, 15, 15)
        knob_x = track.right() - 26 if self.isChecked() else track.left() + 4
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("white"))
        p.drawEllipse(QRectF(knob_x, 5, 22, 22))
        if self.text():
            p.setPen(QColor("#edf1f2"))
            area = (QRectF(0, 0, self.width() - 64, self.height()) if rtl
                    else QRectF(64, 0, self.width() - 64, self.height()))
            p.drawText(area, Qt.AlignVCenter | (Qt.AlignRight if rtl else Qt.AlignLeft), self.text())


class TransferFlow(QWidget):
    """PC -> NetISO -> Xbox 360, the idea of the app in one look. Each device is HB's
    picture (device-pc / device-netiso / device-xbox360 .png) or a kit icon until then;
    data runs along the arrows while the server is on."""

    PICTURES = (("device-pc", "screen"), ("device-netiso", "network"), ("device-xbox360", "console"))
    SIDE = 110

    def __init__(self, captions):
        super().__init__()
        self.captions = captions
        self.pictures = [art(file) or picture(kit, GREEN, 56) for file, kit in self.PICTURES]
        self.active = False
        self.phase = 0.0
        self.timer = QTimer(self, interval=40)
        self.timer.timeout.connect(self._tick)
        self.setMinimumHeight(self.SIDE + 70)

    def set_active(self, active):
        self.active = active
        self.timer.start() if active else self.timer.stop()
        self.update()

    def _tick(self):
        self.phase = (self.phase + 0.015) % 1
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        third = self.width() / 3
        middle = self.SIDE / 2
        for index, (pixmap, (title, text)) in enumerate(zip(self.pictures, self.captions)):
            centre = third * (index + 0.5)
            box = QSize(min(self.SIDE, int(third) - 56), self.SIDE)   # leave room for the arrows; kit icons keep their size
            size = pixmap.size() if pixmap.width() <= box.width() else pixmap.size().scaled(box, Qt.KeepAspectRatio)
            p.drawPixmap(QRectF(centre - size.width() / 2, middle - size.height() / 2, size.width(), size.height()),
                         pixmap, QRectF(pixmap.rect()))
            p.setPen(QColor("#edf1f2"))
            p.setFont(QFont("Segoe UI", 11, QFont.DemiBold))
            p.drawText(QRectF(centre - third / 2, self.SIDE + 4, third, 22), Qt.AlignCenter, title)
            p.setPen(QColor("#a3adb0"))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(QRectF(centre - third / 2 + 4, self.SIDE + 26, third - 8, 40),
                       Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, text)
            if index == 2:
                continue
            gap = size.width() / 2 + 8
            start, end = centre + gap, centre + third - gap
            colour = QColor(GREEN if self.active else "#5d686c")
            p.setPen(QPen(colour, 2, Qt.DashLine))
            p.drawLine(QPointF(start, middle), QPointF(end - 6, middle))
            p.setPen(Qt.NoPen)
            p.setBrush(colour)
            p.drawPolygon([QPointF(end, middle), QPointF(end - 9, middle - 5), QPointF(end - 9, middle + 5)])
            if self.active:
                for offset in (0, 0.33, 0.66):
                    x = start + (end - 10 - start) * ((self.phase + offset) % 1)
                    p.setBrush(QColor(170, 255, 90, 90))
                    p.drawEllipse(QPointF(x, middle), 6, 6)
                    p.setBrush(QColor("#c8ff8a"))
                    p.drawEllipse(QPointF(x, middle), 3, 3)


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


class CoverCarousel(QWidget):
    """The games as a carousel: the chosen cover big in the middle, its neighbours smaller and
    turned towards it, with a reflection. It draws the items of a CoverGrid, so the covers, the
    search filter and the chosen game stay the grid's; picking here sets the grid's current row."""

    menu_requested = Signal(int, QPoint)   # row, global position

    def __init__(self, source):
        super().__init__()
        self.source = source
        self.pos = self.target = self.speed = 0.0   # position along the visible covers, where it heads, its speed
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
        self.update()

    def sync(self, animate=True):
        """Follows the grid's current row (call it after the filter changes too)."""
        rows = self._visible()
        if not rows:
            self.update()
            return
        current = self.source.currentRow()
        self.target = float(min(range(len(rows)), key=lambda i: abs(rows[i] - current)))
        if not (animate and self.isVisible()):
            self.pos, self.speed = self.target, 0.0
            self.tick.stop()
            self.update()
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

    def _layout(self, d):
        """Centre x, scale, turn angle and opacity of the cover d places from the middle."""
        h = self._cover_height()
        w = h * COVER.width() / COVER.height()
        near = max(-1.0, min(1.0, d))
        x = self.width() / 2 + w * (0.78 * near + 0.42 * (d - near))
        return x, 1 / (1 + 0.28 * abs(d)), -48 * near, max(0.0, 1 - 0.2 * abs(d))

    def paintEvent(self, _event):
        p = QPainter(self)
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
        reach = int(self.width() / (w * 0.42)) // 2 + 2
        centre = round(self.pos)
        near = [i for i in range(centre - reach, centre + reach + 1) if 0 <= i < len(rows)]
        for i in sorted(near, key=lambda i: -abs(i - self.pos)):
            x, scale, angle, opacity = self._layout(i - self.pos)
            if opacity <= 0:
                continue
            item = self.source.item(rows[i])
            pixmap, mirror = self._dress(self._pixmap(item))
            dim = min(0.7, 0.17 * abs(i - self.pos))   # the further from the middle, the darker
            if abs(i - self.pos) >= 1:                 # a side cover: its turn never changes, only a plain scale
                sprite, shade, corner = self._turned(pixmap, mirror, 1 if i > self.pos else -1, w, h)
                p.save()
                p.translate(x, top + h / 2)
                p.scale(scale * 1.28, scale * 1.28)
                p.setOpacity(opacity)
                p.drawPixmap(corner, sprite)
                if dim > 0.01:
                    p.setOpacity(opacity * dim)
                    p.drawPixmap(corner, shade)
                p.restore()
                continue
            cw, ch = w * scale, h * scale
            turn = QTransform().translate(x, top + h / 2).rotate(angle, Qt.YAxis).translate(-cw / 2, -ch / 2)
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
            p.setOpacity(opacity * 0.22)              # reflection on the floor, fading out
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
        p.setPen(QColor(255, 255, 255, 30))
        p.setBrush(QColor(255, 255, 255, 18))
        p.drawRoundedRect(pill, 22, 22)
        self.arrows = (QRectF(pill.left() + 5, pill.top() + 5, 34, 34), QRectF(pill.right() - 39, pill.top() + 5, 34, 34))
        p.setBrush(QColor(255, 255, 255, 16))
        p.setPen(Qt.NoPen)
        for box in self.arrows:
            p.drawEllipse(box)
        p.setPen(QColor("#e8ede9"))
        p.drawText(self.arrows[0], Qt.AlignCenter, "\u2039")
        p.drawText(self.arrows[1], Qt.AlignCenter, "\u203a")
        count = "%d / %d" % (centre + 1, len(rows))
        p.setPen(QColor("#8c978f"))
        p.drawText(pill.adjusted(0, 0, -50, 0), Qt.AlignRight | Qt.AlignVCenter, count)
        p.setFont(title)
        p.setPen(QColor("#e8ede9"))
        p.setOpacity(0.25 + 0.75 * swap)
        p.drawText(pill.adjusted(50, 0, -50 - p.fontMetrics().horizontalAdvance(count) - 30, 0), Qt.AlignCenter,
                   p.fontMetrics().elidedText(name, Qt.ElideRight, int(pill_w - 200)))

    def _turned(self, pixmap, mirror, side, w, h):
        """A side cover drawn once in its pose one place from the middle (turned, with its reflection), and a black
        copy of it for the dimming. Further covers only scale it, which is far cheaper than the 3D turn every frame."""
        key = (pixmap.cacheKey(), side, int(h))
        if key not in self.turned:
            if len(self.turned) > 60:
                self.turned.clear()
            cw, ch = w / 1.28, h / 1.28
            turn = QTransform().rotate(-48 * side, Qt.YAxis).translate(-cw / 2, -ch / 2)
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
        top = (self.height() - h) * 0.32
        for i in sorted(range(len(rows)), key=lambda i: abs(i - self.pos)):
            x, scale, _angle, opacity = self._layout(i - self.pos)
            if opacity > 0 and abs(point.x() - x) < w * scale / 2 and abs(point.y() - top - h / 2) < h * scale / 2:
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


class Panel(QFrame):
    """A panel: dark glass with a thin light border, the waves showing through faintly."""

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(QColor(22, 28, 24, 238))   # nearly opaque: the waves behind it are not repainted (Background._tick)
        p.setPen(QColor(255, 255, 255, 26))
        p.drawRoundedRect(rect, 14, 14)


class HeaderBand(QWidget):
    """The top band: a darker strip with a hairline under it."""

    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 70))
        p.setPen(QColor(255, 255, 255, 18))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)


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
    frame = QFrame(objectName="seg")
    line = QHBoxLayout(frame)
    line.setContentsMargins(3, 3, 3, 3)
    line.setSpacing(2)
    buttons = []
    for index, label in enumerate(labels):
        button = QPushButton(label, objectName="segbtn", checkable=True, autoExclusive=True, checked=index == checked)
        line.addWidget(button)
        buttons.append(button)
    return frame, buttons


def item_line(key, title, sub="", end=None, free=False, hub=False):
    """A line of the console page: a small badge, a title with a grey line under it, and a state or a button."""
    frame = QFrame(objectName="line")
    frame.setProperty("free", free)
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(12, 8, 12, 8)
    layout.setSpacing(12)
    if isinstance(key, QPixmap):
        badge = QLabel()
        badge.setPixmap(key.scaled(26, 36, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    else:
        badge = QLabel(key, objectName="key", alignment=Qt.AlignCenter)
        badge.setProperty("hub", hub)
        badge.setFixedSize(28, 28)
    layout.addWidget(badge)
    texts = QVBoxLayout()
    texts.setSpacing(0)
    texts.addWidget(QLabel(title))
    if sub:
        texts.addWidget(QLabel(sub, objectName="sub"))
    layout.addLayout(texts, 1)
    if end is not None:
        layout.addWidget(end)
    return frame


def meter(big, small, used, warn=False):
    """A storage card: the free space in big, what it is under it, and a bar of the used share."""
    from PySide6.QtWidgets import QProgressBar
    box = Panel()
    column = QVBoxLayout(box)
    column.setContentsMargins(18, 14, 18, 16)
    column.setSpacing(4)
    column.addWidget(QLabel(big, objectName="bigwarn" if warn else "big"))
    column.addWidget(QLabel(small, objectName="sub"))
    bar = QProgressBar(objectName="meterwarn" if warn else "meter", textVisible=False, maximum=1000)
    bar.setValue(int(used * 1000))
    column.addSpacing(6)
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
    """A rounded panel with an icon and a title; returns (panel, layout to fill)."""
    box = Panel()
    column = QVBoxLayout(box)
    column.setContentsMargins(18, 16, 18, 16)
    column.setSpacing(12)
    head = QHBoxLayout()
    head.setSpacing(12)
    head.addWidget(glyph(icon_name, "title"))
    head.addWidget(QLabel(title, objectName="card_title"))
    head.addStretch()
    if extra is not None:
        head.addWidget(extra)
    column.addLayout(head)
    return box, column


def row(icon_name, text, end=None):
    """A line of a settings or tools section: icon, text, and a chevron or a control.
    Returns the clickable line."""
    line = QPushButton(objectName="row")
    layout = QHBoxLayout(line)
    layout.setContentsMargins(8, 6, 8, 6)
    layout.addWidget(glyph(icon_name, "row"))
    label = QLabel(text)
    layout.addWidget(label, 1)
    layout.addWidget(end if end is not None else glyph(G["chevron"], "chevron"))
    line.setMinimumHeight(50)
    line.label = label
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
    inner.setContentsMargins(10, 0, 0, 0)
    inner.setSpacing(0)
    for item in rows:
        inner.addWidget(item)
    body.setVisible(opened)
    column.addWidget(body)
    head.clicked.connect(lambda: (body.setVisible(not body.isVisible()), arrow.setPixmap(
        glyph(G["chevron"], "chevron", down=body.isVisible()).pixmap())))
    return box


def saved_cover(path, disc="", size=COVER):
    """A cover downloaded from XboxUnity, at the grid's size (or size), with the disc number on it."""
    image = QPixmap(path)
    if image.isNull():
        return None
    pixmap = QPixmap(size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    painter.drawPixmap(pixmap.rect(), image.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
    painter.scale(size.width() / COVER_LAYOUT.width(), size.height() / COVER_LAYOUT.height())
    if disc:
        painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
        badge = QRectF(COVER_LAYOUT.width() - 34, COVER_LAYOUT.height() - 22, 30, 18)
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
