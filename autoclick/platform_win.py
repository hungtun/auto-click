"""Windows: click bằng SendInput, phím tắt toàn cục bằng RegisterHotKey.

Mọi toạ độ là pixel vật lý, nên đúng cả khi các màn hình có tỉ lệ (scale) khác nhau.
Dùng kiểu số có độ rộng cố định để cấu trúc không đổi theo nền tảng.
"""
import ctypes
import queue
import threading
import time
from ctypes import POINTER, byref, c_int, c_int32, c_ssize_t, c_size_t, c_uint32, c_void_p

ACCESS_HELP = ""
STOP_KEY = "Esc"  # chỉ bị chiếm trong lúc đang chạy


class POINT(ctypes.Structure):
    _fields_ = [("x", c_int32), ("y", c_int32)]


class RECT(ctypes.Structure):
    _fields_ = [("left", c_int32), ("top", c_int32), ("right", c_int32), ("bottom", c_int32)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", c_int32), ("dy", c_int32), ("mouseData", c_uint32),
                ("dwFlags", c_uint32), ("time", c_uint32), ("dwExtraInfo", c_size_t)]


class INPUT(ctypes.Structure):
    # MOUSEINPUT là thành viên lớn nhất của union nên không cần khai báo phần còn lại.
    _fields_ = [("type", c_uint32), ("mi", MOUSEINPUT)]


class MSG(ctypes.Structure):
    _fields_ = [("hwnd", c_void_p), ("message", c_uint32), ("wParam", c_size_t),
                ("lParam", c_ssize_t), ("time", c_uint32), ("pt", POINT),
                ("lPrivate", c_uint32)]


def _load():
    u = ctypes.WinDLL("user32", use_last_error=True)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    sigs = {
        "SendInput": (c_uint32, [c_uint32, POINTER(INPUT), c_int]),
        "SetCursorPos": (c_int, [c_int, c_int]),
        "GetCursorPos": (c_int, [POINTER(POINT)]),
        "GetSystemMetrics": (c_int, [c_int]),
        "MonitorFromPoint": (c_void_p, [POINT, c_uint32]),
        "GetWindowRect": (c_int, [c_void_p, POINTER(RECT)]),
        "SetWindowPos": (c_int, [c_void_p, c_void_p, c_int, c_int, c_int, c_int, c_uint32]),
        # Kiểu mở rộng của cửa sổ là 32 bit nên bản không có "Ptr" là đủ.
        "GetWindowLongW": (c_int32, [c_void_p, c_int]),
        "SetWindowLongW": (c_int32, [c_void_p, c_int, c_int32]),
        "RegisterHotKey": (c_int, [c_void_p, c_int, c_uint32, c_uint32]),
        "UnregisterHotKey": (c_int, [c_void_p, c_int]),
        "GetMessageW": (c_int, [POINTER(MSG), c_void_p, c_uint32, c_uint32]),
        "PeekMessageW": (c_int, [POINTER(MSG), c_void_p, c_uint32, c_uint32, c_uint32]),
        "PostThreadMessageW": (c_int, [c_uint32, c_uint32, c_size_t, c_ssize_t]),
        "keybd_event": (None, [ctypes.c_uint8, ctypes.c_uint8, c_uint32, c_size_t]),
    }
    for name, (res, args) in sigs.items():
        fn = getattr(u, name)
        fn.restype, fn.argtypes = res, args
    k.GetCurrentThreadId.restype = c_uint32
    return u, k


user32, kernel32 = _load()

_MOVE_FLAGS = 0x0001 | 0x8000 | 0x4000  # MOVE | ABSOLUTE | VIRTUALDESK
_BUTTONS = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}
_SM_SWAPBUTTON = 23


def has_access():
    return True


def request_access():
    pass


def begin_run():
    """Tăng độ mịn bộ đếm giờ (mặc định ~15 ms) để thời gian chờ ngắn được chính xác."""
    ctypes.WinDLL("winmm").timeBeginPeriod(1)


def end_run():
    ctypes.WinDLL("winmm").timeEndPeriod(1)


def _send(flags, dx=0, dy=0):
    inp = INPUT(type=0, mi=MOUSEINPUT(dx, dy, 0, flags, 0, 0))
    if user32.SendInput(1, byref(inp), ctypes.sizeof(INPUT)) != 1:
        raise OSError(f"Windows chặn thao tác chuột (mã {ctypes.get_last_error()})")


