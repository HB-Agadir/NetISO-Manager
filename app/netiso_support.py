"""The support page's moving picture, the heart in the bottom bar, and the bubbles that rise from it."""

import math
import random

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen, QTransform
from PySide6.QtWidgets import QAbstractButton, QWidget

from netiso_qtui import GREEN, G, picture
from netiso_scene import glass_bubble, glow_dot, windows_animations

PINK = "#ff6f91"
AROUND = ((G["coffee"], "#f2c14e"), (G["pad"], GREEN), (G["star"], "#ffd966"), (G["disc"], "#5ab4ff"),
          (G["heart"], PINK))


def heart_path(size):
    """A heart centred on 0,0, `size` wide."""
    path = QPainterPath(QPointF(0, 0.42))
    path.cubicTo(QPointF(-0.62, 0.02), QPointF(-0.52, -0.42), QPointF(-0.24, -0.42))
    path.cubicTo(QPointF(-0.10, -0.42), QPointF(-0.02, -0.33), QPointF(0, -0.24))
    path.cubicTo(QPointF(0.02, -0.33), QPointF(0.10, -0.42), QPointF(0.24, -0.42))
    path.cubicTo(QPointF(0.52, -0.42), QPointF(0.62, 0.02), QPointF(0, 0.42))
    return QTransform().scale(size, size).map(path)


def beat(seconds):
    """How much the heart swells: two quick beats, then a rest, every 1.4 s."""
    t = seconds % 1.4
    return math.exp(-((t - 0.12) / 0.07) ** 2) + 0.6 * math.exp(-((t - 0.38) / 0.08) ** 2)


