import math
import time

import widgets
import winapi
from character import Avatar
from esp import draw_fov, draw_target, tracer_origin
from glass import paint_glass
from PySide6.QtCore import (QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer, Signal)
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPainterPath,
                           QPen, QRadialGradient)
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from theme import TEXT, TEXT2, Motion, clamp, font, mono
from widgets import (ColorSwatch, Group, IconButton, KeyCap, PageStack, Page, PillButton, Rail,
                     Readout, Row, Segmented, Slider, Sparkline, StatusChip, TextField, TitleBlock,
                     Toggle)

VERSION = "0.3.0"
GAP = 14


class GlassWindow(QWidget):
    def __init__(self, settings, radius=28):
        super().__init__(None, Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.settings = settings
        self.radius = radius
        self.backdrop = None
        self.shell = None

    def set_backdrop(self, image):
        self.backdrop = image
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        tint = self.settings["ui_opacity"] / 100.0 * 255 * 0.92
        paint_glass(p, QRectF(self.rect()), self.radius, self.backdrop, tint)
        self.paint_content(p)

    def paint_content(self, p):
        return None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.shell is not None:
            self.shell.begin_drag(self, event.globalPosition())

    def mouseMoveEvent(self, event):
        if self.shell is not None and self.shell.dragging is self:
            self.shell.drag_to(event.globalPosition())

    def mouseReleaseEvent(self, event):
        if self.shell is not None:
            self.shell.end_drag()


def bind(settings, key, widget):
    widget.set_value(settings[key])
    widget.changed.connect(lambda value, k=key: settings.set(k, value))
    settings.changed.connect(lambda changed, k=key, w=widget: w.set_value(settings[k], True) if changed == k else None)
    return widget


def row(settings, title, desc, *items):
    return Row(title, desc, *[bind(settings, key, control) for key, control in items])


def percent(value):
    return "%d%%" % round(value * 100)


class MainWindow(GlassWindow):
    hide_requested = Signal()

    def __init__(self, settings):
        super().__init__(settings, 30)
        self.setFixedSize(800, 540)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        pages = [
            ("ESP", "eye", "ESP", "Boxes, labels, health bars and tracers", self.page_esp()),
            ("Aim", "target", "Aim FOV", "The circle drawn around your cursor", self.page_fov()),
            ("Game", "globe", "Game", "Which characters get tracked", self.page_game()),
            ("Setup", "gear", "Settings", "Interface, hotkey and diagnostics", self.page_settings()),
        ]
        self.rail = Rail([(name, icon) for name, icon, _, _, _ in pages])
        outer.addWidget(self.rail)
        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(10, 24, 24, 16)
        column.setSpacing(8)
        header = QHBoxLayout()
        self.title = TitleBlock()
        header.addWidget(self.title, 1)
        minimize = IconButton("minus", "Hide")
        close = IconButton("close", "Hide")
        minimize.clicked.connect(self.hide_requested.emit)
        close.clicked.connect(self.hide_requested.emit)
        header.addWidget(minimize, 0, Qt.AlignTop)
        header.addWidget(close, 0, Qt.AlignTop)
        column.addLayout(header)
        self.stack = PageStack()
        column.addWidget(self.stack, 1)
        outer.addWidget(content, 1)
        self.titles = []
        for _, _, title, subtitle, page in pages:
            self.stack.add(page)
            self.titles.append((title, subtitle))
        self.rail.selected.connect(self.select)
        self.select(0, False)

    def select(self, index, animate=True):
        self.stack.show_index(index, animate)
        self.title.set_text(*self.titles[index], animate)
        if self.rail.index != index:
            self.rail.select(index, animate)
        self.selected_index = index

    def page_esp(self):
        s = self.settings
        page = Page()
        page.section("General", [
            row(s, "Enable ESP", "Draw targets on the overlay", ("esp_enabled", Toggle())),
            row(s, "Max distance", "Targets farther than this are hidden",
                ("max_distance", Slider(100, 5000, 50, 1500, "{} st"))),
            row(s, "Team check", "Skip teammates", ("team_check", Toggle())),
            row(s, "Prediction", "Compensates latency on fast movement",
                ("predict", Slider(0.0, 1.5, 0.05, 1.0, percent))),
        ])
        page.section("Box", [
            row(s, "Box", "Frame around each target", ("box_color", ColorSwatch()), ("box_enabled", Toggle())),
            row(s, "Style", "", ("box_style", Segmented(["Full", "Corners"], "Full"))),
            row(s, "Thickness", "", ("box_thickness", Slider(1.0, 6.0, 0.5, 2.0, "{:g} px"))),
            row(s, "Rounding", "Full style only", ("box_rounding", Slider(0, 14, 1, 0, "{} px"))),
            row(s, "Outline", "Dark border for contrast", ("box_outline", Toggle())),
            row(s, "Fill", "Tint inside the box",
                ("box_fill_alpha", Slider(5, 80, 1, 30, "{}%", 200)), ("box_fill", Toggle())),
        ])
        page.section("Labels", [
            row(s, "Name", "", ("name_color", ColorSwatch()), ("name_enabled", Toggle())),
            row(s, "Text size", "", ("name_size", Slider(9, 20, 1, 12, "{} px"))),
            row(s, "Distance", "", ("distance_color", ColorSwatch()), ("distance_enabled", Toggle())),
        ])
        page.section("Health bar", [
            row(s, "Health bar", "", ("health_side", Segmented(["Left", "Right"], "Left")),
                ("health_enabled", Toggle())),
        ])
        page.section("Tracer", [
            row(s, "Tracer", "Line from the screen to each target",
                ("tracer_color", ColorSwatch()), ("tracer_enabled", Toggle())),
            row(s, "Origin", "", ("tracer_origin", Segmented(["Bottom", "Center", "Top"], "Bottom"))),
            row(s, "Thickness", "", ("tracer_thickness", Slider(1.0, 4.0, 0.5, 1.0, "{:g} px"))),
        ])
        page.finish()
        return page

    def page_fov(self):
        s = self.settings
        page = Page()
        page.section("Circle", [
            row(s, "Show circle", "", ("fov_color", ColorSwatch()), ("fov_enabled", Toggle())),
            row(s, "Radius", "Also exposed to scripts as Fluid.Config.FOVRadius",
                ("fov_radius", Slider(20, 600, 5, 120, "{} px"))),
            row(s, "Thickness", "", ("fov_thickness", Slider(1.0, 4.0, 0.5, 1.0, "{:g} px"))),
            row(s, "Filled", "", ("fov_fill_alpha", Slider(3, 60, 1, 14, "{}%", 200)), ("fov_fill", Toggle())),
            row(s, "Center", "Follow the cursor or stay on the screen center",
                ("fov_center", Segmented(["Mouse", "Screen"], "Mouse"))),
        ])
        page.finish()
        return page

    def page_game(self):
        s = self.settings
        page = Page()
        page.section("Targets", [
            row(s, "Players", "Characters of the other players in the server", ("target_players", Toggle())),
            row(s, "Other characters", "NPCs and custom characters, found automatically in any folder",
                ("target_others", Toggle())),
        ], "Characters are detected automatically: player characters plus any model that has a Humanoid, "
           "or that sits inside a folder named like Characters. Your own character is skipped on its own.")
        page.finish()
        return page

    def page_settings(self):
        s = self.settings
        page = Page()
        page.section("Interface", [
            row(s, "Toggle key", "Opens and closes the Fluid windows", ("toggle_key", KeyCap(0xA5))),
            row(s, "Glass tint", "How dark the frosted glass is", ("ui_opacity", Slider(15, 92, 1, 60, "{}%"))),
            row(s, "Glass blur", "Blurs the game behind the windows",
                ("glass_blur", Segmented(["Off", "Soft", "Strong"], "Soft"))),
            row(s, "Accent color", "", ("ui_accent", ColorSwatch())),
            row(s, "Start hidden", "Run in the background on launch", ("start_hidden", Toggle())),
        ])
        page.section("Preview", [
            row(s, "Avatar render", "Downloads your avatar picture from Roblox for the preview",
                ("avatar_render", Toggle())),
        ])
        self.readouts = {name: Readout() for name in ("Roblox window", "Overlay", "Focus", "Lua stream", "Targets")}
        page.section("Diagnostics", [Row(name, "", readout) for name, readout in self.readouts.items()],
                     "If the ESP does not show, send these five lines.")
        page.finish()
        return page

    def update_diag(self, diag):
        ok = QColor(110, 231, 160)
        bad = QColor(255, 120, 120)
        self.readouts["Roblox window"].set_text(diag["roblox"], ok if diag["roblox_ok"] else bad)
        self.readouts["Overlay"].set_text(diag["overlay"], ok if diag["overlay_ok"] else bad)
        self.readouts["Focus"].set_text(diag["focus"])
        self.readouts["Lua stream"].set_text(diag["stream"], ok if diag["stream_ok"] else bad)
        self.readouts["Targets"].set_text(diag["targets"])


class DockWindow(GlassWindow):
    def __init__(self, settings, on_save, on_reset, on_unload):
        super().__init__(settings, 26)
        self.setFixedSize(760, 84)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 0, 20, 0)
        layout.setSpacing(16)
        self.status = StatusChip()
        self.graph = Sparkline("OVERLAY FPS")
        layout.addWidget(self.status)
        layout.addWidget(self.graph)
        layout.addStretch(1)
        for text, icon, primary, handler in (("Save", "check", True, on_save), ("Reset", "reset", False, on_reset),
                                             ("Unload", "power", False, on_unload)):
            button = PillButton(text, icon, primary)
            button.clicked.connect(handler)
            layout.addWidget(button)

    def set_status(self, state, hz, fps, qps):
        names = {
            "streaming": ("Streaming", "%d q/s from the script" % qps, "#34d399"),
            "connected": ("Connected", "waiting for frames", "#60a5fa"),
            "waiting": ("Waiting for script", "run Fluid.luau in the game", "#fbbf24"),
            "error": ("Server error", "port 8765 unavailable", "#f87171"),
        }
        label, sub, color = names[state]
        self.status.set_status(label, sub, color)
        self.graph.push(fps, hz)