def to_absolute(x, y, left, top, width, height):
    """Pixel -> thang 0..65535 của SendInput, nhắm vào tâm pixel để không lệch do làm tròn."""
    return (((x - left) * 2 + 1) * 65536 // (2 * width),
            ((y - top) * 2 + 1) * 65536 // (2 * height))


def click(x, y, button="left", nth=1, hold=0.02):
    metric = user32.GetSystemMetrics
    if button != "middle" and metric(_SM_SWAPBUTTON):
        button = "right" if button == "left" else "left"
    down, up = _BUTTONS[button]
    user32.SetCursorPos(x, y)
    ax, ay = to_absolute(x, y, metric(76), metric(77), metric(78), metric(79))
    _send(_MOVE_FLAGS, ax, ay)
    _send(down)
    try:
        time.sleep(hold)
    finally:
        _send(up)


def cursor_pos():
    p = POINT()
    user32.GetCursorPos(byref(p))
    return p.x, p.y


def on_screen(x, y):
    return bool(user32.MonitorFromPoint(POINT(x, y), 0))


def primary_center():
    return user32.GetSystemMetrics(0) // 2, user32.GetSystemMetrics(1) // 2


def widget_rect(widget):
    r = RECT()
    user32.GetWindowRect(int(widget.winId()), byref(r))
    return r.left, r.top, r.right, r.bottom


def pixel_scale(widget):
    return widget.devicePixelRatioF()


def center_widget(widget, x, y):
    # Lặp lại lần hai vì cửa sổ có thể đổi kích thước khi sang màn hình có tỉ lệ khác.
    for _ in range(2):
        left, top, right, bottom = widget_rect(widget)
        nx, ny = x - (right - left) // 2, y - (bottom - top) // 2
        if (nx, ny) == (left, top):
            return
        user32.SetWindowPos(int(widget.winId()), None, nx, ny, 0, 0,
                            0x0001 | 0x0004 | 0x0010)  # NOSIZE | NOZORDER | NOACTIVATE


def set_click_through(widget, on):
    hwnd = int(widget.winId())
    style = user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
    style = style | 0x20 | 0x80000 if on else style & ~0x20  # TRANSPARENT, LAYERED
    user32.SetWindowLongW(hwnd, -20, style)


def tap_key(name):
    vk = _vk(name)
    user32.keybd_event(vk, 0, 0, 0)
    user32.keybd_event(vk, 0, 2, 0)


def _vk(name):
    return 0x1B if name == "Esc" else 0x6F + int(name[1:])


class Hotkeys:
    """Luồng riêng có vòng lặp thông điệp, nên phím dừng vẫn nhận khi giao diện bận."""

    def __init__(self, callback):
        self._callback = callback
        self._requests = queue.Queue()
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self._ready.wait()

    def set(self, keys):
        """keys: {hành động: tên phím}. Trả về các hành động không đăng ký được."""
        reply = queue.Queue()
        self._requests.put((dict(keys), reply))
        user32.PostThreadMessageW(self._tid, 0x8000, 0, 0)  # WM_APP
        return reply.get(timeout=5)

    def close(self):
        self.set({})
        user32.PostThreadMessageW(self._tid, 0x0012, 0, 0)  # WM_QUIT
        self._thread.join(2)

    def _loop(self):
        msg = MSG()
        user32.PeekMessageW(byref(msg), None, 0, 0, 0)  # tạo hàng đợi thông điệp
        self._tid = kernel32.GetCurrentThreadId()
        self._ready.set()
        active = {}
        while user32.GetMessageW(byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312 and msg.wParam in active:  # WM_HOTKEY
                self._callback(active[msg.wParam])
            elif msg.message == 0x8000:
                while not self._requests.empty():
                    keys, reply = self._requests.get()
                    for hid in active:
                        user32.UnregisterHotKey(None, hid)
                    active, failed = {}, set()
                    for hid, (action, key) in enumerate(keys.items(), 1):
                        if user32.RegisterHotKey(None, hid, 0x4000, _vk(key)):  # NOREPEAT
                            active[hid] = action
                        else:
                            failed.add(action)
                    reply.put(failed)
