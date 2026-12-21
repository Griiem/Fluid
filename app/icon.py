import os
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap


def base_dir():
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def make_pixmap(size):
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    s = float(size)
    bg = QLinearGradient(0, 0, s, s)
    bg.setColorAt(0, QColor("#8f9bff"))
    bg.setColorAt(1, QColor("#4a55d6"))
    p.setPen(Qt.NoPen)
    p.setBrush(bg)
    p.drawRoundedRect(QRectF(s * 0.04, s * 0.04, s * 0.92, s * 0.92), s * 0.24, s * 0.24)
    drop = QPainterPath()
    cx = s / 2
    drop.moveTo(cx, s * 0.17)
    drop.cubicTo(cx + s * 0.07, s * 0.33, cx + s * 0.27, s * 0.44, cx + s * 0.27, s * 0.62)
    drop.cubicTo(cx + s * 0.27, s * 0.78, cx + s * 0.14, s * 0.85, cx, s * 0.85)
    drop.cubicTo(cx - s * 0.14, s * 0.85, cx - s * 0.27, s * 0.78, cx - s * 0.27, s * 0.62)
    drop.cubicTo(cx - s * 0.27, s * 0.44, cx - s * 0.07, s * 0.33, cx, s * 0.17)
    fill = QLinearGradient(0, s * 0.17, 0, s * 0.85)
    fill.setColorAt(0, QColor(255, 255, 255, 255))
    fill.setColorAt(1, QColor(225, 230, 255, 235))
    p.setBrush(fill)
    p.drawPath(drop)
    p.setBrush(QColor(124, 140, 255, 150))
    p.drawEllipse(QPointF(cx - s * 0.09, s * 0.62), s * 0.05, s * 0.075)
    p.end()
    return pix


def load_icon():
    path = os.path.join(base_dir(), "assets", "icon.png")
    if os.path.exists(path):
        pix = QPixmap(path)
        if not pix.isNull():
            return QIcon(pix)
    return QIcon(make_pixmap(256))