class PreviewWindow(GlassWindow, Motion):
    def __init__(self, settings, avatar):
        GlassWindow.__init__(self, settings, 30)
        self.init_motion(reveal=1.0)
        self.avatar = avatar
        self.setFixedSize(330, 540)
        self.t0 = time.perf_counter()
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.update)

    def showEvent(self, event):
        self.timer.start()
        self.snap("reveal", 0.0)
        self.tween("reveal", 1.0, 1100, QEasingCurve.OutCubic)
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def paint_content(self, p):
        s = self.settings
        p.setFont(font(22, QFont.Weight.Bold, -0.3))
        p.setPen(TEXT)
        p.drawText(QRectF(26, 22, 280, 30), Qt.AlignLeft | Qt.AlignVCenter, "Preview")
        p.setFont(font(12))
        p.setPen(TEXT2)
        name = self.avatar.name or "Join a game to load your character"
        p.drawText(QRectF(26, 52, 280, 18), Qt.AlignLeft | Qt.AlignVCenter, name)
        area = QRectF(18, 86, self.width() - 36, self.height() - 86 - 20)
        clip = QPainterPath()
        clip.addRoundedRect(area, 24, 24)
        p.save()
        p.setClipPath(clip)
        p.fillPath(clip, QColor(0, 0, 0, 56))
        t = time.perf_counter() - self.t0
        reveal = clamp(self.v["reveal"], 0.0, 1.0)
        cx = area.center().x()
        spot = QRadialGradient(QPointF(cx, area.center().y() - 30), area.width() * 0.95)
        spot.setColorAt(0, QColor(255, 255, 255, int(46 * reveal)))
        spot.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(area, spot)
        p.setRenderHint(QPainter.Antialiasing)
        use_image = bool(s["avatar_render"])
        fig_h = area.height() * 0.58
        fig_w = min(area.width() * 0.8, fig_h * self.avatar.aspect(use_image))
        sway = math.sin(t * 0.9) * 10
        bob = math.sin(t * 1.7) * 2.0
        feet = area.center().y() + fig_h * 0.5 + 22
        floor = QRadialGradient(QPointF(cx + sway, feet + 4), fig_w * 0.75)
        floor.setColorAt(0, QColor(0, 0, 0, 120))
        floor.setColorAt(1, QColor(0, 0, 0, 0))
        p.save()
        p.translate(cx + sway, feet + 4)
        p.scale(1.0, 0.16)
        p.translate(-(cx + sway), -(feet + 4))
        p.setPen(Qt.NoPen)
        p.setBrush(floor)
        p.drawEllipse(QPointF(cx + sway, feet + 4), fig_w * 0.75, fig_w * 0.75)
        p.restore()
        figure = QRectF(cx + sway - fig_w / 2, feet - fig_h + bob, fig_w, fig_h)
        p.setOpacity(0.35 + 0.65 * reveal)
        drawn = self.avatar.paint(p, figure, use_image)
        p.setOpacity(1.0)
        fov_r = min(float(s["fov_radius"]) * 0.42, min(area.width(), area.height()) / 2 - 8)
        draw_fov(p, s, cx, area.center().y() - 10, fov_r * reveal)
        scale = 0.86 + 0.14 * reveal
        box = drawn.adjusted(-6, -6, 6, 6)
        centre = box.center()
        box = QRectF(centre.x() - box.width() * scale / 2, centre.y() - box.height() * scale / 2,
                     box.width() * scale, box.height() * scale)
        origin = tracer_origin(s, QRectF(area.left(), area.top() + 8, area.width(), area.height() - 16))
        hp = 0.62 + 0.32 * math.sin(t * 0.6)
        p.setOpacity(reveal)
        draw_target(p, s, box, self.avatar.name or "Player", 128, hp * reveal, origin)
        p.restore()
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(area, 24, 24)


