"""Run locally with unittest. Uses read-only D-Bus calls and simulated writes."""

import os
from unittest import TestCase, main
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtWidgets import QApplication

import aura
import panel


class PowerTest(TestCase):
    def test_masks(self):
        state = {"LedPower": ([(1, False, True, False, False)],)}
        self.assertEqual(aura.power_packet(state, True).hex(), "5dbd010c050200")
        self.assertEqual(aura.power_packet(state, False).hex(), "5dbd0108000200")
        self.assertEqual(
            aura.power_packet({"LedPower": ([(1, 1, 1, 1, 1)],)}, True).hex(), "5dbd01ff1f0f00"
        )

    def test_off(self):
        with (
            patch("aura.controller", return_value=(None, {"Brightness": 0})),
            patch("aura.send_power") as send,
        ):
            aura.synchronize(True)
            send.assert_not_called()

    def test_reject_unknown(self):
        with self.assertRaises(RuntimeError):
            aura.power_packet({"LedPower": ([(0, 1, 1, 1, 1)],)}, True)

    def test_resume(self):
        with (
            patch("lighting20.frame_mask", return_value=(True, True)),
            patch(
                "aura.controller",
                return_value=("obj", {"Brightness": 3, "LedPower": ([(1, 0, 1, 0, 0)],), "LedMode": 0}),
            ),
            patch("aura.send_power") as send,
            patch("aura.properties") as props,
        ):
            aura.synchronize(True)
            send.assert_called_once()
            props.return_value.Set.assert_called_once_with(aura.AURA, "LedMode", 0, timeout=3)


class PanelTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or panel.application()

    def setUp(self):
        self.w = panel.Panel()

    def tearDown(self):
        self.w.close()

    def test_all_modes(self):
        w = self.w
        w.show_tab(1)
        self.assertEqual(w.mode.count(), 5)
        with patch("panel.verified") as set_value, patch("aura.synchronize"):
            for i in range(w.mode.count()):
                w.mode.setCurrentIndex(i)
                w.apply_effect()
                val = set_value.call_args.args[-1]
                self.assertEqual(val, w.effects[w.mode.currentData()])
                self.assertEqual(val[0], w.mode.currentData())
                self.assertEqual(str(val.signature), "uu(yyy)(yyy)ss")
                self.assertEqual(w.speed.isEnabled(), val[0] != 0)
                self.assertEqual(w.direction.isEnabled(), val[0] == 3)

    def test_inactive_source_edit_restores_live_mode_even_after_failure(self):
        w = self.w
        w.auto["Ac"].setCurrentIndex(w.auto["Ac"].findData(0))
        w.auto["Battery"].setCurrentIndex(0)
        state = {
            "PlatformProfile": 2,
            "PlatformProfileOnAc": 1,
            "ChangePlatformProfileOnAc": True,
            "ChangePlatformProfileOnBattery": False,
        }
        for error in (None, RuntimeError("write failed")):
            with (
                self.subTest(error=error),
                patch("panel.proxy"),
                patch("panel.read", return_value="0"),
                patch("panel.properties") as props,
                patch("panel.verified", side_effect=[error, None]) as write,
            ):
                props.return_value.GetAll.return_value = state
                props.return_value.Get.return_value = 0
                if error:
                    with self.assertRaisesRegex(RuntimeError, "write failed"):
                        w.set_auto()
                else:
                    w.set_auto()
                self.assertEqual(
                    [call.args[2:] for call in write.call_args_list],
                    [("PlatformProfileOnAc", 0), ("PlatformProfile", 2)],
                )

    def test_platform(self):
        w = self.w
        w.show_tab(2)
        self.assertTrue(w.power_page.isEnabled())
        self.assertEqual(w.limit.value(), panel.number(panel.BAT / "charge_control_end_threshold"))
        with patch("panel.verified") as write:
            w.set_auto()
            write.assert_not_called()
            w.limit.setValue(80)
            w.set_limit()
            self.assertEqual(write.call_args.args[-1], 80)
            w.set_profile(2)
            self.assertEqual(write.call_args.args[-1], 2)
            w.switches["boot_sound"].click()
            self.assertEqual(write.call_args.args[-2], "CurrentValue")
            w.show_tab(1)
            w.bright.setCurrentIndex(2)
            w.brightness()
            self.assertEqual(write.call_args.args[-1], 2)


if __name__ == "__main__":
    main()
