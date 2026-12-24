"""The opening of the window: four ribbons of light fly in, close into the ring the header wears, light up a glass
ball, and the ring then flies to its place while the window appears. A click or a key skips it."""

import math

from PySide6.QtCore import QElapsedTimer, QEvent, QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from netiso_scene import GREEN, glass_bubble, glow_dot

CLOSED, NAMED, LEAVES, DONE = 1.15, 1.55, 2.2, 2.75     # seconds: ring closed, name shown, ring leaves, window free
HAZE = 6              # how many times smaller the ribbons' glow is drawn
TRAIL = 40            # pieces in a ribbon's tail
BRIGHT = "#b8ff9e"


def ease(x):
    """0 to 1, fast then slow."""
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


class Intro(QWidget):
    """Covers the window, plays once, then deletes itself. ring is the header's ring, where the light ends."""

    def __init__(self, window, ring):
        super().__init__(window)
        self.ring, self.under, self.before = ring, None, window.focusWidget()
        self.ball = glass_bubble(256)
        self.light, self.spark = glow_dot(256, GREEN, 150), glow_dot(96, BRIGHT, 230)
        self.skipped = 0.0
        self.clock = QElapsedTimer()
        self.timer = QTimer(self, timerType=Qt.PreciseTimer, interval=16)
        self.timer.timeout.connect(self._tick)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_OpaquePaintEvent)       # or Qt draws the whole window under it at every picture
        window.installEventFilter(self)
        self._cover()
        warm = QPixmap(8, 8)
        q = QPainter(warm)
        q.setFont(self._font(20))
        q.drawText(0, 8, "n")            # Windows takes 0.4 s to load the typeface: now, not in the middle
        q.end()
        self.show()
        self.raise_()
        self.setFocus()

    @staticmethod
    def _font(size):
        font = QFont("Segoe UI")
        font.setWeight(QFont.Light)
        font.setPixelSize(size)
        return font

    def _cover(self):
        self.setGeometry(self.parentWidget().rect())

    def eventFilter(self, _window, event):
        if event.type() == QEvent.Resize:
            self._cover()
            self.under = None
        return False

    def event(self, event):
        if event.type() == QEvent.ShortcutOverride:      # A would start a game: here every key only skips
            event.accept()
            return True
        return super().event(event)

    def showEvent(self, event):
        self.timer.start()
        super().showEvent(event)

    def seconds(self):
        return self.clock.elapsed() / 1000 + self.skipped if self.clock.isValid() else 0.0

    def _tick(self):
        if self.seconds() >= DONE:
            self.timer.stop()
            self.parentWidget().removeEventFilter(self)
            self.hide()
            if self.before:
                self.before.setFocus()
            self.deleteLater()
        else:
            self.update()

    def _skip(self):
        self.skipped += max(0.0, LEAVES - self.seconds())

    def mousePressEvent(self, _event):
        self._skip()

    def keyPressEvent(self, _event):
        self._skip()

    def paintEvent(self, _event):
        if not self.clock.isValid():
            self._window_under()        # 0.3 s: before the movement rather than in the middle of it
            self.clock.start()          # at the first picture on screen, not while the window is being made
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.draw(p, self.seconds())

    def _window_under(self):
        """The finished window as one picture: showing it through a fading cover would redraw every panel each time."""
        if self.under is None:
            self.under = self.parentWidget().centralWidget().grab()
        return self.under

    def draw(self, p, t):
        w, h = self.width(), self.height()
        leaving = ease((t - LEAVES) / (DONE - LEAVES))
        home, big = QPointF(w / 2, h * 0.45), min(w, h) * 0.13
        target = QPointF(self.ring.mapTo(self.parentWidget(), QPoint(0, 0))) + QPointF(self.ring.width() / 2,
                                                                                       self.ring.height() / 2)
        small = self.ring.width() / 2 - 4
        centre = home + (target - home) * leaving
        radius = big + (small - big) * leaving
        fade = 1 - leaving

        glow = ease(t / CLOSED) * 0.45 + 0.75 * math.exp(-((t - CLOSED - 0.08) / 0.16) ** 2)      # a flash as it closes
        reach = big * (3.0 + 1.6 * ease((t - CLOSED) / 0.7))
        far = max(w, h) * 0.62
        haze = QPixmap(max(1, w // HAZE), max(1, h // HAZE))      # all the soft light is drawn tiny, then stretched once
        haze.fill(QColor("#070a08"))
        soft = QPainter(haze)
        soft.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        soft.setCompositionMode(QPainter.CompositionMode_Plus)
        soft.scale(haze.width() / w, haze.height() / h)
        soft.setOpacity(min(1.0, glow) * fade)
        soft.drawPixmap(QRectF(home.x() - reach, home.y() - reach, 2 * reach, 2 * reach), self.light,
                        QRectF(self.light.rect()))
        soft.setOpacity(1)
        for quarter in range(4):
            self._ribbon(soft, home, big, far, quarter, t, ((big * 0.50, 50, GREEN), (big * 0.20, 130, GREEN)))
        soft.end()
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.drawPixmap(self.rect(), haze)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        if t > LEAVES:
            p.setOpacity(leaving)
            p.drawPixmap(0, 0, self._window_under())
            p.setOpacity(1)
        self._wave(p, home, big, t)
        for quarter in range(4):
            self._ribbon(p, home, big, far, quarter, t, ((big * 0.05, 235, BRIGHT),), spark=True)
        self._ball(p, home, big, t, fade)
        self._quarters(p, centre, radius, t, leaving)
        self._name(p, home, big, t, fade)

    def _wave(self, p, home, big, t):
        life = (t - CLOSED) / 0.8
        if 0 < life < 1:
            reach = big * (1 + 3.2 * ease(life))
            for width, alpha in ((big * 0.12, 40), (big * 0.02, 170)):
                p.setPen(QPen(QColor(79, 195, 58, int(alpha * (1 - life) ** 1.5)), width))
                p.drawEllipse(home, reach, reach)

    def _ribbon(self, p, home, big, far, quarter, t, layers, spark=False):
        """One ribbon: from outside the window, turning in to the start of its quarter. layers: (width, alpha, colour)."""
        start = quarter * 0.07
        head = (t - start) / (CLOSED - 0.28 - start)
        if head <= 0 or head > 1.45:
            return
        points = []
        for piece in range(TRAIL + 1):
            x = head - piece * 0.0135
            if x < 0:
                break
            x = ease(x)
            angle = math.radians(quarter * 90 - 90 + 6 - 285 * (1 - x))
            reach = big + (far - big) * (1 - x) ** 1.35
            points.append(QPointF(home.x() + reach * math.cos(angle), home.y() + reach * math.sin(angle)))
        gone = 1 - max(0.0, head - 1) / 0.45
        for i in range(len(points) - 1):
            strength = (1 - i / TRAIL) ** 1.6 * gone
            for width, alpha, colour in layers:
                tint = QColor(colour)
                tint.setAlpha(int(alpha * strength))
                p.setPen(QPen(tint, width * (0.2 + 0.8 * strength), Qt.SolidLine, Qt.FlatCap))
                p.drawLine(points[i], points[i + 1])
        if spark and points and head < 1:
            self._spark(p, points[0], big * 0.36)

    def _spark(self, p, at, size):
        p.drawPixmap(QRectF(at.x() - size, at.y() - size, 2 * size, 2 * size), self.spark, QRectF(self.spark.rect()))

    def _ball(self, p, home, big, t, fade):
        shown = ease((t - CLOSED + 0.25) / 0.5)
        if shown <= 0 or fade <= 0:
            return
        size = big * 0.66 * (0.7 + 0.3 * shown)
        box = QRectF(home.x() - size, home.y() - size, 2 * size, 2 * size)
        p.setOpacity(shown * fade)
        inside = QRadialGradient(home, size)
        flash = math.exp(-((t - CLOSED - 0.1) / 0.25) ** 2)
        inside.setColorAt(0, QColor(184, 255, 158, int(70 + 170 * flash)))
        inside.setColorAt(0.7, QColor(79, 195, 58, int(30 + 90 * flash)))
        inside.setColorAt(1, QColor(16, 124, 16, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(inside)
        p.drawEllipse(box)
        p.drawPixmap(box, self.ball, QRectF(self.ball.rect()))
        p.setOpacity(1)

    def _quarters(self, p, centre, radius, t, leaving):
        """The ring itself, drawn like StatusRing, so that it lands on the real one without a jump."""
        box = QRectF(centre.x() - radius, centre.y() - radius, 2 * radius, 2 * radius)
        thick = radius * 0.17 + (4.5 - radius * 0.17) * leaving
        p.setBrush(Qt.NoBrush)
        p.setOpacity(min(1.0, (1 - leaving) * 10))          # the real ring, whatever it shows, takes over
        for quarter in range(4):
            grown = ease((t - CLOSED + 0.34 - quarter * 0.05) / 0.3)
            if grown <= 0:
                continue
            for width, colour, alpha in ((thick * 3.4, GREEN, int(14 * (1 - leaving))),
                                         (thick * 2.4, GREEN, int(24 * (1 - leaving))),
                                         (thick * 1.6, GREEN, int(48 * (1 - leaving))), (thick, GREEN, 255),
                                         (thick * 0.3, BRIGHT, int(150 * (1 - leaving)))):
                tint = QColor(colour)
                tint.setAlpha(alpha)
                p.setPen(QPen(tint, width, Qt.SolidLine, Qt.FlatCap))
                p.drawArc(box, (90 - quarter * 90 - 6) * 16, int(-78 * 16 * grown))
            if grown < 1:                                    # the light that came in draws its quarter
                angle = math.radians(quarter * 90 - 84 + 78 * grown)
                self._spark(p, centre + QPointF(math.cos(angle), math.sin(angle)) * radius, radius * 0.36 * (1.3 - grown))
        p.setOpacity(1)

    def _name(self, p, home, big, t, fade):
        shown = ease((t - CLOSED - 0.05) / (NAMED - CLOSED))
        if shown <= 0 or fade <= 0:
            return
        font = self._font(max(16, int(big * 0.40)))
        font.setLetterSpacing(QFont.AbsoluteSpacing, big * 0.05 * (1 - shown))      # the letters draw together
        p.setFont(font)
        p.setOpacity(shown * fade)
        measure = p.fontMetrics()
        parts = (("net", QColor(GREEN)), ("iso manager", QColor("#e8ede9")))
        x = home.x() - sum(measure.horizontalAdvance(text) for text, _colour in parts) / 2
        for text, colour in parts:
            p.setPen(colour)
            p.drawText(QPointF(x, home.y() + big * 1.95), text)
            x += measure.horizontalAdvance(text)
        p.setOpacity(1)
