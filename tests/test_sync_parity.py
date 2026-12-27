"""Offscreen Aura Sync tests with a private profile and simulated hardware."""

import os
import tempfile
from unittest import TestCase
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtCore import QPoint, QSettings, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QPushButton

import login20
from edition20 import Edition, application
from effects20 import basic_frame


class SyncParity(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application()

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        prefs = QSettings(directory + "/temp.ini", QSettings.Format.IniFormat)
        self.enterContext(patch("edition20.settings", return_value=prefs))
        self.enterContext(patch("edition20.Edition.tick"))
        self.enterContext(patch("edition20.Edition.load_platform"))
        controller = Mock()
        modes = (0, 1, 2, 3, 10)
        controller.AllModeData.return_value = {
            key: (key, 0, (255, 0, 255), (0, 0, 0), "Med", "Right") for key in modes
        }
        state = {"LedMode": 0, "Brightness": 3, "SupportedBasicModes": modes}
        self.enterContext(patch("aura.controller", return_value=(controller, state)))
        self.enterContext(patch("panel.service", return_value=True))
        self.enterContext(patch("aura.synchronize"))
        self.enterContext(patch("lighting20.source", return_value="ac"))
        self.enterContext(patch("lighting20.load", return_value={"ac_bar": True}))
        self.led = self.enterContext(patch("panel.verified"))
        self.change = self.enterContext(patch("lighting20.change"))
        self.output = self.enterContext(patch("live_aura.Output")).return_value.start.return_value
        self.meter = self.enterContext(patch("monitor20.OutputMeter")).return_value
        self.meter.levels.return_value = (0.2, 0.3)
        self.question = self.enterContext(patch("creator.QMessageBox.question"))
        self.enterContext(patch("live_aura.Engine.launch"))
        self.enterContext(patch("live_aura.playback_monitor", return_value="speaker.monitor"))
        self.w = w = Edition()
        self.addCleanup(w.close)
        w.resize(1920, 1020)
        w.show()
        w.go("Aura Sync")
        self.app.processEvents()
        self.assertTrue(w.aura_page.isEnabled(), w.status.text())
        self.basic = w.effect_view.basic

    def click(self, b):
        self.assertTrue(b.isVisible(), b.accessibleName())
        self.assertIs(self.w.childAt(b.mapTo(self.w, b.rect().center())), b, b.accessibleName())
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def no_extra_buttons(self):
        controls = self.w.effect_view.findChildren(QPushButton)
        self.assertFalse(any(b.isVisible() and b.text() in ("Terapkan", "Hentikan") for b in controls))
        self.assertFalse(hasattr(self.w, "apply_fx"))
        self.question.assert_not_called()

    def test_gradient(self):
        w, b = self.w, self.basic
        self.click(b.grad)
        self.assertTrue(b.local())
        self.assertEqual(w.engine.key, "aura_basic", w.status.text())
        self.assertEqual(self.output.send.call_args.args[0], basic_frame(b.options(), 0))
        with patch("effects20.QColorDialog.getColor", return_value=QColor("#ffff00")):
            self.click(b.chips[0])
        self.assertTrue(b.isVisible())
        rgb = basic_frame(b.options(), 0)
        self.assertEqual(rgb[1], (255, 255, 0))
        self.assertEqual(rgb[-1], (0, 0, 255))
        self.assertEqual(len(rgb), 7)
        self.assertEqual(self.output.send.call_args.args[0], rgb)
        b.set_direction("Left")
        self.assertEqual(basic_frame(b.options(), 0)[1:], rgb[:0:-1])
        self.no_extra_buttons()
        self.led.assert_not_called()
        previous = b.options()
        w.go("Home")
        w.go("Aura Sync")
        self.assertEqual(b.options(), previous)
        self.assertEqual(w.engine.key, "aura_basic")
        self.led.assert_not_called()

    def test_reselecting_static_keeps_running_gradient(self):
        w = self.w
        self.click(self.basic.grad)
        self.assertEqual(w.engine.key, "aura_basic")
        pattern = w.engine.pattern
        self.click(w.tiles_aura[0])
        self.assertIs(w.engine.pattern, pattern)
        self.assertEqual(self.basic.palette, "gradient")
        self.output.close.assert_not_called()
        self.led.assert_not_called()

    def test_slider_and_random(self):
        w, b = self.w, self.basic
        for size in [(850, 480), (1366, 768), (1920, 1080)]:
            w.resize(*size)
            self.app.processEvents()
            self.click(w.tiles_aura[1])
            self.assertEqual(self.led.call_args.args[-1][0], 1)
            slider = b.speed
            for i in range(5):
                pos = QPoint(round(1 + (slider.width() - 2) * i / 4), slider.height() // 2)
                QTest.mouseClick(slider, Qt.MouseButton.LeftButton, pos=pos)
                self.assertEqual(slider.value(), i)
                self.assertEqual(b.local(), i % 2 == 1)
                if not i % 2:
                    self.assertEqual(w.speed.currentIndex(), i // 2)
            QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=QPoint(1, 5))
            QTest.mouseMove(slider, slider.rect().center())
            QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=slider.rect().center())
            self.assertEqual(slider.value(), 2)
            self.click(b.random)
            self.assertEqual(b.palette, "random")
            self.assertEqual(w.engine.key, "aura_basic")
            self.assertNotEqual(basic_frame(b.options(), 2), basic_frame(b.options(), 6))
            self.click(b.single)
            self.assertFalse(b.local())
            self.assertIsNone(w.engine.key)
            self.click(w.tiles_aura[4])
            b.set_direction("Left")
            self.assertEqual(w.direction.currentData(), "Left")
            self.assertEqual(self.led.call_args.args[-1][-1], "Left")
            self.no_extra_buttons()

    def test_dark_sends_black_to_all_zones_immediately(self):
        w = self.w
        combo = w.quick_profile
        combo.setCurrentText("yt")
        combo.activated.emit(combo.currentIndex())
        self.assertTrue(w.creator.playing())
        tile = next(b for b in w.tiles_aura if b.key == 15)
        self.click(tile)
        self.assertEqual(self.output.send.call_args.args[0], [(0, 0, 0)] * 7)
        self.assertIsNone(login20.snapshot(w.prefs))
        self.click(tile)
        self.assertEqual(w.engine.key, 15)
        self.no_extra_buttons()

    def test_programmatic_panel_selection_never_writes(self):
        w = self.w
        w.mode.setCurrentIndex(w.mode.findData(1))
        w.effect_view.mark_dirty()
        w.effect_view.select_live(15)
        w.effect_view.select_panel(None)
        w.quick_profile.setCurrentText("yt")
        w.effect_view.choose_profile()
        w.section(0)
        w.section(1)
        self.led.assert_not_called()
        self.output.send.assert_not_called()
        self.no_extra_buttons()

    def test_failed_firmware_write_restores_static_mode(self):
        w = self.w
        self.assertEqual(w.mode.currentData(), 0)
        self.led.side_effect = RuntimeError("Perubahan ditolak")
        self.click(w.tiles_aura[1])
        self.led.assert_called_once()
        self.assertIn("Perubahan ditolak", w.status.text())
        self.assertEqual(w.mode.currentData(), 0)
        self.assertEqual(self.basic.key, 0)
        self.assertTrue(self.basic.isVisible())

    def test_failed_firmware_write_keeps_active_profile(self):
        w = self.w
        combo = w.quick_profile
        combo.setCurrentText("yt")
        combo.activated.emit(combo.currentIndex())
        before = login20.snapshot(w.prefs)
        self.led.side_effect = RuntimeError("Perubahan ditolak")
        self.click(w.tiles_aura[1])
        self.assertTrue(w.effect_view.advanced)
        self.assertEqual(combo.currentText(), "yt")
        self.assertTrue(w.creator.playing())
        self.assertEqual(login20.snapshot(w.prefs), before)
        self.output.close.assert_not_called()

    def test_blank_template_cannot_replace_a_running_profile(self):
        w = self.w
        combo = w.quick_profile
        blank = combo.findText("Baru")
        self.assertTrue(combo.view().isRowHidden(blank))
        self.assertFalse(w.creator.profile.view().isRowHidden(blank))
        combo.setCurrentText("yt")
        combo.activated.emit(combo.currentIndex())
        record = login20.snapshot(w.prefs)
        combo.setCurrentIndex(blank)
        combo.activated.emit(blank)
        self.assertEqual(combo.currentText(), "yt")
        self.assertTrue(w.creator.playing())
        self.assertEqual(login20.snapshot(w.prefs), record)
        self.output.close.assert_not_called()

    def test_unavailable_performance(self):
        self.w.section(0)
        view = self.w.aura_page.currentWidget()
        view.set_scroll(True)
        self.click(view.performance)
        self.assertFalse(view.performance.isEnabled())
        self.assertIn("Fitur belum dikembangkan", view.performance.toolTip())
        self.change.assert_not_called()

    def test_unavailable_actions_preserve_lighting_and_navigation(self):
        w, b = self.w, self.basic
        self.click(b.grad)
        self.assertEqual(w.engine.key, "aura_basic")
        effects = w.effect_view
        effects.rail.setValue(effects.rail.maximum())
        self.app.processEvents()
        for item in (effects.game_list, effects.game_details, effects.reset):
            self.assertFalse(item.isEnabled())
            self.assertIn("Fitur belum dikembangkan", item.toolTip())
            self.click(item)
            self.assertEqual(w.page, "Aura Sync")
            self.assertEqual(w.aura_page.currentIndex(), 1)
        w.section(0)
        view = w.aura_page.currentWidget()
        for item in (view.device, view.all, view.wallpaper, view.faq):
            self.assertFalse(item.isEnabled())
            self.assertIn("Fitur belum dikembangkan", item.toolTip())
            self.click(item)
        self.change.assert_not_called()
        self.output.close.assert_not_called()
        self.assertEqual(w.engine.key, "aura_basic")
        self.click(view.device_settings)
        self.assertEqual(w.system_view.index, 3)

    def test_quick_profile_activates_without_confirmation_or_restarting(self):
        w = self.w
        combo = w.quick_profile
        yt = combo.findText("yt")
        combo.setCurrentIndex(yt)
        w.effect_view.choose_profile()
        w.section(0)
        w.section(1)
        self.question.assert_not_called()
        self.output.send.assert_not_called()
        self.assertIsNone(login20.snapshot(w.prefs))
        combo.setCurrentIndex(-1)
        QTest.keyClick(combo, Qt.Key.Key_Down)
        self.assertEqual(combo.currentText(), "yt")
        self.assertTrue(w.creator.playing(), w.status.text())
        record = login20.snapshot(w.prefs)
        self.assertEqual(record["name"], "yt")
        combo.activated.emit(yt)
        self.no_extra_buttons()
        self.assertTrue(w.engine.timer.isActive())
        self.output.close.assert_not_called()
        self.assertEqual(login20.snapshot(w.prefs), record)

    def test_invalid_profile_preserves_current_effect_and_login(self):
        w = self.w
        combo = w.quick_profile
        combo.setCurrentText("yt")
        combo.activated.emit(combo.currentIndex())
        record = login20.snapshot(w.prefs)
        combo.setCurrentText("POLICE")
        with patch("creator.valid", return_value=False):
            combo.activated.emit(combo.currentIndex())
        self.assertEqual(combo.currentText(), "yt")
        self.assertTrue(w.effect_view.advanced)
        self.assertEqual(w.creator.key, "yt")
        self.assertTrue(w.creator.playing())
        self.assertEqual(login20.snapshot(w.prefs), record)
        self.output.close.assert_not_called()
        self.no_extra_buttons()

    def test_invalid_profile_preserves_basic_inspector(self):
        w = self.w
        combo = w.quick_profile
        self.click(self.basic.grad)
        combo.setCurrentText("POLICE")
        with patch("creator.valid", return_value=False):
            combo.activated.emit(combo.currentIndex())
        self.no_extra_buttons()
        self.assertEqual(combo.currentIndex(), -1)
        self.assertTrue(self.basic.isVisible())
        self.assertTrue(self.basic.local())
        self.assertFalse(w.effect_view.advanced)
        self.assertEqual(w.engine.key, "aura_basic")
        self.assertIsNone(login20.snapshot(w.prefs))

    def test_release_only_slider(self):
        from unittest.mock import Mock

        from effects20 import EffectSlider

        s = EffectSlider()
        self.addCleanup(s.close)
        s.setRange(0, 100)
        s.setTracking(False)
        s.resize(394, 40)
        s.show()
        change = Mock()
        s.valueChanged.connect(change)
        QTest.mousePress(s, Qt.MouseButton.LeftButton, pos=QPoint(7, 14))
        QTest.mouseMove(s, QPoint(197, 14))
        self.assertEqual(s.sliderPosition(), 50)
        self.assertEqual(s.value(), 0)
        change.assert_not_called()
        QTest.mouseRelease(s, Qt.MouseButton.LeftButton, pos=QPoint(387, 14))
        change.assert_called_once_with(100)
