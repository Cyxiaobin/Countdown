import configparser
import os
from typing import List

from .models import (
    AppConfig,
    CountDirection,
    HotkeyItem,
    SchemeConfig,
    WindowState,
    split_seconds,
)

DEFAULT_INFO_TEXT = "Courteous Countdown"

# Default global hotkeys
DEFAULT_HOTKEYS = [
    HotkeyItem(1, "", 116, "F5"),        # Start
    HotkeyItem(2, "", 117, "F6"),        # Reset
    HotkeyItem(3, "", 118, "F7"),        # Toolbar
    HotkeyItem(4, "", 119, "F8"),        # Fullscreen
    HotkeyItem(5, "", 120, "F9"),        # Main
    HotkeyItem(6, "", 32, "SpaceBar"),   # Pause / Resume
    HotkeyItem(7, "", 97, "Num1"),       # Scheme 1
    HotkeyItem(8, "", 98, "Num2"),       # Scheme 2
    HotkeyItem(9, "", 99, "Num3"),       # Scheme 3
    HotkeyItem(10, "", 100, "Num4"),     # Scheme 4
    HotkeyItem(11, "", 101, "Num5"),     # Scheme 5
]


def vb_color_to_hex(val: str, default_hex: str) -> str:
    """Convert VB6 OLE/COLORREF integer (R + G*256 + B*65536) or #RRGGBB to #RRGGBB."""
    if not val:
        return default_hex
    s = str(val).strip()
    if s.startswith("#") and len(s) == 7:
        return s.upper()
    try:
        n = int(s) & 0xFFFFFF
        r = n & 0xFF
        g = (n >> 8) & 0xFF
        b = (n >> 16) & 0xFF
        return f"#{r:02X}{g:02X}{b:02X}"
    except ValueError:
        return default_hex


def hex_to_vb_color(hex_color: str) -> int:
    """Convert #RRGGBB to VB6 COLORREF integer (R + G*256 + B*65536)."""
    s = hex_color.strip().lstrip("#")
    if len(s) != 6:
        return 255
    r = int(s[0:2], 16)
    g = int(s[2:4], 16)
    b = int(s[4:6], 16)
    return r + (g << 8) + (b << 16)


