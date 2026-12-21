import math
import time

import winapi
from glass import paint_glass
from icon import make_pixmap
from PySide6.QtCore import (QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRectF, Qt, QTimer,
                            Signal)
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPolygonF)
from PySide6.QtWidgets import (QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit,
                               QScrollArea, QVBoxLayout, QWidget)
from theme import (HAIR, LISTENING, TEXT, TEXT2, TEXT3, Motion, accent, clamp, font, mix, mono,
                   paint_icon, with_alpha)


class Toggle(QWidget, Motion):
    changed = Signal(bool)

    def __init__(self, value=False):
        QWidget.__init__(self)
        self.value = bool(value)
        self.init_motion(t=1.0 if self.value else 0.0, press=0.0, hover=0.0)
        self.setFixedSize(52, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)

    def set_value(self, value, animate=False):
        self.value = bool(value)
        target = 1.0 if self.value else 0.0
        if animate:
            self.tween("t", target, 420, QEasingCurve.OutBack)
        else:
            self.snap("t", target)

    def enterEvent(self, event):
        self.tween("hover", 1.0, 160)

    def leaveEvent(self, event):
        self.tween("hover", 0.0, 220)
        self.tween("press", 0.0, 160)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.tween("press", 1.0, 120)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.v["press"] > 0.01:
            self.tween("press", 0.0, 260, QEasingCurve.OutBack)
            if self.rect().contains(event.position().toPoint()):
                self.set_value(not self.value, True)
                self.changed.emit(self.value)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        t = self.v["t"]
        off = QColor(255, 255, 255, 40 + int(14 * self.v["hover"]))
        p.setPen(Qt.NoPen)
        p.setBrush(mix(off, accent(), t))
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        diameter = h - 6
        knob_w = diameter + 7 * self.v["press"]
        x = 3 + (w - 6 - knob_w) * t
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawRoundedRect(QRectF(x, 4.6, knob_w, diameter), diameter / 2, diameter / 2)
        p.setBrush(QColor(255, 255, 255))
        p.drawRoundedRect(QRectF(x, 3, knob_w, diameter), diameter / 2, diameter / 2)


class Slider(QWidget, Motion):
    changed = Signal(object)

    def __init__(self, low, high, step, value, fmt="{:g}", width=250):
        QWidget.__init__(self)
        self.low, self.high, self.step = low, high, step
        self.integer = isinstance(step, int) and isinstance(low, int)
        self.value = value
        self.fmt = fmt
        self.dragging = False
        self.init_motion(f=self.fraction(value), press=0.0)
        self.setFixedSize(width, 34)
        self.setCursor(Qt.PointingHandCursor)

    def fraction(self, value):
        return clamp((value - self.low) / float(self.high - self.low), 0.0, 1.0)

    def text(self):
        return self.fmt(self.value) if callable(self.fmt) else self.fmt.format(self.value)

    def track(self):
        return QRectF(12, 0, self.width() - 12 - 74, self.height())

    def set_value(self, value, animate=False):
        self.value = clamp(value, self.low, self.high)
        if animate and not self.dragging:
            self.tween("f", self.fraction(self.value), 360, QEasingCurve.OutCubic)
        else:
            self.snap("f", self.fraction(self.value))

    def pick(self, x):
        tr = self.track()
        frac = clamp((x - tr.left()) / tr.width(), 0.0, 1.0)
        raw = self.low + frac * (self.high - self.low)
        snapped = clamp(round(raw / self.step) * self.step, self.low, self.high)
        value = int(round(snapped)) if self.integer else round(snapped, 4)
        self.snap("f", self.fraction(value))
        if value != self.value:
            self.value = value
            self.changed.emit(value)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.tween("press", 1.0, 160, QEasingCurve.OutBack)
            self.pick(event.position().x())

    def mouseMoveEvent(self, event):
        if self.dragging:
            self.pick(event.position().x())

    def mouseReleaseEvent(self, event):
        self.dragging = False
        self.tween("press", 0.0, 240, QEasingCurve.OutCubic)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        tr = self.track()
        cy = self.height() / 2
        x = tr.left() + tr.width() * self.v["f"]
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 36))
        p.drawRoundedRect(QRectF(tr.left(), cy - 2.5, tr.width(), 5), 2.5, 2.5)
        p.setBrush(accent())
        p.drawRoundedRect(QRectF(tr.left(), cy - 2.5, max(0.0, x - tr.left()), 5), 2.5, 2.5)
        radius = 10.5 + 2.0 * self.v["press"]
        p.setBrush(QColor(0, 0, 0, 80))
        p.drawEllipse(QPointF(x, cy + 1.6), radius, radius)
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(QPointF(x, cy), radius, radius)
        p.setFont(mono(12))
        p.setPen(mix(TEXT2, TEXT, self.v["press"]))
        p.drawText(QRectF(self.width() - 70, 0, 70, self.height()), Qt.AlignRight | Qt.AlignVCenter, self.text())


