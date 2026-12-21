import math

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen

_accent = [QColor("#0a84ff")]
LISTENING = [False]

TEXT = QColor(246, 248, 253, 248)
TEXT2 = QColor(236, 241, 255, 150)
TEXT3 = QColor(236, 241, 255, 88)
HAIR = QColor(255, 255, 255, 24)

FAMILIES = ["Segoe UI Variable Display", "Segoe UI Variable Text", "Segoe UI", "SF Pro Display",
            "Helvetica Neue", "Arial"]
MONO_FAMILIES = ["Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Courier New"]

STYLE = """
QLabel { color: #f6f8fd; background: transparent; }
QToolTip { color: #f6f8fd; background: #15171f; border: 1px solid #343846; padding: 5px 8px; border-radius: 6px; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 4px 2px 4px 2px; }
QScrollBar::handle:vertical { background: rgba(255,255,255,46); border-radius: 3px; min-height: 36px; }
QScrollBar::handle:vertical:hover { background: rgba(255,255,255,96); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QLineEdit { color: #f6f8fd; background: rgba(255,255,255,16); border: 1px solid rgba(255,255,255,30);
            border-radius: 10px; padding: 6px 10px; selection-background-color: rgba(10,132,255,160); }
QLineEdit:focus { border: 1px solid rgba(255,255,255,120); }
"""


def accent():
    return QColor(_accent[0])


def set_accent(value):
    _accent[0] = QColor(value)


def font(px, weight=QFont.Weight.Normal, spacing=0.0):
    f = QFont()
    f.setFamilies(FAMILIES)
    f.setPixelSize(px)
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return f


def mono(px, weight=QFont.Weight.Medium):
    f = QFont()
    f.setFamilies(MONO_FAMILIES)
    f.setPixelSize(px)
    f.setWeight(weight)
    return f


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t), int(a.alpha() + (b.alpha() - a.alpha()) * t))


def clamp(value, low, high):
    return max(low, min(high, value))


def with_alpha(color, alpha):
    c = QColor(color)
    c.setAlpha(int(clamp(alpha, 0, 255)))
    return c


class Motion:
    def init_motion(self, **initial):
        self.v = dict(initial)
        self.tweens = {}

    def tween(self, key, end, ms=240, curve=QEasingCurve.OutCubic):
        anim = self.tweens.get(key)
        if anim is None:
            anim = QVariantAnimation(self)
            anim.valueChanged.connect(lambda value, k=key: self.tween_set(k, value))
            self.tweens[key] = anim
        anim.stop()
        anim.setStartValue(float(self.v.get(key, end)))
        anim.setEndValue(float(end))
        anim.setDuration(ms)
        anim.setEasingCurve(curve)
        anim.start()

    def snap(self, key, value):
        anim = self.tweens.get(key)
        if anim is not None:
            anim.stop()
        self.v[key] = float(value)
        self.update()

    def tween_set(self, key, value):
        self.v[key] = float(value)
        self.update()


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
