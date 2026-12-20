import math
import time

import widgets
import winapi
from esp import draw_fov, draw_target, tracer_origin
from icon import make_pixmap
from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget
from widgets import (ActionButton, ColorButton, IconButton, KeyBind, NavItem, Page, Row, Segmented,
                     Slider, StatusChip, TextField, Toggle, draw_glass)

VERSION = "0.2.0"


class GlassWindow(QWidget):
    def __init__(self, settings, radius=24):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.settings = settings
        self.radius = radius

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        draw_glass(p, QRectF(self.rect()), self.radius, self.settings["ui_opacity"] / 100.0)
        self.paint_content(p)

    def paint_content(self, p):
        return None


def bind(settings, key, widget):
    widget.set_value(settings[key])
    widget.changed.connect(lambda value, k=key: settings.set(k, value))
    settings.changed.connect(lambda changed, k=key, w=widget: w.set_value(settings[k]) if changed == k else None)
    return widget


def row(settings, title, desc, *items):
    controls = [bind(settings, key, control) for key, control in items]
    return Row(title, desc, *controls)


def percent(value):
    return "%d%%" % round(value * 100)


class Brand(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(48)
        self.logo = make_pixmap(64)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(QRectF(2, 6, 34, 34).toRect(), self.logo)
        title = QFont(self.font())
        title.setPixelSize(17)
        title.setBold(True)
        p.setFont(title)
        p.setPen(QColor(255, 255, 255, 245))
        p.drawText(QRectF(46, 4, 110, 22), Qt.AlignLeft | Qt.AlignVCenter, "Fluid")
        sub = QFont(self.font())
        sub.setPixelSize(11)
        p.setFont(sub)
        p.setPen(QColor(255, 255, 255, 110))
        p.drawText(QRectF(46, 24, 110, 18), Qt.AlignLeft | Qt.AlignVCenter, "Streamer mode")


class MainWindow(GlassWindow):
    hide_requested = Signal()

    def __init__(self, settings):
        super().__init__(settings, 26)
        self.setFixedSize(780, 500)
        self.drag = None
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        side = QWidget()
        side.setFixedWidth(176)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 18, 14, 16)
        sl.setSpacing(4)
        sl.addWidget(Brand())
        sl.addSpacing(16)
        self.nav = []
        self.titles = []
        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(8, 18, 16, 14)
        cl.setSpacing(10)
        header = QHBoxLayout()
        text = QVBoxLayout()
        text.setSpacing(0)
        self.title = QLabel("")
        self.title.setStyleSheet("font-size: 19px; font-weight: 700;")
        self.subtitle = QLabel("")
        self.subtitle.setStyleSheet("font-size: 12px; color: rgba(255,255,255,110);")
        text.addWidget(self.title)
        text.addWidget(self.subtitle)
        header.addLayout(text)
        header.addStretch(1)
        minimize = IconButton("minus", "Hide")
        close = IconButton("close", "Hide to tray")
        minimize.clicked.connect(self.hide_requested.emit)
        close.clicked.connect(self.hide_requested.emit)
        header.addWidget(minimize)
        header.addWidget(close)
        cl.addLayout(header)
        self.stack = QStackedWidget()
        cl.addWidget(self.stack, 1)
        pages = [
            ("ESP", "eye", "ESP", "Boxes, labels, health and tracers", self.page_esp()),
            ("Aim FOV", "target", "Aim FOV", "The circle drawn around your cursor", self.page_fov()),
            ("Game", "globe", "Game", "Where characters are found in the game", self.page_game()),
            ("Settings", "gear", "Settings", "Interface and hotkeys", self.page_settings()),
        ]
        for index, (name, icon, title, subtitle, page) in enumerate(pages):
            item = NavItem(name, icon)
            item.clicked.connect(lambda i=index: self.select(i))
            sl.addWidget(item)
            self.nav.append(item)
            self.titles.append((title, subtitle))
            self.stack.addWidget(page)
        sl.addStretch(1)
        version = QLabel("v" + VERSION)
        version.setStyleSheet("font-size: 11px; color: rgba(255,255,255,80); padding-left: 6px;")
        sl.addWidget(version)
        outer.addWidget(side)
        outer.addWidget(content, 1)
        self.select(0)

    def select(self, index):
        self.stack.setCurrentIndex(index)
        for i, item in enumerate(self.nav):
            item.set_selected(i == index)
        self.title.setText(self.titles[index][0])
        self.subtitle.setText(self.titles[index][1])

    def page_esp(self):
        s = self.settings
        page = Page()
        page.section("General")
        page.add(row(s, "Enable ESP", "Draw targets on the overlay", ("esp_enabled", Toggle())))
        page.add(row(s, "Max distance", "Targets farther than this are hidden",
                     ("max_distance", Slider(100, 5000, 50, 1500, "{} st"))))
        page.add(row(s, "Team check", "Skip teammates (player characters only)", ("team_check", Toggle())))
        page.add(row(s, "Prediction", "Compensates latency on fast movement",
                     ("predict", Slider(0.0, 1.5, 0.05, 1.0, percent))))
        page.section("Box")
        page.add(row(s, "Box", "Frame around each target", ("box_color", ColorButton()), ("box_enabled", Toggle())))
        page.add(row(s, "Style", "", ("box_style", Segmented(["Full", "Corners"], "Full"))))
        page.add(row(s, "Thickness", "", ("box_thickness", Slider(1.0, 6.0, 0.5, 2.0, "{:g} px"))))
        page.add(row(s, "Rounding", "Full style only", ("box_rounding", Slider(0, 14, 1, 0, "{} px"))))
        page.add(row(s, "Outline", "Dark border for contrast", ("box_outline", Toggle())))
        page.add(row(s, "Fill", "Tint inside the box",
                     ("box_fill_alpha", Slider(5, 80, 1, 30, "{}%", 180)), ("box_fill", Toggle())))
        page.section("Labels")
        page.add(row(s, "Name", "", ("name_color", ColorButton()), ("name_enabled", Toggle())))
        page.add(row(s, "Text size", "", ("name_size", Slider(9, 20, 1, 12, "{} px"))))
        page.add(row(s, "Distance", "", ("distance_color", ColorButton()), ("distance_enabled", Toggle())))
        page.section("Health bar")
        page.add(row(s, "Health bar", "",
                     ("health_side", Segmented(["Left", "Right"], "Left")), ("health_enabled", Toggle())))
        page.section("Tracer")
        page.add(row(s, "Tracer", "Line from the screen to each target",
                     ("tracer_color", ColorButton()), ("tracer_enabled", Toggle())))
        page.add(row(s, "Origin", "", ("tracer_origin", Segmented(["Bottom", "Center", "Top"], "Bottom"))))
        page.add(row(s, "Tracer thickness", "", ("tracer_thickness", Slider(1.0, 4.0, 0.5, 1.0, "{:g} px"))))
        page.finish()
        return page

    def page_fov(self):
        s = self.settings
        page = Page()
        page.section("Circle")
        page.add(row(s, "Show circle", "", ("fov_color", ColorButton()), ("fov_enabled", Toggle())))
        page.add(row(s, "Radius", "Also exposed to scripts as Fluid.Config.FOVRadius",
                     ("fov_radius", Slider(20, 600, 5, 120, "{} px"))))
        page.add(row(s, "Thickness", "", ("fov_thickness", Slider(1.0, 4.0, 0.5, 1.0, "{:g} px"))))
        page.add(row(s, "Filled", "", ("fov_fill_alpha", Slider(3, 60, 1, 14, "{}%", 180)), ("fov_fill", Toggle())))
        page.add(row(s, "Center", "Follow the cursor or stay on the screen center",
                     ("fov_center", Segmented(["Mouse", "Screen"], "Mouse"))))
        page.finish()
        return page

    def page_game(self):
        s = self.settings
        page = Page()
        page.section("Characters")
        page.add(row(s, "Source", "Where targets are collected from",
                     ("source", Segmented(["Auto", "Players", "Folder"], "Auto"))))
        page.add(row(s, "Folder path", "Models inside workspace.<path>, for example Characters",
                     ("folder_path", TextField("Characters", "Characters"))))
        page.note("Auto uses player characters plus the folder. Players uses only Players.Character. "
                  "Folder uses only the models inside the path, which fixes games with custom characters "
                  "such as workspace.Characters. Your own character is skipped automatically.")
        page.finish()
        return page

    def page_settings(self):
        s = self.settings
        page = Page()
        page.section("Interface")
        page.add(row(s, "Toggle key", "Opens and closes this window", ("toggle_key", KeyBind(0x2D))))
        page.add(row(s, "Window opacity", "", ("ui_opacity", Slider(40, 100, 1, 86, "{}%"))))
        page.add(row(s, "Accent color", "", ("ui_accent", ColorButton())))
        page.add(row(s, "Start hidden", "Run in the background on launch", ("start_hidden", Toggle())))
        page.finish()
        return page

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.position().y() < 70:
            self.drag = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self.drag is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag)

    def mouseReleaseEvent(self, event):
        self.drag = None

    def paint_content(self, p):
        p.setPen(QPen(QColor(255, 255, 255, 18), 1))
        p.drawLine(176, 18, 176, self.height() - 18)


