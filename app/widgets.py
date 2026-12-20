import math

import winapi
from PySide6.QtCore import (Property, QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRectF,
                            Qt, QTimer, Signal)
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath,
                           QPen, QRadialGradient)
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QVBoxLayout,
                               QWidget)

_accent = [QColor("#7c8cff")]
LISTENING = [False]
TEXT = QColor(238, 240, 250)
DIM = QColor(255, 255, 255, 120)

STYLE = """
QLabel { color: #eef0fa; background: transparent; }
QToolTip { color: #eef0fa; background: #1b1d2b; border: 1px solid #343852; padding: 4px; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: rgba(255,255,255,50); border-radius: 3px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: rgba(255,255,255,90); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QLineEdit { color: #eef0fa; background: rgba(255,255,255,14); border: 1px solid rgba(255,255,255,26);
            border-radius: 10px; padding: 6px 10px; selection-background-color: rgba(124,140,255,140); }
QLineEdit:focus { border: 1px solid rgba(124,140,255,200); }
"""


def accent():
    return QColor(_accent[0])


def set_accent(value):
    _accent[0] = QColor(value)


def mix(a, b, t):
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t), int(a.alpha() + (b.alpha() - a.alpha()) * t))


def clamp(value, low, high):
    return max(low, min(high, value))


def draw_glass(p, rect, radius, opacity):
    r = rect.adjusted(0.5, 0.5, -0.5, -0.5)
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    base = QLinearGradient(r.topLeft(), r.bottomRight())
    base.setColorAt(0, QColor(30, 33, 48, int(255 * opacity)))
    base.setColorAt(1, QColor(14, 15, 25, int(255 * opacity)))
    p.fillPath(path, base)
    glow_color = accent()
    glow = QRadialGradient(QPointF(r.left() + r.width() * 0.12, r.top() + 10), r.width() * 0.9)
    glow_color.setAlpha(int(48 * opacity))
    glow.setColorAt(0, glow_color)
    glow_color.setAlpha(0)
    glow.setColorAt(1, glow_color)
    p.fillPath(path, glow)
    edge = QLinearGradient(r.topLeft(), r.bottomLeft())
    edge.setColorAt(0, QColor(255, 255, 255, 70))
    edge.setColorAt(0.4, QColor(255, 255, 255, 22))
    edge.setColorAt(1, QColor(255, 255, 255, 14))
    p.setPen(QPen(edge, 1))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)


