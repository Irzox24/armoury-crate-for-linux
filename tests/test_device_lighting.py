"""Direct per-device lighting actions with a simulated ASUS controller."""

import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QPoint, QSettings, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

import lighting20
from edition20 import Edition, application


class DeviceLighting(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application()

    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        cfg = QSettings(folder + "/settings.ini", QSettings.Format.IniFormat)
        self.enterContext(patch("edition20.settings", return_value=cfg))
        self.enterContext(patch("edition20.Edition.tick"))
        self.enterContext(patch("edition20.Edition.load_platform"))
        self.enterContext(patch("edition20.Edition.attr_state"))
        self.enterContext(patch("live_aura.Output.start", return_value=Mock(level=3)))
        self.enterContext(patch("monitor20.OutputMeter"))
        question = self.enterContext(patch("PyQt6.QtWidgets.QMessageBox.question"))
        self.addCleanup(question.assert_not_called)
        self.enterContext(patch.object(lighting20, "CONFIG", Path(folder) / "lighting.json"))
        self.enterContext(patch("lighting20.source", return_value="ac"))
        self.change = self.enterContext(patch("lighting20.change"))
        self.write = self.enterContext(patch("panel.verified"))
        self.enterContext(patch("panel.service", return_value=True))
        self.sync = self.enterContext(patch("aura.synchronize"))
        self.device = Mock()
        self.device.AllModeData.return_value = {
            k: (k, 0, (1, 2, 3), (5, 6, 7), "Med", "Left") for k in (0, 1, 2, 3, 10)
        }
        self.state = {
            "LedPower": ([(1, False, True, False, False)],),
            "LedMode": 0,
            "Brightness": 3,
            "SupportedBasicModes": [0, 1, 2, 3, 10],
        }
        self.controller = self.enterContext(
            patch("aura.controller", return_value=(self.device, self.state))
        )

        def write(obj, interface, field, value):
            self.assertIs(obj, self.device)
            if field == "LedModeData":
                self.state["LedMode"] = int(value[0])
            else:
                self.state[field] = int(value)

        self.write.side_effect = write
        self.w = w = Edition()
        w.show()
        self.addCleanup(w.close)
        w.system_page(3)
        self.app.processEvents()
        self.v = w.system_view
        w.system_timer.stop()
        self.stop = self.enterContext(patch.object(w.engine, "stop"))

    def click(self, b):
        self.assertTrue(b.isVisible(), b.accessibleName())
        self.assertIs(self.w.childAt(b.mapTo(self.w, b.rect().center())), b)
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def hit(self, title):
        return next(b for b in self.v.anchors if b.isVisible() and b.accessibleName() == title)

    def test_inline_choices_and_geometry(self):
        v, w = self.v, self.w
        self.assertNotIn("Terapkan efek perangkat", [b.accessibleName() for b in v.anchors])
        self.write.assert_not_called()
        for shape in ((1920, 1020), (850, 480), (1366, 768), (960, 890)):
            w.resize(*shape)
            self.app.processEvents()
            for key, btn in v.basic_buttons.items():
                before = self.write.call_count
                self.click(btn)
                self.assertEqual(self.write.call_count, before + (key is not None))
                if key is not None:
                    self.assertEqual(self.write.call_args.args[2], "LedModeData")
                    self.assertEqual(self.write.call_args.args[3][0], 10 if key == 9 else key)
                self.assertEqual((w.page, v.index, v.basic_key), ("System", 3, key))
                self.assertEqual(v.chips[0].isVisible(), key in (0, 1, 9))
                self.assertEqual(v.chips[1].isVisible(), key == 1)
                self.assertEqual(v.speed.isVisible(), key in (1, 2, 9))
                self.assertEqual(v.sync_link.isVisible(), key is None)
                for b in (v.speed, v.brightness, v.sync_link, *v.chips):
                    if b.isVisible():
                        self.assertTrue(v.rect().contains(b.geometry()))
                        self.assertIs(v.childAt(b.geometry().center()), b)
                self.assertFalse(w.grab().isNull())
        self.assertEqual(self.sync.call_count, self.write.call_count)
        self.change.assert_not_called()

    def test_two_colors_and_rate_apply_once_each_and_survive_zone_navigation(self):
        w, v = self.w, self.v
        self.click(v.basic_buttons[1])
        with patch("pages20.QColorDialog.getColor", side_effect=[QColor("#a001ef"), QColor("#012340")]):
            for number, chip in enumerate(v.chips, start=2):
                self.click(chip)
                self.assertEqual(self.write.call_count, number)
        QTest.keyClick(v.speed, Qt.Key.Key_Right)
        self.assertEqual(self.write.call_count, 4)
        self.assertEqual(self.write.call_args.args[3], (1, 0, (160, 1, 239), (1, 35, 64), "High", "Left"))
        self.click(v.basic_buttons[2])
        self.click(v.basic_buttons[1])
        self.assertEqual(self.write.call_count, 6)
        self.assertEqual(self.write.call_args.args[3], (1, 0, (160, 1, 239), (1, 35, 64), "High", "Left"))
        self.write.reset_mock()
        self.stop.reset_mock()
        self.sync.reset_mock()
        self.click(self.hit("Pengaturan"))
        self.assertEqual(w.page, "Zone")
        w.escape()
        self.app.processEvents()
        self.assertEqual(v.basic_key, 1)
        self.assertEqual(v.speed.value(), 2)
        self.assertEqual([c.name() for c in v.basic_colors], ["#a001ef", "#012340"])
        self.write.assert_not_called()
        self.stop.assert_not_called()
        self.sync.assert_not_called()
        self.assertEqual(w.page, "System")

    def test_cancel_reset_and_mode_alias(self):
        v = self.v
        self.click(v.basic_buttons[9])
        self.write.assert_called_once()
        self.assertEqual(self.write.call_args.args[3], (10, 0, (1, 2, 3), (5, 6, 7), "Med", "Left"))
        self.write.reset_mock()
        with patch("pages20.QColorDialog.getColor", return_value=QColor()):
            self.click(v.chips[0])
        self.write.assert_not_called()
        QTest.keyClick(v.speed, Qt.Key.Key_Left)
        self.write.assert_called_once()
        self.assertEqual(self.write.call_args.args[3], (10, 0, (1, 2, 3), (5, 6, 7), "Low", "Left"))
        self.write.reset_mock()
        reset = self.hit("Reset ke default")
        self.assertFalse(reset.isEnabled())
        self.click(reset)
        self.assertEqual(v.basic_key, 9)
        self.assertEqual(v.speed.value(), 0)
        v.reload()
        self.assertEqual(v.basic_key, 9)
        self.assertEqual(v.speed.value(), 0)
        self.write.assert_not_called()

    def test_speed_drag_writes_once_on_release(self):
        self.click(self.v.basic_buttons[1])
        self.write.reset_mock()
        slider = self.v.speed
        left, right = QPoint(2, slider.height() // 2), QPoint(slider.width() - 2, slider.height() // 2)
        QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=left)
        QTest.mouseMove(slider, right)
        self.write.assert_not_called()
        QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=right)
        self.write.assert_called_once()
        self.assertEqual(self.write.call_args.args[3][4], "High")

    def test_loading_navigation_and_slider_refresh_are_read_only(self):
        v = self.v
        v.basic(1)
        v.speed.setValue(2)
        v.brightness.setValue(1)
        v.switch(2)
        v.switch(3)
        self.click(v.basic_buttons[None])
        self.click(v.sync_link)
        self.assertEqual((self.w.page, self.w.aura_page.currentIndex()), ("Aura Sync", 0))
        self.write.assert_not_called()
        self.change.assert_not_called()
        self.sync.assert_not_called()
        self.stop.assert_not_called()

    def test_rejected_rate_color_and_mode_preserve_displayed_settings(self):
        v = self.v
        self.click(v.basic_buttons[1])
        self.write.side_effect = RuntimeError("Perubahan ditolak")
        QTest.keyClick(v.speed, Qt.Key.Key_Right)
        self.assertEqual(v.speed.value(), 1)
        self.assertIn("Perubahan ditolak", self.w.status.text())
        with patch("pages20.QColorDialog.getColor", return_value=QColor("#a001ef")):
            self.click(v.chips[0])
        self.assertEqual(v.basic_colors[0].name(), "#010203")
        self.click(v.basic_buttons[2])
        self.assertEqual(v.basic_key, 1)
        self.assertEqual(self.w.mode.currentData(), 1)

    def test_brightness_drag_and_external_key(self):
        slider = self.v.brightness
        QTest.keyClick(slider, Qt.Key.Key_End)
        self.write.assert_not_called()
        with patch("panel.properties") as props:
            props.return_value.Get.return_value = 1
            QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=QPoint(3, slider.height() // 2))
            pos = QPoint(slider.width() // 3, slider.height() // 2)
            QTest.mouseMove(slider, pos)
            self.write.assert_not_called()
            QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=pos)
        self.write.assert_called_once()
        self.assertEqual(self.write.call_args.args[2:], ("Brightness", 1))
        with patch("pages20.number", return_value=2):
            self.v.sample()
        self.assertEqual(slider.value(), 2)
        self.assertEqual(self.w.bright.currentData(), 2)
        self.write.assert_called_once()

    def test_brightness_keeps_running_creator(self):
        import login20

        w = self.w
        with patch("panel.properties") as props:
            props.return_value.Get.return_value = 2
            project = w.creator.drafts[w.creator.key]
            w.engine.start("creator", project)
            login20.remember(w, w.creator.key, project)
            self.stop.reset_mock()
            QTest.keyClick(self.v.brightness, Qt.Key.Key_Left)
            self.stop.assert_not_called()
            self.assertEqual(login20.snapshot(w.prefs)["brightness"], 2)
            props.return_value.Get.return_value = 0
            QTest.keyClick(self.v.brightness, Qt.Key.Key_Home)
            self.stop.assert_called_once()
            self.assertIsNone(login20.snapshot(w.prefs))
            w.engine.timer.stop()

    def test_sync_opens_device_list_and_zone_switch_is_only_in_settings(self):
        v = self.v
        self.assertNotIn("Zona Lampu Laptop", [b.accessibleName() for b in v.anchors])
        self.click(self.hit("Pengaturan"))
        self.assertEqual(self.w.page, "Zone")

        def update(k, value):
            data = dict(lighting20.DEFAULTS, **{k: value})
            lighting20.save(data)
            return dict(data, brightness=3, **lighting20.firmware(self.state))

        self.change.side_effect = update
        self.click(self.w.zone_view.controls["ac_bar"])
        self.change.assert_called_once_with("ac_bar", False)
        self.assertFalse(self.w.zone_view.controls["ac_bar"].isChecked())
        self.w.escape()
        self.app.processEvents()
        self.assertFalse(self.w.sync.isChecked())
        self.stop.assert_not_called()
        self.click(v.basic_buttons[None])
        self.click(v.sync_link)
        self.assertEqual((self.w.page, self.w.aura_page.currentIndex()), ("Aura Sync", 0))

    def test_battery_switch_refreshes_on_reopen_without_writing(self):
        lighting20.save(dict(lighting20.DEFAULTS, battery_bar=False))
        with patch("lighting20.source", return_value="battery"):
            self.v.reload()
            self.assertFalse(self.w.sync.isChecked())
        self.v.reload()
        self.assertTrue(self.w.sync.isChecked())
        self.write.assert_not_called()
        self.change.assert_not_called()
        self.stop.assert_not_called()

    def test_manual_edits_only_fans_even_with_legacy_profile(self):
        self.w.go("Manual")
        self.w.resize(1366, 768)
        self.app.processEvents()
        m = self.w.manual
        key = m.key()
        self.w.prefs.setValue(key + "/cap", 68)
        self.w.prefs.setValue(key + "/boost", False)
        controls = {b.accessibleName(): b for b in m.anchors}
        self.assertNotIn("Batas performa CPU", controls)
        self.assertNotIn("Intel Turbo Boost", controls)
        self.assertTrue(controls["Penyesuaian kecepatan kipas"].property("unavailable"))
        with patch.object(self.w.session, "apply") as apply:
            m.load()
            self.click(controls["Penyesuaian kecepatan kipas"])
            self.assertFalse(m.full)
            self.click(m.auto)
            self.assertTrue(m.full)
            m.save()
            m.reset()
            self.assertFalse(m.full)
            m.load()
            apply.assert_not_called()
            m.apply()
            apply.assert_called_once_with(None, None, True, m.ac)
        self.assertEqual(self.w.prefs.value(key + "/cap"), 68)
        self.assertFalse(self.w.prefs.value(key + "/boost", type=bool))

    def test_process_pickers_do_not_show_unrelated_telemetry(self):
        for index, title in [(1, "Pilih proses"), (2, "Proses GPU"), (2, "Segarkan")]:
            self.v.switch(index)
            button = self.hit(title)
            self.assertTrue(button.property("unavailable"))
            self.click(button)
            self.assertEqual(self.v.index, index)
            self.assertFalse(button.isEnabled())
            self.assertIn("Fitur belum dikembangkan", button.toolTip())
        self.write.assert_not_called()

    def test_monitor_keeps_windows_sensor_order_and_skips_unavailable_data(self):
        with patch("pages20.number", return_value=None):
            self.v.switch(4)
        self.app.processEvents()
        self.assertEqual(
            self.v.metrics[:6],
            ["FPS", "Frekuensi CPU", "Frekuensi GPU", "Penggunaan CPU", "Penggunaan GPU", "Daya CPU"],
        )
        for name in ("FPS", "Daya CPU", "Pengaturan Monitor Real-time", "Warna grafik Frekuensi CPU"):
            button = self.hit(name)
            self.assertFalse(button.isEnabled())
            self.click(button)
            self.assertEqual(self.w.page, "System")
        self.assertEqual(self.v.enabled_lines, {1, 2})
        self.assertEqual(self.v.labels[0], "--")
        self.assertEqual(self.v.labels[5], "--")
        self.click(self.hit("Penggunaan CPU"))
        self.assertIn(3, self.v.enabled_lines)
        self.v.rail.setValue(self.v.rail.maximum())
        self.click(self.hit("Kipas GPU"))
        self.assertIn(len(self.v.metrics) - 1, self.v.enabled_lines)
        self.write.assert_not_called()

    def test_error_leaves_running_effect_and_no_stale_dropdowns(self):
        self.w.go("Zone")
        v = self.w.zone_view
        self.change.side_effect = RuntimeError("Perubahan ditolak")
        self.click(v.controls["awake"])
        self.stop.assert_not_called()
        self.assertTrue(v.controls["awake"].isChecked())
        self.controller.side_effect = RuntimeError("Tidak ada pengontrol")
        with self.assertRaises(RuntimeError):
            v.refresh()
        self.assertTrue(all(m.currentIndex() == -1 and not m.isEnabled() for m in v.menus.values()))
        self.w.escape()
        self.assertFalse(self.v.brightness.isEnabled())
        self.assertFalse(self.v.basic_buttons[1].isEnabled())
        self.assertFalse(self.v.speed.isVisible())
        self.write.assert_not_called()