class Segmented(QWidget, Motion):
    changed = Signal(str)

    def __init__(self, options, value):
        QWidget.__init__(self)
        self.options = list(options)
        self.value = value
        self.opt_font = font(12, QFont.Weight.DemiBold)
        fm = QFontMetrics(self.opt_font)
        self.widths = [fm.horizontalAdvance(o) + 28 for o in self.options]
        self.init_motion(x=self.offset(value), w=self.widths[self.index(value)])
        self.setFixedSize(sum(self.widths) + 6, 32)
        self.setCursor(Qt.PointingHandCursor)

    def index(self, value):
        return self.options.index(value) if value in self.options else 0

    def offset(self, value):
        return 3.0 + sum(self.widths[:self.index(value)])

    def set_value(self, value, animate=False):
        self.value = value
        if animate:
            self.tween("x", self.offset(value), 460, QEasingCurve.OutBack)
            self.tween("w", self.widths[self.index(value)], 460, QEasingCurve.OutBack)
        else:
            self.snap("x", self.offset(value))
            self.snap("w", self.widths[self.index(value)])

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
        p.setPen(QPen(QColor(255, 255, 255, 20), 1))
        p.setBrush(QColor(255, 255, 255, 20))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 11, 11)
        thumb = QRectF(self.v["x"], 3, max(10.0, self.v["w"]), self.height() - 6)
        shade = QLinearGradient(thumb.topLeft(), thumb.bottomLeft())
        shade.setColorAt(0, QColor(255, 255, 255, 96))
        shade.setColorAt(1, QColor(255, 255, 255, 58))
        p.setPen(QPen(QColor(255, 255, 255, 80), 1))
        p.setBrush(shade)
        p.drawRoundedRect(thumb, 9, 9)
        p.setFont(self.opt_font)
        x = 3.0
        for option, w in zip(self.options, self.widths):
            active = option == self.value
            p.setPen(QColor(255, 255, 255, 255 if active else 140))
            p.drawText(QRectF(x, 0, w, self.height()), Qt.AlignCenter, option)
            x += w