def paint_icon(p, kind, rect, color, width=1.7):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(color, width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    c = rect.center()
    k = min(rect.width(), rect.height()) / 22.0
    cx, cy = c.x(), c.y()
    if kind == "eye":
        path = QPainterPath()
        path.moveTo(cx - 9 * k, cy)
        path.quadTo(cx, cy - 10 * k, cx + 9 * k, cy)
        path.quadTo(cx, cy + 10 * k, cx - 9 * k, cy)
        p.drawPath(path)
        p.drawEllipse(c, 3.2 * k, 3.2 * k)
    elif kind == "target":
        p.drawEllipse(c, 7 * k, 7 * k)
        p.drawEllipse(c, 1.8 * k, 1.8 * k)
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            p.drawLine(QPointF(cx + dx * 7 * k, cy + dy * 7 * k), QPointF(cx + dx * 10.5 * k, cy + dy * 10.5 * k))
    elif kind == "globe":
        p.drawEllipse(c, 8.5 * k, 8.5 * k)
        p.drawEllipse(c, 3.6 * k, 8.5 * k)
        p.drawLine(QPointF(cx - 8.5 * k, cy), QPointF(cx + 8.5 * k, cy))
    elif kind == "gear":
        p.drawEllipse(c, 3 * k, 3 * k)
        p.drawEllipse(c, 6.2 * k, 6.2 * k)
        for i in range(8):
            a = math.radians(i * 45)
            p.drawLine(QPointF(cx + math.cos(a) * 6.2 * k, cy + math.sin(a) * 6.2 * k),
                       QPointF(cx + math.cos(a) * 9.2 * k, cy + math.sin(a) * 9.2 * k))
    elif kind == "check":
        path = QPainterPath()
        path.moveTo(cx - 6 * k, cy + 0.5 * k)
        path.lineTo(cx - 2 * k, cy + 5 * k)
        path.lineTo(cx + 6.5 * k, cy - 5 * k)
        p.drawPath(path)
    elif kind == "reset":
        p.drawArc(QRectF(cx - 7 * k, cy - 7 * k, 14 * k, 14 * k), 70 * 16, 280 * 16)
        tip = QPointF(cx + 7 * k * math.cos(math.radians(70)), cy - 7 * k * math.sin(math.radians(70)))
        p.drawLine(tip, QPointF(tip.x() + 4.5 * k, tip.y() - 0.5 * k))
        p.drawLine(tip, QPointF(tip.x() + 0.5 * k, tip.y() + 4.5 * k))
    elif kind == "power":
        p.drawArc(QRectF(cx - 7 * k, cy - 6 * k, 14 * k, 14 * k), 125 * 16, 290 * 16)
        p.drawLine(QPointF(cx, cy - 9 * k), QPointF(cx, cy - 1 * k))
    elif kind == "close":
        p.drawLine(QPointF(cx - 5 * k, cy - 5 * k), QPointF(cx + 5 * k, cy + 5 * k))
        p.drawLine(QPointF(cx - 5 * k, cy + 5 * k), QPointF(cx + 5 * k, cy - 5 * k))
    elif kind == "minus":
        p.drawLine(QPointF(cx - 6 * k, cy), QPointF(cx + 6 * k, cy))
    p.restore()


class Toggle(QWidget):
    changed = Signal(bool)

    def __init__(self, value=False):
        super().__init__()
        self.setFixedSize(46, 26)
        self.setCursor(Qt.PointingHandCursor)
        self.value = bool(value)
        self._t = 1.0 if self.value else 0.0
        self.anim = QPropertyAnimation(self, b"t", self)
        self.anim.setDuration(170)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)

    def get_t(self):
        return self._t

    def set_t(self, value):
        self._t = value
        self.update()

    t = Property(float, get_t, set_t)

    def set_value(self, value, animate=False):
        value = bool(value)
        self.value = value
        target = 1.0 if value else 0.0
        self.anim.stop()
        if animate:
            self.anim.setStartValue(self._t)
            self.anim.setEndValue(target)
            self.anim.start()
        else:
            self._t = target
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.set_value(not self.value, True)
            self.changed.emit(self.value)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        track = mix(QColor(255, 255, 255, 40), accent(), self._t)
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), h / 2, h / 2)
        d = h - 6
        x = 3 + (w - d - 6) * self._t
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawEllipse(QRectF(x, 4.5, d, d))
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(QRectF(x, 3, d, d))


class Slider(QWidget):
    changed = Signal(object)

    def __init__(self, low, high, step, value, fmt="{:g}", width=220):
        super().__init__()
        self.low, self.high, self.step = low, high, step
        self.integer = isinstance(step, int) and isinstance(low, int)
        self.value = value
        self.fmt = fmt
        self.setFixedSize(width, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.dragging = False

    def text(self):
        return self.fmt(self.value) if callable(self.fmt) else self.fmt.format(self.value)

    def track(self):
        return QRectF(8, 0, self.width() - 8 - 62, self.height())

    def set_value(self, value):
        self.value = clamp(value, self.low, self.high)
        self.update()

    def pick(self, x):
        tr = self.track()
        frac = clamp((x - tr.left()) / tr.width(), 0.0, 1.0)
        raw = self.low + frac * (self.high - self.low)
        snapped = round(raw / self.step) * self.step
        snapped = clamp(snapped, self.low, self.high)
        value = int(round(snapped)) if self.integer else round(snapped, 4)
        if value != self.value:
            self.value = value
            self.changed.emit(value)
            self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.pick(event.position().x())

    def mouseMoveEvent(self, event):
        if self.dragging:
            self.pick(event.position().x())

    def mouseReleaseEvent(self, event):
        self.dragging = False

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        tr = self.track()
        cy = self.height() / 2
        frac = (self.value - self.low) / float(self.high - self.low)
        x = tr.left() + tr.width() * frac
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 34))
        p.drawRoundedRect(QRectF(tr.left(), cy - 3, tr.width(), 6), 3, 3)
        p.setBrush(accent())
        p.drawRoundedRect(QRectF(tr.left(), cy - 3, max(0.0, x - tr.left()), 6), 3, 3)
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawEllipse(QPointF(x, cy + 1.5), 8, 8)
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(QPointF(x, cy), 8, 8)
        font = QFont(self.font())
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(QColor(255, 255, 255, 170))
        p.drawText(QRectF(self.width() - 58, 0, 58, self.height()), Qt.AlignRight | Qt.AlignVCenter, self.text())


