"""Tự kiểm tra trên máy thật: click vào một cửa sổ thử riêng rồi đối chiếu toạ độ.

Chạy: python main.py --selftest   (chuột sẽ tự di chuyển trong vài giây)
"""
import os
import tempfile
import time

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication, QWidget

from .model import Config, Point
from .ui import Panel, native


class _Target(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setStyleSheet("background: #446")
        self.setFixedSize(300, 200)
        self.hits = []

    def event(self, e):
        if e.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            # Lấy từ chính sự kiện; vị trí chuột hiện tại có thể đã sang điểm kế tiếp.
            left, top, _, _ = native.widget_rect(self)
            scale = native.pixel_scale(self)
            self.hits.append((left + round(e.position().x() * scale),
                              top + round(e.position().y() * scale), e.button().name))
            return True
        return super().event(e)


def _until(condition, timeout=8):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        QApplication.processEvents()
        if condition():
            return True
        time.sleep(0.005)
    return False


def _pause(seconds):
    _until(lambda: False, seconds)


def run():
    if not native.has_access():
        print("CHUA CO QUYEN dieu khien chuot (macOS Accessibility)")
        return 2
    results = []

    def check(name, ok, detail=""):
        results.append(bool(ok))
        print(("OK   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)

    target = _Target()
    target.show()
    _pause(0.3)
    cx, cy = native.primary_center()
    native.center_widget(target, cx, cy)
    a, b = (cx - 60, cy - 30), (cx + 60, cy + 30)
    cfg = Config(points=[Point(*a, delay=0.05), Point(*b, button="right", clicks=2, delay=0.05)],
                 loop_pause=0.05, stop_mode="rounds", rounds=2, start_delay=0.3)
    with tempfile.TemporaryDirectory() as folder:
        panel = Panel(cfg, os.path.join(folder, "config.json"))
        panel.show()
        native.center_widget(panel, cx, cy + 420)
        _pause(0.5)
        if os.environ.get("AUTOCLICK_SHOT"):
            panel.grab().save(os.environ["AUTOCLICK_SHOT"])
        left, top, right, bottom = native.widget_rect(panel.markers[0])
        center = ((left + right) // 2, (top + bottom) // 2)
        check("diem hien dung toa do", max(abs(center[0] - a[0]), abs(center[1] - a[1])) <= 1,
              f"{center} != {a}")
        if panel._start_problem():
            native.center_widget(panel, cx, cy - 420)
            _pause(0.2)

        expected = ([(*a, "LeftButton")] + [(*b, "RightButton")] * 2) * 2
        for hide in (True, False):
            target.hits.clear()
            panel.cfg.hide_markers = hide
            panel.start()
            check("bat dau chay", panel.is_running, panel.status.text())
            _until(lambda: not panel.is_running)
            _pause(0.2)
            check(f"click dung vi tri, nut va so lan (an diem={hide})",
                  target.hits == expected, f"{target.hits} != {expected}")

        before = len(panel.cfg.points)
        native.tap_key(panel.cfg.hotkey_add)
        check("phim them diem", _until(lambda: len(panel.cfg.points) == before + 1, 2))
        panel.set_point_count(2)
        panel.cfg.stop_mode = "forever"
        native.tap_key(panel.cfg.hotkey_toggle)
        check("phim bat dau", _until(lambda: panel.is_running, 2), panel.status.text())
        _pause(0.6)
        native.tap_key(native.STOP_KEY)
        check(f"phim {native.STOP_KEY} dung", _until(lambda: not panel.is_running, 2))
        native.tap_key(panel.cfg.hotkey_toggle)
        _until(lambda: panel.is_running, 2)
        native.tap_key(panel.cfg.hotkey_toggle)
        check("phim chay/dung cung dung duoc", _until(lambda: not panel.is_running, 2))
        panel.close()
    target.close()
    print("DAT" if all(results) else "KHONG DAT")
    return 0 if all(results) else 1
