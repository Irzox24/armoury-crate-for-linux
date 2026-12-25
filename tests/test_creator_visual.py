"""Exercise the Aura Creator canvas in isolation, without any ASUS calls."""

import os
from itertools import combinations
from types import SimpleNamespace
from unittest import TestCase

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QPushButton

import ui20
from creator import Creator
from edition20 import STYLE
from panel import application

WINDOWS = ((1920, 1020), (1366, 768), (850, 480), (900, 1400), (2560, 620))


def button(text, action, primary=False):
    widget = QPushButton(text)
    if primary:
        widget.setObjectName("primary")
    widget.clicked.connect(lambda _: action())
    return widget


class CreatorVisualTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application()

    def setUp(self):
        owner = SimpleNamespace(
            studio_art=ui20.art("studio"),
            prefs=SimpleNamespace(value=lambda key, default: default),
            button=button,
            guide=lambda: None,
        )
        self.e = Creator(owner)
        self.addCleanup(self.e.close)
        self.e.setStyleSheet(STYLE)
        self.e.show()
        self.e.inspector(True)

    def resize(self, w, h):
        # The shell reserves the first 40 reference pixels for the title bar.
        scale = min(w / 1920, h / 1020)
        self.e.resize(round(1920 * scale), round(1020 * scale) - round(40 * scale))
        self.app.processEvents()
        self.assertFalse(self.e.grab().isNull())

    def test_inspector_and_footer_fit(self):
        e = self.e
        e.drafts[e.key]["ms"] = 3000
        e.index = len(e.frames) - 1
        e.refresh()
        controls = [e.profile, e.save_btn, e.remove, e.zoom, e.rail, e.play, e.swatch]
        for size in WINDOWS:
            with self.subTest(size=size):
                self.resize(*size)
                for control in controls:
                    self.assertTrue(e.rect().contains(control.geometry()))
                    child = e.childAt(control.geometry().center())
                    self.assertTrue(child is control or control.isAncestorOf(child))
                for a, b in combinations(controls, 2):
                    self.assertFalse(a.geometry().intersects(b.geometry()))
                for control in [e.swatch, e.save_btn]:
                    text = control.text().replace("&&", "&")
                    width = control.fontMetrics().horizontalAdvance(text)
                    self.assertLessEqual(width + 4, control.width(), text)

    def test_all_tracks_fit_in_tall_editor(self):
        e = self.e
        e.profile.setCurrentText("Baru")
        for zone in reversed(range(7)):
            e.select(zone)
            e.add_layer.click()
        self.assertEqual(len(e.tracks), 7)
        for extra in (197, 60, 0, 197):
            with self.subTest(spare=extra):
                e.expand_tracks(extra)
                e.resize(960, (980 + extra) // 2)
                self.app.processEvents()
                t = e.timeline
                self.assertEqual(t.rail.isVisible(), extra < 197)
                self.assertLessEqual(t.geometry().bottom(), e.remove.y())
                self.assertTrue(e.rect().contains(e.zoom.geometry()))
                t.focus_row(6)
                self.assertEqual(t.rail.value(), 197 - extra)
                t.focus_row(0)
                QTest.mouseClick(t, Qt.MouseButton.LeftButton, pos=QPoint(61, t.height() - 4))
                self.assertEqual(e.zone, (223 + extra - 8) // 60)
                self.assertFalse(e.grab().isNull())

    def test_last_frame_and_zones_are_reachable(self):
        e = self.e
        e.frames.extend([e.colors.copy() for _ in range(64 - len(e.frames))])
        # Sample points on the laptop illustration, in reference pixels.
        zones = [(523, 390), (413, 423), (413, 575), (505, 588), (680, 588), (811, 574), (811, 392)]
        for size in WINDOWS:
            with self.subTest(size=size):
                self.resize(*size)
                e.index = 0
                t = e.timeline
                point = QPoint(t.rail.x() - 3, round(25 * t.height() / t.design_height))
                self.assertIs(e.childAt(t.pos() + point), t)
                QTest.mouseClick(t, Qt.MouseButton.LeftButton, pos=point)
                self.assertEqual(e.index, 63)
                for zone, (x, y) in enumerate(zones):
                    point = QPoint(
                        round((x - 326) * e.board.width() / 1268),
                        round((y - 116) * e.board.height() / 588),
                    )
                    self.assertIs(e.childAt(e.board.pos() + point), e.board)
                    QTest.mouseClick(e.board, Qt.MouseButton.LeftButton, pos=point)
                    self.assertEqual(e.zone, zone)
