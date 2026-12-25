"""Bảng điều khiển nổi và các điểm nhấn kéo thả trên màn hình."""
import sys

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout,
    QHeaderView, QLabel, QMessageBox, QPushButton, QSpinBox, QTableWidget, QVBoxLayout, QWidget)

from .engine import Engine
from .model import HOTKEYS, MAX_POINTS, Point

if sys.platform == "win32":
    from . import platform_win as native
elif sys.platform == "darwin":
    from . import platform_mac as native
else:
    raise SystemExit("Chỉ hỗ trợ Windows và macOS.")

BUTTON_LABELS = {"left": "Trái", "right": "Phải", "middle": "Giữa"}
STOP_LABELS = {"forever": "Chạy đến khi bấm dừng", "rounds": "Theo số vòng",
               "minutes": "Theo thời gian (phút)"}

STYLE = """
#panel { background: #1f232b; border: 1px solid #3b4252; }
QWidget { color: #e6e9ef; font-size: 13px; }
QLabel { background: transparent; }
#title { font-weight: 600; font-size: 14px; }
#status { color: #a9b1c0; }
#status[error="true"] { color: #ff8f8f; }
QPushButton { background: #323948; border: 1px solid #465066; border-radius: 5px; padding: 6px 11px; }
QPushButton:hover { background: #3e475a; }
QPushButton:disabled { color: #737c8d; background: #272c36; }
#run { background: #1f8a5b; border-color: #2aa871; font-weight: 600; min-width: 92px; }
#run:hover { background: #26a16b; }
#run[running="true"] { background: #b93b46; border-color: #d4545f; }
#small { padding: 3px 8px; }
QComboBox { background: #161a20; border: 1px solid #465066;
  border-radius: 4px; padding: 3px 5px; min-height: 20px; selection-background-color: #3a6ea5; }
QComboBox:disabled, QCheckBox:disabled { color: #737c8d; }
QComboBox QAbstractItemView { background: #161a20; selection-background-color: #3a6ea5; }
QTableWidget { background: #181c23; border: 1px solid #3b4252; gridline-color: #2a303b; }
QHeaderView, QTableCornerButton::section { background: #272c36; border: none; }
QHeaderView::section { background: #272c36; border: none; padding: 5px; color: #a9b1c0; }
"""


class Marker(QWidget):
    """Vòng tròn đánh số; tâm của nó là đúng vị trí sẽ click."""

    SIZE = 56
    moved = Signal(int, int)

    def __init__(self, number, point):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.number, self.active, self._grab = number, False, None
        self.pos_native = (point.x, point.y)

    def place(self, x, y):
        self.pos_native = (x, y)
        native.center_widget(self, x, y)

    def showEvent(self, event):
        super().showEvent(event)
        native.center_widget(self, *self.pos_native)

    def set_active(self, active):
        if active != self.active:
            self.active = active
            self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor("#ff5a5f" if self.active else "#2f9bff")
        c = QPointF(self.width() / 2, self.height() / 2)
        fill = QColor(color)
        fill.setAlpha(70)
        p.setBrush(fill)
        p.setPen(QPen(color, 3))
        p.drawEllipse(c, 20, 20)
        p.setPen(QPen(QColor("white"), 1.5))
        p.drawLine(c - QPointF(7, 0), c + QPointF(7, 0))
        p.drawLine(c - QPointF(0, 7), c + QPointF(0, 7))
        badge = QRectF(self.width() - 25, 0, 25, 18)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(badge, 9, 9)
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor("white"))
        p.drawText(badge, Qt.AlignmentFlag.AlignCenter, str(self.number))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            cx, cy = native.cursor_pos()
            self._grab = (self.pos_native[0] - cx, self.pos_native[1] - cy)

    def mouseMoveEvent(self, _event):
        if self._grab:
            cx, cy = native.cursor_pos()
            x, y = cx + self._grab[0], cy + self._grab[1]
            if native.on_screen(x, y):
                self.place(x, y)
                self.moved.emit(x, y)

    def mouseReleaseEvent(self, _event):
        self._grab = None


class _Bridge(QObject):
    """Chuyển sự kiện từ các luồng khác về luồng giao diện."""
    hotkey = Signal(str)
    progress = Signal(int, int)
    finished = Signal(str, str)


