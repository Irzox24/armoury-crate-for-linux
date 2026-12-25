"""Isolated LED policy, rollback and clickable zone settings."""

import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import dbus
from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

import lighting20 as lights
from edition20 import Edition, application
from live_aura import Output


class Settings(TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.enterContext(patch.object(lights, "CONFIG", Path(directory.name) / "profile.json"))
        self.enterContext(patch.dict(os.environ, WAYLAND_DISPLAY="wayland-0"))
        self.source = self.enterContext(patch.object(lights, "source", return_value="ac"))
        self.watcher = Mock(idle=False)
        self.state = dict(LedPower=([(1, False, True, False, False)],), Brightness=3)
        self.obj = Mock()
        self.enterContext(patch("aura.controller", return_value=(self.obj, self.state)))
        self.raw = self.enterContext(patch("aura.raw_power"))
        self.props = self.enterContext(patch("aura.properties")).return_value
        self.props.Set.side_effect = lambda _, key, value, timeout: self.state.update({key: value})
        self.props.Get.side_effect = lambda _, key, timeout: self.state[key]
        self.policy = lights.Policy(self.watcher)
        self.policy.refresh()

    def packet(self):
        return self.raw.call_args.args[1].hex()

    def test_per_source(self):
        self.assertEqual(self.packet(), "5dbd010c050200")
        self.policy.set("battery_keyboard", False)
        self.assertEqual(self.raw.call_count, 1)
        self.policy.set("ac_bar", False)
        self.assertEqual(self.packet(), "5dbd0108000200")
        self.source.return_value = "battery"
        self.policy.refresh()
        self.assertEqual(self.packet(), "5dbd0104050200")
        self.policy.set("battery_bar", False)
        self.assertEqual(self.packet(), "5dbd0100000000")
        self.assertEqual(lights.Policy(self.watcher).config, self.policy.config)
        self.props.Set.assert_not_called()

    def test_sleep_boot_awake(self):
        self.policy.set("boot", True)
        self.assertEqual(tuple(self.state["LedPower"][0][0]), (1, True, True, False, True))
        self.policy.set("sleep", True)
        self.assertEqual(self.packet(), "5dbd01ff1f0f00")
        self.assertEqual(dbus.lowlevel.Message.guess_signature(self.state["LedPower"]), "(a(ubbbb))")
        self.policy.set("ac_keyboard", False)
        self.raw.reset_mock()
        self.policy.set("awake", False)
        self.assertEqual(self.policy.mask, (False, False))
        self.raw.assert_not_called()
        self.policy.set("awake", True)
        self.assertEqual(self.policy.mask, (False, True))
        self.policy.set("boot", False)
        self.assertEqual(tuple(self.state["LedPower"][0][0]), (1, False, True, True, False))
        self.assertEqual(self.packet(), "5dbd01340d0600")
        self.assertEqual({c.args[1] for c in self.props.Set.call_args_list}, {"LedPower"})

    def test_boot_choice_after_controller_reset(self):
        self.policy.set("boot", True)
        self.state["LedPower"] = ([(1, False, True, True, False)],)
        restored = lights.Policy(self.watcher)
        restored.refresh()
        self.assertEqual(tuple(self.state["LedPower"][0][0]), (1, True, True, True, True))
        restored.set("boot", False)
        self.state["LedPower"] = ([(1, True, False, False, True)],)
        lights.Policy(self.watcher).refresh()
        self.assertEqual(tuple(self.state["LedPower"][0][0]), (1, False, False, False, False))
        self.assertFalse(lights.CONFIG.exists())

    def test_inactivity(self):
        self.policy.set("scope", "battery")
        self.policy.set("timeout", 60)
        self.watcher.idle = True
        self.policy.refresh()
        self.assertEqual(self.policy.mask, (True, True))
        self.source.return_value = "battery"
        self.policy.refresh()
        self.watcher.set_timeout.assert_called_with(60000)
        self.assertEqual(self.policy.mask, (False, False))
        self.watcher.idle = False
        self.policy.refresh()
        self.assertEqual(self.policy.mask, (True, True))
        self.watcher.idle = True
        self.policy.set("timeout", 0)
        self.assertEqual(self.policy.mask, (True, True))
        self.props.Set.assert_not_called()

    def test_effects_off(self):
        self.state["Brightness"] = 0
        self.raw.reset_mock()
        self.policy.set("ac_keyboard", False)
        self.policy.set("sleep", True)
        self.raw.assert_not_called()
        self.state["Brightness"] = 2
        self.policy.refresh()
        self.assertEqual(self.packet(), "5dbd01340d0600")

    def test_reject(self):
        self.raw.reset_mock()
        for key, v in [
            ("scope", "fake"),
            ("timeout", -1),
            ("timeout", False),
            ("boot", "1"),
            ("unknown", True),
        ]:
            with self.assertRaises(ValueError):
                self.policy.set(key, v)
        self.raw.assert_not_called()
        self.props.Set.assert_not_called()

    def test_rollback(self):
        self.raw.side_effect = [RuntimeError("Gagal"), None]
        with self.assertRaises(RuntimeError):
            self.policy.set("boot", True)
        self.assertFalse(self.state["LedPower"][0][0][1])
        self.raw.side_effect = None
        with patch.object(lights, "save", side_effect=OSError("Write failed")):
            with self.assertRaises(OSError):
                self.policy.set("ac_keyboard", False)
        self.assertTrue(self.policy.config["ac_keyboard"])
        self.assertEqual(self.policy.mask, (True, True))
        self.assertEqual(self.packet(), "5dbd010c050200")
        self.assertFalse(lights.CONFIG.exists())

    def test_live_overlay(self):
        output = Output()
        output.obj = self.obj
        output.lock = Mock()
        output.next_check = float("inf")
        frame = [(80, 40, 25)] * 7
        output.mask = (False, True)
        output.send(frame, False)
        data = self.obj.DirectAddressingRaw.call_args.args[0][0]
        self.assertEqual(data[9:21], bytes(12))
        self.assertEqual(data[27:45], bytes((80, 40, 25)) * 6)
        output.mask = (True, False)
        output.send(frame, False)
        data = self.obj.DirectAddressingRaw.call_args.args[0][0]
        self.assertEqual(data[9:21], bytes((80, 40, 25)) * 4)
        self.assertEqual(data[27:45], bytes(18))
        output.mask = (False, False)
        output.send(frame, False)
        self.assertEqual(self.obj.DirectAddressingRaw.call_count, 2)


class ZoneScreen(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        prefs = QSettings(temp.name + "/Control.ini", QSettings.Format.IniFormat)
        self.enterContext(patch("edition20.settings", return_value=prefs))
        self.enterContext(patch.object(lights, "CONFIG", Path(temp.name) / "profile.json"))
        self.w = w = Edition()
        self.addCleanup(w.close)
        w.show()
        w.go("Zone")
        self.v = w.zone_view
        self.v.poll.stop()
        self.app.processEvents()
        self.actions = self.enterContext(patch("lighting20.change", side_effect=self.apply))

    def apply(self, key, value):
        return {**self.v.values, key: value, "brightness": 3}

    def press(self, b):
        self.assertIs(self.w.childAt(b.mapTo(self.w, b.rect().center())), b)
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_disabled_while_no_controller(self):
        v = self.v
        with patch("aura.controller", side_effect=RuntimeError("No device")):
            with self.assertRaises(RuntimeError):
                v.refresh()
            self.assertFalse(any(b.isEnabled() for b in v.controls.values()))
        v.refresh()
        self.assertTrue(all(b.isEnabled() for b in v.controls.values()))

    def test_switches_and_dropdowns(self):
        v = self.v
        for shape in [(1920, 1080), (865, 764), (1280, 660)]:
            self.w.resize(*shape)
            v.switch(0)
            self.app.processEvents()
            for k, b in v.controls.items():
                if k == "sleep":
                    v.switch(1)
                    self.app.processEvents()
                before = v.values.copy()
                self.press(b)
                self.actions.assert_called_with(k, not before[k])
                self.assertEqual(v.values, {**before, k: not before[k]})
                self.assertEqual(v.values[k], b.isChecked())
            for k, menu in v.menus.items():
                self.assertIs(self.w.childAt(menu.mapTo(self.w, menu.rect().center())), menu)
                index = (menu.currentIndex() + 1) % menu.count()
                menu.setCurrentIndex(index)
                menu.activated.emit(index)
                self.actions.assert_called_with(k, menu.currentData())
                self.assertEqual(v.values[k], menu.currentData())
            self.press(v.arrow)
            self.assertTrue(v.rail.isHidden())
            self.assertTrue(v.menus["timeout"].isHidden())
            self.press(v.controls["sleep"])
            self.press(v.arrow)
            self.assertEqual(v.rail.isVisible(), shape != (865, 764))
            if shape == (865, 764):
                self.assertEqual(v.rail.maximum(), 0)
                self.assertTrue(v.rect().contains(v.controls["sleep"].geometry()))
            self.assertTrue(v.menus["timeout"].isVisible())

    def test_cancel_on_failure(self):
        self.actions.side_effect = RuntimeError("Perangkat tidak merespons")
        before = self.v.values.copy()
        self.press(self.v.controls["boot"])
        self.assertEqual(self.v.values, before)
        self.assertEqual(self.v.controls["boot"].isChecked(), before["boot"])
        self.assertIn("tidak merespons", self.w.status.text())