class ColorPopup(QWidget, Motion):
    changed = Signal(str)

    def __init__(self, value):
        QWidget.__init__(self, None, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.init_motion(open=0.0)
        self.setFixedSize(216, 214)
        color = QColor(value)
        h, s, v, _ = color.getHsvF()
        self.h = max(0.0, h)
        self.s = s
        self.v_ = v
        self.drag = None
        self.sv = QRectF(16, 16, 184, 124)
        self.hue = QRectF(16, 154, 184, 14)

    def showEvent(self, event):
        self.snap("open", 0.0)
        self.tween("open", 1.0, 320, QEasingCurve.OutBack)
        super().showEvent(event)

    def current(self):
        return QColor.fromHsvF(self.h, self.s, self.v_)

    def update_from(self, pos):
        if self.drag == "sv":
            self.s = clamp((pos.x() - self.sv.left()) / self.sv.width(), 0.0, 1.0)
            self.v_ = 1.0 - clamp((pos.y() - self.sv.top()) / self.sv.height(), 0.0, 1.0)
        elif self.drag == "hue":
            self.h = clamp((pos.x() - self.hue.left()) / self.hue.width(), 0.0, 0.999)
        self.changed.emit(self.current().name())
        self.update()

    def mousePressEvent(self, event):
        pos = event.position()
        if self.sv.contains(pos):
            self.drag = "sv"
        elif self.hue.adjusted(0, -7, 0, 7).contains(pos):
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
        p.setOpacity(clamp(self.v["open"], 0.0, 1.0))
        paint_glass(p, QRectF(self.rect()), 18, None, 190)
        clip = QPainterPath()
        clip.addRoundedRect(self.sv, 9, 9)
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
        ky = self.sv.top() + (1 - self.v_) * self.sv.height()
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 150), 3.2))
        p.drawEllipse(QPointF(kx, ky), 7, 7)
        p.setPen(QPen(QColor(255, 255, 255), 1.8))
        p.drawEllipse(QPointF(kx, ky), 7, 7)
        hx = self.hue.left() + self.h * self.hue.width()
        p.setPen(QPen(QColor(0, 0, 0, 150), 3.2))
        p.drawEllipse(QPointF(hx, self.hue.center().y()), 9, 9)
        p.setPen(QPen(QColor(255, 255, 255), 1.8))
        p.setBrush(self.current())
        p.drawEllipse(QPointF(hx, self.hue.center().y()), 9, 9)
        p.setFont(mono(12))
        p.setPen(TEXT2)
        p.drawText(QRectF(16, 178, 184, 24), Qt.AlignLeft | Qt.AlignVCenter, self.current().name().upper())
        p.setPen(Qt.NoPen)
        p.setBrush(self.current())
        p.drawRoundedRect(QRectF(160, 181, 40, 18), 9, 9)


class ColorSwatch(QWidget, Motion):
    changed = Signal(str)

    def __init__(self, value="#ffffff"):
        QWidget.__init__(self)
        self.value = value
        self.popup = None
        self.init_motion(hover=0.0)
        self.setFixedSize(30, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)

    def set_value(self, value, animate=False):
        self.value = value
        self.update()

    def pick(self, value):
        self.value = value
        self.changed.emit(value)
        self.update()

    def enterEvent(self, event):
        self.tween("hover", 1.0, 180, QEasingCurve.OutBack)

    def leaveEvent(self, event):
        self.tween("hover", 0.0, 220)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        self.popup = ColorPopup(self.value)
        self.popup.changed.connect(self.pick)
        self.popup.move(self.mapToGlobal(QPoint(self.width() - self.popup.width(), self.height() + 8)))
        self.popup.show()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        scale = 1.0 + 0.1 * self.v["hover"]
        c = QPointF(self.width() / 2, self.height() / 2)
        p.setPen(QPen(QColor(255, 255, 255, 190), 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, 12.5 * scale, 12.5 * scale)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.value))
        p.drawEllipse(c, 9.0 * scale, 9.0 * scale)


