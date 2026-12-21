import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.request

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from app_controller import AppController
from core.qr_generator import make_qr_pixmap, make_qr_svg
from core.remote_server import RemoteServer
from ui.remote_dialog import RemoteDialog
from ui.remote_web import render_mobile_html


class TestRemoteControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_qr_generation(self):
        svg = make_qr_svg("https://example.trycloudflare.com/?token=abc123")
        self.assertIn(b"<svg", svg)
        pm = make_qr_pixmap("https://example.trycloudflare.com/?token=abc123", 128)
        self.assertEqual(pm.width(), 128)
        self.assertEqual(pm.height(), 128)

    def test_remote_http_auth_state_and_action(self):
        received = []
        srv = RemoteServer(
            html_provider=lambda tok: render_mobile_html(tok, "Countdown"),
            on_action=lambda a, v: received.append((a, v)),
            preferred_port=0,
        )
        port = srv.start()
        try:
            srv.broadcast_state({"state": "running", "display_text": "00:05:00"})
            tok = srv.token
            base = f"http://127.0.0.1:{port}"

            # 1. Missing/wrong token rejected with 403
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"{base}/api/state?token=wrong", timeout=5)
            self.assertEqual(ctx.exception.code, 403)

            # 2. Valid token returns mobile HTML
            with urllib.request.urlopen(f"{base}/?token={tok}", timeout=5) as r:
                html = r.read().decode("utf-8")
                self.assertEqual(r.status, 200)
                self.assertIn("临时加减时间", html)
                self.assertIn("手动提示音", html)

            # 3. Valid token returns JSON state
            with urllib.request.urlopen(f"{base}/api/state?token={tok}", timeout=5) as r:
                data = json.loads(r.read().decode("utf-8"))
                self.assertEqual(data["display_text"], "00:05:00")

            # 4. POST /api/action dispatches command
            req = urllib.request.Request(
                f"{base}/api/action?token={tok}",
                data=json.dumps({"action": "adjust", "value": 60}).encode("utf-8"),
                headers={"Content-Type": "application/json", "X-Remote-Token": tok},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as r:
                res = json.loads(r.read().decode("utf-8"))
                self.assertTrue(res["ok"])
            self.assertEqual(received, [("adjust", 60)])

            # 5. Token rotation invalidates old token
            new_tok = srv.rotate_token()
            self.assertNotEqual(tok, new_tok)
            with self.assertRaises(urllib.error.HTTPError) as ctx2:
                urllib.request.urlopen(f"{base}/api/state?token={tok}", timeout=5)
            self.assertEqual(ctx2.exception.code, 403)
        finally:
            srv.stop()

    def test_controller_remote_chime_flash_and_dialog(self):
        with tempfile.TemporaryDirectory() as td:
            ctrl = AppController(td, self.app)
            try:
                ctrl.start_ui()
                # Test remote toggle start -> pause -> resume & start-while-paused resume
                ctrl._handle_remote_action("toggle", None)
                self.assertEqual(ctrl.engine.state.value, "running")
                ctrl._handle_remote_action("toggle", None)
                self.assertEqual(ctrl.engine.state.value, "paused")
                ctrl._handle_remote_action("toggle", None)
                self.assertEqual(ctrl.engine.state.value, "running")
                ctrl._handle_remote_action("pause", None)
                self.assertEqual(ctrl.engine.state.value, "paused")
                ctrl._handle_remote_action("start", None)
                self.assertEqual(ctrl.engine.state.value, "running")
                ctrl._handle_remote_action("reset", None)

                # Test manual chime triggers desktop flash timer
                ctrl._handle_remote_action("chime", None)
                self.assertTrue(ctrl._flash_timer.isActive())
                ctrl._stop_flash()

                # Test remote adjust
                ctrl._handle_remote_action("adjust", 60)
                self.assertEqual(ctrl.engine.effective_total_seconds, ctrl.cfg.active_scheme.total_seconds + 60)

                # Test RemoteDialog instantiation & state update
                dlg = RemoteDialog(td)
                dlg.update_state(
                    active=True,
                    connecting=False,
                    full_url="https://demo.trycloudflare.com/?token=test",
                    local_port=18680,
                    client_count=1,
                )
                self.assertIn("demo.trycloudflare.com", dlg.ed_url.text())
            finally:
                ctrl.cleanup()


if __name__ == "__main__":
    unittest.main()
