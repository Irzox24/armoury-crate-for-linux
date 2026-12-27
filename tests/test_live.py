"""Offline patterns, portal data, and real Qt actions with a simulated light controller."""

import os
import struct
import tempfile
from unittest import TestCase
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtGui import QHelpEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox

from edition20 import Edition, application
from live_aura import Pattern, builtin, cpu_color, stereo
from screen_aura import averages


class Patterns(TestCase):
    def test_restore_bytes(self):
        self.assertEqual(
            builtin((3, 0, (174, 0, 255), (0, 0, 0), "Med", "Right")),
            bytes.fromhex("5db30003ae00ffeb") + bytes(9),
        )
        with self.assertRaises(ValueError):
            builtin((3, 1, (174, 0, 255), (0, 0, 0), "Med", "Right"))

    def test_stereo(self):
        side = stereo(struct.pack("<hh", 12000, 0) * 40)
        self.assertEqual(side, (1, 0))
        p = Pattern(14, {"palette": 0, "color": "#ff0000", "sensitivity": 50, "decay": 0})
        frame = p.render(0, side)
        self.assertGreater(frame[1][0], frame[0][0])
        self.assertGreater(frame[3][0], frame[4][0])
        self.assertEqual(frame[-1], (0, 0, 0))
        self.assertEqual(p.render(3)[1], (0, 0, 0))

    def test_music(self):
        p = Pattern(11, {"palette": 1, "color": "#ff0000", "sensitivity": 50})
        frame = p.render(0, (1, 1))
        self.assertTrue(any(frame[0]))
        self.assertEqual(frame[1], (0, 0, 0))
        self.assertTrue(any(p.render(0.12)[3]))

    def test_region(self):
        buf = bytes(c for y in range(54) for x in range(96) for c in (x, y, 50))
        out = averages(buf, (0, 0, 96, 54))
        self.assertEqual(len(out), 21)
        self.assertEqual(out[::3], bytes([47, 7, 23, 39, 55, 71, 87]))
        self.assertEqual(averages(buf, (0, 0, 64, 30))[:3], bytes((31, 14, 50)))
        with self.assertRaises(ValueError):
            averages(buf, (60, 0, 64, 30))
        p = Pattern(13, {"mirror": True})
        rgb = [tuple(out[i : i + 3]) for i in range(0, 21, 3)]
        self.assertEqual(p.render(0, screen=rgb), rgb)
        p.opt["mirror"] = False
        self.assertEqual(p.render(0, screen=rgb), [rgb[0]] * 7)

    def test_cpu_and_black(self):
        self.assertGreater(cpu_color(10, 40, 60)[1], 200)
        self.assertEqual(cpu_color(50, 40, 60), (255, 255, 0))
        self.assertEqual(cpu_color(95, 40, 60)[0], 255)
        self.assertEqual(Pattern(15, {}).render(0), [(0, 0, 0)] * 7)

    def test_creator(self):
        p = Pattern("creator", {"frames": [["#FF0000"] * 7, ["#0000FF"] * 7], "ms": 600})
        self.assertEqual(p.render(0.4)[0], (255, 0, 0))
        self.assertEqual(p.render(0.7)[1], (0, 0, 255))
        self.assertEqual(p.render(1.3)[4], (255, 0, 0))


class LiveUI(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application()

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.enterContext(
            patch(
                "edition20.settings",
                return_value=QSettings(d.name + "/temp.ini", QSettings.Format.IniFormat),
            )
        )
        self.output = self.enterContext(patch("live_aura.Output")).return_value.start.return_value
        self.launch = self.enterContext(patch("live_aura.Engine.launch"))
        self.enterContext(patch("live_aura.playback_monitor", return_value="mock.monitor"))
        self.w = w = Edition()
        self.addCleanup(w.close)
        w.show()
        w.go("Aura Sync")
        self.app.processEvents()

    def test_immediate_selection_reselect_and_change(self):
        w = self.w
        live = w.effect_view.live
        for b in w.tiles_aura[5:11]:
            b.click()
            self.app.processEvents()
            self.assertTrue(b.software)
            self.assertEqual(live.key, b.key)
            self.assertTrue(live.isVisible())
            self.assertEqual(w.engine.key, b.key)
            pattern = w.engine.pattern
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            self.assertIs(w.engine.pattern, pattern)
            if b.key in (11, 13, 14):
                self.launch.assert_called_once()
                self.launch.reset_mock()
                if b.key == 13:
                    w.engine.screen = [(10, 20, 30)] * 7
                w.engine.levels = (0.8, 0.2)
                w.engine.tick()
            self.assertEqual(len(self.output.send.call_args.args[0]), 7)
            self.assertIs(self.output.send.call_args.args[1], False)
            if b.key == 15:
                self.assertEqual(self.output.send.call_args.args[0], [(0, 0, 0)] * 7)
            w.engine.stop()
            self.assertIsNone(w.engine.key)
            self.output.close.assert_called_once()
            self.output.reset_mock()

    def test_missing_aura_ai_preserves_music(self):
        w = self.w
        live = w.effect_view.live
        w.tiles_aura[6].click()
        self.assertEqual(w.engine.key, 11)
        b = w.tiles_aura[-1]
        self.assertFalse(b.isEnabled())
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        point = b.rect().center()
        self.app.sendEvent(b, QHelpEvent(QHelpEvent.Type.ToolTip, point, b.mapToGlobal(point)))
        self.assertTrue(w.unavailable_hint.isVisible())
        self.assertIn("Fitur belum dikembangkan", w.unavailable_hint.text())
        self.assertTrue(live.isVisible())
        self.assertEqual(live.key, 11)
        self.assertEqual(w.engine.key, 11)
        self.assertIsNone(w.effect_view.read_only)
        self.output.close.assert_not_called()

    def test_failure(self):
        w = self.w
        self.output.send.side_effect = RuntimeError("Device gone")
        w.tiles_aura[5].click()
        self.assertIn("Device gone", w.status.text())
        self.output.close.assert_called_once()
        self.assertIsNone(w.engine.key)
        self.assertFalse(w.engine.timer.isActive())

    def test_persist_while_open(self):
        w = self.w
        w.tiles_aura[5].click()
        w.go("Home")
        self.assertEqual(w.engine.key, 10)
        w.go("Aura Sync")
        self.assertEqual(w.effect_view.live.key, 10)
        w.close()
        self.output.close.assert_called_once()

    def test_creator_plays_copy(self):
        w = self.w
        w.section(2)
        with patch("creator.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes):
            w.creator.apply_live()
        self.assertEqual(w.engine.key, "creator")
        self.assertIsNot(w.engine.pattern.opt["frames"], w.creator.frames)
        self.assertEqual(len(self.output.send.call_args.args[0]), 7)
        w.stop_lighting()
        self.output.close.assert_called_once()

    def test_identical_copy_does_not_stop_original_profile(self):
        import login20

        w = self.w
        w.section(2)
        e = w.creator
        e.profile.setCurrentText("yt")
        with (
            patch("creator.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes),
            patch("creator.QInputDialog.getText", return_value=("yt salinan", True)),
        ):
            e.apply_live()
            self.assertTrue(e.playing())
            e.save()
            self.assertFalse(e.playing())
            e.apply_live()
        self.assertTrue(e.playing())
        self.assertEqual(login20.snapshot(w.prefs)["name"], "yt salinan")
        self.assertEqual(w.engine.key, "creator")
