import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel

from app_controller import AppController
from core.hotkey_manager import HotkeyManager, MOD_ALT, MOD_CONTROL, MOD_SHIFT, parse_modifier_flags
from core.models import HotkeyItem, TimerState, WindowState
from ui.about_dialog import AboutDialog
from ui.hotkey_dialog import HotkeyDialog, qt_key_to_desc
from ui.option_dialog import OptionDialog


class TestAppIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_modifier_parsing_and_oem_key_desc(self):
        self.assertEqual(parse_modifier_flags(""), 0)
        self.assertEqual(parse_modifier_flags("Ctrl"), MOD_CONTROL)
        self.assertEqual(parse_modifier_flags("Ctrl+Alt+Shift"), MOD_CONTROL | MOD_ALT | MOD_SHIFT)
        self.assertEqual(qt_key_to_desc(0, 219), "[")
        self.assertEqual(qt_key_to_desc(0, 221), "]")

    def test_hotkey_suspend_resume_updates_items(self):
        hm = HotkeyManager(lambda _id: None)
        old = [HotkeyItem(1, "", 116, "F5")]
        new = [HotkeyItem(1, "Alt", 117, "F6")]
        hm.register_all(old)
        hm.suspend()
        hm.resume(new)
        self.assertEqual(hm._items[0].vk_code, 117)
        self.assertEqual(hm._items[0].modifier, "Alt")
        hm.unregister_all()

    def test_controller_views_open_source_branding_and_hotkeys(self):
        with tempfile.TemporaryDirectory() as td:
            ctrl = AppController(td, self.app)
            try:
                ctrl.start_ui()
                self.assertTrue(ctrl.main_win.isVisible())

                # MainWindow has Courteous branding only
                main_texts = [lbl.text() for lbl in ctrl.main_win.findChildren(QLabel)]
                self.assertTrue(any("Courteous" in t for t in main_texts))

                # FullScreen has default Courteous Countdown info text
                fs_texts = [lbl.text() for lbl in ctrl.fs_win.findChildren(QLabel)]
                self.assertTrue(any("Courteous Countdown" in t for t in fs_texts))

                # AboutDialog has Courteous branding only
                ab = AboutDialog()
                ab_texts = [lbl.text() for lbl in ab.findChildren(QLabel)]
                self.assertTrue(any("Courteous" in t for t in ab_texts))
                self.assertFalse(any("PySide6" in t for t in ab_texts))

                # Toolbar start hotkey keeps toolbar when STARTSTATE=KEEP
                ctrl.cfg.active_scheme.start_state = WindowState.KEEP
                ctrl.show_toolbar()
                self.assertTrue(ctrl.tb_win.isVisible())
                ctrl._on_hotkey(1)
                self.assertEqual(ctrl.engine.state, TimerState.RUNNING)
                self.assertTrue(ctrl.tb_win.isVisible())
                self.assertFalse(ctrl.main_win.isVisible())

                ctrl._on_hotkey(6)
                self.assertEqual(ctrl.engine.state, TimerState.PAUSED)
                ctrl._on_hotkey(2)
                self.assertEqual(ctrl.engine.state, TimerState.READY)

                opt = OptionDialog(ctrl.cfg, ctrl.audio, td)
                hk = HotkeyDialog(ctrl.cfg.hotkeys)
                self.assertEqual(len(hk.result_hotkeys()), 11)
                self.assertEqual(len(opt.result_schemes()[0]), 5)
            finally:
                ctrl.cleanup()


if __name__ == "__main__":
    unittest.main()
