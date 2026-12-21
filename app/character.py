import json
import os
import threading
import time
import urllib.request

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QColor, QImage, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF)

THUMB_URL = "https://thumbnails.roblox.com/v1/users/avatar?userIds=%d&size=420x420&format=Png&isCircular=false"


def alpha_bbox(image):
    alpha = image.convertToFormat(QImage.Format_Alpha8)
    width, height = alpha.width(), alpha.height()
    stride = alpha.bytesPerLine()
    data = bytes(alpha.constBits())
    top, bottom, left, right = None, None, width, 0
    for y in range(height):
        row = data[y * stride:y * stride + width]
        stripped = row.lstrip(b"\x00")
        if not stripped:
            continue
        first = width - len(stripped)
        last = len(row.rstrip(b"\x00")) - 1
        if top is None:
            top = y
        bottom = y
        left = min(left, first)
        right = max(right, last)
    if top is None:
        return None
    return left, top, right - left + 1, bottom - top + 1


def crop_to_content(image):
    box = alpha_bbox(image)
    if box is None:
        return image
    return image.copy(*box)


class AvatarLoader(QObject):
    loaded = Signal(QImage)

    def __init__(self, cache_dir):
        super().__init__()
        self.cache_dir = cache_dir
        self.user_id = 0
        self.busy = False

    def request(self, user_id):
        if not user_id or user_id == self.user_id:
            return
        self.user_id = user_id
        threading.Thread(target=self.work, args=(user_id,), daemon=True).start()

    def cache_path(self, user_id):
        return os.path.join(self.cache_dir, "avatar_%d.png" % user_id)

    def work(self, user_id):
        image = QImage(self.cache_path(user_id))
        if image.isNull():
            image = self.download(user_id)
            if image is not None and not image.isNull():
                try:
                    os.makedirs(self.cache_dir, exist_ok=True)
                    image.save(self.cache_path(user_id))
                except OSError:
                    pass
        if image is not None and not image.isNull() and user_id == self.user_id:
            self.loaded.emit(image)

    def download(self, user_id):
        headers = {"User-Agent": "Fluid"}
        try:
            for _ in range(6):
                request = urllib.request.Request(THUMB_URL % user_id, headers=headers)
                with urllib.request.urlopen(request, timeout=6) as response:
                    payload = json.loads(response.read())
                item = payload["data"][0]
                if item.get("state") == "Completed" and item.get("imageUrl"):
                    request = urllib.request.Request(item["imageUrl"], headers=headers)
                    with urllib.request.urlopen(request, timeout=8) as response:
                        return crop_to_content(QImage.fromData(response.read()))
                time.sleep(1.5)
        except Exception:
            return None
        return None


