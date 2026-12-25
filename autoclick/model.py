"""Dữ liệu cấu hình: các điểm nhấn, vòng lặp, phím tắt. Lưu/đọc JSON."""
import json
import os
from dataclasses import asdict, dataclass, field

BUTTONS = ("left", "right", "middle")
STOP_MODES = ("forever", "rounds", "minutes")
HOTKEYS = tuple(f"F{i}" for i in range(1, 12))  # F12 bị Windows giữ riêng cho debugger
MAX_POINTS = 100


def _num(value, default, low, high, kind=float):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    if value != value:  # NaN
        return default
    return kind(min(max(value, low), high))


def _choice(value, options, default):
    return value if value in options else default


@dataclass
class Point:
    x: int  # toạ độ gốc của hệ điều hành (Windows: pixel vật lý)
    y: int
    button: str = "left"
    clicks: int = 1
    delay: float = 0.5  # giây chờ sau khi nhấn điểm này


@dataclass
class Config:
    points: list = field(default_factory=list)
    loop_pause: float = 1.0  # giây nghỉ giữa hai vòng
    stop_mode: str = "forever"
    rounds: int = 10
    minutes: float = 5.0
    start_delay: float = 1.0
    hide_markers: bool = True
    hotkey_toggle: str = "F6"
    hotkey_add: str = "F7"

    @classmethod
    def from_dict(cls, data):
        """Đọc dữ liệu, giá trị sai kiểu/ngoài khoảng được thay bằng giá trị hợp lệ."""
        d = cls()
        if not isinstance(data, dict):
            return d
        get = data.get
        raw_points = get("points")
        for p in (raw_points if isinstance(raw_points, list) else [])[:MAX_POINTS]:
            if not isinstance(p, dict) or "x" not in p or "y" not in p:
                continue
            d.points.append(Point(
                x=_num(p["x"], 0, -99999, 99999, int),
                y=_num(p["y"], 0, -99999, 99999, int),
                button=_choice(p.get("button"), BUTTONS, "left"),
                clicks=_num(p.get("clicks"), 1, 1, 100, int),
                delay=_num(p.get("delay"), 0.5, 0, 86400),
            ))
        d.loop_pause = _num(get("loop_pause"), d.loop_pause, 0, 86400)
        d.stop_mode = _choice(get("stop_mode"), STOP_MODES, d.stop_mode)
        d.rounds = _num(get("rounds"), d.rounds, 1, 9999999, int)
        d.minutes = _num(get("minutes"), d.minutes, 0.1, 99999)
        d.start_delay = _num(get("start_delay"), d.start_delay, 0, 3600)
        d.hide_markers = get("hide_markers") is not False
        d.hotkey_toggle = _choice(get("hotkey_toggle"), HOTKEYS, "F6")
        d.hotkey_add = _choice(get("hotkey_add"), HOTKEYS, "F7")
        if d.hotkey_add == d.hotkey_toggle:
            d.hotkey_toggle, d.hotkey_add = "F6", "F7"
        return d

    @classmethod
    def load(cls, path):
        try:
            with open(path, encoding="utf-8") as f:
                return cls.from_dict(json.load(f))
        except (OSError, ValueError):
            return cls()

    def save(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
