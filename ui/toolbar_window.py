from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from core.models import TimerState
from core.timer_engine import TimerSnapshot
from .main_window import ClickableLabel


class ToolbarWindow(QWidget):
    """Floating always-on-top toolbar (supports both normal and extra-large MaxToolsBar mode)."""

    start_or_pause_clicked = Signal()
    reset_clicked = Signal()
    fullscreen_clicked = Signal()
    main_clicked = Signal()
    option_clicked = Signal()
    clock_double_clicked = Signal()
    context_menu_requested = Signal(QPoint)

    def __init__(self, max_mode: bool = False):
        super().__init__()
        self._max_mode = max_mode
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self._drag_pos = None
        self._clock_color = "#FFFF00"
        self._overtime_color = "#FF3B30"
        self._flash_color = None
        self._last_snap = None
        self._build_ui()

    def _build_ui(self):
        self.setObjectName("tbRoot")
        lay = QHBoxLayout(self)
        pad_x = 18 if self._max_mode else 12
        pad_y = 12 if self._max_mode else 7
        lay.setContentsMargins(pad_x, pad_y, pad_x, pad_y)
        lay.setSpacing(12 if self._max_mode else 8)

        self.tag_label = QLabel("●")
        self.tag_label.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.tag_label)

        self.clock_label = ClickableLabel("00:15:00")
        self.clock_label.setToolTip("双击修改工具条文字颜色")
        self.clock_label.double_clicked.connect(self.clock_double_clicked.emit)
        lay.addWidget(self.clock_label)

        sep = QFrame()
        sep.setFrameShape(QFrame.VLine)
        sep.setStyleSheet("color: #334155;")
        lay.addWidget(sep)

        btn_size = 34 if self._max_mode else 26
        btn_font = 15 if self._max_mode else 12

        def mk_btn(text, tip, sig):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setFixedSize(btn_size, btn_size)
            b.setFocusPolicy(Qt.NoFocus)
            b.setStyleSheet(
                f"QPushButton {{ background-color: #263145; color: #f1f5f9; border: 1px solid #3b4b66; "
                f"border-radius: 5px; font-size: {btn_font}px; }}"
                f"QPushButton:hover {{ background-color: #3b4b66; }}"
            )
            b.clicked.connect(sig.emit)
            lay.addWidget(b)
            return b

        self.btn_play = mk_btn("▶", "开始 / 暂停", self.start_or_pause_clicked)
        self.btn_reset = mk_btn("↺", "复位计时", self.reset_clicked)
        self.btn_fs = mk_btn("⛶", "全屏模式", self.fullscreen_clicked)
        self.btn_main = mk_btn("⌂", "返回主界面", self.main_clicked)
        self.btn_opt = mk_btn("⚙", "选项设置", self.option_clicked)

        self._apply_style(False)
        self.adjustSize()

    def set_colors(self, toolbar_hex: str, overtime_hex: str):
        self._clock_color = toolbar_hex
        self._overtime_color = overtime_hex
        is_ot = bool(self._last_snap and self._last_snap.is_overtime)
        self._apply_style(is_ot)

    def set_flash_color(self, color_hex):
        self._flash_color = color_hex
        is_ot = bool(self._last_snap and self._last_snap.is_overtime)
        self._apply_style(is_ot)

    def _apply_style(self, is_overtime: bool):
        bg = "#261015" if is_overtime else "#121722"
        border = "#ef4444" if is_overtime else "#475569"
        bw = 2 if (is_overtime and self._max_mode) else 1
        self.setStyleSheet(
            f"QWidget#tbRoot {{ background-color: {bg}; border: {bw}px solid {border}; border-radius: 10px; }}"
        )
        font_sz = 46 if self._max_mode else 24
        color = self._flash_color or (self._overtime_color if is_overtime else self._clock_color)
        self.clock_label.setStyleSheet(
            f'color: {color}; font-family: "Consolas", "Cascadia Mono", monospace; '
            f'font-size: {font_sz}px; font-weight: 700; letter-spacing: 2px; background: transparent;'
        )
        if is_overtime:
            self.tag_label.setText("已超时" if self._max_mode else "超时")
            self.tag_label.setStyleSheet(
                "background-color: #dc2626; color: #ffffff; border-radius: 5px; "
                f"padding: {'4px 8px' if self._max_mode else '2px 6px'}; font-size: 12px; font-weight: 700;"
            )
        else:
            st = self._last_snap.state if self._last_snap else TimerState.READY
            dot_c = "#34d399" if st == TimerState.RUNNING else ("#fbbf24" if st == TimerState.PAUSED else "#94a3b8")
            self.tag_label.setText("●")
            self.tag_label.setStyleSheet(f"color: {dot_c}; font-size: 13px; background: transparent;")

    def update_snapshot(self, snap: TimerSnapshot):
        self._last_snap = snap
        self.clock_label.setText(snap.display_text)
        if snap.state in (TimerState.RUNNING, TimerState.OVERTIME):
            self.btn_play.setText("⏸")
            self.btn_play.setToolTip("暂停")
        else:
            self.btn_play.setText("▶")
            self.btn_play.setToolTip("开始 / 继续")
        self._apply_style(snap.is_overtime)
        self.adjustSize()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.RightButton:
            self.context_menu_requested.emit(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._drag_pos = None

    def closeEvent(self, event):
        event.ignore()
        self.main_clicked.emit()
