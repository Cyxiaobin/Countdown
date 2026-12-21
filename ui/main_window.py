from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.models import CountDirection, TimerState
from core.timer_engine import TimerSnapshot
from .assets import COURTEOUS_SVG_SMALL, create_app_icon, render_svg_pixmap


class ClickableLabel(QLabel):
    double_clicked = Signal()

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.double_clicked.emit()
        super().mouseDoubleClickEvent(event)


class MainWindow(QWidget):
    start_clicked = Signal()
    pause_clicked = Signal()
    reset_clicked = Signal()
    option_clicked = Signal()
    fullscreen_clicked = Signal()
    toolbar_clicked = Signal()
    remote_clicked = Signal()
    exit_clicked = Signal()
    title_double_clicked = Signal()
    clock_double_clicked = Signal()
    context_menu_requested = Signal(QPoint)

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setWindowIcon(create_app_icon())
        self.setWindowTitle("倒计时器")
        self.setFixedWidth(540)
        self._drag_pos = None
        self._clock_color = "#FF0000"
        self._overtime_color = "#FF3B30"
        self._flash_color = None
        self._last_snap = None
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("""
            QWidget#mainRoot {
                background-color: #161b26;
                border: 1px solid #334155;
                border-radius: 12px;
                color: #e2e8f0;
                font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
            }
            QFrame#titleBar {
                background-color: #1e2636;
                border-top-left-radius: 11px;
                border-top-right-radius: 11px;
                border-bottom: 1px solid #2d3748;
            }
            QFrame#metaCard {
                background-color: #111620;
                border: 1px solid #263042;
                border-radius: 7px;
            }
            QFrame#footerBar {
                background-color: #121722;
                border-bottom-left-radius: 11px;
                border-bottom-right-radius: 11px;
                border-top: 1px solid #242d3d;
            }
            QPushButton#winBtn {
                background: transparent;
                color: #cbd5e1;
                border: none;
                border-radius: 4px;
                font-size: 13px;
                min-width: 26px;
                min-height: 24px;
            }
            QPushButton#winBtn:hover {
                background-color: #334155;
            }
            QPushButton#winCloseBtn {
                background: transparent;
                color: #cbd5e1;
                border: none;
                border-radius: 4px;
                font-size: 13px;
                min-width: 26px;
                min-height: 24px;
            }
            QPushButton#winCloseBtn:hover {
                background-color: #dc2626;
                color: #ffffff;
            }
            QPushButton#subBtn {
                background-color: #1e293b;
                color: #e2e8f0;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 6px 8px;
                font-size: 12px;
            }
            QPushButton#subBtn:hover {
                background-color: #334155;
            }
        """)
        self.setObjectName("mainRoot")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- Title Bar ---
        title_bar = QFrame()
        title_bar.setObjectName("titleBar")
        tb_lay = QHBoxLayout(title_bar)
        tb_lay.setContentsMargins(14, 9, 10, 9)
        tb_lay.setSpacing(8)

        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet("color: #94a3b8; font-size: 11px;")
        tb_lay.addWidget(self.status_dot)

        self.title_label = ClickableLabel("倒计时器")
        self.title_label.setToolTip("双击修改程序标题")
        self.title_label.setStyleSheet("color: #f8fafc; font-size: 14px; font-weight: 600;")
        self.title_label.double_clicked.connect(self.title_double_clicked.emit)
        tb_lay.addWidget(self.title_label, 1)

        btn_tb = QPushButton("▁")
        btn_tb.setObjectName("winBtn")
        btn_tb.setToolTip("切换到工具条")
        btn_tb.clicked.connect(self.toolbar_clicked.emit)

        btn_fs = QPushButton("□")
        btn_fs.setObjectName("winBtn")
        btn_fs.setToolTip("切换到全屏")
        btn_fs.clicked.connect(self.fullscreen_clicked.emit)

        btn_close = QPushButton("✕")
        btn_close.setObjectName("winCloseBtn")
        btn_close.setToolTip("退出程序")
        btn_close.clicked.connect(self.exit_clicked.emit)

        for b in (btn_tb, btn_fs, btn_close):
            b.setFocusPolicy(Qt.NoFocus)
        tb_lay.addWidget(btn_tb)
        tb_lay.addWidget(btn_fs)
        tb_lay.addWidget(btn_close)
        root.addWidget(title_bar)

        # --- Body ---
        body = QVBoxLayout()
        body.setContentsMargins(16, 12, 16, 14)
        body.setSpacing(12)

        # 4 meta cards
        meta_grid = QGridLayout()
        meta_grid.setSpacing(8)
        self.lbl_now = self._make_meta_card(meta_grid, 0, "当前时间", "00:00:00")
        self.lbl_start = self._make_meta_card(meta_grid, 1, "开始时间", "00:00:00")
        self.lbl_end = self._make_meta_card(meta_grid, 2, "预计结束", "00:00:00")
        self.lbl_total = self._make_meta_card(meta_grid, 3, "设定时长", "00:15:00")
        body.addLayout(meta_grid)

        # Big display box
        self.display_box = QFrame()
        self.display_box.setStyleSheet(
            "QFrame { background-color: #0b0f17; border: 1px solid #334155; border-radius: 10px; }"
        )
        disp_lay = QVBoxLayout(self.display_box)
        disp_lay.setContentsMargins(16, 16, 16, 14)
        disp_lay.setSpacing(6)

        self.badge_label = QLabel("倒计时 · 就绪")
        self.badge_label.setAlignment(Qt.AlignCenter)
        self.badge_label.setStyleSheet(
            "background-color: #1e293b; color: #cbd5e1; border-radius: 10px; "
            "padding: 3px 12px; font-size: 12px; font-weight: 600;"
        )
        badge_wrap = QHBoxLayout()
        badge_wrap.addStretch()
        badge_wrap.addWidget(self.badge_label)
        badge_wrap.addStretch()
        disp_lay.addLayout(badge_wrap)

        self.clock_label = ClickableLabel("00:15:00")
        self.clock_label.setAlignment(Qt.AlignCenter)
        self.clock_label.setToolTip("双击修改时间文字颜色")
        self.clock_label.double_clicked.connect(self.clock_double_clicked.emit)
        disp_lay.addWidget(self.clock_label)

        hint = QLabel("双击时间文字修改颜色 · 右键打开快捷菜单")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("color: #64748b; font-size: 11px; border: none; background: transparent;")
        disp_lay.addWidget(hint)
        body.addWidget(self.display_box)

        # Primary 3 buttons
        row1 = QHBoxLayout()
        row1.setSpacing(8)
        self.btn_start = QPushButton("计 时")
        self.btn_pause = QPushButton("暂 停")
        self.btn_reset = QPushButton("复 位")
        for b in (self.btn_start, self.btn_pause, self.btn_reset):
            b.setMinimumHeight(34)
            b.setFocusPolicy(Qt.NoFocus)
        self.btn_start.clicked.connect(self.start_clicked.emit)
        self.btn_pause.clicked.connect(self.pause_clicked.emit)
        self.btn_reset.clicked.connect(self.reset_clicked.emit)
        row1.addWidget(self.btn_start)
        row1.addWidget(self.btn_pause)
        row1.addWidget(self.btn_reset)
        body.addLayout(row1)

        # Secondary 5 buttons
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        for text, sig in (
            ("设 置", self.option_clicked),
            ("全 屏", self.fullscreen_clicked),
            ("工具条", self.toolbar_clicked),
            ("手机遥控", self.remote_clicked),
            ("退 出", self.exit_clicked),
        ):
            btn = QPushButton(text)
            btn.setObjectName("subBtn")
            btn.setFocusPolicy(Qt.NoFocus)
            btn.clicked.connect(sig.emit)
            row2.addWidget(btn)
        body.addLayout(row2)

        root.addLayout(body)

        # --- Footer with Info Text & Courteous Badge ---
        footer = QFrame()
        footer.setObjectName("footerBar")
        ft_lay = QHBoxLayout(footer)
        ft_lay.setContentsMargins(14, 7, 14, 7)

        self.dept_label = QLabel("Countdown")
        self.dept_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        ft_lay.addWidget(self.dept_label)
        ft_lay.addStretch()

        sig_wrap = QHBoxLayout()
        sig_wrap.setSpacing(6)
        logo_lbl = QLabel()
        logo_lbl.setPixmap(render_svg_pixmap(COURTEOUS_SVG_SMALL, 16))
        sig_wrap.addWidget(logo_lbl)

        c_lbl = QLabel("Courteous")
        c_lbl.setStyleSheet('color: #38bdf8; font-family: "Consolas", monospace; font-size: 11px; font-weight: 600;')
        sig_wrap.addWidget(c_lbl)
        ft_lay.addLayout(sig_wrap)

        root.addWidget(footer)
        self._apply_clock_style(False)

    def _make_meta_card(self, grid: QGridLayout, col: int, title: str, val: str) -> QLabel:
        card = QFrame()
        card.setObjectName("metaCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(2)
        t = QLabel(title)
        t.setStyleSheet("color: #94a3b8; font-size: 11px; border: none;")
        v = QLabel(val)
        v.setStyleSheet(
            'color: #f1f5f9; font-family: "Consolas", monospace; font-size: 13px; font-weight: 600; border: none;'
        )
        lay.addWidget(t)
        lay.addWidget(v)
        grid.addWidget(card, 0, col)
        return v

    def set_colors(self, normal_hex: str, overtime_hex: str):
        self._clock_color = normal_hex
        self._overtime_color = overtime_hex
        is_ot = bool(self._last_snap and self._last_snap.is_overtime)
        self._apply_clock_style(is_ot)

    def set_flash_color(self, color_hex):
        self._flash_color = color_hex
        is_ot = bool(self._last_snap and self._last_snap.is_overtime)
        self._apply_clock_style(is_ot)

    def _apply_clock_style(self, is_overtime: bool):
        color = self._flash_color or (self._overtime_color if is_overtime else self._clock_color)
        self.clock_label.setStyleSheet(
            f'color: {color}; font-family: "Consolas", "Cascadia Mono", monospace; '
            f'font-size: 58px; font-weight: 700; letter-spacing: 3px; border: none; background: transparent;'
        )

    def set_header_info(self, title: str, scheme_id: int, total_str: str, direction: CountDirection, dept_text: str):
        dir_str = "正计时" if direction == CountDirection.COUNTUP else "倒计时"
        self.title_label.setText(f"{title} · 方案{scheme_id}（{total_str} {dir_str}）")
        self.setWindowTitle(title)
        self.dept_label.setText(dept_text)

    def set_current_wall_time(self, text: str):
        self.lbl_now.setText(text)

    def update_snapshot(self, snap: TimerSnapshot, start_hk: str = "", pause_hk: str = ""):
        self._last_snap = snap
        self.clock_label.setText(snap.display_text)
        self.lbl_start.setText(snap.start_time_str)
        self.lbl_end.setText(snap.end_time_str)
        self.lbl_total.setText(snap.total_time_str)

        start_suffix = f" ({start_hk})" if start_hk and start_hk != "NotSet" else ""
        pause_suffix = f" ({pause_hk})" if pause_hk and pause_hk != "NotSet" else ""
        self.btn_start.setText(f"计 时{start_suffix}")

        dir_str = "正计时" if snap.direction == CountDirection.COUNTUP else "倒计时"
        st = snap.state

        if st == TimerState.READY:
            self.status_dot.setStyleSheet("color: #94a3b8; font-size: 11px;")
            self.badge_label.setText(f"{dir_str} · 就绪")
            self.badge_label.setStyleSheet(
                "background-color: #1e293b; color: #cbd5e1; border-radius: 10px; padding: 3px 12px; font-size: 12px; font-weight: 600;"
            )
            self.display_box.setStyleSheet(
                "QFrame { background-color: #0b0f17; border: 1px solid #334155; border-radius: 10px; }"
            )
            self.btn_pause.setText(f"暂 停{pause_suffix}")
            self._set_btn_state(start_on=True, pause_on=False)
        elif st == TimerState.RUNNING:
            self.status_dot.setStyleSheet("color: #34d399; font-size: 11px;")
            self.badge_label.setText(f"● {dir_str}运行中")
            self.badge_label.setStyleSheet(
                "background-color: #064e3b; color: #6ee7b7; border-radius: 10px; padding: 3px 12px; font-size: 12px; font-weight: 600;"
            )
            self.display_box.setStyleSheet(
                "QFrame { background-color: #0b0f17; border: 1px solid #334155; border-radius: 10px; }"
            )
            self.btn_pause.setText(f"暂 停{pause_suffix}")
            self._set_btn_state(start_on=False, pause_on=True)
        elif st in (TimerState.PAUSED, TimerState.OVERTIME_PAUSED):
            self.status_dot.setStyleSheet("color: #fbbf24; font-size: 11px;")
            lbl = "❚❚ 超时已暂停" if st == TimerState.OVERTIME_PAUSED else "❚❚ 已暂停"
            self.badge_label.setText(lbl)
            self.badge_label.setStyleSheet(
                "background-color: #78350f; color: #fde68a; border-radius: 10px; padding: 3px 12px; font-size: 12px; font-weight: 600;"
            )
            self.display_box.setStyleSheet(
                "QFrame { background-color: #171208; border: 1px solid #d97706; border-radius: 10px; }"
            )
            self.btn_pause.setText(f"继 续{pause_suffix}")
            self._set_btn_state(start_on=False, pause_on=True)
        elif st == TimerState.OVERTIME:
            self.status_dot.setStyleSheet("color: #ef4444; font-size: 11px;")
            self.badge_label.setText("● 时间已到 · 超时计时中")
            self.badge_label.setStyleSheet(
                "background-color: #dc2626; color: #ffffff; border-radius: 10px; padding: 3px 12px; font-size: 12px; font-weight: 700;"
            )
            self.display_box.setStyleSheet(
                "QFrame { background-color: #1f0b10; border: 2px solid #ef4444; border-radius: 10px; }"
            )
            self.btn_pause.setText(f"暂 停{pause_suffix}")
            self._set_btn_state(start_on=False, pause_on=True)
        else:  # FINISHED
            self.status_dot.setStyleSheet("color: #38bdf8; font-size: 11px;")
            self.badge_label.setText("✓ 计时已结束")
            self.badge_label.setStyleSheet(
                "background-color: #1e3a5f; color: #7dd3fc; border-radius: 10px; padding: 3px 12px; font-size: 12px; font-weight: 600;"
            )
            self.display_box.setStyleSheet(
                "QFrame { background-color: #0b0f17; border: 1px solid #334155; border-radius: 10px; }"
            )
            self.btn_pause.setText(f"暂 停{pause_suffix}")
            self._set_btn_state(start_on=True, pause_on=False)

        self._apply_clock_style(snap.is_overtime)

    def _set_btn_state(self, start_on: bool, pause_on: bool):
        self.btn_start.setEnabled(start_on)
        self.btn_pause.setEnabled(pause_on)
        self.btn_start.setStyleSheet(
            "QPushButton { background-color: #059669; color: #ffffff; border: none; border-radius: 6px; font-weight: 600; font-size: 13px; }"
            "QPushButton:hover { background-color: #047857; }"
            if start_on else
            "QPushButton { background-color: #252f42; color: #64748b; border: none; border-radius: 6px; font-weight: 600; font-size: 13px; }"
        )
        self.btn_pause.setStyleSheet(
            "QPushButton { background-color: #d97706; color: #ffffff; border: none; border-radius: 6px; font-weight: 600; font-size: 13px; }"
            "QPushButton:hover { background-color: #b45309; }"
            if pause_on else
            "QPushButton { background-color: #252f42; color: #64748b; border: none; border-radius: 6px; font-weight: 600; font-size: 13px; }"
        )
        self.btn_reset.setStyleSheet(
            "QPushButton { background-color: #334155; color: #f1f5f9; border: none; border-radius: 6px; font-weight: 600; font-size: 13px; }"
            "QPushButton:hover { background-color: #475569; }"
        )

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
        event.accept()
        self.exit_clicked.emit()
