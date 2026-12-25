"""macOS: click bằng CoreGraphics, phím tắt toàn cục bằng Carbon RegisterEventHotKey."""
import ctypes
import time
from ctypes import (CFUNCTYPE, POINTER, Structure, byref, c_bool, c_double, c_int32, c_int64,
                    c_uint16, c_uint32, c_ulong, c_void_p)

from PySide6.QtCore import QPoint, Qt

# Không dùng Esc: trên macOS phím này vẫn lọt sang ứng dụng đang mở phía trước.
STOP_KEY = "F8"
ACCESS_HELP = (
    "macOS chưa cho phép ứng dụng điều khiển chuột.\n\n"
    "Mở System Settings → Privacy & Security → Accessibility, bật quyền cho ứng dụng "
    "đang chạy chương trình này (Terminal, hoặc AutoClick nếu dùng bản .app), "
    "rồi mở lại chương trình.")


class CGPoint(Structure):
    _fields_ = [("x", c_double), ("y", c_double)]


class CGRect(Structure):
    _fields_ = [("x", c_double), ("y", c_double), ("w", c_double), ("h", c_double)]


class EventTypeSpec(Structure):
    _fields_ = [("cls", c_uint32), ("kind", c_uint32)]


class EventHotKeyID(Structure):
    _fields_ = [("signature", c_uint32), ("id", c_uint32)]


_cg = ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
_carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
_Handler = CFUNCTYPE(c_int32, c_void_p, c_void_p, c_void_p)


def _sig(lib, name, res, *args):
    fn = getattr(lib, name)
    fn.restype, fn.argtypes = res, list(args)
    return fn


_mouse_event = _sig(_cg, "CGEventCreateMouseEvent", c_void_p, c_void_p, c_uint32, CGPoint, c_uint32)
_key_event = _sig(_cg, "CGEventCreateKeyboardEvent", c_void_p, c_void_p, c_uint16, c_bool)
_create_event = _sig(_cg, "CGEventCreate", c_void_p, c_void_p)
_location = _sig(_cg, "CGEventGetLocation", CGPoint, c_void_p)
_set_field = _sig(_cg, "CGEventSetIntegerValueField", None, c_void_p, c_uint32, c_int64)
_post = _sig(_cg, "CGEventPost", None, c_uint32, c_void_p)
_release = _sig(_cg, "CFRelease", None, c_void_p)
_preflight = _sig(_cg, "CGPreflightPostEventAccess", c_bool)
_request = _sig(_cg, "CGRequestPostEventAccess", c_bool)
_displays_at = _sig(_cg, "CGGetDisplaysWithPoint", c_int32, CGPoint, c_uint32,
                    POINTER(c_uint32), POINTER(c_uint32))
_main_display = _sig(_cg, "CGMainDisplayID", c_uint32)
_bounds = _sig(_cg, "CGDisplayBounds", CGRect, c_uint32)
_target = _sig(_carbon, "GetApplicationEventTarget", c_void_p)
_install = _sig(_carbon, "InstallEventHandler", c_int32, c_void_p, _Handler, c_ulong,
                POINTER(EventTypeSpec), c_void_p, POINTER(c_void_p))
_remove = _sig(_carbon, "RemoveEventHandler", c_int32, c_void_p)
_param = _sig(_carbon, "GetEventParameter", c_int32, c_void_p, c_uint32, c_uint32, c_void_p,
              c_ulong, c_void_p, c_void_p)
_register = _sig(_carbon, "RegisterEventHotKey", c_int32, c_uint32, c_uint32, EventHotKeyID,
                 c_void_p, c_uint32, POINTER(c_void_p))
_unregister = _sig(_carbon, "UnregisterEventHotKey", c_int32, c_void_p)

# nút: (sự kiện nhấn, sự kiện nhả, số hiệu nút)
_BUTTONS = {"left": (1, 2, 0), "right": (3, 4, 1), "middle": (25, 26, 2)}
_KEYS = {"F1": 122, "F2": 120, "F3": 99, "F4": 118, "F5": 96, "F6": 97,
         "F7": 98, "F8": 100, "F9": 101, "F10": 109, "F11": 103}


def has_access():
    return bool(_preflight())


def request_access():
    _request()


def begin_run():
    pass


def end_run():
    pass


def _fourcc(text):
    return int.from_bytes(text.encode(), "big")


def _emit(event, nth=0):
    if not event:
        raise OSError("macOS không tạo được sự kiện chuột")
    if nth:
        _set_field(event, 1, nth)  # kCGMouseEventClickState
    _post(0, event)
    _release(event)


def click(x, y, button="left", nth=1, hold=0.02):
    down, up, number = _BUTTONS[button]
    pos = CGPoint(x, y)
    _emit(_mouse_event(None, 5, pos, 0))
    _emit(_mouse_event(None, down, pos, number), nth)
    try:
        time.sleep(hold)
    finally:
        _emit(_mouse_event(None, up, pos, number), nth)


def cursor_pos():
    event = _create_event(None)
    p = _location(event)
    _release(event)
    return int(p.x), int(p.y)


def on_screen(x, y):
    display, count = c_uint32(), c_uint32()
    _displays_at(CGPoint(x, y), 1, byref(display), byref(count))
    return count.value > 0


def primary_center():
    b = _bounds(_main_display())
    return int(b.x + b.w / 2), int(b.y + b.h / 2)


def widget_rect(widget):
    g = widget.frameGeometry()
    return g.x(), g.y(), g.x() + g.width(), g.y() + g.height()


def pixel_scale(_widget):
    return 1


def center_widget(widget, x, y):
    widget.move(QPoint(x - widget.width() // 2, y - widget.height() // 2))


def set_click_through(widget, on):
    widget.windowHandle().setFlag(Qt.WindowType.WindowTransparentForInput, on)


def tap_key(name):
    for pressed in (True, False):
        _emit(_key_event(None, _KEYS[name], pressed))


class Hotkeys:
    def __init__(self, callback):
        self._callback = callback
        self._refs = []
        self._actions = {}
        self._next_id = 1
        self._handler = _Handler(self._on_event)  # giữ tham chiếu, tránh bị thu hồi
        self._handler_ref = c_void_p()
        spec = EventTypeSpec(_fourcc("keyb"), 5)  # kEventHotKeyPressed
        _install(_target(), self._handler, 1, byref(spec), None, byref(self._handler_ref))

    def _on_event(self, _next, event, _data):
        hid = EventHotKeyID()
        _param(event, _fourcc("----"), _fourcc("hkid"), None, ctypes.sizeof(hid), None, byref(hid))
        action = self._actions.get(hid.id)
        if action:
            self._callback(action)
        return 0

    def set(self, keys):
        for ref in self._refs:
            _unregister(ref)
        self._refs, self._actions, failed = [], {}, set()
        for action, key in keys.items():
            ref, hid = c_void_p(), self._next_id
            self._next_id += 1
            if _register(_KEYS[key], 0, EventHotKeyID(_fourcc("ACLK"), hid), _target(), 0,
                         byref(ref)) == 0:
                self._refs.append(ref)
                self._actions[hid] = action
            else:
                failed.add(action)
        return failed

    def close(self):
        self.set({})
        _remove(self._handler_ref)
