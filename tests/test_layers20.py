"""G531GD Creator interactions in a private Qt session, no physical output."""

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
import layers20
import login20
from edition20 import Edition, application
from live_aura import Pattern, from_hex

LEFT = Qt.MouseButton.LeftButton
CTRL = Qt.KeyboardModifier.ControlModifier


class TimelineTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application()

    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        cfg = QSettings(root + "/test.ini", QSettings.Format.IniFormat)
        self.enterContext(patch("edition20.settings", return_value=cfg))
        self.output = self.enterContext(patch("live_aura.Output")).return_value.start.return_value
        self.output.level = 3
        self.w = Edition()
        self.addCleanup(self.w.close)
        self.w.resize(1920, 1020)
        self.w.show()
        self.w.open_creator()
        self.e = e = self.w.creator
        e.profile.setCurrentText("Baru")
        self.t = e.timeline
        self.app.processEvents()

    def board(self, x, y):
        b = self.e.board
        return QPoint(round((x - 326) * b.width() / 1268), round((y - 116) * b.height() / 588))

    def point(self, slot, row=0):
        t = self.t
        return QPoint(
            round((326 + slot * t.track_width() / len(self.e.frames)) * t.width() / 1920),
            round((77 + row * 60) * t.height() / t.design_height),
        )

    def drag(self, widget, a, b):
        QTest.mousePress(widget, LEFT, pos=a)
        QTest.mouseMove(widget, b)
        QTest.mouseRelease(widget, LEFT, pos=b)
        self.app.processEvents()

    def test_drag_select_block_move_trim_copy(self):
        e, t = self.e, self.t
        self.drag(e.board, self.board(401, 558), self.board(825, 607))
        self.assertEqual(e.selection, set(range(1, 7)))
        QTest.mouseClick(e.board, LEFT, CTRL, pos=self.board(503, 428))
        self.assertEqual(e.selection, set(range(7)))
        QTest.mouseClick(e.board, LEFT, CTRL, pos=self.board(503, 428))
        e.add_layer.click()
        self.assertEqual(e.tracks[0]["zones"], [1, 2, 3, 4, 5, 6])
        b = e.effect_buttons[3]
        self.drag(b, b.rect().center(), b.mapFromGlobal(t.mapToGlobal(self.point(1.3))))
        self.assertEqual(t.current()["fx"], "Pelangi")
        self.assertEqual(t.current()["start"], 1)
        self.assertEqual(len(set(e.output_colors()[1:])), 6)
        self.assertTrue(e.block_speed.isVisible())
        self.drag(t, self.point(7), self.point(5))
        self.assertEqual(t.current()["end"], 5)
        self.drag(t, self.point(3), self.point(4))
        self.assertEqual((t.current()["start"], t.current()["end"]), (2, 6))
        QTest.keyClick(t, Qt.Key.Key_C, CTRL)
        QTest.keyClick(t, Qt.Key.Key_V, CTRL)
        self.assertEqual(t.current()["start"], 6)
        self.assertEqual(len(e.tracks[0]["clips"]), 2)
        QTest.keyClick(t, Qt.Key.Key_Delete)
        self.assertEqual(len(e.tracks[0]["clips"]), 1)
        e.undo_btn.click()
        self.assertEqual(len(e.tracks[0]["clips"]), 2)
        e.redo_btn.click()
        self.assertEqual(len(e.tracks[0]["clips"]), 1)
        self.assertTrue(creator.valid(e.drafts[e.key]))
        self.output.send.assert_not_called()

    def test_preview_matches_output_and_layer_priority(self):
        e, t = self.e, self.t
        t.add_layer()
        t.insert("Statis", 0, 0)
        e.edit_block("color", "#233355")
        t.add_layer()
        t.insert("Komet", 0, 0)
        e.edit_block("color", "#11ffcc")
        self.assertEqual(e.output_colors()[0], "#11ffcc")
        QTest.mouseClick(t, LEFT, pos=QPoint(25, 71))
        self.assertEqual(e.output_colors()[0], "#233355")
        self.assertEqual(e.output_colors()[1:], e.colors[1:])
        saved = deepcopy(e.drafts[e.key])
        self.assertTrue(creator.valid(saved))
        for i in range(len(e.frames)):
            pos = i * saved["ms"] / 1000
            self.assertEqual(
                Pattern("creator", saved).render(pos), list(map(from_hex, layers20.render(saved, i)))
            )
        with patch("creator.QInputDialog.getText", return_value=("Lampu", True)):
            e.save()
        self.assertEqual(saved, e.drafts["Lampu"])
        with patch("creator.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes):
            e.apply_live()
        self.assertEqual(login20.snapshot(self.w.prefs)["name"], "Lampu")
        self.assertEqual(login20.snapshot(self.w.prefs)["project"], saved)
        self.output.send.assert_called()
        e.profile.setCurrentText("POLICE")
        self.assertEqual(login20.snapshot(self.w.prefs)["name"], "Lampu")
        self.w.stop_lighting()
        self.assertIsNone(login20.snapshot(self.w.prefs))

    def test_login_non_destructive(self):
        w, e = self.w, self.e
        e.profile.setCurrentText("yt")
        t = self.t
        t.add_layer()
        t.insert("Bintang", 0, 0)
        snapshot = deepcopy(e.drafts["yt"])
        login20.remember(w, "yt", snapshot)
        e.profile.setCurrentText("POLICE")
        login20.restore(w)
        with (
            patch(
                "login20.aura.controller",
                return_value=(None, {"Brightness": 3, "LedPower": ([(1, True, True, False, True)],)}),
            ),
            patch("lighting20.frame_mask", return_value=(True, True)),
        ):
            w._login_restore.attempt()
        self.assertEqual(w.engine.key, "creator")
        self.assertEqual(e.profile.currentText(), "yt")
        self.assertEqual(e.drafts["yt"], snapshot)
        self.assertNotIn("tracks", e.original["yt"])
        self.output.send.assert_called_once()
        w.close()
        self.assertEqual(login20.snapshot(w.prefs)["project"], snapshot)

    def test_local_import_export_and_reposition(self):
        e = self.e
        t = self.t
        t.add_layer()
        t.insert("Pelangi", 0, 0)
        data = deepcopy(e.drafts[e.key])
        with tempfile.TemporaryDirectory() as folder:
            path = folder + "/Sore.json"
            with patch("creator.QFileDialog.getSaveFileName", return_value=(path, "")):
                e.export_local()
            with (
                patch("creator.QFileDialog.getOpenFileName", return_value=(path, "")),
                patch("creator.QInputDialog.getText", return_value=("Sore", True)),
            ):
                e.import_local()
            self.assertEqual(e.key, "Sore")
            self.assertEqual(data, e.drafts[e.key])
            self.assertEqual(self.w.quick_profile.currentText(), "Sore")
        e.arrange_device()
        self.drag(e.board, self.board(520, 400), self.board(820, 440))
        e.arrange_device()
        self.assertEqual(e.board.hit(self.board(820, 440)), 0)
        self.assertIsNone(e.board.hit(self.board(520, 400)))
        self.output.send.assert_not_called()

    def test_slider_and_numeric_time(self):
        e, t = self.e, self.t
        t.add_layer()
        t.insert("Bernapas", 0, 0)
        for size in ((850, 480), (1366, 768), (1920, 1080)):
            self.w.resize(*size)
            self.app.processEvents()
            for c in e.clip_controls:
                if c.isVisible():
                    self.assertTrue(e.rect().contains(c.geometry()))
                    child = e.childAt(c.geometry().center())
                    self.assertTrue(child is c or c.isAncestorOf(child))
            sp = e.block_speed
            QTest.mouseClick(sp, LEFT, pos=QPoint(sp.width() - 1, 1))
            self.assertEqual(t.current()["speed"], 5)
            QTest.keyClick(sp, Qt.Key.Key_Left)
            self.assertEqual(t.current()["speed"], 4)
        e.block_fields[0].setValue(1200)
        self.assertEqual(t.current()["start"], 2)
        e.block_fields[1].setValue(4800)
        self.assertEqual(t.current()["end"], 8)
        saved = deepcopy(e.drafts[e.key])
        for field, value in (("end", 9999), ("start", -1), ("color", "x"), ("speed", 0), ("fx", "?")):
            bad = deepcopy(saved)
            bad["tracks"][0]["clips"][0][field] = value
            self.assertFalse(creator.valid(bad))