class _Header(QFrame):
    """Thanh trên cùng, kéo để di chuyển bảng."""

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.window().windowHandle().startSystemMove()


class Panel(QFrame):
    closed = Signal()

    def __init__(self, config, config_path):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName("panel")
        self.setWindowTitle("Auto Click")
        self.setStyleSheet(STYLE)
        self.cfg, self.path = config, config_path
        self.markers, self.is_running, self._closed = [], False, False

        self.bridge = _Bridge()
        queued = Qt.ConnectionType.QueuedConnection
        self.bridge.hotkey.connect(self._on_hotkey, queued)
        self.bridge.progress.connect(self._on_progress, queued)
        self.bridge.finished.connect(self._on_finished, queued)
        self.engine = Engine(native.click, self.bridge.progress.emit, self.bridge.finished.emit)
        self.hotkeys = native.Hotkeys(self.bridge.hotkey.emit)
        self._failed_keys = set()

        self._save_timer = QTimer(self, singleShot=True, interval=400)
        self._save_timer.timeout.connect(self._save)

        self._build()
        for p in self.cfg.points:
            if not native.on_screen(p.x, p.y):  # ví dụ đã rút màn hình phụ
                p.x, p.y = native.primary_center()
        self._rebuild_points()
        self._apply_hotkeys()

    # ---------- dựng giao diện ----------
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 10)
        root.setSizeConstraint(QVBoxLayout.SizeConstraint.SetFixedSize)

        header = _Header()
        bar = QHBoxLayout(header)
        bar.setContentsMargins(0, 0, 0, 0)
        title = QLabel("⠿ Auto Click")
        title.setObjectName("title")
        title.setToolTip("Giữ và kéo để di chuyển bảng")
        self.run_btn = QPushButton(objectName="run")
        self.run_btn.clicked.connect(self.toggle)
        self.add_btn = QPushButton("+ Điểm")
        self.add_btn.clicked.connect(lambda: self.set_point_count(len(self.cfg.points) + 1))
        self.settings_btn = QPushButton("Thu gọn")
        self.settings_btn.clicked.connect(self._toggle_body)
        minimize = QPushButton("–", objectName="small", toolTip="Thu nhỏ")
        minimize.clicked.connect(self.showMinimized)
        close = QPushButton("✕", objectName="small", toolTip="Thoát")
        close.clicked.connect(self.close)
        bar.addWidget(title)
        bar.addSpacing(8)
        bar.addWidget(self.run_btn)
        bar.addWidget(self.add_btn)
        bar.addWidget(self.settings_btn)
        bar.addStretch()
        bar.addWidget(minimize)
        bar.addWidget(close)
        root.addWidget(header)

        self.status = QLabel(objectName="status")
        self.status.setWordWrap(True)
        root.addWidget(self.status)

        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 4, 0, 0)
        root.addWidget(self.body)

        row = QHBoxLayout()
        self.count = QSpinBox(minimumHeight=28, minimum=0, maximum=MAX_POINTS)
        self.count.setKeyboardTracking(False)  # gõ "12" không bị hiểu là "1" giữa chừng
        self.count.valueChanged.connect(self.set_point_count)
        self.all_delay = self._seconds(0.5)
        apply_all = QPushButton("Áp dụng mọi điểm")
        apply_all.clicked.connect(self._apply_delay_to_all)
        row.addWidget(QLabel("Số điểm nhấn"))
        row.addWidget(self.count)
        row.addStretch()
        row.addWidget(QLabel("Chờ"))
        row.addWidget(self.all_delay)
        row.addWidget(apply_all)
        body.addLayout(row)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["X", "Y", "Nút", "Số lần", "Chờ sau đó", ""])
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setFixedSize(540, 210)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        for col, width in enumerate((84, 84, 82, 74, 112, 50)):
            self.table.setColumnWidth(col, width)
        body.addWidget(self.table)

        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        self.loop_pause = self._seconds(self.cfg.loop_pause)
        self.loop_pause.valueChanged.connect(lambda v: self._set("loop_pause", v))
        self.start_delay = self._seconds(self.cfg.start_delay, 3600)
        self.start_delay.valueChanged.connect(lambda v: self._set("start_delay", v))
        self.stop_mode = QComboBox()
        for key, label in STOP_LABELS.items():
            self.stop_mode.addItem(label, key)
        self.stop_mode.setCurrentIndex(self.stop_mode.findData(self.cfg.stop_mode))
        self.stop_mode.currentIndexChanged.connect(self._on_stop_mode)
        self.rounds = QSpinBox(minimumHeight=28, minimum=1, maximum=9999999, value=self.cfg.rounds, suffix=" vòng")
        self.rounds.valueChanged.connect(lambda v: self._set("rounds", v))
        self.minutes = QDoubleSpinBox(minimumHeight=28, decimals=1, minimum=0.1, maximum=99999, suffix=" phút")
        self.minutes.setValue(self.cfg.minutes)
        self.minutes.valueChanged.connect(lambda v: self._set("minutes", v))
        limit = QHBoxLayout()
        limit.addWidget(self.rounds)
        limit.addWidget(self.minutes)
        self.key_toggle = self._key_combo("hotkey_toggle")
        self.key_add = self._key_combo("hotkey_add")
        self.hide_box = QCheckBox("Ẩn các điểm trên màn hình khi đang chạy")
        self.hide_box.setChecked(self.cfg.hide_markers)
        self.hide_box.toggled.connect(lambda v: self._set("hide_markers", v))
        grid.addWidget(QLabel("Nghỉ giữa các vòng"), 0, 0)
        grid.addWidget(self.loop_pause, 0, 1)
        grid.addWidget(QLabel("Chờ trước khi chạy"), 0, 2)
        grid.addWidget(self.start_delay, 0, 3)
        grid.addWidget(QLabel("Lặp"), 1, 0)
        grid.addWidget(self.stop_mode, 1, 1)
        grid.addLayout(limit, 1, 2, 1, 2)
        grid.addWidget(QLabel("Phím chạy / dừng"), 2, 0)
        grid.addWidget(self.key_toggle, 2, 1)
        grid.addWidget(QLabel("Phím thêm điểm"), 2, 2)
        grid.addWidget(self.key_add, 2, 3)
        grid.addWidget(self.hide_box, 3, 0, 1, 4)
        body.addLayout(grid)
        self._on_stop_mode()

    @staticmethod
    def _seconds(value, maximum=86400):
        box = QDoubleSpinBox(minimumHeight=28, decimals=3, minimum=0, maximum=maximum, singleStep=0.1, suffix=" giây")
        box.setValue(value)
        return box

    def _key_combo(self, attr):
        combo = QComboBox()
        combo.addItems([k for k in HOTKEYS if k != native.STOP_KEY])
        combo.setCurrentText(getattr(self.cfg, attr))
        combo.currentTextChanged.connect(lambda text: self._change_hotkey(attr, text))
        return combo

    # ---------- cấu hình ----------
    def _set(self, attr, value):
        setattr(self.cfg, attr, value)
        self._save_timer.start()

    def _save(self):
        try:
            self.cfg.save(self.path)
        except OSError as e:
            self._show_status(f"Không lưu được cài đặt: {e}", error=True)

    def _on_stop_mode(self):
        mode = self.stop_mode.currentData()
        self.rounds.setVisible(mode == "rounds")
        self.minutes.setVisible(mode == "minutes")
        self._set("stop_mode", mode)

    def _change_hotkey(self, attr, key):
        other = "hotkey_add" if attr == "hotkey_toggle" else "hotkey_toggle"
        if key == getattr(self.cfg, other):  # trùng phím: hoán đổi
            setattr(self.cfg, other, getattr(self.cfg, attr))
        self._set(attr, key)
        for combo, name in ((self.key_toggle, "hotkey_toggle"), (self.key_add, "hotkey_add")):
            combo.blockSignals(True)
            combo.setCurrentText(getattr(self.cfg, name))
            combo.blockSignals(False)
        self._apply_hotkeys()

    def _apply_hotkeys(self):
        keys = {"toggle": self.cfg.hotkey_toggle, "add": self.cfg.hotkey_add}
        if self.is_running:
            keys["stop"] = native.STOP_KEY
        self._failed_keys = self.hotkeys.set(keys)
        self._refresh_run_button()
        if not self.is_running:
            self._show_idle()

    # ---------- điểm nhấn ----------
    def set_point_count(self, count):
        count = min(max(count, 0), MAX_POINTS)
        points = self.cfg.points
        if self.is_running or count == len(points):
            return
        cx, cy = native.primary_center()
        while len(points) < count:
            i = len(points)
            # Xếp so le quanh giữa màn hình để các điểm mới không đè lên nhau.
            points.append(Point(cx + (i % 10 - 5) * 64, cy + (i // 10 % 6 - 4) * 64,
                                delay=self.all_delay.value()))
        del points[count:]
        self._points_changed()

    def add_point_at_cursor(self):
        if self.is_running or len(self.cfg.points) >= MAX_POINTS:
            return
        x, y = native.cursor_pos()
        self.cfg.points.append(Point(x, y, delay=self.all_delay.value()))
        self._points_changed()

    def _remove_point(self, index):
        del self.cfg.points[index]
        self._points_changed()

    def _apply_delay_to_all(self):
        for p in self.cfg.points:
            p.delay = self.all_delay.value()
        self._points_changed()

    def _points_changed(self):
        self._rebuild_points()
        self._save_timer.start()
        self._show_idle()

    def _rebuild_points(self):
        points = self.cfg.points
        self.count.blockSignals(True)
        self.count.setValue(len(points))
        self.count.blockSignals(False)
        while len(self.markers) > len(points):
            marker = self.markers.pop()
            marker.close()
            marker.deleteLater()
        self.table.setRowCount(0)
        self.table.setRowCount(len(points))
        for i, p in enumerate(points):
            self._fill_row(i, p)
            if i < len(self.markers):
                self.markers[i].place(p.x, p.y)
            else:
                marker = Marker(i + 1, p)
                marker.moved.connect(lambda x, y, i=i: self._marker_moved(i, x, y))
                self.markers.append(marker)
                marker.show()

    def _fill_row(self, i, p):
        def spin(attr, low, high):
            box = QSpinBox(minimumHeight=28, minimum=low, maximum=high, value=getattr(p, attr))
            box.setKeyboardTracking(False)
            box.valueChanged.connect(lambda v: self._edit_point(i, attr, v))
            return box

        button = QComboBox()
        for key, label in BUTTON_LABELS.items():
            button.addItem(label, key)
        button.setCurrentIndex(button.findData(p.button))
        button.currentIndexChanged.connect(
            lambda _i, b=button: self._edit_point(i, "button", b.currentData()))
        delay = self._seconds(p.delay)
        delay.valueChanged.connect(lambda v: self._edit_point(i, "delay", v))
        remove = QPushButton("Xoá", objectName="small")
        # Hoãn lại vì việc xoá sẽ huỷ chính nút đang phát tín hiệu.
        remove.clicked.connect(lambda: QTimer.singleShot(0, lambda: self._remove_point(i)))
        cells = (spin("x", -99999, 99999), spin("y", -99999, 99999), button,
                 spin("clicks", 1, 100), delay, remove)
        for col, cell in enumerate(cells):
            self.table.setCellWidget(i, col, cell)

    def _edit_point(self, i, attr, value):
        p = self.cfg.points[i]
        setattr(p, attr, value)
        if attr in ("x", "y"):
            self.markers[i].place(p.x, p.y)
        self._save_timer.start()

    def _marker_moved(self, i, x, y):
        p = self.cfg.points[i]
        p.x, p.y = x, y
        for col, value in ((0, x), (1, y)):
            box = self.table.cellWidget(i, col)
            box.blockSignals(True)
            box.setValue(value)
            box.blockSignals(False)
        self._save_timer.start()

    # ---------- chạy / dừng ----------
    def _on_hotkey(self, action):
        if action == "toggle":
            self.toggle()
        elif action == "stop":
            self.stop()
        elif action == "add":
            self.add_point_at_cursor()

    def toggle(self):
        self.stop() if self.is_running else self.start()

    def _start_problem(self):
        if not self.cfg.points:
            return "Chưa có điểm nhấn nào. Bấm “+ Điểm” để thêm."
        left, top, right, bottom = native.widget_rect(self)
        for i, p in enumerate(self.cfg.points, 1):
            if not native.on_screen(p.x, p.y):
                return f"Điểm {i} nằm ngoài màn hình."
            covered = left <= p.x < right and top <= p.y < bottom
            if covered and not self.isMinimized():
                return f"Điểm {i} nằm dưới bảng điều khiển. Hãy dời bảng hoặc điểm đó ra."
        return ""

    def start(self):
        if self.is_running:
            return
        if self.focusWidget():
            self.focusWidget().clearFocus()  # nhận số đang gõ dở trước khi chạy
        problem = self._start_problem()
        if problem:
            self._show_status(problem, error=True)
            return
        if not native.has_access():
            native.request_access()
            QMessageBox.warning(self, "Auto Click", native.ACCESS_HELP)
            return
        self.is_running = True
        self._apply_hotkeys()
        if {"toggle", "stop"} <= self._failed_keys:
            # Không có phím dừng thì chuột bị chiếm sẽ rất khó dừng.
            self.is_running = False
            self._apply_hotkeys()
            self._show_status("Không đăng ký được phím dừng. Hãy chọn phím khác.", error=True)
            return
        self._lock(True)
        for marker in self.markers:
            if self.cfg.hide_markers:
                marker.hide()
            else:
                native.set_click_through(marker, True)
        native.begin_run()
        self._show_status(f"Sắp chạy… Dừng: {self._stop_keys()}")
        self.engine.start(self.cfg)

    def stop(self):
        self.engine.stop()

    def _stop_keys(self):
        keys = [] if "toggle" in self._failed_keys else [self.cfg.hotkey_toggle]
        return " hoặc ".join(keys + ([] if "stop" in self._failed_keys else [native.STOP_KEY]))

    def _on_progress(self, round_no, index):
        if not self.is_running:
            return
        total = f"/{self.cfg.rounds}" if self.cfg.stop_mode == "rounds" else ""
        self._show_status(f"Đang chạy: vòng {round_no}{total}, điểm {index + 1}. "
                          f"Dừng: {self._stop_keys()}")
        for i, marker in enumerate(self.markers):
            marker.set_active(i == index)

    def _on_finished(self, reason, detail):
        if self._closed:
            return
        self.engine.join()
        native.end_run()
        self.is_running = False
        self._lock(False)
        self._apply_hotkeys()
        for marker in self.markers:
            marker.set_active(False)
            native.set_click_through(marker, False)
            marker.show()
        if reason == "error":
            self._show_status(f"Đã dừng vì lỗi: {detail}", error=True)
        else:
            self._show_status("Đã chạy xong." if reason == "done" else "Đã dừng.")

    def _lock(self, running):
        self.body.setEnabled(not running)
        self.add_btn.setEnabled(not running)
        self._refresh_run_button()

    def _refresh_run_button(self):
        key = "" if "toggle" in self._failed_keys else f" ({self.cfg.hotkey_toggle})"
        self.run_btn.setText(("Dừng" if self.is_running else "Chạy") + key)
        self.run_btn.setProperty("running", self.is_running)
        self.run_btn.style().polish(self.run_btn)

    # ---------- trạng thái ----------
    def _show_status(self, text, error=False):
        self.status.setText(text)
        self.status.setProperty("error", error)
        self.status.style().polish(self.status)

    def _show_idle(self):
        failed = [getattr(self.cfg, f"hotkey_{a}") for a in ("toggle", "add")
                  if a in self._failed_keys]
        if failed:
            self._show_status(f"Phím {', '.join(failed)} đang bị ứng dụng khác dùng. "
                              "Hãy chọn phím khác.", error=True)
        else:
            self._show_status("Kéo các vòng tròn tới chỗ cần nhấn, hoặc trỏ chuột rồi bấm "
                              f"{self.cfg.hotkey_add} để thêm điểm.")

    def _toggle_body(self):
        show = self.body.isHidden()
        self.body.setVisible(show)
        self.settings_btn.setText("Thu gọn" if show else "Cài đặt")

    def closeEvent(self, event):
        if not self._closed:
            self._closed = True
            self.engine.stop()
            self.engine.join()
            if self.is_running:
                native.end_run()
            self.hotkeys.close()
            self._save_timer.stop()
            self._save()
            for marker in self.markers:
                marker.close()
            self.closed.emit()
        super().closeEvent(event)
