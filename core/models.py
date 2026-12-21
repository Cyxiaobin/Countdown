from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import List


class TimerState(str, Enum):
    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    OVERTIME = "overtime"
    OVERTIME_PAUSED = "overtime_paused"
    FINISHED = "finished"


class WindowState(IntEnum):
    MAIN = 0
    TOOLBAR = 1
    FULLSCREEN = 2
    KEEP = 3


class CountDirection(IntEnum):
    COUNTDOWN = 0
    COUNTUP = 1


@dataclass
class SchemeConfig:
    scheme_id: int
    hours: int = 0
    minutes: int = 15
    seconds: int = 0
    direction: CountDirection = CountDirection.COUNTDOWN
    # 5 prompt points stored as integer seconds
    prompts: List[int] = field(default_factory=lambda: [0, 0, 0, 0, 0])
    prompt_wav: str = r"Wav\提示音.wav"
    finish_wav: str = r"Wav\终止音.wav"
    start_state: WindowState = WindowState.KEEP
    finish_state: WindowState = WindowState.KEEP
    max_tools_bar: bool = False
    shake_enabled: bool = False
    enable_overtime: bool = True
    color_normal: str = "#FF0000"      # VB6 255
    color_toolbar: str = "#FFFF00"     # VB6 65535
    color_fullscreen: str = "#FF00FF"  # VB6 16711935
    color_overtime: str = "#FF3B30"    # Bright alert red

    @property
    def total_seconds(self) -> int:
        return max(0, self.hours * 3600 + self.minutes * 60 + self.seconds)

    def format_total(self) -> str:
        return format_seconds(self.total_seconds)


@dataclass
class HotkeyItem:
    hotkey_id: int  # 1..11
    modifier: str = ""  # "", "Ctrl", "Alt", "Shift", "Ctrl+Alt", "Ctrl+Shift", "Shift+Alt", "Ctrl+Alt+Shift"
    vk_code: int = 0
    desc: str = "NotSet"

    @property
    def is_enabled(self) -> bool:
        return bool(self.desc and self.desc != "NotSet" and self.vk_code not in (0, 8, 13))

    def display_label(self) -> str:
        if not self.is_enabled:
            return "NotSet"
        if self.modifier:
            return f"{self.modifier}+{self.desc}"
        return self.desc


@dataclass
class AppConfig:
    info_text: str = "Courteous Countdown"
    window_title: str = "倒计时器"
    active_scheme_id: int = 1
    schemes: List[SchemeConfig] = field(default_factory=list)
    hotkeys: List[HotkeyItem] = field(default_factory=list)

    def get_scheme(self, scheme_id: int) -> SchemeConfig:
        idx = max(1, min(5, scheme_id)) - 1
        return self.schemes[idx]

    @property
    def active_scheme(self) -> SchemeConfig:
        return self.get_scheme(self.active_scheme_id)


def format_seconds(total_sec: int, prefix: str = "") -> str:
    sec = max(0, int(total_sec))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    return f"{prefix}{h:02d}:{m:02d}:{s:02d}"


def split_seconds(total_sec: int):
    sec = max(0, int(total_sec))
    return sec // 3600, (sec % 3600) // 60, sec % 60