class Segmented(QWidget):
    changed = Signal(str)

    def __init__(self, options, value):
        super().__init__()
        self.options = list(options)
        self.value = value
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setBold(True)
        self.opt_font = font
        fm = QFontMetrics(font)
        self.widths = [fm.horizontalAdvance(o) + 26 for o in self.options]
        self.setFixedSize(sum(self.widths) + 6, 30)
        self.setCursor(Qt.PointingHandCursor)
        self._px = self.offset(self.value)
        self.anim = QPropertyAnimation(self, b"px", self)
        self.anim.setDuration(170)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)

    def get_px(self):
        return self._px

    def set_px(self, value):
        self._px = value
        self.update()

    px = Property(float, get_px, set_px)

    def index(self, value):
        return self.options.index(value) if value in self.options else 0

    def offset(self, value):
        return 3.0 + sum(self.widths[:self.index(value)])

    def set_value(self, value, animate=False):
        self.value = value
        self.anim.stop()
        if animate:
            self.anim.setStartValue(self._px)
            self.anim.setEndValue(self.offset(value))
            self.anim.start()
        else:
            self._px = self.offset(value)
            self.update()

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        x = event.position().x() - 3
        for i, w in enumerate(self.widths):
            if x < w:
                if self.options[i] != self.value:
                    self.set_value(self.options[i], True)
                    self.changed.emit(self.value)
                return
            x -= w

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 18))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 10, 10)
        sel = self.widths[self.index(self.value)]
        p.setBrush(accent())
        p.drawRoundedRect(QRectF(self._px, 3, sel, self.height() - 6), 8, 8)
        p.setFont(self.opt_font)
        x = 3.0
        for option, w in zip(self.options, self.widths):
            active = option == self.value
            p.setPen(QColor(255, 255, 255, 255 if active else 150))
            p.drawText(QRectF(x, 0, w, self.height()), Qt.AlignCenter, option)
            x += w


class ColorPopup(QWidget):
    changed = Signal(str)

    def __init__(self, value):
        super().__init__(None, Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(204, 206)
        color = QColor(value)
        h, s, v, _ = color.getHsvF()
        self.h = max(0.0, h)
        self.s = s
        self.v = v
        self.drag = None
        self.sv = QRectF(14, 14, 176, 120)
        self.hue = QRectF(14, 146, 176, 14)

    def current(self):
        return QColor.fromHsvF(self.h, self.s, self.v)

    def update_from(self, pos):
        if self.drag == "sv":
            self.s = clamp((pos.x() - self.sv.left()) / self.sv.width(), 0.0, 1.0)
            self.v = 1.0 - clamp((pos.y() - self.sv.top()) / self.sv.height(), 0.0, 1.0)
        elif self.drag == "hue":
            self.h = clamp((pos.x() - self.hue.left()) / self.hue.width(), 0.0, 0.999)
        self.changed.emit(self.current().name())
        self.update()

    def mousePressEvent(self, event):
        pos = event.position()
        if self.sv.contains(pos):
            self.drag = "sv"
        elif self.hue.adjusted(0, -6, 0, 6).contains(pos):
            self.drag = "hue"
        else:
            self.drag = None
        if self.drag:
            self.update_from(pos)

    def mouseMoveEvent(self, event):
        if self.drag:
            self.update_from(event.position())

    def mouseReleaseEvent(self, event):
        self.drag = None

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        draw_glass(p, QRectF(self.rect()), 16, 0.97)
        clip = QPainterPath()
        clip.addRoundedRect(self.sv, 8, 8)
        p.save()
        p.setClipPath(clip)
        p.fillRect(self.sv, QColor.fromHsvF(self.h, 1, 1))
        white = QLinearGradient(self.sv.left(), 0, self.sv.right(), 0)
        white.setColorAt(0, QColor(255, 255, 255, 255))
        white.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(self.sv, white)
        black = QLinearGradient(0, self.sv.top(), 0, self.sv.bottom())
        black.setColorAt(0, QColor(0, 0, 0, 0))
        black.setColorAt(1, QColor(0, 0, 0, 255))
        p.fillRect(self.sv, black)
        p.restore()
        hue = QLinearGradient(self.hue.left(), 0, self.hue.right(), 0)
        for i in range(7):
            hue.setColorAt(i / 6.0, QColor.fromHsvF(min(i / 6.0, 0.999), 1, 1))
        p.setPen(Qt.NoPen)
        p.setBrush(hue)
        p.drawRoundedRect(self.hue, 7, 7)
        kx = self.sv.left() + self.s * self.sv.width()
        ky = self.sv.top() + (1 - self.v) * self.sv.height()
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 160), 3))
        p.drawEllipse(QPointF(kx, ky), 6, 6)
        p.setPen(QPen(QColor(255, 255, 255), 1.6))
        p.drawEllipse(QPointF(kx, ky), 6, 6)
        hx = self.hue.left() + self.h * self.hue.width()
        p.setPen(QPen(QColor(0, 0, 0, 160), 3))
        p.drawEllipse(QPointF(hx, self.hue.center().y()), 8, 8)
        p.setPen(QPen(QColor(255, 255, 255), 1.6))
        p.setBrush(self.current())
        p.drawEllipse(QPointF(hx, self.hue.center().y()), 8, 8)
        font = QFont(self.font())
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(QColor(255, 255, 255, 170))
        p.drawText(QRectF(14, 172, 176, 22), Qt.AlignLeft | Qt.AlignVCenter, self.current().name().upper())


