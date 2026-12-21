import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import theme
import winapi
from character import Avatar, AvatarLoader
from esp import EspOverlay
from glass import Backdrop
from icon import load_icon
from PySide6.QtCore import QLockFile, QStandardPaths, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon
from server import Bridge
from settings import LUA_KEYS, Settings, config_path, lua_config
from ui import DockWindow, MainWindow, PreviewWindow, Shell


def install_excepthook():
    folder = os.path.dirname(config_path())

    def hook(kind, value, tb):
        try:
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, "fluid.log"), "a", encoding="utf-8") as handle:
                handle.write("".join(traceback.format_exception(kind, value, tb)) + "\n")
        except OSError:
            pass

    sys.excepthook = hook


def main():
    install_excepthook()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Fluid")
    app.setFont(theme.font(13))
    app.setStyleSheet(theme.STYLE)
    icon = load_icon()
    app.setWindowIcon(icon)

    lock_dir = QStandardPaths.writableLocation(QStandardPaths.TempLocation)
    lock = QLockFile(os.path.join(lock_dir, "fluid.lock"))
    if not lock.tryLock(100):
        return 0

    settings = Settings()
    theme.set_accent(settings["ui_accent"])
    bridge = Bridge()
    bridge.set_cfg(lua_config(settings))
    bridge.start()

    overlay = EspOverlay(settings, bridge)
    avatar = Avatar()
    loader = AvatarLoader(os.path.join(os.path.dirname(config_path())))
    loader.loaded.connect(avatar.set_image)

    def save():
        settings.save()

    def reset():
        settings.reset()

    def unload():
        settings.save()
        app.quit()

    main_window = MainWindow(settings)
    dock = DockWindow(settings, save, reset, unload)
    preview = PreviewWindow(settings, avatar)
    backdrop = Backdrop(settings)
    for window in (main_window, dock, preview):
        backdrop.register(window)
    shell = Shell(main_window, dock, preview, backdrop.disable)
    main_window.hide_requested.connect(shell.hide)

    push_timer = QTimer()
    push_timer.setSingleShot(True)
    push_timer.setInterval(120)
    push_timer.timeout.connect(lambda: bridge.set_cfg(lua_config(settings)))

    def on_changed(key):
        if key in LUA_KEYS:
            push_timer.start()
        if key == "ui_accent":
            theme.set_accent(settings["ui_accent"])
        if key in ("ui_accent", "ui_opacity", "glass_blur"):
            for widget in app.allWidgets():
                widget.update()
        if key == "avatar_render" and settings["avatar_render"] and avatar.user_id:
            loader.user_id = 0
            loader.request(avatar.user_id)

    settings.changed.connect(on_changed)

    tray = QSystemTrayIcon(icon)
    tray.setToolTip("Fluid")
    menu = QMenu()
    toggle_action = QAction("Show / Hide", menu)
    toggle_action.triggered.connect(shell.toggle)
    quit_action = QAction("Quit", menu)
    quit_action.triggered.connect(unload)
    menu.addAction(toggle_action)
    menu.addSeparator()
    menu.addAction(quit_action)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: shell.toggle() if reason == QSystemTrayIcon.Trigger else None)
    tray.show()

    state = {"down": False, "me_seq": -1, "qps": 0, "t": time.monotonic()}

    def poll_hotkey():
        down = winapi.key_down(settings["toggle_key"])
        if down and not state["down"] and not theme.LISTENING[0]:
            shell.toggle()
        state["down"] = down

    hotkey_timer = QTimer()
    hotkey_timer.setInterval(16)
    hotkey_timer.timeout.connect(poll_hotkey)
    hotkey_timer.start()

    def refresh_status():
        now = time.monotonic()
        elapsed = max(0.001, now - state["t"])
        state["t"] = now
        qps = int(round(bridge.take_count() / elapsed))
        stamp = bridge.snapshot()[2]
        age = now - stamp if stamp else 999.0
        if bridge.error:
            status = "error"
        elif bridge.connected() and age < 1.0:
            status = "streaming"
        elif bridge.connected():
            status = "connected"
        else:
            status = "waiting"
        dock.set_status(status, overlay.hz, overlay.fps, qps)
        if bridge.me_seq != state["me_seq"]:
            state["me_seq"] = bridge.me_seq
            if isinstance(bridge.me, dict) and avatar.set_me(bridge.me) and settings["avatar_render"]:
                loader.request(avatar.user_id)
        diag = dict(overlay.diag)
        diag["stream"] = "%d frames/s" % qps if qps else ("connected, no frames" if bridge.connected() else "no script")
        diag["stream_ok"] = qps > 0
        diag["targets"] = str(overlay.target_count)
        main_window.update_diag(diag)

    status_timer = QTimer()
    status_timer.setInterval(500)
    status_timer.timeout.connect(refresh_status)
    status_timer.start()

    if not settings["start_hidden"]:
        shell.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
