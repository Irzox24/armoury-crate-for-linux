"""Read the laptop's capabilities, and simulate every lighting write."""

import os
import tempfile
from unittest import TestCase, main
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QSettings
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication, QMessageBox

from creator import NAMES, ZoneTest, valid
from edition20 import Edition, application
from live_aura import TEST, builtin, zoned


class EditorTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        cfg = QSettings(temp.name + "/settings.ini", QSettings.Format.IniFormat)
        self.enterContext(patch("edition20.settings", return_value=cfg))
        self.w = w = Edition()
        self.addCleanup(w.close)
        w.show()
        w.go("Aura Sync")
        w.section(2)
        self.e = w.creator
        self.app.processEvents()

    def test_source_and_playback(self):
        e = self.e
        self.assertIs(e.childAt(e.play.geometry().center()), e.play)
        with patch("creator.ZoneTest") as device, patch("panel.verified") as write:
            for key, n in [("yt", 16), ("1", 14), ("POLICE", 13), ("SaveFile", 10)]:
                e.profile.setCurrentText(key)
                self.assertEqual(len(e.frames), n)
                self.assertTrue(valid(e.drafts[key]))
                self.assertFalse(e.timer.isActive())
                e.play.click()
                with patch("creator.time.monotonic", return_value=e._origin + 0.615):
                    e.advance()
                self.assertEqual(e.index, 1)
                self.assertTrue(e.timer.isActive())
                self.assertFalse(e.grab().isNull())
                e.play.click()
            e.play.click()
            self.w.section(1)
            self.assertFalse(e.timer.isActive())
            write.assert_not_called()
            device.assert_not_called()

    def test_effect_edit_save_reset(self):
        e = self.e
        orig = e.original["yt"]["frames"][0].copy()
        e.select(2)
        with patch("creator.QColorDialog.getColor", return_value=QColor("#123456")):
            e.pick()
        e.copy_frame()
        self.assertEqual(e.colors[2], "#123456")
        e.remove_frame()
        e.drafts[e.key]["ms"] = 1000
        with patch("creator.QInputDialog.getText", return_value=("Sore", True)):
            e.save()
        self.assertEqual(e.key, "Sore")
        self.assertEqual(e.colors[2], "#123456")
        e.profile.setCurrentText("yt")
        with patch("creator.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes):
            e.reset()
        self.assertEqual(e.colors, orig)
        other = Edition()
        self.addCleanup(other.close)
        other.creator.profile.setCurrentText("Sore")
        self.assertEqual(other.creator.frame_ms, 1000)
        self.assertEqual(other.creator.colors[2], "#123456")
        self.assertEqual(other.quick_profile.currentText(), "Sore")

    def test_history_and_zoom(self):
        e = self.e
        initial = e.snapshot()
        self.assertFalse(e.undo_btn.isEnabled())
        self.assertFalse(e.swatch.isVisible())
        e.inspector(True)
        self.assertTrue(e.swatch.isVisible())
        e.add_layer.click()
        e.effect("Pelangi")
        e.edit_block("speed", 5)
        edited = e.snapshot()
        self.assertNotEqual(initial, edited)
        for _ in range(3):
            e.undo_btn.click()
        self.assertEqual(e.snapshot(), initial)
        for _ in range(3):
            e.redo_btn.click()
        self.assertEqual(e.snapshot(), edited)
        e.zoom.setValue(100)
        self.assertLess(e.timeline.span()[1], len(e.frames))
        e.profile.setCurrentText("POLICE")
        self.assertFalse(e.undo_btn.isEnabled())
        e.profile.setCurrentText("yt")
        self.assertTrue(e.undo_btn.isEnabled())
        e.undo_btn.click()
        e.copy_frame()
        self.assertFalse(e.redo_btn.isEnabled())

    def test_layout(self):
        e = self.e
        self.assertEqual(len(NAMES), 7)
        self.assertEqual(
            NAMES,
            [
                "Keyboard",
                "Sisi kiri",
                "Sudut kiri",
                "Depan kiri",
                "Depan kanan",
                "Sudut kanan",
                "Sisi kanan",
            ],
        )
        self.assertEqual(len(e.board.regions), 7)
        for i, r in enumerate(e.board.regions):
            for other in e.board.regions[i + 1 :]:
                self.assertFalse(r.intersects(other))
        e.profile.setCurrentText("POLICE")
        self.assertEqual(len(e.colors), 7)
        self.assertGreater(QColor(e.colors[0]).blue(), QColor(e.colors[0]).red())
        self.assertGreater(QColor(e.colors[2]).red(), QColor(e.colors[2]).blue())

    def test_effect_tiles_only_edit_selected_layer(self):
        e = self.e
        e.profile.setCurrentText("Baru")
        e.selection = set(range(1, 7))
        e.zone = 1
        initial = e.snapshot()
        e.effect_buttons[0].click()
        self.assertEqual(e.snapshot(), initial)
        e.add_layer.click()
        for tile in e.effect_buttons:
            tile.click()
            self.assertEqual(e.timeline.current()["fx"], tile.name)
            self.assertTrue(valid(e.drafts[e.key]))
            self.assertTrue(all(f[0] == "#ff00ff" for f in e.frames))
            if tile.name == "Pelangi":
                self.assertEqual(len(set(e.output_colors()[1:])), 6)

    def test_look(self):
        w = self.w
        self.assertEqual(len(w.tiles_aura), 12)
        self.assertTrue(all(not icon.isNull() for t in w.tiles_aura for icon in t.icons))
        self.assertTrue(all(not icon.isNull() for icons in w.mode_icons for icon in icons))
        for width, height in [(1010, 610), (1538, 826), (1920, 1020)]:
            w.resize(width, height)
            for folded in [True, False]:
                w.folded = folded
                w.section(2)
                self.app.processEvents()
                self.assertTrue(w.creator.isVisible())
                self.assertGreaterEqual(w.pages.width(), w.pages.minimumSizeHint().width())
                self.assertGreaterEqual(w.pages.height(), w.pages.minimumSizeHint().height())
                self.assertFalse(w.grab().isNull())

    def test_full_workspace_navigation(self):
        from PyQt6.QtCore import QPoint, Qt
        from PyQt6.QtTest import QTest

        e = self.e
        for width, height in [(1010, 610), (1920, 1020)]:
            self.w.resize(width, height)
            self.app.processEvents()
            self.assertEqual(self.w.pages.width(), width)
            self.assertIn("Aura Creator", self.w.windowTitle())
            self.assertGreater(e.board.width(), width * 0.6)
            for i, (x, y) in enumerate(
                [(523, 390), (413, 423), (413, 575), (505, 588), (680, 588), (811, 574), (811, 392)]
            ):
                pos = QPoint(
                    round((x - 326) * e.board.width() / 1268), round((y - 116) * e.board.height() / 588)
                )
                self.assertIs(e.childAt(e.board.pos() + pos), e.board)
                QTest.mouseClick(e.board, Qt.MouseButton.LeftButton, pos=pos)
                self.assertEqual(e.zone, i)
                self.assertTrue(e.swatch.isVisible())
            e.step(1)
            self.assertTrue(e.index > 0)
        self.w.escape()
        self.assertEqual(self.w.aura_page.currentIndex(), 1)
        self.assertFalse(e.isVisible())
        self.assertIn("Armoury Crate", self.w.windowTitle())

    def test_test_requires_consent(self):
        with (
            patch("creator.ZoneTest") as test,
            patch("creator.QMessageBox.question", return_value=QMessageBox.StandardButton.No),
        ):
            self.e.try_device()
            self.assertFalse(self.e.timer.isActive())
            test.assert_not_called()

    def test_finished_or_hidden(self):
        e = self.e
        with (
            patch("creator.ZoneTest") as test,
            patch("creator.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes),
        ):
            trial = test.return_value
            trial.deadline = float(10**10)
            e.try_device()
            trial.send.assert_called_once()
            self.w.section(1)
            trial.restore.assert_called_once()
            self.assertFalse(e.timer.isActive())
            self.w.section(2)
            e.try_device()
            with patch("creator.time.monotonic", return_value=e._origin + len(e.frames) * 0.6 + 0.01):
                e.advance()
            self.assertEqual(trial.restore.call_count, 2)
            trial.send.side_effect = RuntimeError("D-Bus error")
            e.try_device()
            self.assertEqual(trial.restore.call_count, 3)
            self.assertIn("D-Bus error", self.w.status.text())
            self.assertFalse(e.timer.isActive())

    def test_unavailable(self):
        with patch("aura.controller", side_effect=RuntimeError("offline")):
            self.w.go("Aura Sync")
            self.w.section(2)
            self.assertTrue(self.e.isEnabled())
            self.assertFalse(self.e.save_btn.isEnabled())
            self.assertIsNone(self.e.try_device())
            self.assertTrue(self.e.play.isEnabled())


class LightingTest(TestCase):
    def test_zone_packet(self):
        raw = zoned(TEST)
        self.assertEqual(len(raw), 64)
        self.assertEqual(raw[:9], bytes.fromhex("5dbc01010000000000"))
        self.assertEqual(raw[9:21], bytes(TEST[0]) * 4)
        self.assertEqual(raw[27:45], b"".join(bytes(c) for c in reversed(TEST[1:])))
        self.assertEqual(raw[45:], bytes(19))
        for bad in (TEST[:3], [(0, 255, 300)] * 7, ["red"] * 7):
            with self.assertRaises(ValueError):
                zoned(bad)

    def test_restore_and_guards(self):
        runtime = tempfile.TemporaryDirectory()
        self.addCleanup(runtime.cleanup)
        self.enterContext(patch.dict(os.environ, {"XDG_RUNTIME_DIR": runtime.name}))
        obj = Mock()
        state = {
            "SupportedBasicZones": [1, 2, 3, 4],
            "SupportedBasicModes": [0, 1],
            "Brightness": 3,
            "LedMode": 1,
            "LedModeData": (1, 0, (1, 2, 3), (4, 5, 6), "Low", "Right"),
            "LedPower": ([(1, False, True, False, False)],),
        }
        with (
            patch("lighting20.frame_mask", return_value=(True, True)),
            patch("aura.controller", return_value=(obj, state)),
            patch("aura.proxy"),
            patch("aura.properties") as props,
        ):
            props.return_value.Get.return_value = "6.3.2"
            props.return_value.GetAll.return_value = state
            device = ZoneTest()
            self.assertEqual(obj.DirectAddressingRaw.call_args.args[0], [bytes.fromhex("5dbd010c050200")])
            device.send(["#ff00ff"] * 7)
            self.assertEqual(obj.DirectAddressingRaw.call_count, 2)
            self.assertEqual(obj.DirectAddressingRaw.call_args.args[0][0], zoned([(255, 0, 255)] * 7))
            with patch.dict(state, Brightness=2):
                device.output.next_check = 0
                device.send(["#ff00ff"] * 7)
                self.assertEqual(device.output.level, 2)
            with self.assertRaises(RuntimeError):
                ZoneTest()
            device.restore()
            device.restore()
            self.assertEqual(obj.DirectAddressingRaw.call_count, 4)
            self.assertEqual(obj.DirectAddressingRaw.call_args.args[0], [builtin(state["LedModeData"])])
            props.return_value.Set.assert_not_called()
            for k, v in [("Brightness", 0), ("SupportedBasicModes", [1])]:
                with patch.dict(state, {k: v}), self.assertRaises(RuntimeError):
                    ZoneTest()
            props.return_value.Get.return_value = "6.4"
            with self.assertRaises(RuntimeError):
                ZoneTest()
            self.assertEqual(obj.DirectAddressingRaw.call_count, 4)


if __name__ == "__main__":
    main()