class KeyCap(QWidget, Motion):
    changed = Signal(int)

    def __init__(self, vk):
        QWidget.__init__(self)
        self.vk = vk
        self.listening = False
        self.armed = False
        self.init_motion(press=0.0)
        self.setFixedSize(112, 34)
        self.setCursor(Qt.PointingHandCursor)
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.poll)

    def set_value(self, value, animate=False):
        self.vk = value
        self.update()

    def stop(self):
        self.listening = False
        LISTENING[0] = False
        self.timer.stop()
        self.tween("press", 0.0, 220, QEasingCurve.OutBack)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self.listening:
            self.listening = True
            self.armed = False
            LISTENING[0] = True
            self.timer.start()
            self.tween("press", 1.0, 140)

    def poll(self):
        self.update()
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
        depth = 3.0 * (1.0 - self.v["press"])
        top = 3.0 - depth
        base = QRectF(0.5, 3.5, self.width() - 1, self.height() - 4)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawRoundedRect(base, 9, 9)
        face = QRectF(0.5, top, self.width() - 1, self.height() - 4)
        shade = QLinearGradient(face.topLeft(), face.bottomLeft())
        shade.setColorAt(0, QColor(255, 255, 255, 70))
        shade.setColorAt(1, QColor(255, 255, 255, 34))
        pulse = 0.5 + 0.5 * math.sin(time.perf_counter() * 7.0) if self.listening else 0.0
        p.setPen(QPen(mix(QColor(255, 255, 255, 70), accent(), pulse), 1.2))
        p.setBrush(shade)
        p.drawRoundedRect(face, 9, 9)
        p.setFont(mono(12, QFont.Weight.DemiBold))
        p.setPen(QColor(255, 255, 255, 170 if self.listening else 245))
        label = "press a key" if self.listening else winapi.key_name(self.vk)
        p.drawText(face, Qt.AlignCenter, label)


class TextField(QLineEdit):
    changed = Signal(str)

    def __init__(self, value="", placeholder=""):
        super().__init__(value)
        self.setPlaceholderText(placeholder)
        self.setFixedSize(200, 34)
        self.setFont(font(13))
        self.textEdited.connect(self.changed.emit)

    def set_value(self, value, animate=False):
        if self.text() != value:
            self.setText(value)


class PillButton(QWidget, Motion):
    clicked = Signal()

    def __init__(self, text, icon, primary=False):
        QWidget.__init__(self)
        self.text = text
        self.icon = icon
        self.primary = primary
        self.label_font = font(13, QFont.Weight.DemiBold)
        self.init_motion(hover=0.0, press=0.0)
        self.setFixedSize(QFontMetrics(self.label_font).horizontalAdvance(text) + 62, 40)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)

    def enterEvent(self, event):
        self.tween("hover", 1.0, 160)

    def leaveEvent(self, event):
        self.tween("hover", 0.0, 220)
        self.tween("press", 0.0, 180)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.tween("press", 1.0, 90)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.v["press"] > 0.01:
            self.tween("press", 0.0, 320, QEasingCurve.OutBack)
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        scale = 1.0 - 0.045 * self.v["press"]
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(scale, scale)
        p.translate(-self.width() / 2, -self.height() / 2)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        if self.primary:
            fill = QLinearGradient(r.topLeft(), r.bottomLeft())
            fill.setColorAt(0, mix(accent().lighter(130), accent(), 0.4))
            fill.setColorAt(1, accent().darker(115))
            p.setBrush(fill)
            p.setPen(QPen(QColor(255, 255, 255, 90), 1))
        else:
            p.setBrush(QColor(255, 255, 255, 22 + int(22 * self.v["hover"])))
            p.setPen(QPen(QColor(255, 255, 255, 46 + int(30 * self.v["hover"])), 1))
        p.drawRoundedRect(r, 20, 20)
        paint_icon(p, self.icon, QRectF(15, 10, 20, 20), QColor(255, 255, 255, 240), 1.8)
        p.setFont(self.label_font)
        p.setPen(QColor(255, 255, 255, 250))
        p.drawText(QRectF(41, 0, self.width() - 41, self.height()), Qt.AlignLeft | Qt.AlignVCenter, self.text)


class IconButton(QWidget, Motion):
    clicked = Signal()

    def __init__(self, icon, tip=""):
        QWidget.__init__(self)
        self.icon = icon
        self.init_motion(hover=0.0)
        self.setFixedSize(32, 32)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tip)
        self.setAttribute(Qt.WA_Hover, True)

    def enterEvent(self, event):
        self.tween("hover", 1.0, 160)

    def leaveEvent(self, event):
        self.tween("hover", 0.0, 240)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, int(34 * self.v["hover"])))
        p.drawEllipse(QRectF(1, 1, 30, 30))
        paint_icon(p, self.icon, QRectF(6, 6, 20, 20), QColor(255, 255, 255, 150 + int(90 * self.v["hover"])), 1.6)


