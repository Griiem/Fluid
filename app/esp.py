import os
import time

import winapi
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget


def qcolor(value, alpha=255):
    color = QColor(value)
    color.setAlpha(alpha)
    return color


def health_color(frac):
    frac = max(0.0, min(1.0, frac))
    return QColor.fromHsvF(frac * 0.34, 0.85, 0.95)


def tracer_origin(s, rect):
    mode = s["tracer_origin"]
    x = rect.center().x()
    if mode == "Top":
        return QPointF(x, rect.top())
    if mode == "Center":
        return QPointF(x, rect.center().y())
    return QPointF(x, rect.bottom())


def box_path(rect, style, rounding):
    path = QPainterPath()
    if style == "Corners":
        length = min(rect.width(), rect.height()) * 0.28
        l, t, r, b = rect.left(), rect.top(), rect.right(), rect.bottom()
        for cx, cy, dx, dy in ((l, t, 1, 1), (r, t, -1, 1), (l, b, 1, -1), (r, b, -1, -1)):
            path.moveTo(cx + dx * length, cy)
            path.lineTo(cx, cy)
            path.lineTo(cx, cy + dy * length)
    elif rounding > 0:
        path.addRoundedRect(rect, rounding, rounding)
    else:
        path.addRect(rect)
    return path


def stroke(p, path, color, width, outline):
    if outline:
        pen = QPen(QColor(0, 0, 0, 170), width + 2)
        pen.setJoinStyle(Qt.MiterJoin)
        pen.setCapStyle(Qt.FlatCap)
        p.setPen(pen)
        p.drawPath(path)
    pen = QPen(color, width)
    pen.setJoinStyle(Qt.MiterJoin)
    pen.setCapStyle(Qt.FlatCap)
    p.setPen(pen)
    p.drawPath(path)


def draw_text(p, text, cx, baseline, size, color):
    font = QFont("Segoe UI")
    font.setPixelSize(int(size))
    font.setBold(True)
    p.setFont(font)
    width = QFontMetricsF(font).horizontalAdvance(text)
    x = cx - width / 2.0
    p.setPen(QColor(0, 0, 0, 210))
    p.drawText(QPointF(x + 1, baseline + 1), text)
    p.setPen(color)
    p.drawText(QPointF(x, baseline), text)


def draw_target(p, s, rect, name, dist, hp, origin):
    thickness = float(s["box_thickness"])
    box_color = qcolor(s["box_color"])
    if s["tracer_enabled"] and origin is not None:
        line = QPainterPath()
        line.moveTo(origin)
        line.lineTo(QPointF(rect.center().x(), rect.bottom()))
        stroke(p, line, qcolor(s["tracer_color"]), float(s["tracer_thickness"]), s["box_outline"])
    if s["box_enabled"]:
        path = box_path(rect, s["box_style"], int(s["box_rounding"]))
        if s["box_fill"]:
            p.setPen(Qt.NoPen)
            p.setBrush(qcolor(s["box_color"], int(s["box_fill_alpha"] * 2.55)))
            if s["box_style"] == "Corners":
                p.drawRect(rect)
            else:
                p.drawPath(box_path(rect, "Full", int(s["box_rounding"])))
            p.setBrush(Qt.NoBrush)
        stroke(p, path, box_color, thickness, s["box_outline"])
    if s["health_enabled"]:
        gap = thickness + 4
        x = rect.left() - gap - 3 if s["health_side"] == "Left" else rect.right() + gap
        back = QRectF(x - 1, rect.top() - 1, 5, rect.height() + 2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 170))
        p.drawRoundedRect(back, 2, 2)
        frac = max(0.0, min(1.0, hp))
        fill_h = rect.height() * frac
        p.setBrush(health_color(frac))
        p.drawRoundedRect(QRectF(x, rect.bottom() - fill_h, 3, fill_h), 1.5, 1.5)
    size = int(s["name_size"])
    if s["name_enabled"] and name:
        draw_text(p, name, rect.center().x(), rect.top() - 6, size, qcolor(s["name_color"]))
    if s["distance_enabled"] and dist >= 0:
        draw_text(p, "%dm" % dist, rect.center().x(), rect.bottom() + size + 4, max(9, size - 1),
                  qcolor(s["distance_color"]))


