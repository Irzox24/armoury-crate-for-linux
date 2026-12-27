"""Regression tests for returning to Armoury Crate and keeping a running yt session."""

import os
import tempfile
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QPoint, QSettings, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox

import creator
import instance20
import layers20
import login20
import program20
from edition20 import Edition, application

LEFT = Qt.MouseButton.LeftButton


class CreatorNavigation(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application()

    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        prefs = QSettings(temp + "/ui.ini", QSettings.Format.IniFormat)
        prefs.setValue(program20.METER_PREF, True)
        prefs.setValue(program20.KEYBOARD_PREF, "#7d00ff")
        self.enterContext(patch("edition20.settings", return_value=prefs))
        self.enterContext(
            patch("creator.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes)
        )
        self.out = self.enterContext(patch("live_aura.Output")).return_value.start.return_value
        self.out.level = 3
        self.out.send.side_effect = lambda colors, multi: colors
        self.meter = self.enterContext(patch("monitor20.OutputMeter")).return_value
        self.meter.levels.return_value = (0.4, 0.5)
        w = self.w = Edition()
        self.addCleanup(w.close)
        w.show()
        w.resize(1920, 1020)
        w.open_creator()
        self.app.processEvents()
        e = self.e = w.creator
        self.t = e.timeline
        e.profile.setCurrentText("yt")
        e.apply_live()
        self.record = login20.snapshot(prefs)
        self.assertEqual(self.record["name"], "yt")
        self.playback()

    def playback(self):
        w = self.w
        self.assertEqual(w.engine.key, "creator")
        self.assertTrue(w.engine.timer.isActive())
        self.assertIs(w.engine.output, self.out)
        self.assertIs(w.engine.creator_meter, self.meter)
        self.out.close.assert_not_called()
        self.meter.stop.assert_not_called()
        self.assertEqual(login20.snapshot(w.prefs), self.record)
        w.engine.tick()
        self.assertEqual(w.engine.colors[0], (125, 0, 255))

    def click_row(self, x, row):
        t = self.t
        t.show_row(row)
        y = 76 + row * 60 - t.rail.value()
        pt = QPoint(round(x * t.width() / 1920), round(y * t.height() / t.design_height))
        self.assertTrue(t.rect().contains(pt))
        QTest.mouseClick(t, LEFT, pos=pt)
        self.app.processEvents()

    def test_cancel_save_of_new_draft_keeps_yt_running(self):
        self.e.profile.setCurrentText("Baru")
        with patch("creator.QInputDialog.getText", return_value=("", False)) as prompt:
            self.e.save_apply()
        prompt.assert_called_once()
        self.assertEqual(self.e.key, "Baru")
        self.playback()

    def test_studio_navigation_and_draft(self):
        w, e = self.w, self.e
        e.add_layer.click()
        draft = deepcopy(e.drafts["yt"])
        close = next(b for b, *_ in w.hits if b.accessibleName() == "Close")
        for width, height in [(850, 480), (1366, 768), (1920, 1080)]:
            w.resize(width, height)
            self.app.processEvents()
            self.assertIs(w.childAt(close.geometry().center()), close)
            self.assertIn("Armoury Crate", close.toolTip())
            QTest.mouseClick(close, LEFT)
            self.assertFalse(w.in_studio())
            self.assertEqual(w.aura_page.currentIndex(), 1)
            self.assertTrue(w.effect_view.advanced)
            self.assertEqual(w.quick_profile.currentText(), "yt")
            self.assertTrue(w.isVisible())
            self.playback()
            w.open_creator()
        for leave in (
            lambda: QTest.mouseClick(close, LEFT),
            lambda: QTest.keyClick(w, Qt.Key.Key_Escape),
            lambda: QTest.keyClick(w, Qt.Key.Key_Left, Qt.KeyboardModifier.AltModifier),
            lambda: instance20.Actions(w).perform("show"),
        ):
            self.app.processEvents()
            leave()
            self.assertFalse(w.in_studio())
            self.assertIn("Armoury Crate", w.windowTitle())
            self.assertTrue(w.isVisible())
            self.playback()
            w.open_creator()
            self.assertEqual(e.drafts["yt"], draft)

    def test_play_head_layer_controls_and_undo(self):
        t, e = self.t, self.e
        e.play.click()
        self.click_row(970, 0)
        self.assertTrue(e.timer.isActive())
        self.assertTrue(5 <= e.index <= 8)
        self.assertEqual(e.selection, {2, 5})
        i = e.index
        e.step(1)
        self.assertEqual(e.index, i + 1)
        self.assertTrue(e.timer.isActive())
        e.effect_buttons[1].click()
        self.assertTrue(e.timer.isActive())
        self.click_row(27, 0)
        self.assertTrue(e.timer.isActive())
        self.assertEqual(e.drafts["yt"]["hidden_layers"], [0])
        self.assertNotEqual(
            layers20.render(self.record["project"], 1.5), layers20.render(e.drafts["yt"], 1.5)
        )
        self.click_row(27, 2)
        self.assertEqual(self.w.status.text(), "Fitur belum dikembangkan")
        self.assertTrue(e.timer.isActive())
        with patch("timeline20.QInputDialog.getText", return_value=("Sisi", True)):
            self.click_row(241, 0)
        self.assertEqual(t.originals()[0][0], "Sisi")
        self.assertTrue(e.timer.isActive())
        e.play.click()
        self.assertFalse(e.timer.isActive())
        e.undo_btn.click()
        self.assertNotEqual(t.originals()[0][0], "Sisi")
        e.undo_btn.click()
        self.assertTrue(e.playing())
        self.playback()

    def test_unverified_controls_do_not_change_lighting_or_draft(self):
        from PyQt6.QtWidgets import QPushButton

        w, e = self.w, self.e
        self.click_row(970, 0)
        self.assertEqual(e.inspector_title(), "Musik")
        self.assertFalse(e.swatch.isVisible())
        self.assertFalse(e.remove.isEnabled())
        initial = e.snapshot()
        QTest.mouseClick(e.remove, LEFT)
        QTest.keyClick(e.timeline, Qt.Key.Key_Delete)
        names = {"Panel kiri", "Panel kanan", "Panel lini waktu", "Pengaturan Aura Creator", "Komponen PC"}
        for b in e.anchors:
            if b.accessibleName() in names:
                names.remove(b.accessibleName())
                self.assertFalse(b.isEnabled())
                self.assertIn("Fitur belum dikembangkan", b.toolTip())
                QTest.mouseClick(b, LEFT)
        self.assertFalse(names)
        extras = {"Buat efek", "Ke Statis", "Uji 7 zona", "Hentikan Aura", "＋ Salin", "Muat ulang"}
        self.assertFalse(
            extras.intersection(b.text() for b in w.findChildren(QPushButton) if b.isVisible())
        )
        self.assertEqual(e.snapshot(), initial)
        self.assertTrue(w.in_studio())
        self.playback()

    def test_tray_restore_does_not_end_aura(self):
        w = self.w
        tray = instance20.PanelTray(w, instance20.Actions(w))
        self.assertNotIn("Hentikan Aura", [a.text() for a in tray.contextMenu().actions()])
        tray.restore.trigger()
        self.assertFalse(w.in_studio())
        self.playback()

    def test_dark_then_yt_single_click_without_flash_or_confirmation(self):
        w = self.w
        w.leave_creator()
        self.app.processEvents()
        self.out.send.reset_mock()
        with patch("creator.QMessageBox.question") as prompt:
            dark = next(b for b in w.tiles_aura if b.key == 15)
            self.assertTrue(dark.isVisible())
            QTest.mouseClick(dark, LEFT)
            self.out.send.assert_called_once_with([(0, 0, 0)] * 7, False)
            self.out.close.assert_not_called()
            self.meter.stop.assert_called_once()
            self.assertIsNone(login20.snapshot(w.prefs))
            self.assertEqual(w.engine.key, 15)
            combo = w.quick_profile
            combo.setCurrentText("yt")
            combo.activated.emit(combo.currentIndex())
            prompt.assert_not_called()
            self.assertEqual(w.engine.key, "creator")
            self.assertEqual(w.engine.colors[0], (125, 0, 255))
            self.assertEqual(self.record, login20.snapshot(w.prefs))
            self.out.close.assert_called_once_with(restore=False)

    def test_creator_user_selection_has_no_start_prompt(self):
        w, e = self.w, self.e
        with patch("creator.QMessageBox.question") as prompt:
            e.profile.setCurrentText("1")
            self.playback()
            e.profile.activated.emit(e.profile.currentIndex())
            self.assertEqual(login20.snapshot(w.prefs)["name"], "1")
            self.assertEqual(w.engine.pattern.profile_name, "1")
            self.assertTrue(e.playing())
            prompt.assert_not_called()

    def test_test_mode_resumes_on_back_timeout_and_failure(self):
        w, e = self.w, self.e
        with patch("creator.Output.start") as competing:
            for event in ("back", "timeout", "pause", "error"):
                w.open_creator()
                e.try_device()
                self.assertTrue(e.timer.isActive())
                self.assertFalse(w.engine.timer.isActive())
                if event == "back":
                    w.leave_creator()
                if event == "pause":
                    e.play.click()
                if event == "timeout":
                    e._origin -= 60
                    e.advance()
                if event == "error":
                    self.out.send.side_effect = [RuntimeError("Temporary error"), [(125, 0, 255)] * 7]
                    e.advance()
                    self.out.send.side_effect = lambda colors, multi: colors
                self.assertIsNone(e.device, event)
                self.assertFalse(e.timer.isActive(), event)
                self.playback()
            competing.assert_not_called()

    def test_explicit_stop_during_test_wins(self):
        self.e.try_device()
        self.w.stop_lighting()
        self.assertIsNone(self.w.engine.key)
        self.assertIsNone(self.e.device)
        self.assertFalse(self.e.timer.isActive())
        self.assertFalse(self.w.engine.timer.isActive())
        self.assertIsNone(login20.snapshot(self.w.prefs))

    def test_hidden_rows_and_saved_yt(self):
        e = self.e
        self.click_row(27, 5)
        self.click_row(27, 8)
        self.assertEqual(e.output_colors()[0], "#000000")
        self.assertTrue(creator.valid(e.drafts["yt"]))
        with patch("creator.QInputDialog.getText") as rename:
            e.save_btn.click()
            rename.assert_not_called()
        self.assertEqual(e.key, "yt")
        self.assertTrue(e.playing())
        self.assertEqual(self.w.engine.colors[0], (0, 0, 0))
        self.assertEqual(login20.snapshot(self.w.prefs)["project"]["hidden_layers"], [5, 8])
        for bad in ([10], [4], [False], [1, 1], None):
            self.assertFalse(creator.valid(dict(e.drafts["yt"], hidden_layers=bad)))

    def test_edit_one_zone_preserves_others_and_survives_reopening(self):
        from PyQt6.QtGui import QColor

        e = self.e
        e.select(1, True)
        with patch("creator.QColorDialog.getColor", return_value=QColor("#00ff00")):
            e.pick()
        e.copy_frame()
        e.remove_frame()
        project = e.drafts["yt"]
        self.assertTrue(program20.is_yt(project))
        self.assertTrue(creator.valid(project))
        self.assertFalse(creator.valid(dict(project, source_indices=[100] * len(e.frames))))
        base = self.record["project"]
        for pos in (0, 0.5, 1.2, 15.99):
            colors = layers20.render(project, pos, (0.25, 0.5), "#7d00ff")
            self.assertEqual(colors[0], "#7d00ff")
            self.assertEqual(colors[2:], layers20.render(base, pos, (0.25, 0.5))[2:])
        self.assertEqual(layers20.render(project, 0)[1], "#00ff00")
        e.save_btn.click()
        self.record = login20.snapshot(self.w.prefs)
        self.playback()
        self.w.stop_lighting()
        other = Edition()
        self.addCleanup(other.close)
        self.assertEqual(other.creator.drafts["yt"], project)
        self.assertIsNone(login20.snapshot(other.prefs))

    def test_rejected_frame_preserves_running_project(self):
        self.click_row(27, 0)
        self.out.send.side_effect = RuntimeError("temporary disconnect")
        self.e.save_btn.click()
        self.assertIn("temporary disconnect", self.w.status.text())
        self.out.send.side_effect = lambda colors, multi: colors
        self.assertEqual(self.w.engine.pattern.opt, self.record["project"])
        self.playback()