class Rail(QWidget, Motion):
    selected = Signal(int)

    def __init__(self, items):
        QWidget.__init__(self)
        self.items = list(items)
        self.index = 0
        self.logo = make_pixmap(72)
        self.init_motion(y=0.0)
        for i in range(len(self.items)):
            self.v["h%d" % i] = 0.0
        self.setFixedWidth(92)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_Hover, True)
        self.top = 96.0
        self.pitch = 76.0
        self.v["y"] = self.top

    def slot_y(self, i):
        return self.top + i * self.pitch

    def select(self, index, animate=True):
        self.index = index
        if animate:
            self.tween("y", self.slot_y(index), 520, QEasingCurve.OutBack)
        else:
            self.snap("y", self.slot_y(index))

    def hit(self, pos):
        for i in range(len(self.items)):
            if QRectF(8, self.slot_y(i), self.width() - 16, 68).contains(pos):
                return i
        return -1

    def mouseMoveEvent(self, event):
        hit = self.hit(event.position())
        for i in range(len(self.items)):
            self.tween("h%d" % i, 1.0 if i == hit else 0.0, 180)

    def leaveEvent(self, event):
        for i in range(len(self.items)):
            self.tween("h%d" % i, 0.0, 220)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            hit = self.hit(event.position())
            if hit >= 0 and hit != self.index:
                self.select(hit)
                self.selected.emit(hit)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(QRectF(26, 26, 40, 40).toRect(), self.logo)
        pill = QRectF(10, self.v["y"], self.width() - 20, 68)
        shade = QLinearGradient(pill.topLeft(), pill.bottomLeft())
        shade.setColorAt(0, QColor(255, 255, 255, 52))
        shade.setColorAt(1, QColor(255, 255, 255, 24))
        p.setPen(QPen(QColor(255, 255, 255, 56), 1))
        p.setBrush(shade)
        p.drawRoundedRect(pill, 18, 18)
        for i, (name, icon) in enumerate(self.items):
            active = clamp(1.0 - abs(self.v["y"] - self.slot_y(i)) / self.pitch, 0.0, 1.0)
            level = max(active, 0.0)
            color = mix(QColor(255, 255, 255, 140 + int(40 * self.v["h%d" % i])), QColor(255, 255, 255, 255), level)
            paint_icon(p, icon, QRectF(self.width() / 2 - 12, self.slot_y(i) + 12, 24, 24), color, 1.8)
            p.setFont(font(11, QFont.Weight.DemiBold if level > 0.5 else QFont.Weight.Normal))
            p.setPen(color)
            p.drawText(QRectF(0, self.slot_y(i) + 42, self.width(), 18), Qt.AlignHCenter | Qt.AlignVCenter, name)