def draw_fov(p, s, cx, cy, radius):
    if not s["fov_enabled"] or radius <= 0:
        return
    p.setPen(QPen(qcolor(s["fov_color"]), float(s["fov_thickness"])))
    if s["fov_fill"]:
        p.setBrush(qcolor(s["fov_color"], int(s["fov_fill_alpha"] * 2.55)))
    else:
        p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(cx, cy), radius, radius)
    p.setBrush(Qt.NoBrush)


class Predictor:
    def __init__(self):
        self.tracks = {}
        self.t_lua = 0.0
        self.t_recv = 0.0

    def feed(self, data, t_lua, t_recv, jump_limit):
        dt = t_lua - self.t_lua if self.t_lua else 0.0
        tracks = {}
        for key, pos in data.items():
            old = self.tracks.get(key)
            if old and 0.0005 < dt < 0.25 and all(abs(a - b) <= jump_limit for a, b in zip(pos, old[0])):
                vel = tuple(0.6 * ((a - b) / dt) + 0.4 * o for a, b, o in zip(pos, old[0], old[1]))
            else:
                vel = (0.0, 0.0, 0.0, 0.0)
            tracks[key] = (pos, vel)
        self.tracks = tracks
        self.t_lua = t_lua
        self.t_recv = t_recv

    def at(self, key, ahead):
        pos, vel = self.tracks[key]
        return tuple(a + b * ahead for a, b in zip(pos, vel))


