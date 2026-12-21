from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, Optional, Set
import time

from .models import CountDirection, SchemeConfig, TimerState, format_seconds


@dataclass
class TimerSnapshot:
    state: TimerState
    display_text: str
    display_seconds: int
    start_time_str: str
    end_time_str: str
    total_time_str: str
    is_overtime: bool
    direction: CountDirection


class TimerEngine:
    """Monotonic-clock timer state machine supporting countdown, count-up, prompts, overtime, and live +/- adjustment."""

    def __init__(
        self,
        scheme: SchemeConfig,
        on_prompt: Optional[Callable[[int], None]] = None,
        on_finished: Optional[Callable[[], None]] = None,
        on_state_changed: Optional[Callable[[TimerSnapshot], None]] = None,
    ):
        self._scheme = scheme
        self._on_prompt = on_prompt
        self._on_finished = on_finished
        self._on_state_changed = on_state_changed

        self._state = TimerState.READY
        self._effective_total: int = self._scheme.total_seconds
        self._elapsed_base: float = 0.0
        self._run_started_mono: Optional[float] = None
        self._display_seconds: int = self._initial_display_seconds()
        self._start_time_str: str = "00:00:00"
        self._end_time_str: str = "00:00:00"
        self._triggered_prompts: Set[int] = set()
        self._last_emitted_key = None

    def _initial_display_seconds(self) -> int:
        if self._scheme.direction == CountDirection.COUNTDOWN:
            return self._effective_total
        return 0

    @property
    def state(self) -> TimerState:
        return self._state

    @property
    def scheme(self) -> SchemeConfig:
        return self._scheme

    @property
    def effective_total_seconds(self) -> int:
        return self._effective_total

    @property
    def is_active(self) -> bool:
        return self._state in (
            TimerState.RUNNING,
            TimerState.PAUSED,
            TimerState.OVERTIME,
            TimerState.OVERTIME_PAUSED,
        )

    @property
    def is_running(self) -> bool:
        return self._state in (TimerState.RUNNING, TimerState.OVERTIME)

    def set_scheme(self, scheme: SchemeConfig) -> None:
        self._scheme = scheme
        self.reset()

    def _current_elapsed(self, mono_now: float) -> float:
        if self._run_started_mono is not None:
            return self._elapsed_base + max(0.0, mono_now - self._run_started_mono)
        return self._elapsed_base

    def snapshot(self) -> TimerSnapshot:
        is_ot = self._state in (TimerState.OVERTIME, TimerState.OVERTIME_PAUSED)
        prefix = "+" if is_ot else ""
        return TimerSnapshot(
            state=self._state,
            display_text=format_seconds(self._display_seconds, prefix=prefix),
            display_seconds=self._display_seconds,
            start_time_str=self._start_time_str,
            end_time_str=self._end_time_str,
            total_time_str=format_seconds(self._effective_total),
            is_overtime=is_ot,
            direction=self._scheme.direction,
        )

    def _emit_if_changed(self, force: bool = False) -> None:
        snap = self.snapshot()
        key = (snap.state, snap.display_text, snap.start_time_str, snap.end_time_str, snap.total_time_str)
        if force or key != self._last_emitted_key:
            self._last_emitted_key = key
            if self._on_state_changed:
                self._on_state_changed(snap)

    def start(self, now_dt: Optional[datetime] = None, mono_now: Optional[float] = None) -> None:
        now_dt = now_dt or datetime.now()
        mono_now = time.monotonic() if mono_now is None else mono_now

        if self._state == TimerState.FINISHED:
            self._effective_total = self._scheme.total_seconds
        total = self._effective_total
        self._elapsed_base = 0.0
        self._run_started_mono = mono_now
        self._triggered_prompts.clear()
        self._start_time_str = now_dt.strftime("%H:%M:%S")
        self._end_time_str = (now_dt + timedelta(seconds=total)).strftime("%H:%M:%S")

        if total == 0:
            self._display_seconds = 0
            if self._scheme.direction == CountDirection.COUNTDOWN and self._scheme.enable_overtime:
                self._state = TimerState.OVERTIME
            else:
                self._state = TimerState.FINISHED
                self._run_started_mono = None
            self._emit_if_changed(force=True)
            if self._on_finished:
                self._on_finished()
            return

        self._state = TimerState.RUNNING
        self._display_seconds = total if self._scheme.direction == CountDirection.COUNTDOWN else 0
        self._emit_if_changed(force=True)

    def toggle_pause(self, now_dt: Optional[datetime] = None, mono_now: Optional[float] = None) -> None:
        now_dt = now_dt or datetime.now()
        mono_now = time.monotonic() if mono_now is None else mono_now

        if self._state == TimerState.RUNNING:
            self._elapsed_base = self._current_elapsed(mono_now)
            self._run_started_mono = None
            self._state = TimerState.PAUSED
            self._emit_if_changed(force=True)
        elif self._state == TimerState.PAUSED:
            self._run_started_mono = mono_now
            self._state = TimerState.RUNNING
            rem = max(0, self._effective_total - int(self._elapsed_base))
            self._end_time_str = (now_dt + timedelta(seconds=rem)).strftime("%H:%M:%S")
            self._emit_if_changed(force=True)
        elif self._state == TimerState.OVERTIME:
            self._elapsed_base = self._current_elapsed(mono_now)
            self._run_started_mono = None
            self._state = TimerState.OVERTIME_PAUSED
            self._emit_if_changed(force=True)
        elif self._state == TimerState.OVERTIME_PAUSED:
            self._run_started_mono = mono_now
            self._state = TimerState.OVERTIME
            self._emit_if_changed(force=True)

    def adjust_seconds(
        self,
        delta: int,
        now_dt: Optional[datetime] = None,
        mono_now: Optional[float] = None,
    ) -> None:
        """Temporarily adjust timer duration by delta seconds without mutating saved SchemeConfig.
        In OVERTIME/OVERTIME_PAUSED, adding more seconds than current overtime pulls the timer
        smoothly back into normal RUNNING/PAUSED countdown.
        """
        if delta == 0:
            return
        now_dt = now_dt or datetime.now()
        mono_now = time.monotonic() if mono_now is None else mono_now

        if self._state in (TimerState.READY, TimerState.FINISHED):
            self._effective_total = max(1, self._effective_total + delta)
            if self._state == TimerState.READY:
                self._display_seconds = self._initial_display_seconds()
            self._emit_if_changed(force=True)
            return

        elapsed_sec = int(self._current_elapsed(mono_now))

        if self._state in (TimerState.OVERTIME, TimerState.OVERTIME_PAUSED):
            ot = max(0, elapsed_sec - self._effective_total)
            if delta > ot:
                # Pull back into normal countdown!
                new_rem = delta - ot
                self._effective_total = elapsed_sec + new_rem
                self._display_seconds = new_rem
                self._state = TimerState.RUNNING if self._state == TimerState.OVERTIME else TimerState.PAUSED
                self._end_time_str = (now_dt + timedelta(seconds=new_rem)).strftime("%H:%M:%S")
                self._triggered_prompts = {p for p in self._triggered_prompts if p >= new_rem}
            else:
                new_ot = max(0, ot - delta)
                self._effective_total = max(0, elapsed_sec - new_ot)
                self._display_seconds = new_ot
            self._emit_if_changed(force=True)
            return

        # RUNNING or PAUSED
        if self._scheme.direction == CountDirection.COUNTDOWN:
            cur_rem = max(1, self._effective_total - elapsed_sec)
            new_rem = max(1, cur_rem + delta)
            self._effective_total = elapsed_sec + new_rem
            self._display_seconds = new_rem
            self._end_time_str = (now_dt + timedelta(seconds=new_rem)).strftime("%H:%M:%S")
            self._triggered_prompts = {p for p in self._triggered_prompts if p >= new_rem}
        else:
            # Count-up: adjust target total (keep > elapsed_sec)
            self._effective_total = max(elapsed_sec + 1, self._effective_total + delta)
            rem = max(1, self._effective_total - elapsed_sec)
            self._end_time_str = (now_dt + timedelta(seconds=rem)).strftime("%H:%M:%S")

        self._emit_if_changed(force=True)

    def reset(self) -> None:
        self._state = TimerState.READY
        self._effective_total = self._scheme.total_seconds
        self._elapsed_base = 0.0
        self._run_started_mono = None
        self._triggered_prompts.clear()
        self._display_seconds = self._initial_display_seconds()
        self._start_time_str = "00:00:00"
        self._end_time_str = "00:00:00"
        self._emit_if_changed(force=True)

    def poll(self, mono_now: Optional[float] = None) -> None:
        if self._state not in (TimerState.RUNNING, TimerState.OVERTIME):
            return
        mono_now = time.monotonic() if mono_now is None else mono_now
        elapsed_sec = int(self._current_elapsed(mono_now))
        total = self._effective_total

        if self._state == TimerState.RUNNING:
            if self._scheme.direction == CountDirection.COUNTDOWN:
                remaining = total - elapsed_sec
                if remaining > 0:
                    self._display_seconds = remaining
                    self._check_prompt(remaining, total)
                    self._emit_if_changed()
                else:
                    if self._scheme.enable_overtime:
                        self._state = TimerState.OVERTIME
                        self._display_seconds = max(0, elapsed_sec - total)
                    else:
                        self._state = TimerState.FINISHED
                        self._run_started_mono = None
                        self._display_seconds = 0
                    self._emit_if_changed(force=True)
                    if self._on_finished:
                        self._on_finished()
            else:
                if elapsed_sec < total:
                    self._display_seconds = elapsed_sec
                    if elapsed_sec > 0:
                        self._check_prompt(elapsed_sec, total)
                    self._emit_if_changed()
                else:
                    self._state = TimerState.FINISHED
                    self._run_started_mono = None
                    self._display_seconds = 0
                    self._emit_if_changed(force=True)
                    if self._on_finished:
                        self._on_finished()
        elif self._state == TimerState.OVERTIME:
            overtime_sec = max(0, elapsed_sec - total)
            self._display_seconds = overtime_sec
            self._emit_if_changed()

    def _check_prompt(self, current_sec: int, total_sec: int) -> None:
        if current_sec <= 0 or current_sec >= total_sec:
            return
        if current_sec in self._triggered_prompts:
            return
        for p in self._scheme.prompts:
            if p > 0 and p < total_sec and p == current_sec:
                self._triggered_prompts.add(current_sec)
                if self._on_prompt:
                    self._on_prompt(current_sec)
                break