class SupportScene(QWidget):
    """A heart beating in a big glass bubble, with smaller bubbles turning around it."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(300, 270)
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self.update)
        self.made = None

    def showEvent(self, event):
        if windows_animations():
            self.timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def _make(self, side):
        if self.made != side:
            self.made = side
            self.ball = glass_bubble(int(side * 0.56), PINK)
            self.halo = glow_dot(256, PINK, 110)
            self.small = glass_bubble(int(side * 0.2), GREEN)
            self.tiny = glass_bubble(max(6, int(side * 0.06)), "#ffffff")
            self.icons = [picture(name, colour, int(side * 0.09)) for name, colour in AROUND]

    def paintEvent(self, _event):
        side = min(self.width(), self.height())
        self._make(side)
        t = self.clock.elapsed() / 1000 if self.timer.isActive() else 0.7
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.translate(self.width() / 2, self.height() / 2)
        swell = beat(t)
        glow = side * (0.98 + 0.06 * swell)
        p.drawPixmap(QRectF(-glow / 2, -glow / 2, glow, glow), self.halo, QRectF(self.halo.rect()))
        for i in range(7):                                    # small ones rising behind
            rise = (t * (0.05 + 0.012 * (i % 3)) + i / 7) % 1
            p.setOpacity(min(1, 5 * rise, 5 * (1 - rise)) * 0.6)
            p.drawPixmap(QPointF((((i * 0.37) % 1) - 0.5) * side * 0.95 + 6 * math.sin(t + i),
                                 (0.5 - rise) * side * 1.02), self.tiny)
        p.setOpacity(1)
        r = self.small.width() / 2
        places = []
        for i, mark in enumerate(self.icons):
            turn = t * 0.16 + i * 2 * math.pi / len(self.icons)
            places.append((math.cos(turn) * side * 0.395, math.sin(turn) * side * 0.36 + 4 * math.sin(t * 1.1 + i), mark))
        for x, y, mark in places:
            p.drawPixmap(QPointF(x - r, y - r), self.small)
            p.drawPixmap(QPointF(x - mark.width() / 2, y - mark.height() / 2), mark)
        p.drawPixmap(QPointF(-self.ball.width() / 2, -self.ball.height() / 2), self.ball)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(PINK))
        p.drawPath(heart_path(side * 0.27 * (1 + 0.09 * swell)))
        p.setBrush(QColor(255, 255, 255, 70))
        p.drawEllipse(QRectF(-side * 0.085, -side * 0.082, side * 0.045, side * 0.03))


class HeartButton(QAbstractButton):
    """The way to the support page, in the bottom bar: a heart and its name. The heart beats under the mouse,
    and while the bubbles rise."""

    def __init__(self, text):
        super().__init__(text=text)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(text)
        self.until = 0
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self._step)

    def beat_for(self, ms):
        self.until = self.clock.elapsed() + ms
        if windows_animations():
            self.timer.start()

    def _step(self):
        if self.clock.elapsed() > self.until:
            self.timer.stop()
        self.update()

    def enterEvent(self, event):
        self.beat_for(1400)
        super().enterEvent(event)

    def sizeHint(self):
        font = self.font()
        font.setPointSizeF(10.5)
        return QSize(44 + QFontMetrics(font).horizontalAdvance(self.text()), 32)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        hot = self.underMouse() or self.hasFocus()
        box = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(QColor(255, 111, 145, 46 if hot else 22))
        p.setPen(QPen(QColor(255, 111, 145, 190 if self.hasFocus() else 80), 1))
        p.drawRoundedRect(box, 16, 16)
        rtl = self.layoutDirection() == Qt.RightToLeft
        p.save()
        p.translate(self.width() - 19 if rtl else 19, self.height() / 2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(PINK))
        p.drawPath(heart_path(17 * (1 + (0.28 * beat(self.clock.elapsed() / 1000) if self.timer.isActive() else 0))))
        p.restore()
        font = self.font()
        font.setPointSizeF(10.5)
        p.setFont(font)
        p.setPen(QColor("#ffd7e0"))
        p.drawText(QRectF(8 if rtl else 33, 0, self.width() - 41, self.height()),
                   Qt.AlignVCenter | (Qt.AlignRight if rtl else Qt.AlignLeft), self.text())


class BubbleRise(QWidget):
    """Bubbles with a heart, a cup, a star... rising over the page for a few seconds. The mouse goes through them."""

    WIDTH, HEIGHT, SECONDS = 260, 420, 9.0

    def __init__(self, parent, x, bottom):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(max(0, min(parent.width() - self.WIDTH, int(x - self.WIDTH / 2))),
                         max(0, int(bottom - self.HEIGHT)), self.WIDTH, min(self.HEIGHT, int(bottom)))
        chance = random.Random()
        self.balls = {size: glass_bubble(size, PINK) for size in (34, 46, 60)}
        marks = [(G["heart"], PINK)] + [mark for mark in AROUND]      # a heart leads
        self.bubbles = []
        for i in range(11):
            size = chance.choice((34, 46, 60)) if i else 60
            name, colour = marks[i % len(marks)]
            self.bubbles.append((size, None if colour == PINK else picture(name, colour, int(size * 0.46)),
                                 i * 0.52, chance.uniform(2.9, 3.7), chance.uniform(-80, 80) if i else 0,
                                 chance.uniform(0, 6.3)))
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self._step)
        self.timer.start()
        self.show()
        self.raise_()

    def _step(self):
        if self.clock.elapsed() > self.SECONDS * 1000:
            self.timer.stop()
            self.deleteLater()
        self.update()

    def paintEvent(self, _event):
        t = self.clock.elapsed() / 1000
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        for size, mark, start, life, drift, phase in self.bubbles:
            age = (t - start) / life
            if not 0 < age < 1:
                continue
            rise = 1 - (1 - age) ** 1.5                      # quick at first, then slower
            grow = min(1.0, age * 6) * (1 + max(0.0, age - 0.93) * 4)    # swells, then pops
            x = self.width() / 2 + drift * rise + 9 * math.sin(t * 1.8 + phase)
            y = self.height() - size / 2 - rise * (self.height() - size * 1.4)
            p.save()
            p.translate(x, y)
            p.scale(grow, grow)
            p.setOpacity(min(1.0, (1 - age) * 7))
            p.drawPixmap(QPointF(-size / 2, -size / 2), self.balls[size])
            if mark is None:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(PINK))
                p.drawPath(heart_path(size * 0.44 * (1 + 0.12 * beat(t + phase))))
            else:
                p.drawPixmap(QPointF(-mark.width() / 2, -mark.height() / 2), mark)
            p.restore()
