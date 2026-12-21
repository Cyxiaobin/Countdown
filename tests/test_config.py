import os
import tempfile
import unittest

from core.audio_player import AudioPlayer
from core.config_manager import ConfigManager, hex_to_vb_color, vb_color_to_hex
from core.models import CountDirection, WindowState

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestConfigManager(unittest.TestCase):
    def test_vb_color_roundtrip(self):
        self.assertEqual(vb_color_to_hex("255", "#000000"), "#FF0000")
        self.assertEqual(vb_color_to_hex("65535", "#000000"), "#FFFF00")
        self.assertEqual(vb_color_to_hex("16711935", "#000000"), "#FF00FF")
        self.assertEqual(hex_to_vb_color("#FF0000"), 255)
        self.assertEqual(hex_to_vb_color("#FFFF00"), 65535)
        self.assertEqual(hex_to_vb_color("#FF00FF"), 16711935)

    def test_load_default_ini_and_save_roundtrip(self):
        ini_path = os.path.join(PROJECT_ROOT, "config.ini")
        mgr = ConfigManager(ini_path)
        cfg = mgr.load()
        self.assertEqual(cfg.info_text, "Courteous Countdown")
        self.assertEqual(cfg.active_scheme_id, 1)
        self.assertEqual(cfg.get_scheme(1).total_seconds, 900)
        self.assertEqual(cfg.get_scheme(1).direction, CountDirection.COUNTDOWN)
        self.assertEqual(cfg.get_scheme(3).direction, CountDirection.COUNTUP)
        self.assertEqual(cfg.get_scheme(1).start_state, WindowState.KEEP)
        self.assertTrue(cfg.get_scheme(1).enable_overtime)
        self.assertEqual(cfg.hotkeys[0].desc, "F5")
        self.assertEqual(cfg.hotkeys[5].desc, "SpaceBar")

        with tempfile.TemporaryDirectory() as td:
            out_ini = os.path.join(td, "config.ini")
            out_mgr = ConfigManager(out_ini)
            cfg.get_scheme(1).enable_overtime = False
            out_mgr.save(cfg)
            reloaded = out_mgr.load()
            self.assertFalse(reloaded.get_scheme(1).enable_overtime)
            self.assertEqual(reloaded.active_scheme_id, 1)

    def test_audio_fallback_resolution(self):
        player = AudioPlayer(PROJECT_ROOT)
        resolved = player.resolve_path(r"X:\MissingFolder\提示音.wav")
        self.assertTrue(resolved.lower().endswith(os.path.join("wav", "提示音.wav")))
        self.assertEqual(player.resolve_path(r"Z:\NonExistent\ghost.wav"), "")


if __name__ == "__main__":
    unittest.main()
