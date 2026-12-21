from datetime import datetime
import unittest

from core.models import CountDirection, SchemeConfig, TimerState
from core.timer_engine import TimerEngine


class TestTimerEngine(unittest.TestCase):
    def test_countdown_with_prompts_and_overtime(self):
        prompts_hit = []
        finished_hits = []
        scheme = SchemeConfig(
            scheme_id=1,
            hours=0,
            minutes=0,
            seconds=10,
            direction=CountDirection.COUNTDOWN,
            prompts=[5, 0, 20, 0, 0],
            enable_overtime=True,
        )
        eng = TimerEngine(
            scheme=scheme,
            on_prompt=lambda s: prompts_hit.append(s),
            on_finished=lambda: finished_hits.append(True),
        )
        t0 = datetime(2026, 12, 17, 10, 0, 0)
        eng.start(now_dt=t0, mono_now=100.0)
        self.assertEqual(eng.state, TimerState.RUNNING)
        self.assertEqual(eng.snapshot().display_text, "00:00:10")

        eng.poll(mono_now=105.0)
        eng.poll(mono_now=105.4)
        self.assertEqual(prompts_hit, [5])
        self.assertEqual(eng.snapshot().display_text, "00:00:05")

        eng.toggle_pause(now_dt=datetime(2026, 12, 17, 10, 0, 6), mono_now=106.0)
        self.assertEqual(eng.state, TimerState.PAUSED)
        eng.poll(mono_now=116.0)
        self.assertEqual(eng.snapshot().display_text, "00:00:05")

        eng.toggle_pause(now_dt=datetime(2026, 12, 17, 10, 0, 16), mono_now=116.0)
        self.assertEqual(eng.state, TimerState.RUNNING)
        self.assertEqual(eng.snapshot().end_time_str, "10:00:20")

        eng.poll(mono_now=120.0)
        self.assertEqual(len(finished_hits), 1)
        self.assertEqual(eng.state, TimerState.OVERTIME)
        self.assertEqual(eng.snapshot().display_text, "+00:00:00")

        eng.poll(mono_now=125.0)
        self.assertEqual(eng.snapshot().display_text, "+00:00:05")
        self.assertEqual(len(finished_hits), 1)
        self.assertEqual(prompts_hit, [5])

        eng.toggle_pause(mono_now=125.0)
        self.assertEqual(eng.state, TimerState.OVERTIME_PAUSED)
        eng.poll(mono_now=140.0)
        self.assertEqual(eng.snapshot().display_text, "+00:00:05")
        eng.toggle_pause(mono_now=140.0)
        self.assertEqual(eng.state, TimerState.OVERTIME)
        eng.poll(mono_now=143.0)
        self.assertEqual(eng.snapshot().display_text, "+00:00:08")

        eng.reset()
        self.assertEqual(eng.state, TimerState.READY)
        self.assertEqual(eng.snapshot().display_text, "00:00:10")

    def test_countdown_without_overtime_stops_at_zero(self):
        finished_hits = []
        scheme = SchemeConfig(
            scheme_id=2, hours=0, minutes=0, seconds=3,
            direction=CountDirection.COUNTDOWN, enable_overtime=False,
        )
        eng = TimerEngine(scheme=scheme, on_finished=lambda: finished_hits.append(True))
        eng.start(mono_now=10.0)
        eng.poll(mono_now=13.0)
        self.assertEqual(eng.state, TimerState.FINISHED)
        self.assertEqual(len(finished_hits), 1)
        self.assertEqual(eng.snapshot().display_text, "00:00:00")

    def test_countup_resume_end_time_fix_and_finish(self):
        finished_hits = []
        scheme = SchemeConfig(
            scheme_id=3, hours=0, minutes=0, seconds=10,
            direction=CountDirection.COUNTUP, enable_overtime=True,
        )
        eng = TimerEngine(scheme=scheme, on_finished=lambda: finished_hits.append(True))
        t0 = datetime(2026, 12, 17, 10, 0, 0)
        eng.start(now_dt=t0, mono_now=50.0)
        eng.poll(mono_now=53.0)
        self.assertEqual(eng.snapshot().display_text, "00:00:03")

        eng.toggle_pause(now_dt=datetime(2026, 12, 17, 10, 0, 3), mono_now=53.0)
        eng.toggle_pause(now_dt=datetime(2026, 12, 17, 10, 0, 10), mono_now=60.0)
        self.assertEqual(eng.snapshot().end_time_str, "10:00:17")

        eng.poll(mono_now=67.0)
        self.assertEqual(eng.state, TimerState.FINISHED)
        self.assertEqual(len(finished_hits), 1)

    def test_adjust_seconds_and_overtime_pullback(self):
        scheme = SchemeConfig(
            scheme_id=1, hours=0, minutes=1, seconds=0,
            direction=CountDirection.COUNTDOWN, enable_overtime=True,
        )
        eng = TimerEngine(scheme=scheme)
        t0 = datetime(2026, 12, 21, 10, 0, 0)

        # Ready state adjustment does not mutate scheme
        eng.adjust_seconds(30, now_dt=t0, mono_now=0.0)
        self.assertEqual(eng.snapshot().display_text, "00:01:30")
        self.assertEqual(scheme.total_seconds, 60)

        # Reset restores scheme default
        eng.reset()
        self.assertEqual(eng.snapshot().display_text, "00:01:00")

        # Start and subtract more than remaining -> clamps safely to 00:00:01
        eng.start(now_dt=t0, mono_now=100.0)
        eng.poll(mono_now=110.0)
        eng.adjust_seconds(-300, now_dt=datetime(2026, 12, 21, 10, 0, 10), mono_now=110.0)
        self.assertEqual(eng.state, TimerState.RUNNING)
        self.assertEqual(eng.snapshot().display_text, "00:00:01")

        # Advance into overtime (+00:00:20)
        eng.poll(mono_now=131.0)
        self.assertEqual(eng.state, TimerState.OVERTIME)
        self.assertEqual(eng.snapshot().display_text, "+00:00:20")

        # Add +120s -> pulls smoothly back into RUNNING countdown with 00:01:40 remaining
        eng.adjust_seconds(120, now_dt=datetime(2026, 12, 21, 10, 0, 31), mono_now=131.0)
        self.assertEqual(eng.state, TimerState.RUNNING)
        self.assertEqual(eng.snapshot().display_text, "00:01:40")
        self.assertEqual(eng.snapshot().end_time_str, "10:02:11")


if __name__ == "__main__":
    unittest.main()