class ColorButton(QWidget):
    changed = Signal(str)

    def __init__(self, value="#ffffff"):
        super().__init__()
        self.value = value
        self.popup = None
        self.setFixedSize(38, 24)
        self.setCursor(Qt.PointingHandCursor)

    def set_value(self, value):
        self.value = value
        self.update()

    def pick(self, value):
        self.value = value
        self.changed.emit(value)
        self.update()

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        self.popup = ColorPopup(self.value)
        self.popup.changed.connect(self.pick)
        origin = self.mapToGlobal(QPoint(self.width() - self.popup.width(), self.height() + 6))
        self.popup.move(origin)
        self.popup.show()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.setBrush(QColor(self.value))
        p.drawRoundedRect(r, 8, 8)


class KeyBind(QWidget):
    changed = Signal(int)

    def __init__(self, vk):
        super().__init__()
        self.vk = vk
        self.listening = False
        self.armed = False
        self.setFixedSize(120, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.poll)

    def set_value(self, value):
        self.vk = value
        self.update()

    def stop(self):
        self.listening = False
        LISTENING[0] = False
        self.timer.stop()
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self.listening:
            self.listening = True
            self.armed = False
            LISTENING[0] = True
            self.timer.start()
            self.update()

    def poll(self):
        pressed = winapi.scan_pressed_key()
        if pressed is None:
            self.armed = True
            return
        if not self.armed:
            return
        if pressed == 0x1B:
            self.stop()
            return
        self.vk = pressed
        self.stop()
        self.changed.emit(pressed)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        p.setPen(QPen(accent() if self.listening else QColor(255, 255, 255, 36), 1.2))
        p.setBrush(QColor(255, 255, 255, 16))
        p.drawRoundedRect(r, 10, 10)
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(255, 255, 255, 235 if not self.listening else 160))
        label = "Press a key..." if self.listening else winapi.key_name(self.vk)
        p.drawText(r, Qt.AlignCenter, label)


class TextField(QLineEdit):
    changed = Signal(str)

    def __init__(self, value="", placeholder=""):
        super().__init__(value)
        self.setPlaceholderText(placeholder)
        self.setFixedSize(200, 32)
        self.textEdited.connect(self.changed.emit)

    def set_value(self, value):
        if self.text() != value:
            self.setText(value)


class ActionButton(QWidget):
    clicked = Signal()

    def __init__(self, text, icon, primary=False):
        super().__init__()
        self.text = text
        self.icon = icon
        self.primary = primary
        self.hover = False
        self.down = False
        self.font_ = QFont(self.font())
        self.font_.setPixelSize(13)
        self.font_.setBold(True)
        self.setFixedSize(QFontMetrics(self.font_).horizontalAdvance(text) + 58, 38)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)

    def enterEvent(self, event):
        self.hover = True
        self.update()

    def leaveEvent(self, event):
        self.hover = False
        self.down = False
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.down = True
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.down:
            self.down = False
            self.update()
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        if self.primary:
            base = accent()
            base.setAlpha(230 if not self.down else 170)
        else:
            base = QColor(255, 255, 255, 30 if self.hover else 18)
            if self.down:
                base = QColor(255, 255, 255, 12)
        p.setPen(QPen(QColor(255, 255, 255, 34), 1))
        p.setBrush(base)
        p.drawRoundedRect(r, 14, 14)
        paint_icon(p, self.icon, QRectF(14, 9, 20, 20), QColor(255, 255, 255, 235), 1.8)
        p.setFont(self.font_)
        p.setPen(QColor(255, 255, 255, 240))
        p.drawText(QRectF(38, 0, self.width() - 38, self.height()), Qt.AlignLeft | Qt.AlignVCenter, self.text)