class Spring:
    def __init__(self, stiffness, damping_ratio):
        self.k = stiffness
        self.c = 2.0 * damping_ratio * math.sqrt(stiffness)
        self.x = self.y = 0.0
        self.vx = self.vy = 0.0

    def place(self, x, y):
        self.x, self.y = x, y
        self.vx = self.vy = 0.0

    def advance(self, tx, ty, dt):
        steps = max(1, int(dt / 0.004) + 1)
        h = dt / steps
        for _ in range(steps):
            self.vx += (self.k * (tx - self.x) - self.c * self.vx) * h
            self.vy += (self.k * (ty - self.y) - self.c * self.vy) * h
            self.x += self.vx * h
            self.y += self.vy * h
        if abs(tx - self.x) < 0.08 and abs(ty - self.y) < 0.08 and abs(self.vx) < 1 and abs(self.vy) < 1:
            self.place(tx, ty)


class Shell:
    def __init__(self, main, dock, preview, on_affinity_fail=None):
        self.main = main
        self.dock = dock
        self.preview = preview
        self.windows = (main, dock, preview)
        self.springs = {main: Spring(520, 0.92), dock: Spring(190, 0.62), preview: Spring(140, 0.58)}
        self.anchor = QPointF(0, 0)
        self.placed = False
        self.dragging = None
        self.grab = QPointF(0, 0)
        self.shown = False
        self.intro = 0.0
        self.last = time.perf_counter()
        self.anims = {}
        self.on_affinity_fail = on_affinity_fail
        self.timer = QTimer(main)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(8)
        self.timer.timeout.connect(self.step)
        for window in self.windows:
            window.shell = self

    def offsets(self):
        return {
            self.main: QPointF(0, 0),
            self.dock: QPointF((self.main.width() - self.dock.width()) / 2, self.main.height() + GAP),
            self.preview: QPointF(self.main.width() + GAP, 0),
        }

    def targets(self):
        offsets = self.offsets()
        lift = self.intro
        return {w: QPointF(self.anchor.x() + offsets[w].x(), self.anchor.y() + offsets[w].y() + (lift if w is self.main else 0.0))
                for w in self.windows}

    def center_anchor(self):
        area = QGuiApplication.primaryScreen().availableGeometry()
        total_w = self.main.width() + GAP + self.preview.width()
        total_h = self.main.height() + GAP + self.dock.height()
        self.anchor = QPointF(area.center().x() - total_w / 2, area.center().y() - total_h / 2)

    def begin_drag(self, window, global_pos):
        spring = self.springs[window]
        self.dragging = window
        self.grab = QPointF(global_pos.x() - spring.x, global_pos.y() - spring.y)

    def drag_to(self, global_pos):
        window = self.dragging
        if window is None:
            return
        wanted = QPointF(global_pos.x() - self.grab.x(), global_pos.y() - self.grab.y())
        offset = self.offsets()[window]
        self.anchor = QPointF(wanted.x() - offset.x(), wanted.y() - offset.y())

    def end_drag(self):
        self.dragging = None

    def step(self):
        now = time.perf_counter()
        dt = min(0.05, now - self.last)
        self.last = now
        for window, target in self.targets().items():
            spring = self.springs[window]
            if window is self.dragging:
                spring.place(target.x(), target.y())
            else:
                spring.advance(target.x(), target.y(), dt)
            window.move(int(round(spring.x)), int(round(spring.y)))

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
        if not self.placed:
            self.center_anchor()
            self.placed = True
        offsets = self.offsets()
        base = self.anchor
        self.springs[self.main].place(base.x(), base.y() + 26)
        self.springs[self.dock].place(base.x() + offsets[self.dock].x() + 70, base.y() + self.main.height() - 70)
        self.springs[self.preview].place(base.x() + self.main.width() - 120, base.y())
        for window in (self.dock, self.preview, self.main):
            window.setWindowOpacity(0.0)
            window.show()
            if not winapi.set_affinity(int(window.winId())) and self.on_affinity_fail:
                self.on_affinity_fail()
        self.last = time.perf_counter()
        self.step()
        self.timer.start()
        for index, window in enumerate((self.main, self.dock, self.preview)):
            QTimer.singleShot(index * 70, lambda w=window: self.shown and self.fade(w, 0.0, 1.0, 340))

    def hide(self):
        self.shown = False
        for window in self.windows:
            self.fade(window, window.windowOpacity(), 0.0, 200, self.finish_hide)

    def finish_hide(self):
        if self.shown:
            return
        for window in self.windows:
            window.hide()
        self.timer.stop()

    def toggle(self):
        if self.shown:
            self.hide()
        else:
            self.show()