class Avatar:
    def __init__(self):
        self.parts = []
        self.name = ""
        self.user_id = 0
        self.pixmap = None

    def set_me(self, me):
        parts = []
        try:
            self.user_id = int(me.get("id", 0))
            self.name = str(me.get("name", ""))
            for raw in (me.get("parts") or [])[:90]:
                points = [float(v) for v in raw["p"]][:32]
                if len(points) < 6 or len(points) % 2:
                    continue
                parts.append({
                    "c": QColor(str(raw.get("c", "#9aa3b5"))),
                    "k": str(raw.get("k", "box")),
                    "n": str(raw.get("n", "")),
                    "z": float(raw.get("z", 0)),
                    "p": points,
                })
        except (AttributeError, KeyError, TypeError, ValueError):
            return False
        parts.sort(key=lambda item: -item["z"])
        self.parts = parts
        return True

    def set_image(self, image):
        self.pixmap = QPixmap.fromImage(image)

    def bounds(self):
        xs, ys = [], []
        for part in self.parts:
            xs.extend(part["p"][0::2])
            ys.extend(part["p"][1::2])
        if not xs:
            return None
        return min(xs), min(ys), max(xs), max(ys)

    def aspect(self, use_image):
        if use_image and self.pixmap is not None and not self.pixmap.isNull():
            return self.pixmap.width() / float(self.pixmap.height())
        box = self.bounds()
        if box and box[3] > box[1]:
            return (box[2] - box[0]) / (box[3] - box[1])
        return 0.45

    def paint(self, p, rect, use_image):
        if use_image and self.pixmap is not None and not self.pixmap.isNull():
            return self.paint_image(p, rect)
        if self.parts:
            return self.paint_parts(p, rect)
        return paint_mannequin(p, rect)

    def paint_image(self, p, rect):
        scale = min(rect.width() / self.pixmap.width(), rect.height() / self.pixmap.height())
        w, h = self.pixmap.width() * scale, self.pixmap.height() * scale
        target = QRectF(rect.center().x() - w / 2, rect.bottom() - h, w, h)
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(target, self.pixmap, QRectF(self.pixmap.rect()))
        p.restore()
        return target

    def paint_parts(self, p, rect):
        box = self.bounds()
        bw, bh = box[2] - box[0], box[3] - box[1]
        scale = min(rect.width() / bw, rect.height() / bh)
        w, h = bw * scale, bh * scale
        left, top = rect.center().x() - w / 2, rect.bottom() - h
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        for part in self.parts:
            pts = part["p"]
            poly = QPolygonF([QPointF(left + (pts[i] - box[0]) * scale, top + (box[3] - pts[i + 1]) * scale)
                              for i in range(0, len(pts), 2)])
            bounds = poly.boundingRect()
            fill = QLinearGradient(bounds.topLeft(), bounds.bottomLeft())
            fill.setColorAt(0, part["c"].lighter(118))
            fill.setColorAt(1, part["c"].darker(112))
            p.setPen(QPen(part["c"].darker(170), 1.0))
            p.setBrush(fill)
            if part["k"] == "ball":
                p.drawEllipse(bounds)
            elif part["k"] == "mesh":
                p.drawRoundedRect(bounds, bounds.width() * 0.22, bounds.width() * 0.22)
            else:
                p.drawPolygon(poly)
            if part["n"] == "Head":
                self.paint_face(p, bounds)
        p.restore()
        return QRectF(left, top, w, h)

    def paint_face(self, p, bounds):
        c = bounds.center()
        r = bounds.width()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(30, 30, 36, 220))
        p.drawEllipse(QPointF(c.x() - r * 0.18, c.y() - r * 0.06), r * 0.055, r * 0.075)
        p.drawEllipse(QPointF(c.x() + r * 0.18, c.y() - r * 0.06), r * 0.055, r * 0.075)
        p.setPen(QPen(QColor(30, 30, 36, 220), max(1.0, r * 0.045), Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(c.x() - r * 0.2, c.y() + r * 0.0, r * 0.4, r * 0.26), 200 * 16, 140 * 16)


def paint_mannequin(p, rect):
    h = rect.height()
    w = min(rect.width(), h * 0.5)
    cx = rect.center().x()
    top = rect.top()
    body = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    body.setColorAt(0, QColor(190, 198, 222, 235))
    body.setColorAt(1, QColor(110, 120, 150, 235))
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(body)
    head = h * 0.085
    p.drawEllipse(QPointF(cx, top + head + 2), head, head)
    p.drawRoundedRect(QRectF(cx - w * 0.24, top + h * 0.2, w * 0.48, h * 0.38), 7, 7)
    p.drawRoundedRect(QRectF(cx - w * 0.46, top + h * 0.2, w * 0.17, h * 0.36), 6, 6)
    p.drawRoundedRect(QRectF(cx + w * 0.29, top + h * 0.2, w * 0.17, h * 0.36), 6, 6)
    p.drawRoundedRect(QRectF(cx - w * 0.24, top + h * 0.6, w * 0.22, h * 0.39), 6, 6)
    p.drawRoundedRect(QRectF(cx + w * 0.02, top + h * 0.6, w * 0.22, h * 0.39), 6, 6)
    p.restore()
    return QRectF(cx - w / 2, top, w, h)
