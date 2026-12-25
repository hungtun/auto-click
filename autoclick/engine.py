"""Bộ máy chạy vòng lặp click trong luồng riêng, không phụ thuộc giao diện."""
import copy
import threading
import time

MULTI_CLICK_GAP = 0.06  # đủ nhanh để hệ điều hành hiểu là nhấp đúp


class _Finished(Exception):
    pass


class Engine:
    """click(x, y, button, nth) được gọi từ luồng chạy.

    on_progress(round, index) và on_finish(reason, detail) cũng từ luồng đó.
    reason: "stopped" | "done" | "error"
    """

    def __init__(self, click, on_progress, on_finish):
        self._click = click
        self._on_progress = on_progress
        self._on_finish = on_finish
        self._stop = threading.Event()
        self._thread = None

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self, config):
        if self.running or not config.points:
            return False
        self._stop.clear()
        # Sao chép để việc sửa giao diện không ảnh hưởng lượt đang chạy.
        self._thread = threading.Thread(
            target=self._run, args=(copy.deepcopy(config),), daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._stop.set()

    def join(self, timeout=2):
        if self._thread:
            self._thread.join(timeout)

    def _wait(self, seconds, deadline):
        end = time.monotonic() + seconds
        if self._stop.wait(max(0, min(end, deadline) - time.monotonic())):
            raise _Finished("stopped")
        if time.monotonic() >= deadline:
            raise _Finished("done")

    def _run(self, cfg):
        reason, detail = "done", ""
        try:
            self._loop(cfg)
        except _Finished as e:
            reason = str(e)
        except Exception as e:  # lỗi API hệ thống: báo lên giao diện
            reason, detail = "error", str(e)
        self._on_finish(reason, detail)

    def _loop(self, cfg):
        never = time.monotonic() + 10 ** 9
        self._wait(cfg.start_delay, never)
        deadline = never
        if cfg.stop_mode == "minutes":
            deadline = time.monotonic() + cfg.minutes * 60
        done = 0
        while True:
            for i, p in enumerate(cfg.points):
                self._on_progress(done + 1, i)
                for nth in range(1, p.clicks + 1):
                    self._wait(MULTI_CLICK_GAP if nth > 1 else 0, deadline)
                    self._click(p.x, p.y, p.button, nth)
                self._wait(p.delay, deadline)
            done += 1
            if cfg.stop_mode == "rounds" and done >= cfg.rounds:
                return
            self._wait(cfg.loop_pause, deadline)
