import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import widgets
import winapi
from esp import EspOverlay
from icon import load_icon
from PySide6.QtCore import QLockFile, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QAction, QFont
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
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(widgets.STYLE)
    icon = load_icon()
    app.setWindowIcon(icon)

    lock_dir = QStandardPaths.writableLocation(QStandardPaths.TempLocation)
    lock = QLockFile(os.path.join(lock_dir, "fluid.lock"))
    if not lock.tryLock(100):
        return 0

    settings = Settings()
    widgets.set_accent(settings["ui_accent"])
    bridge = Bridge()
    bridge.hz = 60
    bridge.set_cfg(lua_config(settings))
    bridge.start()

    overlay = EspOverlay(settings, bridge)

    def save():
        settings.save()

    def reset():
        settings.reset()

    def unload():
        settings.save()
        app.quit()

    main_window = MainWindow(settings)
    dock = DockWindow(settings, save, reset, unload)
    preview = PreviewWindow(settings)
    shell = Shell(main_window, dock, preview)
    main_window.hide_requested.connect(shell.hide)

    push_timer = QTimer()
    push_timer.setSingleShot(True)
    push_timer.setInterval(120)
    push_timer.timeout.connect(lambda: bridge.set_cfg(lua_config(settings)))

    def on_changed(key):
        if key in LUA_KEYS:
            push_timer.start()
        if key == "ui_accent":
            widgets.set_accent(settings["ui_accent"])
        if key in ("ui_accent", "ui_opacity"):
            for widget in app.allWidgets():
                widget.update()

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

    state = {"down": False}

    def poll_hotkey():
        down = winapi.key_down(settings["toggle_key"])
        if down and not state["down"] and not widgets.LISTENING[0]:
            shell.toggle()
        state["down"] = down

    hotkey_timer = QTimer()
    hotkey_timer.setInterval(16)
    hotkey_timer.timeout.connect(poll_hotkey)
    hotkey_timer.start()

    def refresh_status():
        stamp = bridge.snapshot()[2]
        age = time.monotonic() - stamp if stamp else 999.0
        if bridge.error:
            status = "error"
        elif bridge.connected() and age < 1.0:
            status = "streaming"
        elif bridge.connected():
            status = "connected"
        else:
            status = "waiting"
        dock.set_status(status, overlay.hz, overlay.fps)

    status_timer = QTimer()
    status_timer.setInterval(500)
    status_timer.timeout.connect(refresh_status)
    status_timer.start()

    if not settings["start_hidden"]:
        shell.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
