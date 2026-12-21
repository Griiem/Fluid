import json
import os

from PySide6.QtCore import QObject, QTimer, Signal

CONFIG_VERSION = 2

DEFAULTS = {
    "config_version": CONFIG_VERSION,
    "esp_enabled": True,
    "max_distance": 1500,
    "team_check": False,
    "predict": 1.0,
    "target_players": True,
    "target_others": True,
    "box_enabled": True,
    "box_style": "Full",
    "box_color": "#ff4d5e",
    "box_thickness": 2.0,
    "box_rounding": 0,
    "box_outline": True,
    "box_fill": False,
    "box_fill_alpha": 30,
    "name_enabled": True,
    "name_color": "#ffffff",
    "name_size": 12,
    "distance_enabled": True,
    "distance_color": "#c9cdd8",
    "health_enabled": True,
    "health_side": "Left",
    "tracer_enabled": False,
    "tracer_origin": "Bottom",
    "tracer_color": "#ffffff",
    "tracer_thickness": 1.0,
    "fov_enabled": True,
    "fov_radius": 120,
    "fov_color": "#ffffff",
    "fov_thickness": 1.0,
    "fov_fill": False,
    "fov_fill_alpha": 14,
    "fov_center": "Mouse",
    "ui_opacity": 60,
    "ui_accent": "#0a84ff",
    "glass_blur": "Soft",
    "avatar_render": True,
    "toggle_key": 0xA5,
    "start_hidden": False,
}

LUA_KEYS = {"esp_enabled", "max_distance", "team_check", "fov_radius", "target_players", "target_others"}
KEEP_ON_RESET = {"toggle_key", "config_version"}
MIGRATED_AWAY = {1: {"toggle_key"}}


def config_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Fluid", "config.json")


def lua_config(s):
    return {
        "ESP": bool(s["esp_enabled"]),
        "MaxDistance": int(s["max_distance"]),
        "TeamCheck": bool(s["team_check"]),
        "FOVRadius": int(s["fov_radius"]),
        "Players": bool(s["target_players"]),
        "Others": bool(s["target_others"]),
    }


def compatible(default, value):
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, (int, float)):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, type(default))


class Settings(QObject):
    changed = Signal(str)

    def __init__(self, path=None):
        super().__init__()
        self.path = path or config_path()
        self.data = dict(DEFAULTS)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.save)
        self.load()

    def __getitem__(self, key):
        return self.data[key]

    def set(self, key, value):
        if self.data.get(key) == value:
            return
        self.data[key] = value
        self.changed.emit(key)
        self.timer.start()

    def reset(self):
        for key, value in DEFAULTS.items():
            if key not in KEEP_ON_RESET:
                self.set(key, value)

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                stored = json.load(handle)
        except (OSError, ValueError):
            return
        if not isinstance(stored, dict):
            return
        version = stored.get("config_version", 1)
        dropped = set()
        for old_version, keys in MIGRATED_AWAY.items():
            if version <= old_version:
                dropped |= keys
        for key, default in DEFAULTS.items():
            if key in dropped or key == "config_version":
                continue
            if key in stored and compatible(default, stored[key]):
                self.data[key] = stored[key]

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as handle:
                json.dump(self.data, handle, indent=2)
            return True
        except OSError:
            return False