class TitleBlock(QWidget, Motion):
    def __init__(self):
        QWidget.__init__(self)
        self.title = ""
        self.subtitle = ""
        self.init_motion(s=1.0)
        self.setFixedHeight(66)

    def set_text(self, title, subtitle, animate=True):
        self.title = title
        self.subtitle = subtitle
        if animate:
            self.snap("s", 0.0)
            self.tween("s", 1.0, 520, QEasingCurve.OutCubic)
        else:
            self.snap("s", 1.0)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        s = self.v["s"]
        dx = (1.0 - s) * 26
        p.setOpacity(clamp(s * 1.2, 0.0, 1.0))
        p.setFont(font(28, QFont.Weight.Bold, -0.4))
        p.setPen(TEXT)
        p.drawText(QRectF(dx, 0, self.width(), 38), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.setOpacity(clamp((s - 0.15) * 1.2, 0.0, 1.0))
        p.setFont(font(13))
        p.setPen(TEXT2)
        p.drawText(QRectF(dx * 1.4, 38, self.width(), 22), Qt.AlignLeft | Qt.AlignVCenter, self.subtitle)


class Section(QWidget):
    def __init__(self, text):
        super().__init__()
        self.text = text.upper()
        self.setFixedHeight(30)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setFont(font(11, QFont.Weight.Bold, 1.4))
        p.setPen(TEXT3)
        p.drawText(QRectF(6, 8, self.width(), 20), Qt.AlignLeft | Qt.AlignVCenter, self.text)


class Row(QWidget):
    def __init__(self, title, desc="", *controls):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 8, 16, 8)
        layout.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(2)
        name = QLabel(title)
        name.setFont(font(14, QFont.Weight.DemiBold))
        left.addWidget(name)
        if desc:
            note = QLabel(desc)
            note.setWordWrap(True)
            note.setFont(font(12))
            note.setStyleSheet("color: rgba(236,241,255,120);")
            left.addWidget(note)
        layout.addLayout(left, 1)
        for control in controls:
            layout.addWidget(control, 0, Qt.AlignVCenter)
        self.setMinimumHeight(56)


class Group(QWidget):
    def __init__(self, rows):
        super().__init__()
        self.rows = list(rows)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        for row in self.rows:
            layout.addWidget(row)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        shade = QLinearGradient(r.topLeft(), r.bottomLeft())
        shade.setColorAt(0, QColor(255, 255, 255, 26))
        shade.setColorAt(1, QColor(255, 255, 255, 12))
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(shade)
        p.drawRoundedRect(r, 18, 18)
        p.setPen(QPen(HAIR, 1))
        for row in self.rows[:-1]:
            y = row.y() + row.height()
            p.drawLine(QPointF(18, y), QPointF(self.width() - 12, y))


class Readout(QWidget):
    def __init__(self, text="-"):
        super().__init__()
        self.text = text
        self.color = TEXT
        self.setFixedSize(250, 30)

    def set_text(self, text, color=None):
        if text != self.text or (color is not None and color != self.color):
            self.text = text
            self.color = color if color is not None else TEXT
            self.update()

    def set_value(self, value, animate=False):
        return None

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setFont(mono(12))
        p.setPen(self.color)
        p.drawText(QRectF(0, 0, self.width(), self.height()), Qt.AlignRight | Qt.AlignVCenter, self.text)


class Page(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        self.box = QVBoxLayout(inner)
        self.box.setContentsMargins(0, 0, 10, 18)
        self.box.setSpacing(6)
        self.setWidget(inner)
        self.viewport().setAutoFillBackground(False)
        self.viewport().setStyleSheet("background: transparent;")
        inner.setStyleSheet("background: transparent;")

    def section(self, title, rows, footer=""):
        self.box.addWidget(Section(title))
        self.box.addWidget(Group(rows))
        if footer:
            note = QLabel(footer)
            note.setWordWrap(True)
            note.setFont(font(12))
            note.setStyleSheet("color: rgba(236,241,255,100); padding: 4px 8px 0px 8px;")
            self.box.addWidget(note)

    def finish(self):
        self.box.addStretch(1)


class PageStack(QWidget):
    def __init__(self):
        super().__init__()
        self.pages = []
        self.current = -1
        self.anim = None
        self.effect = None

    def add(self, page):
        page.setParent(self)
        page.hide()
        self.pages.append(page)

    def resizeEvent(self, event):
        for page in self.pages:
            page.setGeometry(0, 0, self.width(), self.height())
        super().resizeEvent(event)

    def show_index(self, index, animate=True):
        if index == self.current:
            return
        previous = self.current
        self.current = index
        for i, page in enumerate(self.pages):
            if i != index:
                page.hide()
        page = self.pages[index]
        page.setGeometry(0, 0, self.width(), self.height())
        page.show()
        if not animate or previous < 0:
            return
        direction = 1 if index > previous else -1
        effect = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(effect)
        fade = QPropertyAnimation(effect, b"opacity", page)
        fade.setDuration(380)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.OutCubic)
        slide = QPropertyAnimation(page, b"pos", page)
        slide.setDuration(520)
        slide.setStartValue(QPoint(0, 34 * direction))
        slide.setEndValue(QPoint(0, 0))
        slide.setEasingCurve(QEasingCurve.OutCubic)
        fade.finished.connect(lambda p_=page: p_.setGraphicsEffect(None))
        self.anim = (fade, slide)
        fade.start()
        slide.start()


