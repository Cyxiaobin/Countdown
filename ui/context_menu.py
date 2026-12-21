from PySide6.QtWidgets import QMenu

from core.models import AppConfig, TimerState


def build_context_menu(cfg: AppConfig, state: TimerState, callbacks: dict, parent=None) -> QMenu:
    menu = QMenu(parent)
    menu.setStyleSheet("""
        QMenu {
            background-color: #161b26;
            color: #e2e8f0;
            border: 1px solid #334155;
            border-radius: 8px;
            padding: 6px 0;
            font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
            font-size: 13px;
        }
        QMenu::item {
            padding: 6px 24px 6px 16px;
        }
        QMenu::item:selected {
            background-color: #0284c7;
            color: #ffffff;
        }
        QMenu::item:disabled {
            color: #64748b;
        }
        QMenu::separator {
            height: 1px;
            background: #2b3548;
            margin: 4px 10px;
        }
    """)

    def hk_txt(hk_id: int) -> str:
        lbl = cfg.hotkeys[hk_id - 1].display_label()
        return f"\t{lbl}" if lbl != "NotSet" else ""

    is_active = state in (TimerState.RUNNING, TimerState.PAUSED, TimerState.OVERTIME, TimerState.OVERTIME_PAUSED)
    is_paused = state in (TimerState.PAUSED, TimerState.OVERTIME_PAUSED)

    act_start = menu.addAction(f"▶ 开始计时{hk_txt(1)}")
    act_start.setEnabled(not is_active)
    act_start.triggered.connect(callbacks["start"])

    pause_name = "▶ 继续计时" if is_paused else "⏸ 暂停计时"
    act_pause = menu.addAction(f"{pause_name}{hk_txt(6)}")
    act_pause.setEnabled(is_active)
    act_pause.triggered.connect(callbacks["pause"])

    act_reset = menu.addAction(f"↺ 复位计时{hk_txt(2)}")
    act_reset.triggered.connect(callbacks["reset"])

    menu.addSeparator()

    # 5 Schemes
    for s in cfg.schemes:
        sid = s.scheme_id
        act = menu.addAction(f"计时方案 {sid} ({s.format_total()}){hk_txt(6 + sid)}")
        act.setCheckable(True)
        act.setChecked(sid == cfg.active_scheme_id)
        act.setEnabled(not is_active)
        act.triggered.connect(lambda checked=False, x=sid: callbacks["select_scheme"](x))

    menu.addSeparator()

    act_main = menu.addAction(f"普通主界面{hk_txt(5)}")
    act_main.triggered.connect(callbacks["show_main"])

    act_tb = menu.addAction(f"工具条模式{hk_txt(3)}")
    act_tb.triggered.connect(callbacks["show_toolbar"])

    act_fs = menu.addAction(f"全屏模式{hk_txt(4)}")
    act_fs.triggered.connect(callbacks["show_fullscreen"])

    menu.addSeparator()

    active_scheme = cfg.active_scheme
    act_max_tb = menu.addAction("使用特大工具条")
    act_max_tb.setCheckable(True)
    act_max_tb.setChecked(active_scheme.max_tools_bar)
    act_max_tb.triggered.connect(callbacks["toggle_max_toolbar"])

    act_shake = menu.addAction("窗口抖动提示")
    act_shake.setCheckable(True)
    act_shake.setChecked(active_scheme.shake_enabled)
    act_shake.triggered.connect(callbacks["toggle_shake"])

    menu.addSeparator()

    act_info = menu.addAction("修改全屏程序信息...")
    act_info.triggered.connect(callbacks["edit_info"])

    act_remote = menu.addAction("📱 手机公网遥控...")
    act_remote.triggered.connect(callbacks["open_remote"])

    act_hk = menu.addAction("全局热键设置...")
    act_hk.triggered.connect(callbacks["open_hotkeys"])

    act_opt = menu.addAction("选项设置...")
    act_opt.triggered.connect(callbacks["open_options"])

    act_about = menu.addAction("关于...")
    act_about.triggered.connect(callbacks["open_about"])

    menu.addSeparator()

    act_exit = menu.addAction("退出程序")
    act_exit.triggered.connect(callbacks["exit"])

    return menu
