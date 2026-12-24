"""The room behind the window: the animated backgrounds, and the glass panels that blur them.

A scene draws one frame from a time in seconds, at any size, so the same code fills the window and the small
previews of the settings. Costly shapes are drawn once into pixmaps; a frame only places them.
"""

import ctypes
import math
import random
import sys

from PySide6.QtCore import QElapsedTimer, QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient, QRegion)
from PySide6.QtWidgets import QAbstractButton, QFrame, QPushButton, QWidget

GREEN = "#4fc33a"
BASE = "#0c0f0d"


def windows_animations():
    """False when the user turned off "Animation effects" in Windows: nothing should move by itself then."""
    if sys.platform != "win32":
        return True
    on = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)   # SPI_GETCLIENTAREAANIMATION
    return bool(on.value)


def glow_dot(size, colour, alpha=255):
    """A soft round spot of light."""
    dot = QPixmap(size, size)
    dot.fill(Qt.transparent)
    inner, edge = QColor(colour), QColor(colour)
    inner.setAlpha(alpha)
    edge.setAlpha(0)
    gradient = QRadialGradient(QPointF(size / 2, size / 2), size / 2)
    gradient.setColorAt(0, inner)
    gradient.setColorAt(1, edge)
    p = QPainter(dot)
    p.fillRect(dot.rect(), gradient)
    p.end()
    return dot


