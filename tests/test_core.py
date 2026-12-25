import ctypes
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from autoclick.engine import Engine
from autoclick.model import Config, Point


def run_engine(cfg, stop_after=None, click=None):
    clicks, end, finished = [], [], threading.Event()

    def on_finish(*args):
        end.append(args)
        finished.set()

    engine = Engine(click or (lambda *a: clicks.append(a)), lambda *_: None, on_finish)
    started = time.monotonic()
    engine.start(cfg)
    if stop_after is not None:
        time.sleep(stop_after)
        engine.stop()
    assert finished.wait(5)
    return clicks, end[0], time.monotonic() - started


class EngineTest(unittest.TestCase):
    def test_rounds_and_order(self):
        cfg = Config([Point(1, 2, delay=0), Point(3, 4, "right", 2, 0)], loop_pause=0,
                     stop_mode="rounds", rounds=2, start_delay=0)
        clicks, end, _ = run_engine(cfg)
        self.assertEqual(clicks, [(1, 2, "left", 1), (3, 4, "right", 1), (3, 4, "right", 2)] * 2)
        self.assertEqual(end[0], "done")

    def test_timing(self):
        cfg = Config([Point(1, 1, delay=0.1)], loop_pause=0.1, stop_mode="rounds", rounds=3,
                     start_delay=0.1)
        elapsed = run_engine(cfg)[2]
        self.assertGreaterEqual(elapsed, 0.59)
        self.assertLess(elapsed, 1.0)

    def test_stop_interrupts_long_wait(self):
        cfg = Config([Point(1, 1, delay=3600)], start_delay=0)
        clicks, end, elapsed = run_engine(cfg, stop_after=0.1)
        self.assertEqual((len(clicks), end[0]), (1, "stopped"))
        self.assertLess(elapsed, 0.5)

    def test_time_limit_cuts_long_wait(self):
        cfg = Config([Point(1, 1, delay=3600)], start_delay=0, stop_mode="minutes",
                     minutes=0.2 / 60)
        _, end, elapsed = run_engine(cfg)
        self.assertEqual(end[0], "done")
        self.assertLess(elapsed, 0.6)

    def test_click_error_is_reported(self):
        def bad(*_):
            raise OSError("bị chặn")
        self.assertEqual(run_engine(Config([Point(1, 1)], start_delay=0), click=bad)[1],
                         ("error", "bị chặn"))


class ConfigTest(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "sub", "c.json")
            cfg = Config([Point(-5, 7, "middle", 3, 0.25)], stop_mode="minutes", minutes=2)
            cfg.save(path)
            self.assertEqual(Config.load(path), cfg)

    def test_bad_files(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "c.json")
            self.assertEqual(Config.load(path), Config())
            for text in ("", "[]", "{", '{"points": 3, "rounds": "x", "loop_pause": NaN}'):
                with open(path, "w") as f:
                    f.write(text)
                self.assertEqual(Config.load(path), Config())

    def test_clamps(self):
        cfg = Config.from_dict(json.loads(
            '{"points":[{"x":1,"y":2,"clicks":-4,"delay":-1,"button":"?"},{"x":1}],'
            '"rounds":0,"hotkey_toggle":"F7"}'))
        self.assertEqual(cfg.points, [Point(1, 2, "left", 1, 0)])
        self.assertEqual((cfg.rounds, cfg.hotkey_toggle, cfg.hotkey_add), (1, "F6", "F7"))


class WindowsLayerTest(unittest.TestCase):
    """Kiểm phần không cần Windows thật: kích thước cấu trúc, toạ độ, thứ tự sự kiện."""

    @classmethod
    def setUpClass(cls):
        if sys.platform == "win32":
            from autoclick import platform_win
        else:
            with mock.patch.object(ctypes, "WinDLL", mock.MagicMock(), create=True):
                from autoclick import platform_win
        cls.w = platform_win

    def test_struct_sizes(self):
        self.assertEqual(ctypes.sizeof(self.w.INPUT), 40)
        self.assertEqual(ctypes.sizeof(self.w.MSG), 48)

    def test_absolute_maps_back_to_same_pixel(self):
        for left, width in ((0, 1366), (0, 1920), (-1920, 4480), (-2560, 6400)):
            for x in range(left, left + width):
                n = self.w.to_absolute(x, 0, left, 0, width, 100)[0]
                self.assertEqual(n * width // 65536 + left, x)
                self.assertLess(n, 65536)

    def test_click_respects_swapped_buttons(self):
        for swapped, flags in ((0, [0x0002, 0x0004]), (1, [0x0008, 0x0010])):
            metrics = {23: swapped, 76: 0, 77: 0, 78: 1920, 79: 1080}
            user32, sent = mock.MagicMock(), []
            user32.GetSystemMetrics.side_effect = metrics.get
            with mock.patch.object(self.w, "user32", user32), \
                    mock.patch.object(self.w, "_send", lambda f, *a: sent.append(f)):
                self.w.click(10, 20, "left", hold=0)
            self.assertEqual(sent[1:], flags)

    def test_virtual_keys(self):
        self.assertEqual([self.w._vk(k) for k in ("F1", "F6", "F11", "Esc")],
                         [0x70, 0x75, 0x7A, 0x1B])


if __name__ == "__main__":
    unittest.main()
