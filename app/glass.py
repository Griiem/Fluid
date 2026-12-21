import random

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)

import theme
import winapi

BLUR_LEVELS = {"Off": 0, "Soft": 10, "Strong": 22}

_grain = []


def grain_tile():
    if _grain:
        return _grain[0]
    rng = random.Random(7)
    size = 96
    img = QImage(size, size, QImage.Format_ARGB32)
    for y in range(size):
        for x in range(size):
            v = rng.randint(0, 255)
            img.setPixel(x, y, (rng.randint(14, 34) << 24) | (v << 16) | (v << 8) | v)
    _grain.append(QPixmap.fromImage(img))
    return _grain[0]


def vibrancy(image, saturation=1.45, brightness=0.92):
    out = QImage(image.size(), QImage.Format_ARGB32)
    for y in range(image.height()):
        for x in range(image.width()):
            c = image.pixelColor(x, y)
            r, g, b = c.red(), c.green(), c.blue()
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            r = min(255, max(0, (lum + (r - lum) * saturation) * brightness))
            g = min(255, max(0, (lum + (g - lum) * saturation) * brightness))
            b = min(255, max(0, (lum + (b - lum) * saturation) * brightness))
            out.setPixelColor(x, y, QColor(int(r), int(g), int(b)))
    return out


def average_luma(image):
    total = 0
    count = 0
    step_x = max(1, image.width() // 8)
    step_y = max(1, image.height() // 8)
    for y in range(0, image.height(), step_y):
        for x in range(0, image.width(), step_x):
            c = image.pixelColor(x, y)
            total += c.red() + c.green() + c.blue()
            count += 3
    return total / max(1, count)


def paint_glass(p, rect, radius, backdrop, tint, accent=None):
    r = rect.adjusted(0.5, 0.5, -0.5, -0.5)
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    p.save()
    p.setClipPath(path)
    if backdrop is not None:
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(r, backdrop)
    else:
        base = QLinearGradient(r.topLeft(), r.bottomRight())
        base.setColorAt(0, QColor(58, 64, 82))
        base.setColorAt(1, QColor(22, 25, 36))
        p.fillRect(r, base)
    p.fillRect(r, QColor(9, 11, 17, int(theme.clamp(tint, 0, 255))))
    sheen = QLinearGradient(r.topLeft(), QPointF(r.left(), r.top() + r.height() * 0.55))
    sheen.setColorAt(0, QColor(255, 255, 255, 30))
    sheen.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillRect(r, sheen)
    glow = QRadialGradient(QPointF(r.left() + r.width() * 0.08, r.top() + 4), r.width() * 0.7)
    glow.setColorAt(0, QColor(255, 255, 255, 26))
    glow.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillRect(r, glow)
    p.setOpacity(0.55)
    p.drawTiledPixmap(r.toRect(), grain_tile())
    p.restore()
    rim = QLinearGradient(r.topLeft(), r.bottomRight())
    rim.setColorAt(0.0, QColor(255, 255, 255, 150))
    rim.setColorAt(0.2, QColor(255, 255, 255, 46))
    rim.setColorAt(0.5, QColor(255, 255, 255, 16))
    rim.setColorAt(0.8, QColor(255, 255, 255, 40))
    rim.setColorAt(1.0, QColor(255, 255, 255, 120))
    p.setPen(QPen(rim, 1.0))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    inner = QPainterPath()
    inner.addRoundedRect(r.adjusted(1, 1, -1, -1), max(1, radius - 1), max(1, radius - 1))
    p.setPen(QPen(QColor(0, 0, 0, 50), 1.0))
    p.drawPath(inner)


class Backdrop(QObject):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.windows = []
        self.index = 0
        self.enabled = True
        self.timer = QTimer(self)
        self.timer.setInterval(24)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def register(self, window):
        self.windows.append(window)

    def disable(self):
        self.enabled = False
        for window in self.windows:
            window.set_backdrop(None)

    def tick(self):
        level = BLUR_LEVELS.get(self.settings["glass_blur"], 10)
        visible = [w for w in self.windows if w.isVisible() and w.windowOpacity() > 0.05]
        if not visible:
            return
        if level == 0 or not self.enabled:
            for window in visible:
                if window.backdrop is not None:
                    window.set_backdrop(None)
            return
        self.index = (self.index + 1) % len(visible)
        self.capture(visible[self.index], level)

    def capture(self, window, level):
        screen = window.screen()
        if screen is None:
            return
        geo = screen.geometry()
        rect = window.geometry()
        pix = screen.grabWindow(0, rect.x() - geo.x(), rect.y() - geo.y(), rect.width(), rect.height())
        if pix.isNull():
            window.set_backdrop(None)
            return
        self.process(window, pix.toImage(), level)

    def process(self, window, image, level):
        w = max(4, image.width() // level)
        h = max(3, image.height() // level)
        small = image.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        if average_luma(small) < 2.0:
            window.set_backdrop(None)
            return
        small = vibrancy(small)
        mid = small.scaled(max(8, image.width() // 4), max(6, image.height() // 4),
                           Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        window.set_backdrop(mid)
