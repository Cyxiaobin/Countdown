from datetime import datetime
import os
import random
from typing import Any, Optional

from PySide6.QtCore import QObject, QPoint, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QColorDialog, QInputDialog, QMessageBox

from core.audio_player import AudioPlayer
from core.config_manager import ConfigManager
from core.hotkey_manager import HotkeyManager
from core.models import TimerState, WindowState
from core.remote_server import RemoteServer
from core.timer_engine import TimerEngine, TimerSnapshot
from core.tunnel_manager import CloudflareTunnel, find_cloudflared
from ui.about_dialog import AboutDialog
from ui.assets import shake_widget
from ui.context_menu import build_context_menu
from ui.fullscreen_window import FullScreenWindow
from ui.hotkey_dialog import HOTKEY_LABELS, HotkeyDialog
from ui.main_window import MainWindow
from ui.option_dialog import OptionDialog
from ui.remote_dialog import RemoteDialog
from ui.remote_web import render_mobile_html
from ui.toolbar_window import ToolbarWindow


class AppController(QObject):
    # Cross-thread signals (QueuedConnection back to Qt main thread)
    _remote_action_sig = Signal(str, object)
    _remote_clients_sig = Signal(int)
    _tunnel_ready_sig = Signal(str)
    _tunnel_error_sig = Signal(str)
    _tunnel_stopped_sig = Signal()

    def __init__(self, base_dir: str, app: QApplication):
        super().__init__()
        self.base_dir = base_dir
        self.app = app

        self.cfg_mgr = ConfigManager(os.path.join(base_dir, "config.ini"))
        self.cfg = self.cfg_mgr.load()
        self.audio = AudioPlayer(base_dir)

        self.engine = TimerEngine(
            scheme=self.cfg.active_scheme,
            on_prompt=self._on_prompt,
            on_finished=self._on_finished,
            on_state_changed=self._on_state_changed,
        )

        # Views
        self.main_win = MainWindow()
        self.tb_win = ToolbarWindow(max_mode=False)
        self.tb_max_win = ToolbarWindow(max_mode=True)
        self.fs_win = FullScreenWindow()
        self._active_view_name = "main"

        # Public Remote Control (Loopback HTTP+SSE + Cloudflare Tunnel / Custom Public URL)
        self.remote_server = RemoteServer(
            html_provider=lambda tok: render_mobile_html(tok, app_title=self.cfg.window_title),
            on_action=self._remote_action_sig.emit,
            on_clients_changed=self._remote_clients_sig.emit,
        )
        self.tunnel = CloudflareTunnel(
            on_ready=self._tunnel_ready_sig.emit,
            on_error=self._tunnel_error_sig.emit,
            on_stopped=self._tunnel_stopped_sig.emit,
        )
        self.remote_dlg: Optional[RemoteDialog] = None
        self._public_base_url: str = ""
        self._remote_connecting: bool = False
        self._remote_error: str = ""
        self._remote_clients: int = 0

        # Hotkeys
        self.hotkeys = HotkeyManager(on_hotkey=self._on_hotkey)
        self.app.installNativeEventFilter(self.hotkeys)

        # Flash timer (replaces MainForm.Timer2: 500ms x 7 ticks)
        self._flash_count = 0
        self._flash_timer = QTimer(self)
        self._flash_timer.timeout.connect(self._on_flash_tick)

        # Poll timer (100ms monotonic polling + wall-clock refresh)
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._on_poll)
        self._poll_timer.start(100)

        self._wire_signals()
        self._apply_config_to_views()
        self.hotkeys.register_all(self.cfg.hotkeys)
        self._on_state_changed(self.engine.snapshot())
        self._on_poll()

    def _wire_signals(self):
        # Cross-thread remote control signals
        self._remote_action_sig.connect(self._handle_remote_action)
        self._remote_clients_sig.connect(self._on_remote_clients_changed)
        self._tunnel_ready_sig.connect(self._on_tunnel_ready)
        self._tunnel_error_sig.connect(self._on_tunnel_error)
        self._tunnel_stopped_sig.connect(self._on_tunnel_stopped)

        # Main window
        self.main_win.start_clicked.connect(self.action_start)
        self.main_win.pause_clicked.connect(self.action_pause_resume)
        self.main_win.reset_clicked.connect(self.action_reset)
        self.main_win.option_clicked.connect(self.open_options)
        self.main_win.fullscreen_clicked.connect(self.show_fullscreen)
        self.main_win.toolbar_clicked.connect(self.show_toolbar)
        self.main_win.remote_clicked.connect(self.open_remote)
        self.main_win.exit_clicked.connect(self.exit_app)
        self.main_win.title_double_clicked.connect(self.edit_window_title)
        self.main_win.clock_double_clicked.connect(lambda: self.pick_color("normal"))
        self.main_win.context_menu_requested.connect(self.show_context_menu)

        # Toolbars
        for tb in (self.tb_win, self.tb_max_win):
            tb.start_or_pause_clicked.connect(self.action_start_or_pause)
            tb.reset_clicked.connect(self.action_reset)
            tb.fullscreen_clicked.connect(self.show_fullscreen)
            tb.main_clicked.connect(self.show_main)
            tb.option_clicked.connect(self.open_options)
            tb.clock_double_clicked.connect(lambda: self.pick_color("toolbar"))
            tb.context_menu_requested.connect(self.show_context_menu)

        # Fullscreen
        self.fs_win.start_or_pause_clicked.connect(self.action_start_or_pause)
        self.fs_win.reset_clicked.connect(self.action_reset)
        self.fs_win.toolbar_clicked.connect(self.show_toolbar)
        self.fs_win.exit_fullscreen_clicked.connect(self.show_main)
        self.fs_win.clock_double_clicked.connect(lambda: self.pick_color("fullscreen"))
        self.fs_win.context_menu_requested.connect(self.show_context_menu)

    def start_ui(self):
        self.show_main()

    def _active_visible_window(self):
        for w in (self.main_win, self.tb_win, self.tb_max_win, self.fs_win):
            if w.isVisible():
                return w
        return self.main_win

    def _apply_config_to_views(self):
        s = self.cfg.active_scheme
        self.main_win.set_colors(s.color_normal, s.color_overtime)
        self.tb_win.set_colors(s.color_toolbar, s.color_overtime)
        self.tb_max_win.set_colors(s.color_toolbar, s.color_overtime)
        self.fs_win.set_colors(s.color_fullscreen, s.color_overtime)

        self.main_win.set_header_info(
            self.cfg.window_title, s.scheme_id, s.format_total(), s.direction, self.cfg.info_text
        )
        self.fs_win.set_scheme_info(s.scheme_id, s.format_total(), s.direction)
        self.fs_win.set_info_text(self.cfg.info_text)
        self._broadcast_remote_state()

    def _broadcast_remote_state(self, snap: Optional[TimerSnapshot] = None):
        snap = snap or self.engine.snapshot()
        s = self.cfg.active_scheme
        payload = {
            "state": snap.state.value,
            "display_text": snap.display_text,
            "display_seconds": snap.display_seconds,
            "start_time_str": snap.start_time_str,
            "end_time_str": snap.end_time_str,
            "total_time_str": snap.total_time_str,
            "is_overtime": snap.is_overtime,
            "direction": int(snap.direction),
            "active_scheme_id": self.cfg.active_scheme_id,
            "active_view": self._active_view_name,
            "normal_color": s.color_normal,
            "overtime_color": s.color_overtime,
        }
        self.remote_server.broadcast_state(payload)

    # --- Window Switching ---
    def show_main(self):
        self._active_view_name = "main"
        self.tb_win.hide()
        self.tb_max_win.hide()
        self.fs_win.hide()
        self.main_win.show()
        self.main_win.raise_()
        self.main_win.activateWindow()
        self._broadcast_remote_state()

    def show_toolbar(self):
        self._active_view_name = "toolbar"
        self.main_win.hide()
        self.fs_win.hide()
        if self.cfg.active_scheme.max_tools_bar:
            self.tb_win.hide()
            self.tb_max_win.show()
            self.tb_max_win.raise_()
        else:
            self.tb_max_win.hide()
            self.tb_win.show()
            self.tb_win.raise_()
        self._broadcast_remote_state()

    def show_fullscreen(self):
        self._active_view_name = "fullscreen"
        self.main_win.hide()
        self.tb_win.hide()
        self.tb_max_win.hide()
        self.fs_win.showFullScreen()
        self.fs_win.raise_()
        self._broadcast_remote_state()

    def _switch_by_state(self, state: WindowState):
        if state == WindowState.MAIN:
            self.show_main()
        elif state == WindowState.TOOLBAR:
            self.show_toolbar()
        elif state == WindowState.FULLSCREEN:
            self.show_fullscreen()

    # --- Timer Actions ---
    def action_start(self):
        if self.engine.is_active:
            return
        self._stop_flash()
        self.engine.start()
        self._switch_by_state(self.cfg.active_scheme.start_state)

    def action_pause_resume(self):
        if not self.engine.is_active:
            return
        self.engine.toggle_pause()

    def action_start_or_pause(self):
        if self.engine.is_active:
            self.action_pause_resume()
        else:
            self.action_start()

    def action_reset(self):
        self._stop_flash()
        self.audio.stop()
        self.engine.reset()

    def action_adjust_time(self, delta_seconds: int):
        self.engine.adjust_seconds(delta_seconds)

    def action_manual_chime(self):
        """Play current scheme's prompt sound and flash digits on desktop views."""
        self.audio.play(self.cfg.active_scheme.prompt_wav)
        self._start_flash()

    def select_scheme(self, scheme_id: int):
        if self.engine.is_active:
            return
        self.cfg.active_scheme_id = max(1, min(5, scheme_id))
        self.cfg_mgr.save(self.cfg)
        self.engine.set_scheme(self.cfg.active_scheme)
        self._apply_config_to_views()
        self._on_state_changed(self.engine.snapshot())

    # --- Public Remote Control ---
    def open_remote(self):
        if self.remote_dlg is None:
            self.remote_dlg = RemoteDialog(self.base_dir, parent=None)
            self.remote_dlg.start_requested.connect(self.start_public_remote)
            self.remote_dlg.stop_requested.connect(self.stop_public_remote)
            self.remote_dlg.rotate_token_requested.connect(self.rotate_remote_token)
        self._sync_remote_dialog()
        self.remote_dlg.show()
        self.remote_dlg.raise_()
        self.remote_dlg.activateWindow()

    def _current_remote_full_url(self) -> str:
        if not self._public_base_url:
            return ""
        base = self._public_base_url.rstrip("/")
        return f"{base}/?token={self.remote_server.token}"

    def _sync_remote_dialog(self):
        if self.remote_dlg is None:
            return
        self.remote_dlg.update_state(
            active=self.remote_server.is_running and bool(self._public_base_url),
            connecting=self._remote_connecting,
            full_url=self._current_remote_full_url(),
            local_port=self.remote_server.port,
            client_count=self._remote_clients,
            error_msg=self._remote_error,
        )

    def start_public_remote(self, custom_public_url: str = ""):
        self._remote_error = ""
        self._public_base_url = ""
        self.tunnel.stop()

        port = self.remote_server.start()
        self._broadcast_remote_state()

        if custom_public_url:
            self._remote_connecting = False
            self._public_base_url = custom_public_url.rstrip("/")
            self._sync_remote_dialog()
            return

        cf_bin = find_cloudflared(self.base_dir)
        if not cf_bin:
            self.remote_server.stop()
            self._remote_connecting = False
            self._remote_error = "未找到 cloudflared 组件，请先点击上方一键下载或填写自定义公网地址。"
            self._sync_remote_dialog()
            return

        self._remote_connecting = True
        self._sync_remote_dialog()
        self.tunnel.start(cf_bin, port)

    def stop_public_remote(self):
        self._remote_connecting = False
        self._remote_error = ""
        self._public_base_url = ""
        self._remote_clients = 0
        self.tunnel.stop()
        self.remote_server.stop()
        self._sync_remote_dialog()

    def rotate_remote_token(self):
        self.remote_server.rotate_token()
        self._sync_remote_dialog()

    def _on_tunnel_ready(self, public_url: str):
        self._remote_connecting = False
        self._remote_error = ""
        self._public_base_url = public_url
        self._sync_remote_dialog()

    def _on_tunnel_error(self, msg: str):
        self._remote_connecting = False
        self._public_base_url = ""
        self._remote_error = msg
        self.remote_server.stop()
        self._sync_remote_dialog()

    def _on_tunnel_stopped(self):
        if self._public_base_url:
            self._public_base_url = ""
            self._remote_connecting = False
            self._remote_error = "Cloudflare 公网通道已意外断开，请重新开启。"
            self.remote_server.stop()
            self._sync_remote_dialog()

    def _on_remote_clients_changed(self, count: int):
        self._remote_clients = count
        self._sync_remote_dialog()

    def _handle_remote_action(self, action: str, value: Any):
        if action == "toggle":
            self.action_start_or_pause()
        elif action == "start":
            if self.engine.state in (TimerState.PAUSED, TimerState.OVERTIME_PAUSED):
                self.action_pause_resume()
            else:
                self.action_start()
        elif action == "pause" or action == "resume":
            self.action_pause_resume()
        elif action == "reset":
            self.action_reset()
        elif action == "adjust":
            try:
                self.action_adjust_time(int(value))
            except (TypeError, ValueError):
                pass
        elif action == "chime":
            self.action_manual_chime()
        elif action == "stop_audio":
            self.audio.stop()
        elif action == "switch_view":
            if value == "main":
                self.show_main()
            elif value == "toolbar":
                self.show_toolbar()
            elif value == "fullscreen":
                self.show_fullscreen()
        elif action == "select_scheme":
            try:
                self.select_scheme(int(value))
            except (TypeError, ValueError):
                pass

    # --- Engine Callbacks ---
    def _on_poll(self):
        self.main_win.set_current_wall_time(datetime.now().strftime("%H:%M:%S"))
        self.engine.poll()

    def _on_state_changed(self, snap: TimerSnapshot):
        start_hk = self.cfg.hotkeys[0].display_label()
        pause_hk = self.cfg.hotkeys[5].display_label()
        self.main_win.update_snapshot(snap, start_hk=start_hk, pause_hk=pause_hk)
        self.tb_win.update_snapshot(snap)
        self.tb_max_win.update_snapshot(snap)
        self.fs_win.update_snapshot(snap)
        self._broadcast_remote_state(snap)

    def _on_prompt(self, _sec: int):
        s = self.cfg.active_scheme
        self.audio.play(s.prompt_wav)
        self._start_flash()
        if s.shake_enabled:
            self._trigger_shake()

    def _on_finished(self):
        s = self.cfg.active_scheme
        self._stop_flash()
        self.audio.play(s.finish_wav)
        self._switch_by_state(s.finish_state)
        if s.shake_enabled:
            self._trigger_shake()

    def _trigger_shake(self):
        for w in (self.main_win, self.tb_win, self.tb_max_win):
            if w.isVisible():
                shake_widget(w)

    # --- Flash (Timer2: 500ms x 7 ticks) ---
    def _start_flash(self):
        self._flash_count = 0
        self._flash_timer.start(500)
        self._on_flash_tick()

    def _stop_flash(self):
        if self._flash_timer.isActive():
            self._flash_timer.stop()
        for w in (self.main_win, self.tb_win, self.tb_max_win, self.fs_win):
            w.set_flash_color(None)

    def _on_flash_tick(self):
        if self._flash_count >= 7:
            self._stop_flash()
            return
        self._flash_count += 1
        r = random.randint(80, 255)
        g = random.randint(80, 255)
        b = random.randint(80, 255)
        c = f"#{r:02X}{g:02X}{b:02X}"
        for w in (self.main_win, self.tb_win, self.tb_max_win, self.fs_win):
            w.set_flash_color(c)

    # --- Global Hotkey Dispatch (IDs 1..11) ---
    def _on_hotkey(self, hk_id: int):
        if hk_id == 1:
            if not self.engine.is_active:
                self.action_start()
        elif hk_id == 2:
            self.action_reset()
        elif hk_id == 3:
            self.show_toolbar()
        elif hk_id == 4:
            self.show_fullscreen()
        elif hk_id == 5:
            self.show_main()
        elif hk_id == 6:
            if self.engine.is_active:
                self.action_pause_resume()
        elif 7 <= hk_id <= 11:
            if not self.engine.is_active:
                self.select_scheme(hk_id - 6)

    # --- Settings & Context Menu ---
    def show_context_menu(self, global_pos: QPoint):
        callbacks = {
            "start": self.action_start,
            "pause": self.action_pause_resume,
            "reset": self.action_reset,
            "select_scheme": self.select_scheme,
            "show_main": self.show_main,
            "show_toolbar": self.show_toolbar,
            "show_fullscreen": self.show_fullscreen,
            "toggle_max_toolbar": self.toggle_max_toolbar,
            "toggle_shake": self.toggle_shake,
            "edit_info": self.edit_info_text,
            "open_remote": self.open_remote,
            "open_hotkeys": self.open_hotkeys,
            "open_options": self.open_options,
            "open_about": self.open_about,
            "exit": self.exit_app,
        }
        menu = build_context_menu(self.cfg, self.engine.state, callbacks, parent=self._active_visible_window())
        menu.exec(global_pos)

    def toggle_max_toolbar(self):
        s = self.cfg.active_scheme
        s.max_tools_bar = not s.max_tools_bar
        self.cfg_mgr.save(self.cfg)
        if self.tb_win.isVisible() or self.tb_max_win.isVisible():
            self.show_toolbar()

    def toggle_shake(self):
        s = self.cfg.active_scheme
        s.shake_enabled = not s.shake_enabled
        self.cfg_mgr.save(self.cfg)

    def pick_color(self, target: str):
        s = self.cfg.active_scheme
        is_ot = self.engine.snapshot().is_overtime
        if is_ot:
            init_c = s.color_overtime
            title = "选择超时时间文字颜色"
        elif target == "normal":
            init_c = s.color_normal
            title = "选择主界面时间文字颜色"
        elif target == "toolbar":
            init_c = s.color_toolbar
            title = "选择工具条时间文字颜色"
        else:
            init_c = s.color_fullscreen
            title = "选择全屏时间文字颜色"

        c = QColorDialog.getColor(QColor(init_c), self._active_visible_window(), title)
        if not c.isValid():
            return
        hex_c = c.name().upper()
        if is_ot:
            s.color_overtime = hex_c
        elif target == "normal":
            s.color_normal = hex_c
        elif target == "toolbar":
            s.color_toolbar = hex_c
        else:
            s.color_fullscreen = hex_c
        self.cfg_mgr.save(self.cfg)
        self._apply_config_to_views()

    def edit_window_title(self):
        self.hotkeys.suspend()
        try:
            text, ok = QInputDialog.getText(
                self._active_visible_window(),
                "修改程序标题",
                "请输入新的窗口标题：",
                text=self.cfg.window_title,
            )
            if ok and text.strip():
                self.cfg.window_title = text.strip()
                self.cfg_mgr.save(self.cfg)
                self._apply_config_to_views()
        finally:
            self.hotkeys.resume()

    def edit_info_text(self):
        self.hotkeys.suspend()
        try:
            text, ok = QInputDialog.getText(
                self._active_visible_window(),
                "修改全屏程序信息",
                "请输入底部显示的单位/程序信息：",
                text=self.cfg.info_text,
            )
            if ok and text.strip():
                self.cfg.info_text = text.strip()
                self.cfg_mgr.save(self.cfg)
                self._apply_config_to_views()
        finally:
            self.hotkeys.resume()

    def open_options(self):
        self.hotkeys.suspend()
        try:
            dlg = OptionDialog(self.cfg, self.audio, self.base_dir, parent=self._active_visible_window())
            if dlg.exec():
                schemes, selected_id = dlg.result_schemes()
                self.cfg.schemes = schemes
                if not self.engine.is_active:
                    self.cfg.active_scheme_id = selected_id
                    self.engine.set_scheme(self.cfg.active_scheme)
                self.cfg_mgr.save(self.cfg)
                self._apply_config_to_views()
                self._on_state_changed(self.engine.snapshot())
        finally:
            self.hotkeys.resume()

    def open_hotkeys(self):
        self.hotkeys.suspend()
        saved = False
        try:
            dlg = HotkeyDialog(self.cfg.hotkeys, parent=self._active_visible_window())
            if dlg.exec():
                self.cfg.hotkeys = dlg.result_hotkeys()
                self.cfg_mgr.save(self.cfg)
                self._on_state_changed(self.engine.snapshot())
                saved = True
        finally:
            results = self.hotkeys.resume(self.cfg.hotkeys)

        if saved:
            failed = [hk_id for hk_id, ok in results.items() if not ok]
            if failed:
                label_map = dict(HOTKEY_LABELS)
                lines = []
                for fid in failed:
                    hk_desc = self.cfg.hotkeys[fid - 1].display_label()
                    lines.append(f"• {label_map.get(fid, f'热键{fid}')}（{hk_desc}）")
                QMessageBox.warning(
                    self._active_visible_window(),
                    "部分全局热键注册失败",
                    "以下快捷键已被 Windows 系统或其他程序占用（例如 Ctrl+Space 为输入法切换键），请更换其他按键：\n\n"
                    + "\n".join(lines),
                )

    def open_about(self):
        self.hotkeys.suspend()
        try:
            dlg = AboutDialog(parent=self._active_visible_window())
            dlg.exec()
        finally:
            self.hotkeys.resume()

    def cleanup(self):
        self._poll_timer.stop()
        self._stop_flash()
        self.tunnel.stop()
        self.remote_server.stop()
        self.audio.stop()
        self.hotkeys.unregister_all()
        if self.remote_dlg is not None:
            self.remote_dlg.close()

    def exit_app(self):
        self.cleanup()
        self.app.quit()