class DockWindow(GlassWindow):
    def __init__(self, settings, on_save, on_reset, on_unload):
        super().__init__(settings, 22)
        self.setFixedSize(720, 64)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 13, 14, 13)
        layout.setSpacing(8)
        self.link = StatusChip()
        self.rate = StatusChip()
        layout.addWidget(self.link)
        layout.addWidget(self.rate)
        layout.addStretch(1)
        for text, icon, primary, handler in (("Save", "check", True, on_save), ("Reset", "reset", False, on_reset),
                                             ("Unload", "power", False, on_unload)):
            button = ActionButton(text, icon, primary)
            button.clicked.connect(handler)
            layout.addWidget(button)
        self.set_status("waiting", 60, 0)

    def set_status(self, state, hz, fps):
        labels = {
            "streaming": ("Streaming", "#46d68c"),
            "connected": ("Connected", "#6ab0ff"),
            "waiting": ("Waiting for script", "#f2b84b"),
            "error": ("Server error", "#ff5d6c"),
        }
        label, color = labels[state]
        self.link.set_status(label, color)
        self.rate.set_status("%d Hz  |  %d fps" % (hz, fps), "#9aa3c7")


class PreviewWindow(GlassWindow):
    def __init__(self, settings):
        super().__init__(settings, 26)
        self.setFixedSize(300, 500)
        self.t0 = time.perf_counter()
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.update)

    def showEvent(self, event):
        self.timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def draw_dummy(self, p, rect):
        cx = rect.center().x()
        w, h = rect.width(), rect.height()
        body = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        body.setColorAt(0, QColor(150, 162, 200, 235))
        body.setColorAt(1, QColor(88, 98, 138, 235))
        p.setPen(Qt.NoPen)
        p.setBrush(body)
        head = h * 0.085
        p.drawEllipse(QPointF(cx, rect.top() + head + 2), head, head)
        p.drawRoundedRect(QRectF(cx - w * 0.24, rect.top() + h * 0.2, w * 0.48, h * 0.38), 7, 7)
        p.drawRoundedRect(QRectF(cx - w * 0.46, rect.top() + h * 0.2, w * 0.17, h * 0.36), 6, 6)
        p.drawRoundedRect(QRectF(cx + w * 0.29, rect.top() + h * 0.2, w * 0.17, h * 0.36), 6, 6)
        p.drawRoundedRect(QRectF(cx - w * 0.24, rect.top() + h * 0.6, w * 0.22, h * 0.39), 6, 6)
        p.drawRoundedRect(QRectF(cx + w * 0.02, rect.top() + h * 0.6, w * 0.22, h * 0.39), 6, 6)

    def paint_content(self, p):
        s = self.settings
        title = QFont(self.font())
        title.setPixelSize(19)
        title.setBold(True)
        p.setFont(title)
        p.setPen(QColor(255, 255, 255, 245))
        p.drawText(QRectF(22, 16, 250, 26), Qt.AlignLeft | Qt.AlignVCenter, "Preview")
        sub = QFont(self.font())
        sub.setPixelSize(12)
        p.setFont(sub)
        p.setPen(QColor(255, 255, 255, 110))
        p.drawText(QRectF(22, 40, 250, 18), Qt.AlignLeft | Qt.AlignVCenter, "Live look of your ESP")
        area = QRectF(16, 72, self.width() - 32, self.height() - 72 - 18)
        clip = QPainterPath()
        clip.addRoundedRect(area, 18, 18)
        p.save()
        p.setClipPath(clip)
        bg = QLinearGradient(area.topLeft(), area.bottomRight())
        bg.setColorAt(0, QColor(255, 255, 255, 16))
        bg.setColorAt(1, QColor(255, 255, 255, 6))
        p.fillPath(clip, bg)
        p.setRenderHint(QPainter.Antialiasing)
        t = time.perf_counter() - self.t0
        sway = math.sin(t * 1.1) * 14
        height = area.height() * 0.5
        width = height * 0.42
        cx = area.center().x() + sway
        top = area.center().y() - height / 2 + 8
        dummy = QRectF(cx - width / 2, top, width, height)
        self.draw_dummy(p, dummy)
        box = dummy.adjusted(-5, -5, 5, 5)
        center_x = area.center().x()
        fov_r = min(float(s["fov_radius"]) * 0.42, min(area.width(), area.height()) / 2 - 6)
        draw_fov(p, s, center_x, area.center().y() + 8, fov_r)
        origin = tracer_origin(s, QRectF(area.left(), area.top() + 6, area.width(), area.height() - 12))
        hp = 0.62 + 0.3 * math.sin(t * 0.6)
        draw_target(p, s, box, "Player", 128, hp, origin)
        p.restore()
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(area, 18, 18)


