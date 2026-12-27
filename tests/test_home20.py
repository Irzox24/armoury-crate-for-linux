"""Deterministic display transitions. No device polling or hardware writes."""

import os
from unittest import TestCase
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtWidgets import QApplication, QWidget

import panel
from home20 import Motion, Reading, dirty_region, reading
from layout20 import Layout


class HomeMotionTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or panel.application()

    def setUp(self):
        self.w = QWidget()
        self.w.page = "Home"
        self.w.frame = Layout(1920, 1020, True, False, 1860)
        self.w.show()
        self.m = Motion(self.w)
        self.addCleanup(self.w.close)
        self.addCleanup(self.m.finish)

    def advance(self, now):
        with patch("home20.monotonic", return_value=now):
            self.m.frame()

    def test_bar_and_number_use_same_time_and_stop_at_sample(self):
        self.m.retarget({"cpu_load": reading("0%", 100)}, 0)
        self.assertFalse(self.m.timer.isActive())
        self.m.retarget({"cpu_load": reading("80%", 100)}, 1)
        self.assertTrue(self.m.timer.isActive())
        self.advance(1.21)
        sample = self.m.values["cpu_load"]
        self.assertEqual(sample.text, "40%")
        self.assertAlmostEqual(sample.ratio, 0.4)
        self.advance(1.6)
        self.assertEqual(self.m.values["cpu_load"], reading("80%", 100))
        self.assertFalse(self.m.timer.isActive())

    def test_late_gpu_reply_does_not_restart_cpu_or_jump_on_reversal(self):
        low, high = reading("0%", 100), reading("100%", 100)
        self.m.retarget({"cpu_load": low, "gpu_load": low}, 0)
        self.m.retarget({"cpu_load": high}, 1)
        self.advance(1.21)
        self.m.retarget({"cpu_load": high, "gpu_load": high}, 1.21)
        self.advance(1.43)
        self.assertEqual(self.m.values["cpu_load"], high)
        self.assertNotIn("cpu_load", self.m.moves)
        previous = self.m.values["gpu_load"]
        self.m.retarget({"gpu_load": low}, 1.43)
        self.assertEqual(self.m.values["gpu_load"], previous)
        self.advance(1.54)
        self.assertLess(self.m.values["gpu_load"].value, previous.value)
        self.advance(2)
        self.assertEqual(self.m.values["gpu_load"], low)

    def test_partial_data_and_changed_units_switch_immediately(self):
        for value in ("--", "—", "Tidak tersedia", "Nonaktif", "2667 MT/s (BIOS)"):
            self.m.retarget({"gpu_clock": reading("1500 MHz", 2100)}, 0)
            self.m.retarget({"gpu_clock": reading(value)}, 1)
            self.assertEqual(self.m.values["gpu_clock"].text, value)
            self.assertFalse(self.m.timer.isActive())
        self.assertEqual(reading("1600 MHz", None).ratio, 0)

    def test_precision_and_fixed_totals(self):
        for a, b, mid in [
            ("0.720 V", "0.840 V", "0.780 V"),
            ("10.0 W", "11.0 W", "10.5 W"),
            ("7.1 / 15.5 GiB", "7.5 / 15.5 GiB", "7.3 / 15.5 GiB"),
            ("80 °C", "60 °C", "70 °C"),
            ("6000 RPM", "0 RPM", "3000 RPM"),
        ]:
            self.assertEqual(reading(a).toward(reading(b), 0.5).text, mid)
        self.assertFalse(reading("7.1 / 15.5 GiB").compatible(reading("7.5 / 16.0 GiB")))

    def test_stops_when_hidden_or_off_page(self):
        for action in ("tray", "navigate", "minimize"):
            self.w.showNormal()
            self.w.page = "Home"
            self.m.retarget({"mode": Reading(0)}, 0)
            self.m.finish()
            self.m.retarget({"mode": Reading(3)}, 1)
            self.advance(1.11)
            self.assertAlmostEqual(self.m.values["mode"].value, 1.5)
            if action == "tray":
                self.w.hide()
            elif action == "navigate":
                self.w.page = "Aura Sync"
            else:
                self.w.showMinimized()
            self.advance(1.12)
            self.assertEqual(self.m.values["mode"].value, 3)
            self.assertFalse(self.m.timer.isActive())

    def test_repaint_region_tracks_layout(self):
        for width, height in [(1920, 1020), (980, 890), (850, 480)]:
            for folded in (True, False):
                d = Layout(width, height, folded, False, 1860).home
                area = dirty_region(d, ["cpu_load", "gpu_temp", "ram", "fan_cpu"])
                for name in ("cpu", "gpu", "fans", "memory"):
                    self.assertTrue(area.intersects(d.targets[name]))
                self.assertFalse(area.intersects(d.targets["device"]))
                self.assertFalse(area.intersects(d.targets["edit"]))
