"""Tests for the mock-exam UI-state helpers (no Qt required)."""

import unittest

from app.ui.mock_exam.exam_state import (
    palette_status, progress_percent, timer_state,
)


class TimerStateTests(unittest.TestCase):
    def test_normal_state(self):
        self.assertEqual(timer_state(3600), "normal")
        self.assertEqual(timer_state(301), "normal")

    def test_warn_state_inside_five_minutes(self):
        self.assertEqual(timer_state(300), "warn")
        self.assertEqual(timer_state(120), "warn")

    def test_danger_state_inside_one_minute(self):
        self.assertEqual(timer_state(60), "danger")
        self.assertEqual(timer_state(1), "danger")
        self.assertEqual(timer_state(0), "danger")

    def test_garbage_input_is_danger_not_crash(self):
        self.assertEqual(timer_state(None), "danger")
        self.assertEqual(timer_state("x"), "danger")


class PaletteStatusTests(unittest.TestCase):
    def test_unanswered(self):
        self.assertEqual(palette_status(False, False), "unanswered")

    def test_answered(self):
        self.assertEqual(palette_status(True, False), "answered")

    def test_marked_wins_over_answered(self):
        self.assertEqual(palette_status(True, True), "marked")
        self.assertEqual(palette_status(False, True), "marked")


class ProgressPercentTests(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(progress_percent(0, 60), 0)
        self.assertEqual(progress_percent(30, 60), 50)
        self.assertEqual(progress_percent(60, 60), 100)

    def test_rounding(self):
        self.assertEqual(progress_percent(1, 3), 33)
        self.assertEqual(progress_percent(2, 3), 67)

    def test_empty_exam(self):
        self.assertEqual(progress_percent(0, 0), 0)

    def test_out_of_range_is_clamped(self):
        self.assertEqual(progress_percent(120, 60), 100)
        self.assertEqual(progress_percent(-4, 60), 0)


if __name__ == "__main__":
    unittest.main()
