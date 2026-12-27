"""Test startup through private settings, a simulated controller and a fake engine."""

import json
import os
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtCore import QSettings, Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QComboBox, QWidget

import instance20
import lighting20
import login20


class LoginTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or login20.panel.application()

    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        w = self.w = QWidget()
        self.addCleanup(w.close)
        self.addCleanup(login20.cancel, w)
        w.prefs = QSettings(temp + "/isolated.ini", QSettings.Format.IniFormat)
        w.timer = QTimer(w)
        w.tick = Mock()
        w.engine = Mock(key=None, output=SimpleNamespace(level=2))
        w.creator = SimpleNamespace(
            profile=QComboBox(w), device=None, timer=QTimer(w), drafts={}, load=Mock(), stop=Mock()
        )
        w.creator.profile.addItems(["yt", "Sore"])
        w.quick_profile = QComboBox(w)
        w.quick_profile.setModel(w.creator.profile.model())
        w.tray = Mock()
        self.project = {"frames": [["#66aabb"] * 7, ["#ff0011"] * 7], "ms": 600}
        self.state = {"LedPower": ([(1, True, True, False, True)],), "Brightness": 2}
        self.controller = self.enterContext(patch("aura.controller", return_value=("obj", self.state)))
        self.write = self.enterContext(patch("panel.verified"))
        self.zones = lighting20.DEFAULTS.copy()
        self.enterContext(patch("lighting20.load", return_value=self.zones))
        self.enterContext(patch("lighting20.source", return_value="battery"))
        self.mask = self.enterContext(patch("lighting20.frame_mask", return_value=(True, True)))

    def schedule(self):
        login20.remember(self.w, "Sore", self.project)
        login20.restore(self.w)
        return self.w._login_restore

    def test_snapshot_isolation(self):
        w = self.w
        timer = self.schedule()
        self.project["frames"][0][0] = "#112233"
        timer.attempt()
        self.assertIsNone(w._login_restore)
        self.assertEqual(w.creator.profile.currentText(), "Sore")
        self.assertEqual(w.quick_profile.currentText(), "Sore")
        w.engine.start.assert_called_once()
        effect, saved = w.engine.start.call_args.args
        self.assertEqual(effect, "creator")
        self.assertEqual(saved["frames"][0][0], "#66aabb")
        self.assertIsNot(saved, w.creator.drafts["Sore"])
        w.creator.drafts["Sore"]["frames"][0][0] = "#ffffff"
        self.assertEqual(saved, login20.snapshot(w.prefs)["project"])
        self.write.assert_not_called()
        w.close()
        self.assertEqual(login20.snapshot(w.prefs)["name"], "Sore")

    def test_late_controller_and_reset_brightness(self):
        self.state["Brightness"] = 0
        self.controller.side_effect = [RuntimeError("late"), ("obj", self.state)]
        timer = self.schedule()
        timer.attempt()
        self.assertTrue(timer.isActive())
        self.w.engine.start.assert_not_called()
        timer.attempt()
        self.write.assert_called_once_with("obj", login20.aura.AURA, "Brightness", 2)
        self.w.engine.start.assert_called_once()

    def test_stopped_disabled_missing_invalid(self):
        w = self.w
        login20.restore(w)
        for invalid in ["!", "[]", "null", json.dumps({"name": "Sore", "brightness": 3, "project": {}})]:
            w.prefs.setValue(login20.PREF, invalid)
            login20.restore(w)
        self.controller.assert_not_called()
        timer = self.schedule()
        login20.forget(w)
        self.assertFalse(timer.isActive())
        self.assertFalse(w.prefs.contains(login20.PREF))
        self.state["Brightness"] = 0
        self.state["LedPower"] = ([(1, True, False, False, True)],)
        self.schedule().attempt()
        self.state["LedPower"] = ([(1, True, True, False, True)],)
        self.mask.return_value = (False, False)
        self.schedule().attempt()
        self.mask.return_value = (True, True)
        self.zones.update(battery_keyboard=False, battery_bar=False)
        self.schedule().attempt()
        self.write.assert_not_called()
        w.engine.start.assert_not_called()

    def test_interaction_and_new_effect(self):
        w = self.w
        w.show()
        t = self.schedule()
        QTest.keyClick(w.creator.profile, Qt.Key.Key_Down)
        self.assertFalse(t.isActive())
        w.engine.key = 11
        self.schedule().attempt()
        self.assertIsNone(w._login_restore)
        self.controller.assert_not_called()
        w.engine.start.assert_not_called()

    def test_failure_stops_retrying(self):
        self.controller.side_effect = RuntimeError("absent")
        timer = self.schedule()
        for _ in range(len(login20.RETRIES_MS) + 1):
            timer.attempt()
        self.assertIsNone(self.w._login_restore)
        self.w.tray.showMessage.assert_called_once()
        self.w.engine.start.assert_not_called()

    def test_hidden_launch_single_instance(self):
        w = self.w
        args = ["--restore-lighting"]
        factory = Mock(return_value=w)
        app = Mock()
        with (
            patch("instance20.QDBusConnection") as connection,
            patch("instance20.PanelTray") as tray,
            patch("features.settings", return_value=w.prefs),
            patch("login20.restore") as restore,
        ):
            bus = connection.sessionBus.return_value
            bus.isConnected.return_value = True
            remote = bus.interface.return_value.isServiceRegistered.return_value.value
            remote.return_value = False
            self.assertEqual(instance20.launch(app, factory, args), 0)
            factory.assert_not_called()
            login20.remember(w, "Sore", self.project)
            remote.return_value = True
            self.assertEqual(instance20.launch(app, factory, args), 0)
            bus.call.assert_not_called()
            factory.assert_not_called()
            remote.return_value = False
            instance20.launch(app, factory, args)
            restore.assert_called_once_with(w)
            tray.return_value.show.assert_called_once()
            self.assertFalse(w.isVisible())
            self.assertFalse(w.timer.isActive())
            instance20.Actions(w).perform("show")
            self.assertTrue(w.isVisible())
            self.assertTrue(w.timer.isActive())
            w.timer.stop()

    def test_tray_exit_when_never_shown(self):
        tray = instance20.PanelTray(self.w, instance20.Actions(self.w))
        with patch("instance20.QApplication.quit") as quit_app:
            tray.exit_action.trigger()
            quit_app.assert_called_once()
