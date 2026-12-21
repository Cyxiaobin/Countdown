from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QMouseEvent, QResizeEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core.models import CountDirection, TimerState
from core.timer_engine import TimerSnapshot
from .main_window import ClickableLabel


class FullScreenWindow(QWidget):
    """Clean big-screen projection view (no InfoPic.jpg, no personal signature)."""

    start_or_pause_clicked = Signal()
    reset_clicked = Signal()
    toolbar_clicked = Signal()
    exit_fullscreen_clicked = Signal()
    clock_double_clicked = Signal()
    context_menu_requested = Signal(QPoint)

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Window)
        self._clock_color = "#FF00FF"
        self._overtime_color = "#FF3B30"
        self._flash_color = None
        self._last_snap = None
        self._marquee_idx = 0

        self._marquee_timer = QTimer(self)
        self._marquee_timer.timeout.connect(self._advance_marquee)
        self._marquee_timer.start(500)

        self._build_ui()

    def _build_ui(self):
        self.setObjectName("fsRoot")
        root = QVBoxLayout(self)
        root.setContentsMargins(42, 28, 42, 28)
        root.setSpacing(12)

        # Top control bar
        top_bar = QHBoxLayout()
        self.scheme_pill = QLabel("方案一 · 倒计时")
        self.scheme_pill.setStyleSheet(
            "background-color: rgba(255,255,255,0.08); color: #cbd5e1; "
            "border-radius: 6px; padding: 6px 14px; font-size: 13px;"
        )
        top_bar.addWidget(self.scheme_pill)
        top_bar.addStretch()

        btn_qss = (
            "QPushButton { background-color: rgba(255,255,255,0.10); color: #e2e8f0; "
            "border: 1px solid rgba(255,255,255,0.15); border-radius: 6px; padding: 6px 14px; font-size: 13px; }"
            "QPushButton:hover { background-color: rgba(255,255,255,0.22); }"
        )
        self.btn_play = QPushButton("开 始")
        self.btn_reset = QPushButton("复 位")
        self.btn_tb = QPushButton("工具条")
        self.btn_exit = QPushButton("退出全屏")
        for b, sig in (
            (self.btn_play, self.start_or_pause_clicked),
            (self.btn_reset, self.reset_clicked),
            (self.btn_tb, self.toolbar_clicked),
            (self.btn_exit, self.exit_fullscreen_clicked),
        ):
            b.setFocusPolicy(Qt.NoFocus)
            b.setStyleSheet(btn_qss)
            b.clicked.connect(sig.emit)
            top_bar.addWidget(b)
        root.addLayout(top_bar)

        root.addStretch(2)

        # Center area
        self.overtime_tag = QLabel("● 发言时间已到 · 已超时")
        self.overtime_tag.setAlignment(Qt.AlignCenter)
        self.overtime_tag.setStyleSheet(
            "background-color: #dc2626; color: #ffffff; border-radius: 16px; "
            "padding: 6px 24px; font-size: 18px; font-weight: 700;"
        )
        self.overtime_tag.hide()
        tag_wrap = QHBoxLayout()
        tag_wrap.addStretch()
        tag_wrap.addWidget(self.overtime_tag)
        tag_wrap.addStretch()
        root.addLayout(tag_wrap)

        self.clock_label = ClickableLabel("00:15:00")
        self.clock_label.setAlignment(Qt.AlignCenter)
        self.clock_label.setToolTip("双击修改全屏文字颜色")
        self.clock_label.double_clicked.connect(self.clock_double_clicked.emit)
        root.addWidget(self.clock_label)

        self.overtime_sub = QLabel("请控制发言节奏 · 按暂停键冻结 / 复位键清零")
        self.overtime_sub.setAlignment(Qt.AlignCenter)
        self.overtime_sub.setStyleSheet("color: rgba(254, 202, 202, 0.85); font-size: 16px; margin-top: 8px;")
        self.overtime_sub.hide()
        root.addWidget(self.overtime_sub)

        # 9-dot marquee indicator
        dots_wrap = QHBoxLayout()
        dots_wrap.setSpacing(14)
        dots_wrap.addStretch()
        self.dots = []
        for _ in range(9):
            d = QLabel("●")
            d.setStyleSheet("color: rgba(56, 189, 248, 0.25); font-size: 14px;")
            self.dots.append(d)
            dots_wrap.addWidget(d)
        dots_wrap.addStretch()
        root.addLayout(dots_wrap)

        root.addStretch(3)

        # Bottom info bar (clean: editable info text only)
        bot_bar = QHBoxLayout()
        self.info_label = QLabel("Courteous Countdown")
        self.info_label.setStyleSheet("color: #cbd5e1; font-size: 16px; font-weight: 600; letter-spacing: 1px;")
        bot_bar.addWidget(self.info_label)
        bot_bar.addStretch()

        hint = QLabel("双击时间改颜色 · 右键打开菜单")
        hint.setStyleSheet("color: rgba(148, 163, 184, 0.75); font-size: 12px;")
        bot_bar.addWidget(hint)
        root.addLayout(bot_bar)

        self._apply_style(False)

    def set_colors(self, fs_hex: str, overtime_hex: str):
        self._clock_color = fs_hex
        self._overtime_color = overtime_hex
        is_ot = bool(self._last_snap and self._last_snap.is_overtime)
        self._apply_style(is_ot)

    def set_flash_color(self, color_hex):
        self._flash_color = color_hex
        is_ot = bool(self._last_snap and self._last_snap.is_overtime)
        self._apply_style(is_ot)

    def set_info_text(self, text: str):
        self.info_label.setText(text)

    def set_scheme_info(self, scheme_id: int, total_str: str, direction: CountDirection):
        dir_str = "正计时" if direction == CountDirection.COUNTUP else "倒计时"
        self.scheme_pill.setText(f"方案 {scheme_id} · {total_str} {dir_str}")

    def _compute_font_size(self) -> int:
        h = max(600, self.height())
        return max(96, min(220, int(h * 0.22)))

    def _apply_style(self, is_overtime: bool):
        if is_overtime:
            self.setStyleSheet(
                "QWidget#fsRoot { background: qradialgradient(cx:0.5, cy:0.5, radius:0.85, "
                "fx:0.5, fy:0.5, stop:0 #2b0c14, stop:1 #0d0508); }"
            )
        else:
            self.setStyleSheet(
                "QWidget#fsRoot { background: qradialgradient(cx:0.5, cy:0.5, radius:0.85, "
                "fx:0.5, fy:0.5, stop:0 #111b30, stop:1 #070b14); }"
            )
        color = self._flash_color or (self._overtime_color if is_overtime else self._clock_color)
        fsz = self._compute_font_size()
        self.clock_label.setStyleSheet(
            f'color: {color}; font-family: "Consolas", "Cascadia Mono", monospace; '
            f'font-size: {fsz}px; font-weight: 700; letter-spacing: 6px; background: transparent;'
        )

    def update_snapshot(self, snap: TimerSnapshot):
        self._last_snap = snap
        self.clock_label.setText(snap.display_text)
        if snap.state in (TimerState.RUNNING, TimerState.OVERTIME):
            self.btn_play.setText("暂 停")
        elif snap.state in (TimerState.PAUSED, TimerState.OVERTIME_PAUSED):
            self.btn_play.setText("继 续")
        else:
            self.btn_play.setText("开 始")

        self.overtime_tag.setVisible(snap.is_overtime)
        self.overtime_sub.setVisible(snap.is_overtime)
        for d in self.dots:
            d.setVisible(not snap.is_overtime)

        self._apply_style(snap.is_overtime)

    def _advance_marquee(self):
        if not self.isVisible() or not self._last_snap or self._last_snap.state != TimerState.RUNNING:
            for d in self.dots:
                d.setStyleSheet("color: rgba(56, 189, 248, 0.22); font-size: 14px;")
            return
        self._marquee_idx = (self._marquee_idx + 1) % 9
        for i, d in enumerate(self.dots):
            if i == self._marquee_idx:
                d.setStyleSheet("color: #38bdf8; font-size: 16px;")
            elif (i + 1) % 9 == self._marquee_idx:
                d.setStyleSheet("color: rgba(56, 189, 248, 0.55); font-size: 14px;")
            else:
                d.setStyleSheet("color: rgba(56, 189, 248, 0.22); font-size: 14px;")

    def resizeEvent(self, event: QResizeEvent):
        super().resizeEvent(event)
        is_ot = bool(self._last_snap and self._last_snap.is_overtime)
        self._apply_style(is_ot)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.RightButton:
            self.context_menu_requested.emit(event.globalPosition().toPoint())
            event.accept()

    def closeEvent(self, event):
        event.ignore()
        self.exit_fullscreen_clicked.emit()
