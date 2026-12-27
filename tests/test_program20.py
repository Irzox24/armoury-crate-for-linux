"""Test true profile colors, smooth transitions and the opt-in playback monitor."""

import json
import os
import tempfile
from copy import deepcopy
from itertools import pairwise
from unittest import TestCase
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtWidgets import QApplication

import layers20
import login20
import program20
from edition20 import Edition, application
from live_aura import Pattern, from_hex, zoned


def profile():
    return {"source": "yt", "frames": deepcopy(program20.reference()[1]), "tracks": [], "ms": 600}


class Colors(TestCase):
    def test_sampled_fade_and_yt_edits_round_identically_at_the_loop_seam(self):
        first, last = "#0001ff", "#ff0280"
        sampled = {"source": "1", "frames": [[first] * 7, [last] * 7]}
        edited = profile()
        program20.keep_source(edited)
        edited["frames"][0][0] = first
        edited["frames"][-1][0] = last
        for fraction, expected in ((0.25, "#d70294"), (0.5, "#8002c0"), (1, first)):
            with self.subTest(fraction=fraction):
                for project in (sampled, edited):
                    pos = len(project["frames"]) - 1 + fraction
                    self.assertEqual(layers20.render(project, pos)[0], expected)

    def test_original_program_and_smooth_playback(self):
        data = profile()
        self.assertEqual(
            {x["id"] for x in program20.program()},
            {"Music0", "Music1", "Static5", "Music6", "Music7", "Star8", "Star9"},
        )
        self.assertEqual(program20.yt(0)[0], "#ff00ff")
        pat = Pattern("creator", data)
        frames = [pat.render(i / 40) for i in range(401)]
        self.assertTrue(all(f[0] == (255, 0, 255) for f in frames))
        raw = [zoned(f) for f in frames]
        self.assertGreater(len(set(raw)), 360)
        self.assertLess(max(abs(x - y) for a, b in pairwise(raw) for x, y in zip(a, b)), 10)
        self.assertEqual(frames[48], list(map(from_hex, layers20.render(data, 2))))
        a = program20.yt(2, (0, 0))
        b = program20.yt(2, (1, 1))
        self.assertTrue(all(x != y for x, y in zip(a[1:], b[1:])))
        self.assertEqual(b[3], b[4])
        self.assertNotEqual(program20.yt(2, (1, 0))[3], program20.yt(2, (0, 1))[3])

    def test_migrate_masks_and_overrides(self):
        a = profile()
        a["frames"] = deepcopy(program20.reference()[0])
        self.assertEqual(program20.upgrade(a), profile())
        a["frames"][0][0] = "#abcdef"
        self.assertEqual(layers20.render(program20.upgrade(a), 0)[0], "#abcdef")
        self.assertFalse(program20.is_yt(a))
        b = profile()
        row = layers20.new_track("L", [1, 6])
        row["clips"].append(layers20.block("Statis", 0, 16, "#ff0a30"))
        b["tracks"] = [row]
        self.assertEqual(layers20.render(b, 0.25, (1, 1))[1::5], ["#ff0a30"] * 2)

    def test_live_preview_and_meter_scope(self):
        self.app = app = QApplication.instance() or application()
        path = self.enterContext(tempfile.TemporaryDirectory())
        prefs = QSettings(path + "/test.ini", QSettings.Format.IniFormat)
        self.enterContext(patch("edition20.settings", return_value=prefs))
        out = self.enterContext(patch("live_aura.Output")).return_value.start.return_value
        meter = self.enterContext(patch("monitor20.OutputMeter"))
        out.level = 3
        out.send.side_effect = lambda colors, multi: [colors[0]] + [(0, 0, 0)] * 6
        w = Edition()
        self.addCleanup(w.close)
        w.show()
        w.open_creator()
        app.processEvents()
        data = profile()
        login20.start_profile(w, "yt", data)
        meter.assert_not_called()
        self.assertEqual(w.engine.timer.interval(), 25)
        self.assertEqual(w.engine.timer.timerType(), Qt.TimerType.PreciseTimer)
        e = w.creator
        self.assertTrue(e.playing())
        self.assertEqual(e.output_colors(), ["#ff00ff"] + ["#000000"] * 6)
        e.audio_yt(True)
        meter.return_value.start.assert_called_once()
        meter.return_value.levels.return_value = (0.8, 0.3)
        out.send.side_effect = lambda colors, multi: colors
        w.engine.started -= 2
        w.engine.tick()
        self.assertEqual(list(map(from_hex, e.output_colors())), out.send.call_args.args[0])
        e.audio_yt(False)
        meter.return_value.stop.assert_called_once()
        e.audio_yt(True)
        login20.remember(w, "yt", data)
        self.assertNotIn("ytOutput", json.dumps(login20.snapshot(prefs)))
        login20.start_profile(w, "copy", data)
        self.assertIsNone(w.engine.creator_meter)
        self.assertEqual(meter.return_value.stop.call_count, 2)

    def test_keyboard_adjustment_and_cancel(self):
        from PyQt6.QtGui import QColor

        self.app = QApplication.instance() or application()
        path = self.enterContext(tempfile.TemporaryDirectory())
        prefs = QSettings(path + "/test.ini", QSettings.Format.IniFormat)
        self.enterContext(patch("edition20.settings", return_value=prefs))
        out = self.enterContext(patch("live_aura.Output")).return_value.start.return_value
        out.send.side_effect = lambda colors, multi: colors
        w = Edition()
        self.addCleanup(w.close)
        w.show()
        w.open_creator()
        self.app.processEvents()
        e = w.creator
        data = profile()
        login20.start_profile(w, "yt", data)
        old = w.engine.pattern.render(0)
        with patch("creator.QColorDialog") as dialog:
            picker = dialog.return_value
            picker.exec.return_value = 1
            picker.currentColor.return_value = QColor("#6000ff")
            e.keyboard_yt()
            picker.exec.return_value = 0
            e.keyboard_yt()
        frame = w.engine.pattern.render(0)
        self.assertEqual(frame[0], (96, 0, 255))
        self.assertEqual(frame[1:], old[1:])
        self.assertEqual(data, profile())
        login20.start_profile(w, "yt", data)
        self.assertEqual(w.engine.colors, frame)
        self.assertEqual(e.output_colors()[0], "#6000ff")
        login20.start_profile(w, "copy", data)
        self.assertEqual(w.engine.colors, old)
        login20.start_profile(w, "yt", data)
        e.keyboard_yt(reset=True)
        self.assertEqual(w.engine.pattern.render(0), old)
        self.assertFalse(prefs.contains(program20.KEYBOARD_PREF))