def _read_ini_text(path: str) -> str:
    for enc in ("utf-8-sig", "gb18030", "gbk", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


class ConfigManager:
    def __init__(self, ini_path: str):
        self.ini_path = ini_path

    def load(self) -> AppConfig:
        cp = configparser.ConfigParser(interpolation=None)
        cp.optionxform = str  # preserve case for VB6 keys
        if os.path.exists(self.ini_path):
            cp.read_string(_read_ini_text(self.ini_path))

        info_text = cp.get("InfoTxtSet", "ShowinfoTxt", fallback=DEFAULT_INFO_TEXT).strip()
        if not info_text:
            info_text = DEFAULT_INFO_TEXT

        window_title = cp.get("InfoTxtSet", "WindowTitle", fallback="倒计时器").strip() or "倒计时器"

        try:
            active_id = int(cp.get("FangAnSelect", "JsFangAnId", fallback="1").strip())
        except ValueError:
            active_id = 1
        active_id = max(1, min(5, active_id))

        schemes: List[SchemeConfig] = []
        for sid in range(1, 6):
            comm = f"COMMSET{sid}"
            js = f"JSSET{sid}"
            ts = f"TSSET{sid}"
            wav = f"WAVSET{sid}"
            col = f"ColorSet{sid}"

            def get_int(sec, key, default):
                try:
                    return int(cp.get(sec, key, fallback=str(default)).strip())
                except ValueError:
                    return default

            hh = max(0, min(99, get_int(js, "JSHH", 0)))
            mm = max(0, min(59, get_int(js, "JSMM", 0 if sid != 1 else 15)))
            ss = max(0, min(59, get_int(js, "JSSS", 30 if (hh == 0 and mm == 0) else 0)))
            jsfx = get_int(js, "JSFX", 0)
            direction = CountDirection.COUNTUP if jsfx == 1 else CountDirection.COUNTDOWN

            prompts = []
            for p_idx in range(1, 6):
                ph = max(0, get_int(ts, f"TSHH{p_idx}", 0))
                pm = max(0, get_int(ts, f"TSMM{p_idx}", 0))
                ps = max(0, get_int(ts, f"TSSS{p_idx}", 0))
                prompts.append(ph * 3600 + pm * 60 + ps)

            ts_wav = cp.get(wav, "TSWAV", fallback=r"Wav\提示音.wav").strip()
            js_wav = cp.get(wav, "JSWAV", fallback=r"Wav\终止音.wav").strip()

            start_val = get_int(comm, "STARTSTATE", int(WindowState.KEEP))
            finish_val = get_int(comm, "FINSHSTATE", int(WindowState.KEEP))
            start_state = WindowState(start_val) if start_val in (0, 1, 2, 3) else WindowState.KEEP
            finish_state = WindowState(finish_val) if finish_val in (0, 1, 2, 3) else WindowState.KEEP

            max_tb = cp.get(comm, "MaxToolsBar", fallback="No").strip().lower() == "yes"
            shake = cp.get(comm, "DouDong", fallback="No").strip().lower() == "yes"
            enable_ot = cp.get(comm, "EnableOvertime", fallback="Yes").strip().lower() != "no"

            c_norm = vb_color_to_hex(cp.get(col, "Normal", fallback="255"), "#FF0000")
            c_tb = vb_color_to_hex(cp.get(col, "ToolsBar", fallback="65535"), "#FFFF00")
            c_fs = vb_color_to_hex(cp.get(col, "FullScreen", fallback="16711935"), "#FF00FF")
            c_ot = vb_color_to_hex(cp.get(col, "Overtime", fallback="#FF3B30"), "#FF3B30")

            schemes.append(
                SchemeConfig(
                    scheme_id=sid,
                    hours=hh,
                    minutes=mm,
                    seconds=ss,
                    direction=direction,
                    prompts=prompts,
                    prompt_wav=ts_wav,
                    finish_wav=js_wav,
                    start_state=start_state,
                    finish_state=finish_state,
                    max_tools_bar=max_tb,
                    shake_enabled=shake,
                    enable_overtime=enable_ot,
                    color_normal=c_norm,
                    color_toolbar=c_tb,
                    color_fullscreen=c_fs,
                    color_overtime=c_ot,
                )
            )

        hotkeys: List[HotkeyItem] = []
        has_hk_sec = cp.has_section("COMMSET")
        for idx in range(1, 12):
            if has_hk_sec:
                mod = cp.get("COMMSET", f"HotKeySetA{idx}", fallback="").strip()
                try:
                    vk = int(cp.get("COMMSET", f"HotKeySetB{idx}", fallback="0").strip())
                except ValueError:
                    vk = 0
                desc = cp.get("COMMSET", f"HotKeyDesc{idx}", fallback="NotSet").strip() or "NotSet"
                hotkeys.append(HotkeyItem(idx, mod, vk, desc))
            else:
                d = DEFAULT_HOTKEYS[idx - 1]
                hotkeys.append(HotkeyItem(d.hotkey_id, d.modifier, d.vk_code, d.desc))

        return AppConfig(
            info_text=info_text,
            window_title=window_title,
            active_scheme_id=active_id,
            schemes=schemes,
            hotkeys=hotkeys,
        )

    def save(self, cfg: AppConfig) -> None:
        cp = configparser.ConfigParser(interpolation=None)
        cp.optionxform = str

        cp["InfoTxtSet"] = {
            "ShowinfoTxt": cfg.info_text or DEFAULT_INFO_TEXT,
            "WindowTitle": cfg.window_title or "倒计时器",
        }
        cp["FangAnSelect"] = {
            "JsFangAnId": str(max(1, min(5, cfg.active_scheme_id))),
        }

        hk_dict = {}
        for hk in cfg.hotkeys:
            i = hk.hotkey_id
            hk_dict[f"HotKeySetA{i}"] = hk.modifier
            hk_dict[f"HotKeySetB{i}"] = str(hk.vk_code)
            hk_dict[f"HotKeyDesc{i}"] = hk.desc
        cp["COMMSET"] = hk_dict

        for s in cfg.schemes:
            sid = s.scheme_id
            cp[f"COMMSET{sid}"] = {
                "MaxToolsBar": "Yes" if s.max_tools_bar else "No",
                "STARTSTATE": str(int(s.start_state)),
                "FINSHSTATE": str(int(s.finish_state)),
                "DouDong": "Yes" if s.shake_enabled else "No",
                "EnableOvertime": "Yes" if s.enable_overtime else "No",
            }
            cp[f"JSSET{sid}"] = {
                "JSHH": f"{s.hours:02d}",
                "JSMM": f"{s.minutes:02d}",
                "JSSS": f"{s.seconds:02d}",
                "JSFX": str(int(s.direction)),
            }
            ts_dict = {}
            for p_idx in range(5):
                p_sec = s.prompts[p_idx] if p_idx < len(s.prompts) else 0
                ph, pm, ps = split_seconds(p_sec)
                ts_dict[f"TSHH{p_idx + 1}"] = f"{ph:02d}"
                ts_dict[f"TSMM{p_idx + 1}"] = f"{pm:02d}"
                ts_dict[f"TSSS{p_idx + 1}"] = f"{ps:02d}"
            cp[f"TSSET{sid}"] = ts_dict
            cp[f"WAVSET{sid}"] = {
                "TSWAV": s.prompt_wav,
                "JSWAV": s.finish_wav,
            }
            cp[f"ColorSet{sid}"] = {
                "Normal": str(hex_to_vb_color(s.color_normal)),
                "ToolsBar": str(hex_to_vb_color(s.color_toolbar)),
                "FullScreen": str(hex_to_vb_color(s.color_fullscreen)),
                "Overtime": str(hex_to_vb_color(s.color_overtime)),
            }

        os.makedirs(os.path.dirname(os.path.abspath(self.ini_path)), exist_ok=True)
        with open(self.ini_path, "w", encoding="utf-8") as f:
            cp.write(f, space_around_delimiters=False)
