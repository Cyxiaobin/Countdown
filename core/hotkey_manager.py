import ctypes
from ctypes import wintypes
import sys
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QAbstractNativeEventFilter

from .models import HotkeyItem

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000


class _MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", wintypes.POINT),
    ]


def parse_modifier_flags(modifier_str: str) -> int:
    if not modifier_str:
        return 0
    flags = 0
    parts = [p.strip().lower() for p in modifier_str.split("+") if p.strip()]
    if "alt" in parts:
        flags |= MOD_ALT
    if "ctrl" in parts or "control" in parts:
        flags |= MOD_CONTROL
    if "shift" in parts:
        flags |= MOD_SHIFT
    return flags


class HotkeyManager(QAbstractNativeEventFilter):
    """Windows global hotkey manager using RegisterHotKey/UnregisterHotKey + Qt native event filter."""

    def __init__(self, on_hotkey: Callable[[int], None]):
        super().__init__()
        self._on_hotkey = on_hotkey
        self._registered_ids: List[int] = []
        self._items: List[HotkeyItem] = []
        self._suspended = False
        self._user32 = ctypes.windll.user32 if sys.platform == "win32" else None

    def register_all(self, items: List[HotkeyItem]) -> Dict[int, bool]:
        self._items = list(items)
        self.unregister_all()
        results: Dict[int, bool] = {}
        if self._suspended or self._user32 is None:
            return results
        for item in self._items:
            if not item.is_enabled:
                continue
            mods = parse_modifier_flags(item.modifier) | MOD_NOREPEAT
            ok = bool(self._user32.RegisterHotKey(None, item.hotkey_id, mods, item.vk_code))
            results[item.hotkey_id] = ok
            if ok:
                self._registered_ids.append(item.hotkey_id)
        return results

    def unregister_all(self) -> None:
        if self._user32 is None:
            self._registered_ids.clear()
            return
        for hk_id in self._registered_ids:
            try:
                self._user32.UnregisterHotKey(None, hk_id)
            except Exception:
                pass
        self._registered_ids.clear()

    def suspend(self) -> None:
        self._suspended = True
        self.unregister_all()

    def resume(self, items: Optional[List[HotkeyItem]] = None) -> Dict[int, bool]:
        self._suspended = False
        if items is not None:
            self._items = list(items)
        return self.register_all(self._items)

    def nativeEventFilter(self, eventType, message):
        if sys.platform != "win32":
            return False, 0
        if eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            try:
                msg = _MSG.from_address(int(message))
                if msg.message == WM_HOTKEY:
                    hk_id = int(msg.wParam)
                    if hk_id in self._registered_ids:
                        self._on_hotkey(hk_id)
                        return True, 0
            except Exception:
                pass
        return False, 0
