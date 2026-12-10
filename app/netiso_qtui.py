"""Look of the 2.0 window: HB's UI kit (app/ui, from design/NetISO-360-UI-Kit).

Metal background with green curves, SVG icons recoloured on the fly, switch,
panels, setting rows. Icons the kit lacks come from the icon font built into
Windows (Segoe Fluent Icons): nothing to download, no brand logo.
"""

import os
import sys

import shiboken6

from PySide6.QtCore import (QByteArray, QEasingCurve, QPoint, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation,
                            Signal)
from PySide6.QtGui import QBrush, QColor, QFont, QIcon, QLinearGradient, QPainter, QPen, QPixmap, QTransform
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel, QListWidget, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.join(APP_DIR, "ui")
GREEN = "#78ed20"
ORANGE = "#f5a623"
RED = "#ff5a52"
BLUE = "#5ab4ff"
COVER = QSize(240, 336)          # covers are drawn this big; the grid shows them smaller (zoom)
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
* { font-family: 'Segoe UI'; font-size: 11pt; color: #edf1f2; }
QDialog, QMessageBox { background: #161b1d; }
#card_title { font-size: 15pt; font-weight: 600; }
#hint, #subtitle { color: #a3adb0; font-size: 10.5pt; }
#subtitle { font-size: 11.5pt; }
#link { background: transparent; border: none; padding: 6px 12px; font-size: 11pt; }
#link:hover { color: %(green)s; }
#link::menu-indicator { subcontrol-position: right center; }
QPushButton { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #384144, stop:0.5 #283033, stop:1 #1c2225);
              border: 1px solid #4b5458; border-top-color: #5f696d; border-radius: 7px; padding: 10px 18px;
              qproperty-iconSize: 20px 20px; }
QPushButton:hover { border-color: %(green)s; }
QPushButton:pressed { background: #1c2225; }
QPushButton:disabled { color: #6b746e; border-color: #2f3639; }
#sync { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #a6f040, stop:0.5 #7fd21e, stop:1 #4f9c10);
        border: 1px solid #b8f56a; border-radius: 8px; color: white; font-size: 14pt; font-weight: 600; padding: 14px; }
#sync:disabled { background: #3a4a2c; color: #9aa49c; }
#view { padding: 7px 12px; }
#view:checked { background: #34501c; border-color: %(green)s; }
QLineEdit { background: #0f1416; border: 1px solid #3a4246; border-radius: 7px; padding: 10px 12px; font-size: 11pt; }
QLineEdit:focus { border-color: %(green)s; }
QComboBox { background: #0f1416; color: #e8eef0; border: 1px solid #3a4246; border-radius: 7px; padding: 6px 10px; font-size: 10pt; min-width: 150px; }
QComboBox QAbstractItemView { background: #0f1416; color: #e8eef0; selection-background-color: #2a3a22; }
QListWidget { background: transparent; border: none; outline: none; }
QListWidget::item { padding: 6px 8px; border-radius: 5px; }
QListWidget::item:selected { background: #34501c; border: 1px solid %(green)s; color: white; }
QTableWidget { background: #12181a; border: 1px solid #394145; border-radius: 8px; outline: none; }
QTableWidget::item { padding-left: 10px; border-bottom: 1px solid #2c3437; }
QTableWidget::item:selected { background: #34501c; color: white; }
QHeaderView::section { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #262d30, stop:1 #1a2023);
                       border: none; border-bottom: 1px solid #3a4246; padding: 10px; color: #d2d9dc;
                       font-size: 10.5pt; }
#row { background: transparent; border: none; border-bottom: 1px solid #2f373a; border-radius: 0; text-align: left; }
#row:hover { background: rgba(120, 237, 32, 18); }
#section { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2b3336, stop:1 #1f2629);
           border: 1px solid #394145; border-radius: 7px; }
#journal, #choices { background: #0f1416; border: 1px solid #2c3437; border-radius: 7px; font-size: 10.5pt; }
QPlainTextEdit, QTextBrowser { background: #101512; border: 1px solid #262e29; border-radius: 6px;
                               font-size: 10pt; color: #c2cbc4; }
QScrollArea, #transparent { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 10px; }
QScrollBar::handle:vertical { background: #3a4246; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QMenu { background: #1a1f1c; border: 1px solid #3a423d; }
QMenu::item { padding: 6px 18px; }
QMenu::item:selected { background: #34501c; }
QSlider::groove:horizontal { height: 4px; background: #3a4246; border-radius: 2px; }
QSlider::sub-page:horizontal { background: %(green)s; border-radius: 2px; }
QSlider::handle:horizontal { width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; background: white; }
QCheckBox::indicator { width: 18px; height: 18px; border: 1px solid #77848a; border-radius: 4px; background: #1a2023; }
QCheckBox::indicator:hover { border-color: %(green)s; }
QCheckBox::indicator:checked { background: %(green)s; border-color: %(green)s; image: url(%(check)s); }
""" % {"green": GREEN, "check": os.path.join(KIT, "icons", "check.svg").replace("\\", "/")}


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
    """The kit's metal background with its green curves, cropped to cover the window."""

    def __init__(self):
        super().__init__()
        self.image = art("background")
        self.renderer = QSvgRenderer(os.path.join(KIT, "background-metal-curves.svg"))

    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#101517"))
        if self.image:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            size = self.image.size().scaled(self.size(), Qt.KeepAspectRatioByExpanding)
            p.drawPixmap(QRectF((self.width() - size.width()) / 2, (self.height() - size.height()) / 2,
                                size.width(), size.height()), self.image, QRectF(self.image.rect()))
            return
        art = self.renderer.defaultSize()
        if art.width() and art.height():
            scale = max(self.width() / art.width(), self.height() / art.height())
            w, h = art.width() * scale, art.height() * scale
            self.renderer.render(p, QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h))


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
        self.pos = 0.0                       # position along the visible covers, animated
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumHeight(260)
        self.anim = QVariantAnimation(self, duration=260, easingCurve=QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._moved)
        # bound methods, not lambdas: Qt drops them when this widget is deleted (the window is rebuilt on a language change)
        source.selectionModel().currentRowChanged.connect(self._follow)
        model = source.model()
        for signal in (model.dataChanged, model.rowsInserted, model.rowsRemoved, model.modelReset):
            signal.connect(self._reset)

    def _follow(self, *_):
        self.sync()

    def _reset(self, *_):
        self.sync(animate=False)

    def _visible(self):
        if not shiboken6.isValid(self.source):   # the model still talks while the grid is being deleted
            return []
        return [r for r in range(self.source.count()) if not self.source.item(r).isHidden()]

    def _moved(self, value):
        self.pos = value
        self.update()

    def sync(self, animate=True):
        """Follows the grid's current row (call it after the filter changes too)."""
        rows = self._visible()
        if not rows:
            self.update()
            return
        current = self.source.currentRow()
        target = min(range(len(rows)), key=lambda i: abs(rows[i] - current))
        self.anim.stop()
        if animate and self.isVisible() and abs(target - self.pos) < 30:
            self.anim.setStartValue(float(self.pos))
            self.anim.setEndValue(float(target))
            self.anim.start()
        else:
            self._moved(float(target))

    def step(self, delta):
        rows = self._visible()
        if rows:
            index = max(0, min(len(rows) - 1, round(self.anim.endValue() if self.anim.state() == QVariantAnimation.Running else self.pos) + delta))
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
        reach = int(self.width() / (w * 0.42)) // 2 + 2
        centre = round(self.pos)
        near = [i for i in range(centre - reach, centre + reach + 1) if 0 <= i < len(rows)]
        for i in sorted(near, key=lambda i: -abs(i - self.pos)):
            x, scale, angle, opacity = self._layout(i - self.pos)
            if opacity <= 0:
                continue
            item = self.source.item(rows[i])
            pixmap = item.icon().pixmap(COVER)
            cw, ch = w * scale, h * scale
            turn = QTransform().translate(x, top + h / 2).rotate(angle, Qt.YAxis).translate(-cw / 2, -ch / 2)
            p.save()
            p.setTransform(turn)
            p.setOpacity(opacity)
            target = QRectF(0, 0, cw, ch)
            p.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
            p.setOpacity(opacity * 0.28)              # reflection on the floor, fading out
            p.drawPixmap(QRectF(0, ch + 4, cw, ch * 0.35), self._reflection(pixmap), QRectF(0, 0, pixmap.width(), pixmap.height() * 0.35))
            if i == centre and abs(i - self.pos) < 0.5:
                p.setOpacity(1)
                for width, alpha in ((6, 40), (2.5, 120), (1.2, 255)):
                    p.setPen(QPen(QColor(120, 237, 32, alpha), width))
                    p.setBrush(Qt.NoBrush)
                    p.drawRoundedRect(target.adjusted(-1, -1, 1, 1), 4, 4)
            p.restore()
        item = self.source.item(rows[max(0, min(len(rows) - 1, centre))])
        title = QFont(self.font())
        title.setPointSizeF(title.pointSizeF() * 1.35)
        title.setBold(True)
        p.setFont(title)
        p.setPen(QColor("#edf1f2"))
        below = min(top + h + h * 0.36, self.height() - 52)   # under the reflection when there is room
        p.drawText(QRectF(0, below, self.width(), 30), Qt.AlignCenter, item.text())
        p.setFont(self.font())
        p.setPen(QColor("#8c979a"))
        p.drawText(QRectF(0, below + 28, self.width(), 22), Qt.AlignCenter, "%d / %d" % (centre + 1, len(rows)))

    @staticmethod
    def _reflection(pixmap):
        """The cover upside down, its alpha fading towards the bottom."""
        flipped = pixmap.transformed(QTransform().scale(1, -1))
        fade = QPixmap(flipped.size())
        fade.fill(Qt.transparent)
        p = QPainter(fade)
        p.drawPixmap(0, 0, flipped)
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        gradient = QLinearGradient(0, 0, 0, flipped.height() * 0.35)
        gradient.setColorAt(0, QColor(0, 0, 0, 255))
        gradient.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(fade.rect(), gradient)
        p.end()
        return fade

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
        self.step(-1 if event.angleDelta().y() > 0 or event.angleDelta().x() > 0 else 1)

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
    """A panel of the kit: brushed dark gradient, thin light border, and a green light
    running down the upper part of its left edge."""

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        fill = QLinearGradient(0, 0, self.width() * 0.3, self.height())
        fill.setColorAt(0, QColor(36, 43, 46, 238))
        fill.setColorAt(0.25, QColor(22, 28, 30, 240))
        fill.setColorAt(1, QColor(14, 19, 21, 242))
        p.setBrush(fill)
        p.setPen(QColor(64, 73, 77))
        p.drawRoundedRect(rect, 10, 10)
        p.setPen(QColor(255, 255, 255, 22))                     # top highlight of brushed metal
        p.drawLine(QPointF(rect.left() + 10, rect.top() + 1), QPointF(rect.right() - 10, rect.top() + 1))
        light = QLinearGradient(0, rect.top() + 8, 0, rect.top() + self.height() * 0.45)
        light.setColorAt(0, QColor(120, 237, 32, 0))
        light.setColorAt(0.2, QColor(140, 255, 60, 255))
        light.setColorAt(1, QColor(120, 237, 32, 0))
        for width, alpha in ((7, 40), (3, 110), (1.4, 255)):
            pen = QPen(QBrush(light), width)
            p.setOpacity(alpha / 255)
            p.setPen(pen)
            p.drawLine(QPointF(rect.left() + 0.5, rect.top() + 10),
                       QPointF(rect.left() + 0.5, rect.top() + self.height() * 0.45))
        p.setOpacity(1)


class HeaderBand(QWidget):
    """The top band: brushed metal with a green light along its bottom edge."""

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        fill = QLinearGradient(0, 0, 0, self.height())
        fill.setColorAt(0, QColor(46, 53, 56, 215))
        fill.setColorAt(1, QColor(16, 21, 23, 215))
        p.fillRect(self.rect(), fill)
        line = QLinearGradient(0, 0, self.width(), 0)
        line.setColorAt(0, QColor(120, 237, 32, 0))
        line.setColorAt(0.08, QColor(140, 255, 60, 230))
        line.setColorAt(0.55, QColor(120, 237, 32, 90))
        line.setColorAt(1, QColor(120, 237, 32, 0))
        for width, alpha in ((6, 45), (2, 255)):
            p.setOpacity(alpha / 255)
            p.setPen(QPen(QBrush(line), width))
            p.drawLine(QPointF(0, self.height() - 1.5), QPointF(self.width(), self.height() - 1.5))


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


def saved_cover(path, disc=""):
    """A cover downloaded from XboxUnity, at the grid's size, with the disc number on it."""
    image = QPixmap(path)
    if image.isNull():
        return None
    pixmap = QPixmap(COVER)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    painter.drawPixmap(pixmap.rect(), image.scaled(COVER, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
    painter.scale(COVER.width() / COVER_LAYOUT.width(), COVER.height() / COVER_LAYOUT.height())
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
