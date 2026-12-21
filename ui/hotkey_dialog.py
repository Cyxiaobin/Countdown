import copy
from typing import List, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from core.config_manager import DEFAULT_HOTKEYS
from core.models import HotkeyItem
from .assets import GLOBAL_DIALOG_QSS, create_app_icon

HOTKEY_LABELS = [
    (1, "1. 开始计时"),
    (2, "2. 复位计时"),
    (3, "3. 工具条模式"),
    (4, "4. 全屏模式"),
    (5, "5. 普通主界面"),
    (6, "6. 暂停 / 继续"),
    (7, "7. 切换方案一"),
    (8, "8. 切换方案二"),
    (9, "9. 切换方案三"),
    (10, "10. 切换方案四"),
    (11, "11. 切换方案五"),
]


def qt_key_to_desc(key: int, vk: int) -> str:
    if key == Qt.Key_Space or vk == 32:
        return "SpaceBar"
    if key == Qt.Key_Escape or vk == 27:
        return "Esc"
    if Qt.Key_F1 <= key <= Qt.Key_F12:
        return f"F{key - Qt.Key_F1 + 1}"
    if 96 <= vk <= 105:
        return f"Num{vk - 96}"
    if 65 <= vk <= 90:
        return chr(vk)
    if 48 <= vk <= 57:
        return chr(vk)
    special = {
        Qt.Key_Up: "Up",
        Qt.Key_Down: "Down",
        Qt.Key_Left: "Left",
        Qt.Key_Right: "Right",
        Qt.Key_Home: "Home",
        Qt.Key_End: "End",
        Qt.Key_PageUp: "PageUp",
        Qt.Key_PageDown: "PageDown",
        Qt.Key_Insert: "Insert",
        Qt.Key_Delete: "Delete",
        Qt.Key_BracketLeft: "[",
        Qt.Key_BracketRight: "]",
        Qt.Key_Minus: "-",
        Qt.Key_Equal: "=",
        Qt.Key_Semicolon: ";",
        Qt.Key_Apostrophe: "'",
        Qt.Key_Comma: ",",
        Qt.Key_Period: ".",
        Qt.Key_Slash: "/",
        Qt.Key_Backslash: "\\",
    }
    if key in special:
        return special[key]
    oem_vk = {
        219: "[", 221: "]", 189: "-", 187: "=", 186: ";",
        222: "'", 188: ",", 190: ".", 191: "/", 220: "\\", 192: "`",
    }
    if vk in oem_vk:
        return oem_vk[vk]
    return f"VK_{vk}" if vk else "NotSet"


class HotkeyLineEdit(QLineEdit):
    def __init__(self, item: HotkeyItem, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setAlignment(Qt.AlignCenter)
        self.setFixedWidth(135)
        self.modifier = item.modifier
        self.vk_code = item.vk_code
        self.desc = item.desc
        self._refresh_text()

    def set_item(self, item: HotkeyItem):
        self.modifier = item.modifier
        self.vk_code = item.vk_code
        self.desc = item.desc
        self._refresh_text()

    def _refresh_text(self):
        if not self.desc or self.desc == "NotSet" or self.vk_code in (0, 8, 13):
            self.setText("NotSet")
            self.setStyleSheet("color: #64748b;")
        else:
            lbl = f"{self.modifier}+{self.desc}" if self.modifier else self.desc
            self.setText(lbl)
            self.setStyleSheet("color: #38bdf8; font-weight: 600;")

    def keyPressEvent(self, event: QKeyEvent):
        key = event.key()
        if key in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta):
            event.accept()
            return
        if key == Qt.Key_Backspace:
            self.modifier = ""
            self.vk_code = 8
            self.desc = "NotSet"
            self._refresh_text()
            event.accept()
            return
        if key in (Qt.Key_Return, Qt.Key_Enter):
            event.accept()
            return

        mods = event.modifiers()
        parts = []
        if mods & Qt.ControlModifier:
            parts.append("Ctrl")
        if mods & Qt.ShiftModifier:
            parts.append("Shift")
        if mods & Qt.AltModifier:
            parts.append("Alt")
        mod_str = "+".join(parts)

        vk = int(event.nativeVirtualKey())
        if vk == 0:
            event.accept()
            return
        self.modifier = mod_str
        self.vk_code = vk
        self.desc = qt_key_to_desc(key, vk)
        self._refresh_text()
        event.accept()


class HotkeyDialog(QDialog):
    def __init__(self, hotkeys: List[HotkeyItem], parent=None):
        super().__init__(parent)
        self.setWindowTitle("全局热键设置")
        self.setWindowIcon(create_app_icon())
        self.setStyleSheet(GLOBAL_DIALOG_QSS)
        self.setMinimumWidth(560)
        self._hotkeys = copy.deepcopy(hotkeys)
        self._edits = {}
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        tip = QLabel("点击下方输入框后直接按下目标按键或组合键（支持 Ctrl / Alt / Shift + 按键），按 Backspace 清除设为 NotSet。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color: #94a3b8; font-size: 12px;")
        root.addWidget(tip)

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(10)

        for idx, (hk_id, label) in enumerate(HOTKEY_LABELS):
            r = idx // 2
            c = (idx % 2) * 2
            item = self._hotkeys[hk_id - 1]
            grid.addWidget(QLabel(label), r, c)
            ed = HotkeyLineEdit(item)
            self._edits[hk_id] = ed
            grid.addWidget(ed, r, c + 1)

        root.addLayout(grid)

        foot = QHBoxLayout()
        btn_def = QPushButton("恢复默认 (F5-F9)")
        btn_def.setAutoDefault(False)
        btn_def.clicked.connect(self._restore_defaults)
        foot.addWidget(btn_def)
        foot.addStretch()

        btn_cancel = QPushButton("取 消")
        btn_cancel.setAutoDefault(False)
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("保存热键")
        btn_save.setObjectName("primaryBtn")
        btn_save.setAutoDefault(False)
        btn_save.clicked.connect(self._on_save_clicked)
        foot.addWidget(btn_cancel)
        foot.addWidget(btn_save)
        root.addLayout(foot)

    def _restore_defaults(self):
        for d in DEFAULT_HOTKEYS:
            self._edits[d.hotkey_id].set_item(d)

    def _on_save_clicked(self):
        seen = {}
        label_map = dict(HOTKEY_LABELS)
        for hk_id in range(1, 12):
            ed = self._edits[hk_id]
            item = HotkeyItem(hk_id, ed.modifier, ed.vk_code, ed.desc)
            if not item.is_enabled:
                continue
            key_sig = (item.modifier, item.vk_code)
            if key_sig in seen:
                prev_id = seen[key_sig]
                QMessageBox.warning(
                    self,
                    "快捷键重复",
                    f"「{label_map[prev_id]}」与「{label_map[hk_id]}」设置了相同的快捷键（{item.display_label()}），请修改后再保存。",
                )
                return
            seen[key_sig] = hk_id
        self.accept()

    def result_hotkeys(self) -> List[HotkeyItem]:
        res = []
        for hk_id in range(1, 12):
            ed = self._edits[hk_id]
            res.append(HotkeyItem(hk_id, ed.modifier, ed.vk_code, ed.desc))
        return res
