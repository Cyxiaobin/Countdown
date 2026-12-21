import copy
import os
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from core.audio_player import AudioPlayer
from core.models import AppConfig, CountDirection, SchemeConfig, WindowState, split_seconds
from .assets import GLOBAL_DIALOG_QSS, create_app_icon

START_STATE_LABELS = [
    "0 - 开始计时后显示主界面",
    "1 - 开始计时后显示工具条",
    "2 - 开始计时后全屏幕显示",
    "3 - 开始计时后保持当前状态",
]

FINISH_STATE_LABELS = [
    "0 - 结束计时后显示主界面",
    "1 - 结束计时后显示工具条",
    "2 - 结束计时后全屏幕显示",
    "3 - 结束计时后保持当前状态",
]


class OptionDialog(QDialog):
    def __init__(self, cfg: AppConfig, audio: AudioPlayer, base_dir: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("选项设置")
        self.setWindowIcon(create_app_icon())
        self.setStyleSheet(GLOBAL_DIALOG_QSS)
        self.setMinimumWidth(620)

        self._orig_cfg = cfg
        self._schemes = copy.deepcopy(cfg.schemes)
        self._audio = audio
        self._base_dir = base_dir
        self._current_idx = max(0, min(4, cfg.active_scheme_id - 1))
        self._dirty = False
        self._loading = False
        self._overtime_color = "#FF3B30"

        self._build_ui()
        self._load_scheme_to_ui(self._current_idx)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        # Row 1: Scheme selector + Total duration
        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        sc_box = QVBoxLayout()
        sc_box.addWidget(QLabel("选择计时方案"))
        self.combo_scheme = QComboBox()
        for i in range(1, 6):
            self.combo_scheme.addItem(f"计时方案 {i}")
        self.combo_scheme.setCurrentIndex(self._current_idx)
        self.combo_scheme.currentIndexChanged.connect(self._on_scheme_changed)
        sc_box.addWidget(self.combo_scheme)
        top_row.addLayout(sc_box, 1)

        dur_box = QVBoxLayout()
        dur_box.addWidget(QLabel("总计时时长（时 : 分 : 秒）"))
        dur_lay = QHBoxLayout()
        self.sp_hh = self._mk_spin(0, 99)
        self.sp_mm = self._mk_spin(0, 59)
        self.sp_ss = self._mk_spin(0, 59)
        dur_lay.addWidget(self.sp_hh)
        dur_lay.addWidget(QLabel(":"))
        dur_lay.addWidget(self.sp_mm)
        dur_lay.addWidget(QLabel(":"))
        dur_lay.addWidget(self.sp_ss)
        dur_box.addLayout(dur_lay)
        top_row.addLayout(dur_box, 1)
        root.addLayout(top_row)

        # Row 2: Direction & Overtime settings
        mode_grp = QGroupBox("计时方向与超时设置")
        mode_lay = QVBoxLayout(mode_grp)
        mode_lay.setSpacing(8)

        self.chk_countup = QCheckBox("正计时（不勾选则为倒计时，对应 JSFX=1/0）")
        self.chk_countup.toggled.connect(self._on_direction_toggled)
        mode_lay.addWidget(self.chk_countup)

        ot_row = QHBoxLayout()
        self.chk_overtime = QCheckBox("倒计时结束后继续计超时时间（Overtime）")
        self.chk_overtime.toggled.connect(self._mark_dirty)
        ot_row.addWidget(self.chk_overtime)
        ot_row.addStretch()

        ot_row.addWidget(QLabel("超时颜色："))
        self.ot_color_swatch = QLabel()
        self.ot_color_swatch.setFixedSize(22, 22)
        ot_row.addWidget(self.ot_color_swatch)

        self.btn_ot_color = QPushButton("更改")
        self.btn_ot_color.clicked.connect(self._pick_overtime_color)
        ot_row.addWidget(self.btn_ot_color)
        mode_lay.addLayout(ot_row)
        root.addWidget(mode_grp)

        # Row 3: 5 Prompt times
        ts_grp = QGroupBox("剩余时间提示点（最多 5 组，全 0 或大于总时长不启用）")
        ts_grid = QGridLayout(ts_grp)
        ts_grid.setSpacing(8)
        self.prompt_spins = []
        for idx in range(5):
            r = idx // 2
            c = (idx % 2) * 2
            ts_grid.addWidget(QLabel(f"提示 {idx + 1}"), r, c)
            cell = QHBoxLayout()
            cell.setSpacing(4)
            sh = self._mk_spin(0, 99)
            sm = self._mk_spin(0, 59)
            ss = self._mk_spin(0, 59)
            cell.addWidget(sh)
            cell.addWidget(QLabel(":"))
            cell.addWidget(sm)
            cell.addWidget(QLabel(":"))
            cell.addWidget(ss)
            ts_grid.addLayout(cell, r, c + 1)
            self.prompt_spins.append((sh, sm, ss))
        root.addWidget(ts_grp)

        # Row 4: Sounds
        snd_grp = QGroupBox("提示音与终止音（支持自动回退同目录 Wav/）")
        snd_grid = QGridLayout(snd_grp)
        snd_grid.setSpacing(8)

        snd_grid.addWidget(QLabel("提示声音"), 0, 0)
        self.ed_tswav = QLineEdit()
        self.ed_tswav.textChanged.connect(self._mark_dirty)
        btn_ts_browse = QPushButton("浏览...")
        btn_ts_browse.clicked.connect(lambda: self._browse_wav(self.ed_tswav))
        btn_ts_test = QPushButton("试听 ▶")
        btn_ts_test.clicked.connect(lambda: self._audio.play(self.ed_tswav.text()))
        snd_grid.addWidget(self.ed_tswav, 0, 1)
        snd_grid.addWidget(btn_ts_browse, 0, 2)
        snd_grid.addWidget(btn_ts_test, 0, 3)

        snd_grid.addWidget(QLabel("终止声音"), 1, 0)
        self.ed_jswav = QLineEdit()
        self.ed_jswav.textChanged.connect(self._mark_dirty)
        btn_js_browse = QPushButton("浏览...")
        btn_js_browse.clicked.connect(lambda: self._browse_wav(self.ed_jswav))
        btn_js_test = QPushButton("试听 ▶")
        btn_js_test.clicked.connect(lambda: self._audio.play(self.ed_jswav.text()))
        snd_grid.addWidget(self.ed_jswav, 1, 1)
        snd_grid.addWidget(btn_js_browse, 1, 2)
        snd_grid.addWidget(btn_js_test, 1, 3)
        root.addWidget(snd_grp)

        # Row 5: Start / Finish Window States
        win_row = QHBoxLayout()
        win_row.setSpacing(14)
        st_box = QVBoxLayout()
        st_box.addWidget(QLabel("开始计时后窗口切换 (STARTSTATE)"))
        self.combo_start = QComboBox()
        self.combo_start.addItems(START_STATE_LABELS)
        self.combo_start.currentIndexChanged.connect(self._mark_dirty)
        st_box.addWidget(self.combo_start)
        win_row.addLayout(st_box, 1)

        fn_box = QVBoxLayout()
        fn_box.addWidget(QLabel("结束计时后窗口切换 (FINSHSTATE)"))
        self.combo_finish = QComboBox()
        self.combo_finish.addItems(FINISH_STATE_LABELS)
        self.combo_finish.currentIndexChanged.connect(self._mark_dirty)
        fn_box.addWidget(self.combo_finish)
        win_row.addLayout(fn_box, 1)
        root.addLayout(win_row)

        # Footer
        foot = QHBoxLayout()
        brand = QLabel("Courteous")
        brand.setStyleSheet('color: #64748b; font-family: "Consolas", monospace; font-size: 12px;')
        foot.addWidget(brand)
        foot.addStretch()

        btn_cancel = QPushButton("取 消")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("保存配置")
        btn_save.setObjectName("primaryBtn")
        btn_save.clicked.connect(self._on_save_clicked)
        foot.addWidget(btn_cancel)
        foot.addWidget(btn_save)
        root.addLayout(foot)

    def _mk_spin(self, lo: int, hi: int) -> QSpinBox:
        sp = QSpinBox()
        sp.setRange(lo, hi)
        sp.setAlignment(Qt.AlignCenter)
        sp.setMinimumWidth(56)
        sp.valueChanged.connect(self._mark_dirty)
        return sp

    def _mark_dirty(self, *_):
        if not self._loading:
            self._dirty = True

    def _on_direction_toggled(self, is_countup: bool):
        self.chk_overtime.setEnabled(not is_countup)
        self.btn_ot_color.setEnabled(not is_countup)
        self._mark_dirty()

    def _update_ot_swatch(self):
        self.ot_color_swatch.setStyleSheet(
            f"background-color: {self._overtime_color}; border: 1px solid #64748b; border-radius: 4px;"
        )

    def _pick_overtime_color(self):
        c = QColorDialog.getColor(QColor(self._overtime_color), self, "选择超时文字颜色")
        if c.isValid():
            self._overtime_color = c.name().upper()
            self._update_ot_swatch()
            self._mark_dirty()

    def _browse_wav(self, line_edit: QLineEdit):
        wav_dir = os.path.join(self._base_dir, "Wav")
        start_dir = wav_dir if os.path.isdir(wav_dir) else self._base_dir
        path, _ = QFileDialog.getOpenFileName(self, "选择音频文件", start_dir, "声音文件 (*.wav *.WAV)")
        if path:
            try:
                rel = os.path.relpath(path, self._base_dir)
                if not rel.startswith(".."):
                    path = rel
            except ValueError:
                pass
            line_edit.setText(path)

    def _load_scheme_to_ui(self, idx: int):
        self._loading = True
        s: SchemeConfig = self._schemes[idx]
        self.sp_hh.setValue(s.hours)
        self.sp_mm.setValue(s.minutes)
        self.sp_ss.setValue(s.seconds)
        is_up = s.direction == CountDirection.COUNTUP
        self.chk_countup.setChecked(is_up)
        self.chk_overtime.setChecked(s.enable_overtime)
        self.chk_overtime.setEnabled(not is_up)
        self.btn_ot_color.setEnabled(not is_up)
        self._overtime_color = s.color_overtime
        self._update_ot_swatch()

        for i in range(5):
            sec = s.prompts[i] if i < len(s.prompts) else 0
            ph, pm, ps = split_seconds(sec)
            sh, sm, ss = self.prompt_spins[i]
            sh.setValue(ph)
            sm.setValue(pm)
            ss.setValue(ps)

        self.ed_tswav.setText(s.prompt_wav)
        self.ed_jswav.setText(s.finish_wav)
        self.combo_start.setCurrentIndex(int(s.start_state))
        self.combo_finish.setCurrentIndex(int(s.finish_state))
        self._dirty = False
        self._loading = False

    def _save_ui_to_scheme(self, idx: int):
        s: SchemeConfig = self._schemes[idx]
        s.hours = self.sp_hh.value()
        s.minutes = self.sp_mm.value()
        s.seconds = self.sp_ss.value()
        s.direction = CountDirection.COUNTUP if self.chk_countup.isChecked() else CountDirection.COUNTDOWN
        s.enable_overtime = self.chk_overtime.isChecked()
        s.color_overtime = self._overtime_color
        s.prompts = [
            sh.value() * 3600 + sm.value() * 60 + ss.value()
            for sh, sm, ss in self.prompt_spins
        ]
        s.prompt_wav = self.ed_tswav.text().strip() or r"Wav\提示音.wav"
        s.finish_wav = self.ed_jswav.text().strip() or r"Wav\终止音.wav"
        s.start_state = WindowState(self.combo_start.currentIndex())
        s.finish_state = WindowState(self.combo_finish.currentIndex())
        self._dirty = False

    def _on_scheme_changed(self, new_idx: int):
        if new_idx == self._current_idx:
            return
        if self._dirty:
            ans = QMessageBox.question(
                self,
                "未保存提示",
                f"计时方案 {self._current_idx + 1} 的配置还没有保存，是否先保存更改？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if ans == QMessageBox.Yes:
                self._save_ui_to_scheme(self._current_idx)
        self._current_idx = new_idx
        self._load_scheme_to_ui(new_idx)

    def _on_save_clicked(self):
        if self.sp_hh.value() == 0 and self.sp_mm.value() == 0 and self.sp_ss.value() == 0:
            QMessageBox.warning(self, "时长无效", "总计时时长不能为 00:00:00，请至少设置 1 秒。")
            return
        self._save_ui_to_scheme(self._current_idx)
        self.accept()

    def result_schemes(self):
        return self._schemes, self._current_idx + 1