class Sparkline(QWidget):
    def __init__(self, label, limit=60):
        super().__init__()
        self.label = label
        self.values = []
        self.limit = limit
        self.ceiling = 60.0
        self.setFixedSize(150, 44)

    def push(self, value, ceiling):
        self.values.append(float(value))
        self.values = self.values[-self.limit:]
        self.ceiling = max(30.0, float(ceiling))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        area = QRectF(0, 14, w, h - 16)
        p.setFont(font(10, QFont.Weight.Bold, 1.2))
        p.setPen(TEXT3)
        p.drawText(QRectF(0, 0, w, 13), Qt.AlignLeft | Qt.AlignVCenter, self.label)
        p.setFont(mono(11))
        p.setPen(TEXT2)
        last = self.values[-1] if self.values else 0
        p.drawText(QRectF(0, 0, w, 13), Qt.AlignRight | Qt.AlignVCenter, "%d" % last)
        p.setPen(QPen(QColor(255, 255, 255, 18), 1))
        p.drawLine(QPointF(0, area.bottom()), QPointF(w, area.bottom()))
        if len(self.values) < 2:
            return
        step = w / float(self.limit - 1)
        x0 = w - step * (len(self.values) - 1)
        points = [QPointF(x0 + i * step, area.bottom() - clamp(v / self.ceiling, 0.0, 1.05) * area.height())
                  for i, v in enumerate(self.values)]
        fill = QPainterPath()
        fill.moveTo(points[0].x(), area.bottom())
        for point in points:
            fill.lineTo(point)
        fill.lineTo(points[-1].x(), area.bottom())
        shade = QLinearGradient(0, area.top(), 0, area.bottom())
        shade.setColorAt(0, with_alpha(accent(), 90))
        shade.setColorAt(1, with_alpha(accent(), 0))
        p.fillPath(fill, shade)
        line = QPainterPath()
        line.moveTo(points[0])
        for point in points[1:]:
            line.lineTo(point)
        p.setPen(QPen(accent().lighter(140), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPath(line)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(points[-1], 2.6, 2.6)


class StatusChip(QWidget):
    def __init__(self):
        super().__init__()
        self.label = ""
        self.sub = ""
        self.color = QColor(150, 150, 160)
        self.setFixedSize(190, 44)

    def set_status(self, label, sub, color):
        if (label, sub, color) == (self.label, self.sub, self.color.name()):
            return
        self.label = label
        self.sub = sub
        self.color = QColor(color)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pulse = 0.5 + 0.5 * math.sin(time.perf_counter() * 3.2)
        p.setPen(Qt.NoPen)
        p.setBrush(with_alpha(self.color, 38 + 34 * pulse))
        p.drawEllipse(QPointF(14, 22), 10 + 3 * pulse, 10 + 3 * pulse)
        p.setBrush(self.color)
        p.drawEllipse(QPointF(14, 22), 4.6, 4.6)
        p.setFont(font(14, QFont.Weight.DemiBold))
        p.setPen(TEXT)
        p.drawText(QRectF(34, 3, self.width() - 34, 22), Qt.AlignLeft | Qt.AlignVCenter, self.label)
        p.setFont(font(11))
        p.setPen(TEXT2)
        p.drawText(QRectF(34, 23, self.width() - 34, 18), Qt.AlignLeft | Qt.AlignVCenter, self.sub)