class Shell:
    def __init__(self, main, dock, preview):
        self.main = main
        self.dock = dock
        self.preview = preview
        self.pos = {}
        self.rates = {dock: 11.0, preview: 8.0}
        self.last = time.perf_counter()
        self.shown = False
        self.anims = {}
        self.timer = QTimer(main)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(8)
        self.timer.timeout.connect(self.step)

    def targets(self):
        g = self.main.geometry()
        return {
            self.dock: QPointF(g.x() + (g.width() - self.dock.width()) / 2, g.y() + g.height() + 12),
            self.preview: QPointF(g.x() + g.width() + 12, g.y()),
        }

    def step(self):
        now = time.perf_counter()
        dt = min(0.05, now - self.last)
        self.last = now
        for window, target in self.targets().items():
            current = self.pos.get(window, target)
            k = 1.0 - math.exp(-dt * self.rates[window])
            current = QPointF(current.x() + (target.x() - current.x()) * k,
                              current.y() + (target.y() - current.y()) * k)
            if abs(target.x() - current.x()) < 0.2 and abs(target.y() - current.y()) < 0.2:
                current = QPointF(target)
            self.pos[window] = current
            window.move(int(round(current.x())), int(round(current.y())))

    def fade(self, window, start, end, ms, done=None):
        old = self.anims.get(window)
        if old is not None:
            old.stop()
        anim = QPropertyAnimation(window, b"windowOpacity", window)
        anim.setDuration(ms)
        anim.setStartValue(start)
        anim.setEndValue(end)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        if done is not None:
            anim.finished.connect(done)
        self.anims[window] = anim
        anim.start()

    def show(self):
        self.shown = True
        g = self.main.geometry()
        self.pos[self.dock] = QPointF(g.x() + 40, g.y() + g.height() - 70)
        self.pos[self.preview] = QPointF(g.x() + g.width() - 90, g.y())
        for window in (self.main, self.dock, self.preview):
            window.setWindowOpacity(0.0)
            window.show()
            winapi.set_affinity(int(window.winId()))
        self.last = time.perf_counter()
        self.step()
        self.timer.start()
        for window in (self.main, self.dock, self.preview):
            self.fade(window, 0.0, 1.0, 220)

    def hide(self):
        self.shown = False
        for window in (self.main, self.dock, self.preview):
            self.fade(window, window.windowOpacity(), 0.0, 160, self.finish_hide)

    def finish_hide(self):
        if self.shown:
            return
        for window in (self.main, self.dock, self.preview):
            window.hide()
        self.timer.stop()

    def toggle(self):
        if self.shown:
            self.hide()
        else:
            self.show()