class IconButton(QWidget):
    clicked = Signal()

    def __init__(self, icon, tip=""):
        super().__init__()
        self.icon = icon
        self.hover = False
        self.setFixedSize(30, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tip)
        self.setAttribute(Qt.WA_Hover, True)

    def enterEvent(self, event):
        self.hover = True
        self.update()

    def leaveEvent(self, event):
        self.hover = False
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 26))
            p.drawEllipse(QRectF(1, 1, 28, 28))
        paint_icon(p, self.icon, QRectF(5, 5, 20, 20), QColor(255, 255, 255, 190), 1.6)


class NavItem(QWidget):
    clicked = Signal()

    def __init__(self, text, icon):
        super().__init__()
        self.text = text
        self.icon = icon
        self.selected = False
        self.hover = False
        self.setFixedHeight(40)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)

    def set_selected(self, value):
        self.selected = value
        self.update()

    def enterEvent(self, event):
        self.hover = True
        self.update()

    def leaveEvent(self, event):
        self.hover = False
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0, 0, self.width(), self.height())
        if self.selected:
            fill = accent()
            fill.setAlpha(60)
            p.setPen(QPen(QColor(255, 255, 255, 22), 1))
            p.setBrush(fill)
            p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)
        elif self.hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 14))
            p.drawRoundedRect(r, 12, 12)
        bright = QColor(255, 255, 255, 245 if self.selected else 150)
        paint_icon(p, self.icon, QRectF(12, 10, 20, 20), bright, 1.7)
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setBold(self.selected)
        p.setFont(font)
        p.setPen(bright)
        p.drawText(QRectF(42, 0, self.width() - 42, self.height()), Qt.AlignLeft | Qt.AlignVCenter, self.text)


class StatusChip(QWidget):
    def __init__(self):
        super().__init__()
        self.label = ""
        self.color = QColor(150, 150, 160)
        self.setFixedHeight(28)
        self.font_ = QFont(self.font())
        self.font_.setPixelSize(12)
        self.font_.setBold(True)

    def set_status(self, label, color):
        if label == self.label and color == self.color:
            return
        self.label = label
        self.color = QColor(color)
        self.setFixedWidth(QFontMetrics(self.font_).horizontalAdvance(label) + 40)
        self.updateGeometry()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(255, 255, 255, 26), 1))
        p.setBrush(QColor(255, 255, 255, 14))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 14, 14)
        glow = QColor(self.color)
        glow.setAlpha(70)
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(15, 14), 7, 7)
        p.setBrush(self.color)
        p.drawEllipse(QPointF(15, 14), 3.6, 3.6)
        p.setFont(self.font_)
        p.setPen(QColor(255, 255, 255, 215))
        p.drawText(QRectF(28, 0, self.width() - 28, self.height()), Qt.AlignLeft | Qt.AlignVCenter, self.label)


class Row(QWidget):
    def __init__(self, title, desc="", *controls):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 14, 10)
        layout.setSpacing(10)
        left = QVBoxLayout()
        left.setSpacing(1)
        name = QLabel(title)
        name.setStyleSheet("font-size: 13px; font-weight: 600;")
        left.addWidget(name)
        if desc:
            note = QLabel(desc)
            note.setWordWrap(True)
            note.setStyleSheet("font-size: 11px; color: rgba(255,255,255,110);")
            left.addWidget(note)
        layout.addLayout(left, 1)
        for control in controls:
            layout.addWidget(control, 0, Qt.AlignVCenter)
        self.setMinimumHeight(54)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(255, 255, 255, 18), 1))
        p.setBrush(QColor(255, 255, 255, 12))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 14, 14)


class Page(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        self.box = QVBoxLayout(inner)
        self.box.setContentsMargins(0, 0, 8, 12)
        self.box.setSpacing(8)
        self.setWidget(inner)
        self.viewport().setAutoFillBackground(False)
        self.viewport().setStyleSheet("background: transparent;")
        inner.setStyleSheet("background: transparent;")

    def section(self, text):
        label = QLabel(text.upper())
        label.setStyleSheet("font-size: 11px; font-weight: 700; color: rgba(255,255,255,100); "
                            "padding: 8px 4px 0px 4px; letter-spacing: 1px;")
        self.box.addWidget(label)

    def note(self, text):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setStyleSheet("font-size: 11px; color: rgba(255,255,255,100); padding: 2px 6px;")
        self.box.addWidget(label)

    def add(self, widget):
        self.box.addWidget(widget)

    def finish(self):
        self.box.addStretch(1)