def glass_bubble(size, tint=GREEN):
    """A glass bubble: nearly clear in the middle, a tinted rim, a highlight at the top left."""
    ball = QPixmap(size, size)
    ball.fill(Qt.transparent)
    p = QPainter(ball)
    p.setRenderHint(QPainter.Antialiasing)
    edge = max(1.0, size / 60)
    box = QRectF(edge, edge, size - 2 * edge, size - 2 * edge)
    body = QRadialGradient(box.center(), size / 2)
    rim = QColor(tint)
    for stop, alpha in ((0, 10), (0.7, 26), (0.94, 105), (1, 60)):
        rim.setAlpha(alpha)
        body.setColorAt(stop, rim)
    p.setBrush(body)
    p.setPen(QPen(QColor(255, 255, 255, 70), edge))
    p.drawEllipse(box)
    shine = QRadialGradient(QPointF(size * 0.33, size * 0.27), size * 0.24)
    shine.setColorAt(0, QColor(255, 255, 255, 150))
    shine.setColorAt(1, QColor(255, 255, 255, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(shine)
    p.drawEllipse(QRectF(size * 0.12, size * 0.09, size * 0.42, size * 0.34))
    p.end()
    return ball


class Still:
    """No movement: a soft green light from below."""

    fps = 12          # everything is slow: 12 frames a second look smooth and stay cheap
    moves = 0.0       # share of the window, from the bottom, that changes from one frame to the next

    def __init__(self):
        self.size = None

    def draw(self, p, w, h, seconds):
        if self.size != (w, h):
            self.size = (w, h)
            self.prepare(w, h)
        self.frame(p, w, h, seconds)

    def prepare(self, w, h):
        self.light = glow_dot(256, "#107c10", 120)

    def frame(self, p, w, h, seconds):
        p.drawPixmap(QRectF(-w * 0.1, h * 0.45, w * 1.2, h * 1.1), self.light, QRectF(self.light.rect()))


class Waves(Still):
    """Slow green ribbons along the bottom."""

    moves = 0.45
    # (height as a share of the window, amplitude, wave length, wave lengths per second, thickness, colour, alpha),
    # lengths for a window 960 high
    RIBBONS = ((0.34, 34, 900, 0.03, 70, "#107c10", 34), (0.27, 24, 700, -0.045, 36, "#1e9e1e", 50),
               (0.21, 16, 560, 0.06, 16, "#4fc33a", 62))

    def prepare(self, w, h):
        self.strips = []
        k = max(0.24, h / 960)      # the small previews would only show threads otherwise
        for share, amp, length, speed, width, colour, alpha in self.RIBBONS:
            amp, length, width = amp * k, max(8, int(length * k)), width * k
            pad = int(width * 1.2 + amp) + 2
            strip = QPixmap(w + length + 40, 2 * pad)
            strip.fill(Qt.transparent)
            p = QPainter(strip)
            p.setRenderHint(QPainter.Antialiasing)
            path = QPainterPath(QPointF(-20, pad))
            for x in range(-20, strip.width() + 20, max(2, int(10 * k))):
                path.lineTo(x, pad + amp * math.sin(x / length * 2 * math.pi))
            c = QColor(colour)
            for grow, part in ((2.2, 0.35), (1.0, 0.7), (0.06, 2.6)):   # soft halo, body, bright thread
                c.setAlpha(min(255, int(alpha * part)))
                p.setPen(QPen(c, max(1.2 * min(1, k * 2), width * grow), Qt.SolidLine, Qt.RoundCap))
                p.drawPath(path)
            p.end()
            self.strips.append((strip, h * (1 - share) + amp - pad, length, speed))

    def frame(self, p, w, h, seconds):
        for strip, top, length, speed in self.strips:
            p.drawPixmap(QPointF(-((seconds * speed * length) % length), top), strip)


class Aurora(Still):
    """Broad veils of green and teal light drifting across the window."""

    moves = 1.0
    fps = 6           # so soft that a step does not show
    # (centre x, centre y, width, height, x drift, seconds per drift, colour, alpha), shares of the window
    VEILS = ((0.20, 0.30, 0.95, 0.75, 0.14, 47, "#107c10", 150), (0.78, 0.24, 0.80, 0.70, -0.16, 61, "#0f7f74", 120),
             (0.52, 0.86, 1.20, 0.62, 0.12, 53, "#1e9e1e", 120), (0.92, 0.80, 0.60, 0.70, -0.10, 39, "#7fae1c", 80))

    def prepare(self, w, h):
        self.lights = [glow_dot(160, veil[6], veil[7]) for veil in self.VEILS]
        self.small = QPixmap(max(8, w // 12), max(8, h // 12))   # all soft: drawn tiny, then stretched

    def frame(self, p, w, h, seconds):
        self.small.fill(Qt.transparent)
        q = QPainter(self.small)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        sw, sh = self.small.width(), self.small.height()
        for light, (x, y, width, height, drift, period, _colour, _alpha) in zip(self.lights, self.VEILS):
            turn = seconds / period * 2 * math.pi
            q.setOpacity(0.78 + 0.22 * math.sin(turn * 1.7 + x * 9))
            cx, cy = (x + drift * math.sin(turn)) * sw, (y + 0.05 * math.cos(turn * 1.3)) * sh
            q.drawPixmap(QRectF(cx - width * sw / 2, cy - height * sh / 2, width * sw, height * sh), light,
                         QRectF(light.rect()))
        q.end()
        p.drawPixmap(QRectF(0, 0, w, h), self.small, QRectF(self.small.rect()))


class Bubbles(Still):
    """Glass bubbles rising slowly."""

    moves = 1.0
    COUNT = 16

    def prepare(self, w, h):
        chance = random.Random(360)      # the same bubbles every time
        k = max(0.3, h / 960)
        balls = [glass_bubble(max(4, int(size * k)), tint) for size, tint in
                 ((26, GREEN), (44, "#1e9e1e"), (70, "#7fd13b"), (108, "#1e9e1e"))]
        self.light = glow_dot(256, "#107c10", 95)
        # (sprite, x share, start share, windows per second, sway in pixels, sway phase)
        self.floats = [(balls[min(3, int(chance.random() ** 1.6 * 4))], chance.random(), i / self.COUNT,
                        chance.uniform(0.012, 0.03), chance.uniform(8, 30) * k, chance.uniform(0, 6.3))
                       for i in range(self.COUNT)]

    def frame(self, p, w, h, seconds):
        Still.frame(self, p, w, h, seconds)
        for ball, x, start, speed, sway, phase in self.floats:
            rise = (start + seconds * speed) % 1
            y = h - rise * (h + ball.height())
            p.setOpacity(min(1.0, 5 * rise, 5 * (1 - rise)) * 0.85)
            p.drawPixmap(QPointF(x * w - ball.width() / 2 + sway * math.sin(seconds * 0.5 + phase), y), ball)
        p.setOpacity(1)


class Dust(Still):
    """Sparks of green light floating in the dark, each brightening and dimming."""

    moves = 1.0
    COUNT = 80

    def prepare(self, w, h):
        chance = random.Random(17559)
        k = max(0.3, h / 960)
        dots = [glow_dot(max(3, int(size * k)), colour, 230) for size, colour in
                ((7, "#c8f7bb"), (10, GREEN), (18, "#1e9e1e"))]
        self.light = glow_dot(256, "#107c10", 95)
        self.sparks = [(dots[min(2, int(chance.random() * 3))], chance.random(), chance.random(),
                        chance.uniform(-0.006, 0.006), chance.uniform(0.004, 0.014), chance.uniform(0.3, 1.1),
                        chance.uniform(0, 6.3)) for _ in range(self.COUNT)]

    def frame(self, p, w, h, seconds):
        Still.frame(self, p, w, h, seconds)
        for dot, x, y, dx, dy, blink, phase in self.sparks:
            p.setOpacity(0.25 + 0.6 * (0.5 + 0.5 * math.sin(seconds * blink + phase)))
            p.drawPixmap(QPointF((x + dx * seconds) % 1 * w, (y - dy * seconds) % 1 * h), dot)
        p.setOpacity(1)


class Rings(Still):
    """Rings of light in four quarters, spreading from the middle like the console's when it starts."""

    moves = 1.0
    fps = 9
    COUNT, PERIOD = 3, 36.0

    def prepare(self, w, h):
        self.light = glow_dot(256, "#107c10", 105)

    def frame(self, p, w, h, seconds):
        centre, reach = QPointF(w / 2, h * 0.52), math.hypot(w, h) * 0.56
        p.drawPixmap(QRectF(centre.x() - w * 0.45, centre.y() - h * 0.6, w * 0.9, h * 1.2), self.light,
                     QRectF(self.light.rect()))
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        for i in range(self.COUNT):
            life = (seconds / self.PERIOD + i / self.COUNT) % 1
            radius = reach * life
            box = QRectF(centre.x() - radius, centre.y() - radius, 2 * radius, 2 * radius)
            strength = min(1.0, life * 6) * (1 - life)
            turn = 90 + 40 * life * (1 if i % 2 else -1)
            for width, alpha in ((h * 0.022, 38), (h * 0.0035, 190)):
                p.setRenderHint(QPainter.Antialiasing, alpha > 100)     # the faint halo does without: far cheaper
                p.setPen(QPen(QColor(79, 195, 58, int(alpha * strength)), max(0.8, width), Qt.SolidLine, Qt.FlatCap))
                for quarter in range(4):
                    p.drawArc(box, int((turn - quarter * 90 - 5) * 16), -80 * 16)
        p.restore()


SCENES = {"waves": Waves, "aurora": Aurora, "bubbles": Bubbles, "dust": Dust, "rings": Rings, "still": Still}


class Background(QWidget):
    """The window's body: the chosen game's cover blurred into the dark, and a scene moving over it (set_scene)."""

    def __init__(self, scene="waves"):
        super().__init__()
        self.mood = self.room = self.blurred = None
        self.panes = None      # the glass widgets, listed at the first tick (the pages keep theirs for good)
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.set_scene(scene)

    def set_scene(self, name):
        self.scene_name = name if name in SCENES else "waves"
        self.scene = SCENES[self.scene_name]()
        self.timer.setInterval(1000 // self.scene.fps)
        self.timer.start() if self.scene.moves and windows_animations() else self.timer.stop()
        self._changed()

    def set_cover(self, pixmap):
        """The chosen game's cover, shrunk then stretched back: a cheap, soft blur."""
        if pixmap is None or pixmap.isNull():
            self.mood = None
        else:
            small = pixmap.scaled(12, 17, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self.mood = small.scaled(240, 340, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        self.room = None
        self._changed()

    def _changed(self):
        self.blurred = None
        self.update()

    def _tick(self):
        """Repaints only the gaps between the panels: under them it would repaint every widget they hold. The glass
        keeps the blurred picture it has: through that much blur, the slow movement would not show."""
        if not self.isVisible() or self.window().isMinimized():
            return
        if self.panes is None:
            self.panes = [child for child in self.findChildren(QWidget) if isinstance(child, Glass)]
        band = int(self.height() * self.scene.moves)
        gaps = QRegion(0, self.height() - band, self.width(), band)
        for panel in self.panes:
            if panel.isVisible():
                gaps -= QRegion(QRect(panel.mapTo(self, QPoint(0, 0)), panel.size()).adjusted(3, 3, -3, -3))
        self.update(gaps)

    def resizeEvent(self, event):
        self.room = self.blurred = None   # drawn again for the new size
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setClipRegion(event.region())
        p.drawPixmap(0, 0, self._room())
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        self.scene.draw(p, self.width(), self.height(), self.clock.elapsed() / 1000)

    def frost(self):
        """The whole room seen through frosted glass, at a quarter of the size: what the panels show behind them."""
        if self.blurred is None:
            full = QPixmap(self.size())
            p = QPainter(full)
            p.drawPixmap(0, 0, self._room())
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            self.scene.draw(p, self.width(), self.height(), self.clock.elapsed() / 1000)
            p.end()
            w, h = max(1, self.width()), max(1, self.height())
            small = full.scaled(max(1, w // 40), max(1, h // 40), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self.blurred = small.scaled(max(1, w // 4), max(1, h // 4), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        return self.blurred

    def _room(self):
        """The still part (dark fill, blurred cover, vignette), drawn once per size and per cover."""
        if self.room is not None and self.room.size() == self.size():
            return self.room
        self.room = QPixmap(self.size())
        p = QPainter(self.room)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        p.fillRect(self.room.rect(), QColor(BASE))
        if self.mood:
            p.setOpacity(0.46)
            size = self.mood.size().scaled(self.size(), Qt.KeepAspectRatioByExpanding)
            p.drawPixmap(QRectF((w - size.width()) / 2, (h - size.height()) / 2, size.width(), size.height()),
                         self.mood, QRectF(self.mood.rect()))
            p.setOpacity(1)
        shade = QRadialGradient(QPointF(w / 2, h * 0.42), max(w, h) * 0.75)
        shade.setColorAt(0, QColor(8, 10, 9, 50))
        shade.setColorAt(0.6, QColor(8, 10, 9, 150))
        shade.setColorAt(1, QColor(8, 10, 9, 235))
        p.fillRect(self.room.rect(), shade)
        p.end()
        return self.room


def paint_glass(p, rect, radius, background=None, origin=None):
    """Frosted glass: the room behind it blurred, a dark tint that keeps text readable, light falling from the top,
    and an edge that catches it."""
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    p.save()
    p.setClipPath(path)
    if background is not None:
        frost = background.frost()
        kx, ky = frost.width() / max(1, background.width()), frost.height() / max(1, background.height())
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(rect, frost, QRectF((origin.x() + rect.x()) * kx, (origin.y() + rect.y()) * ky,
                                         rect.width() * kx, rect.height() * ky))
    p.fillRect(rect, QColor(20, 27, 22, 158))
    light = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    light.setColorAt(0, QColor(255, 255, 255, 26))
    light.setColorAt(min(1.0, 90 / max(90.0, rect.height())), QColor(255, 255, 255, 7))
    light.setColorAt(1, QColor(255, 255, 255, 3))
    p.fillRect(rect, light)
    p.restore()
    edge = QLinearGradient(rect.topLeft(), rect.bottomRight())
    edge.setColorAt(0, QColor(255, 255, 255, 96))
    edge.setColorAt(0.35, QColor(255, 255, 255, 30))
    edge.setColorAt(0.75, QColor(255, 255, 255, 18))
    edge.setColorAt(1, QColor(150, 230, 135, 66))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(edge, 1))
    p.drawPath(path)


def room_of(widget):
    """The Background a widget sits in, or None (a window of its own, a test)."""
    parent = widget.parentWidget()
    while parent is not None and not isinstance(parent, Background):
        parent = parent.parentWidget()
    return parent


class Glass:
    """The frosted pane of a widget, kept until the widget or the room behind it changes: the background repaints its
    edges 12 times a second."""

    radius = 18
    pane = pane_key = None

    def paint_pane(self, p):
        room = room_of(self)
        origin = self.mapTo(room, QPoint(0, 0)) if room else QPoint()
        ratio = self.devicePixelRatioF()
        key = (self.size(), origin, ratio, room.frost().cacheKey() if room else 0)
        if self.pane_key != key:
            self.pane_key = key
            self.pane = QPixmap(self.size() * ratio)
            self.pane.setDevicePixelRatio(ratio)
            self.pane.fill(Qt.transparent)
            rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            q = QPainter(self.pane)
            paint_glass(q, rect, min(self.radius, rect.height() / 2), room, origin)
            q.end()
        p.drawPixmap(0, 0, self.pane)


class Panel(Glass, QFrame):
    """A frame of frosted glass."""

    def __init__(self, radius=18):
        super().__init__()
        self.radius = radius

    def paintEvent(self, _event):
        self.paint_pane(QPainter(self))


class ToolButton(Glass, QPushButton):
    """A button of frosted glass, lit green under the mouse, framed when the keyboard is on it."""

    radius = 14

    def paintEvent(self, _event):
        p = QPainter(self)
        self.paint_pane(p)
        hot = self.underMouse() and self.isEnabled()
        if hot or self.hasFocus():
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor(79, 195, 58, 20 if self.isDown() else 44) if hot else Qt.NoBrush)
            p.setPen(QPen(QColor("#c4f5b6") if self.hasFocus() else QColor(150, 230, 135, 130), 1))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), self.radius, self.radius)


class SceneButton(QAbstractButton):
    """A small preview of a background, to choose it. It moves while the mouse or the keyboard is on it."""

    def __init__(self, name, label):
        super().__init__(checkable=True, autoExclusive=True, text=label)
        self.scene = SCENES[name]()
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(label)
        self.setFixedHeight(104)
        self.setMinimumWidth(96)
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self, interval=1000 // 24)
        self.timer.timeout.connect(self.update)

    def _live(self, on):
        self.timer.start() if on and self.scene.moves and windows_animations() else self.timer.stop()

    def enterEvent(self, event):
        self._live(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._live(self.hasFocus())
        super().leaveEvent(event)

    def focusInEvent(self, event):
        self._live(True)
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self._live(False)
        super().focusOutEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        box = QRectF(2, 2, self.width() - 4, self.height() - 30)
        path = QPainterPath()
        path.addRoundedRect(box, 10, 10)
        p.save()
        p.setClipPath(path)
        p.fillRect(box, QColor(BASE))
        p.translate(box.topLeft())
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        self.scene.draw(p, int(box.width()), int(box.height()), 8 + self.clock.elapsed() / 1000)
        p.restore()
        p.setBrush(Qt.NoBrush)
        strong = self.isChecked() or self.hasFocus()
        p.setPen(QPen(QColor(GREEN) if self.isChecked() else QColor(255, 255, 255, 150 if strong else 45),
                      2 if strong else 1))
        p.drawRoundedRect(box, 10, 10)
        font = self.font()
        font.setPointSizeF(10)
        font.setBold(self.isChecked())
        p.setFont(font)
        p.setPen(QColor("#e8ede9" if self.isChecked() else "#a3ada5"))
        p.drawText(QRectF(0, self.height() - 26, self.width(), 24), Qt.AlignCenter,
                   ("\u2713 " if self.isChecked() else "") + self.text())