class EspOverlay(QWidget):
    def __init__(self, settings, bridge):
        flags = (Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                 | Qt.WindowTransparentForInput)
        super().__init__(None, flags)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.s = settings
        self.bridge = bridge
        self.pred = Predictor()
        self.meta = {}
        self.vw = 1.0
        self.vh = 1.0
        self.seq_fed = -1
        self.items = []
        self.fov = None
        self.prev_bounds = QRectF()
        self.geo = None
        self.active = False
        self.roblox = 0
        self.pid = os.getpid()
        self.hz = 60
        self.fps = 0
        self.frames = 0
        self.next_draw = 0.0
        self.t_win = 0.0
        self.t_hz = 0.0
        self.t_aff = 0.0
        self.t_fps = time.monotonic()
        self.t_full = 0.0
        self.t_place = 0.0
        self.target_count = 0
        self.diag = {"roblox": "not found", "roblox_ok": False, "overlay": "-", "overlay_ok": False, "focus": "-"}
        self.move(-32000, -32000)
        self.resize(8, 8)
        self.show()
        winapi.set_affinity(int(self.winId()))
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(1)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def hwnd(self):
        return int(self.winId())

    def refresh_window(self, now):
        self.roblox = winapi.find_roblox()
        rect = winapi.client_rect(self.roblox) if self.roblox else None
        if rect is None:
            self.active = False
            self.diag.update(roblox="minimized" if self.roblox else "not found", roblox_ok=False,
                             overlay="-", overlay_ok=False, focus="-")
            return
        pid = winapi.window_pid(self.roblox)
        foreground = winapi.foreground_pid()
        self.active = foreground in (pid, self.pid)
        focus = "Roblox" if foreground == pid else ("Fluid" if foreground == self.pid else "another app")
        native = winapi.window_rect(self.hwnd())
        if rect != self.geo or (native != rect and now - self.t_place > 0.25):
            self.geo = rect
            self.t_place = now
            winapi.place_topmost(self.hwnd(), *rect)
            self.update()
        matched = native == rect
        self.diag.update(roblox="%dx%d" % (rect[2], rect[3]), roblox_ok=True,
                         overlay="matched" if matched else "adjusting...", overlay_ok=matched, focus=focus)

    def ingest(self, frame, t_recv):
        try:
            vw, vh = float(frame["vw"]), float(frame["vh"])
            if vw <= 0 or vh <= 0:
                return
            t_lua = float(frame.get("t", t_recv))
            data = {"fov": (float(frame.get("mx", vw / 2)), float(frame.get("my", vh / 2)), 0.0, 0.0)}
            meta = {}
            players = frame.get("p")
            for p in (players if isinstance(players, list) else [])[:80]:
                try:
                    key = "p%s" % p.get("i", len(data))
                    data[key] = (float(p["x"]), float(p["y"]), float(p["w"]), float(p["h"]))
                    meta[key] = (str(p.get("n", "")), int(p.get("d", -1)), float(p.get("hp", 1.0)))
                except (KeyError, TypeError, ValueError, AttributeError):
                    continue
        except (KeyError, TypeError, ValueError, AttributeError):
            return
        self.vw, self.vh, self.meta = vw, vh, meta
        self.pred.feed(data, t_lua, t_recv, 0.35 * vw)

    def compose(self):
        seq, frame, stamp = self.bridge.snapshot()
        if seq != self.seq_fed:
            self.seq_fed = seq
            if isinstance(frame, dict):
                self.ingest(frame, stamp)
        now = time.monotonic()
        live = bool(self.pred.tracks) and now - self.pred.t_recv <= 0.3
        items, fov = [], None
        if self.active and live:
            ahead = min(0.05, (now - self.pred.t_recv + 1.0 / self.hz) * float(self.s["predict"]))
            sx, sy = self.width() / self.vw, self.height() / self.vh
            if self.s["fov_enabled"]:
                mx, my, _, _ = self.pred.at("fov", ahead)
                if self.s["fov_center"] == "Screen":
                    mx, my = self.vw / 2, self.vh / 2
                fov = (mx * sx, my * sy, float(self.s["fov_radius"]) * sx)
            if self.s["esp_enabled"]:
                for key, (name, dist, hp) in self.meta.items():
                    if key not in self.pred.tracks:
                        continue
                    x, y, w, h = self.pred.at(key, ahead)
                    rect = QRectF(x * sx - w * sx / 2, y * sy, w * sx, h * sy)
                    items.append((rect, name, dist, hp))
        self.items, self.fov = items, fov
        self.target_count = len(items)
        bounds = QRectF()
        for rect, _, _, _ in items:
            bounds = bounds.united(rect.adjusted(-110, -40, 110, 44))
            origin = tracer_origin(self.s, QRectF(0, 0, self.width(), self.height()))
            bounds = bounds.united(QRectF(origin, QPointF(rect.center().x(), rect.bottom())).normalized().adjusted(-6, -6, 6, 6))
        if fov:
            r = fov[2] + 6
            bounds = bounds.united(QRectF(fov[0] - r, fov[1] - r, 2 * r, 2 * r))
        region = bounds.united(self.prev_bounds)
        self.prev_bounds = bounds
        if not region.isNull():
            self.update(region.toAlignedRect())
        if now - self.t_full > 2.0:
            self.t_full = now
            self.update()

    def tick(self):
        now = time.monotonic()
        if now < self.next_draw:
            return
        period = 1.0 / max(30, min(self.hz, 360))
        self.next_draw = max(self.next_draw + period, now - period)
        if now - self.t_win > 0.05:
            self.t_win = now
            self.refresh_window(now)
        if now - self.t_hz > 1.0:
            self.t_hz = now
            self.hz = winapi.monitor_hz(self.roblox or self.hwnd())
            self.bridge.hz = self.hz
        if now - self.t_aff > 3.0:
            self.t_aff = now
            winapi.set_affinity(self.hwnd())
        self.compose()
        self.frames += 1
        if now - self.t_fps >= 1.0:
            self.fps = int(round(self.frames / (now - self.t_fps)))
            self.frames = 0
            self.t_fps = now

    def paintEvent(self, event):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(event.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setRenderHint(QPainter.Antialiasing)
        p.setClipRect(event.rect())
        if self.fov:
            draw_fov(p, self.s, *self.fov)
        origin = tracer_origin(self.s, QRectF(0, 0, self.width(), self.height()))
        for rect, name, dist, hp in self.items:
            draw_target(p, self.s, rect, name, dist, hp, origin)
        p.end()
