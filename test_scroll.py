"""Exercise wheel, touchpad, keyboard and drag at different scale factors."""

import os
import tempfile
from unittest import TestCase
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QPoint, QPointF, QSettings, Qt
from PyQt6.QtGui import QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from edition20 import Edition, application


class ScrollTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application()

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.enterContext(
            patch(
                "edition20.settings",
                return_value=QSettings(d.name + "/settings.ini", QSettings.Format.IniFormat),
            )
        )
        self.w = Edition()
        self.addCleanup(self.w.close)
        self.w.show()
        self.app.processEvents()

    def wheel(self, target, dy, trackpad=False):
        local = target.rect().center()
        event = QWheelEvent(
            QPointF(local),
            QPointF(target.mapToGlobal(local)),
            QPoint(0, dy if trackpad else 0),
            QPoint(0, dy if not trackpad else 0),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.ScrollUpdate,
            False,
        )
        self.app.sendEvent(target, event)
        self.app.processEvents()

    def exercise(self, surface):
        self.app.processEvents()
        b = surface.rail
        self.assertTrue(b.isVisible(), b.accessibleName())
        self.assertIs(self.w.childAt(b.mapTo(self.w, b.rect().center())), b, b.accessibleName())
        b.setValue(0)
        self.wheel(surface, -8, True)
        self.assertEqual(b.value(), 8, b.accessibleName())
        self.wheel(surface, -120)
        self.assertGreater(b.value(), 8)
        QTest.keyClick(b, Qt.Key.Key_Home)
        self.assertEqual(b.value(), 0)
        before = surface.grab().toImage()
        start = QPoint(b.width() // 2, 6)
        end = QPoint(b.width() // 2, b.height() - 2)
        QTest.mousePress(b, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(b, end)
        QTest.mouseRelease(b, Qt.MouseButton.LeftButton, pos=end)
        self.app.processEvents()
        self.assertEqual(b.value(), b.maximum())
        self.assertNotEqual(before, surface.grab().toImage())
        self.wheel(b, 120)
        self.assertLess(b.value(), b.maximum())
        b.setValue(0)

    def test_scrollbars(self):
        w = self.w
        for size in [(1920, 1020), (1010, 530)]:
            w.resize(*size)
            w.go("Aura Sync")
            self.exercise(w.effect_view)
            w.tiles_aura[8].reveal()
            self.exercise(w.effect_view.live)
            w.section(0)
            self.exercise(w.aura_page.widget(0))
            w.section(2)
            self.exercise(w.creator.timeline)
            self.exercise(w.creator)
            w.system_page(4)
            self.exercise(w.system_view)
            w.go("Zone")
            self.exercise(w.zone_view)
            w.folded = False
            w.go("Settings")
            self.exercise(w.appearance)
            w.go("Scenario Profile")
            self.exercise(w.library.editor)
            w.go("Account", reference=True)
            self.exercise(w.special["Account"])
            w.folded = True

    def test_tall_views_reveal_offscreen_controls(self):
        w = self.w
        w.resize(910, 1050)
        for page, section in [("Settings", None), ("Zone", None), ("Aura Sync", 0), ("Aura Sync", 1)]:
            w.go(page)
            view = w.special.get(page)
            if section is not None:
                w.section(section)
                view = w.aura_page.currentWidget()
            self.app.processEvents()
            self.assertEqual(view.rail.maximum(), 0)
            self.assertTrue(view.rail.isHidden())
            self.assertTrue(all(not b.isVisible() or b.mask().isEmpty() for b in view.scroll_items))
            w.resize(1920, 1020)
            self.app.processEvents()
            self.assertTrue(view.rail.isVisible())
            self.exercise(view)
            w.resize(910, 1050)

    def test_wheel_over_fully_visible_lighting_settings(self):
        w = self.w
        w.resize(910, 1050)
        w.go("Zone")
        self.app.processEvents()
        self.assertTrue(w.zone_view.rail.isHidden())
        menu = w.zone_view.menus["timeout"]
        initial = menu.currentIndex()
        with patch("lighting20.change") as change:
            self.wheel(menu, -120)
            self.wheel(menu, 120)
            change.assert_not_called()
            self.assertEqual(menu.currentIndex(), initial)

    def test_widgets_scroll_with_labels(self):
        w = self.w
        w.resize(1920, 1020)
        w.go("Aura Sync")
        w.tiles_aura[8].reveal()
        self.app.processEvents()
        panel = w.effect_view.live
        pos = panel.y()
        self.wheel(w.effect_view, -120)
        self.assertLess(panel.y(), pos)
        w.go("Scenario Profile")
        self.app.processEvents()
        lib = w.library
        initial = lib.ac.currentIndex()
        y = lib.ac.y()
        self.wheel(lib.ac, -120)
        self.assertEqual(lib.ac.currentIndex(), initial)
        self.assertLess(lib.ac.y(), y)
        w.go("Settings")
        self.app.processEvents()
        view = w.appearance
        view.rail.setValue(602)
        self.app.processEvents()
        b = next(b for b, name, x, y in view.choices if name == "System")
        self.assertIs(view.childAt(b.geometry().center()), b)
        self.assertTrue(not view.landing.mask().contains(view.landing.rect().center()))
        w.go("Zone")
        self.app.processEvents()
        view = w.zone_view
        view.rail.setValue(115)
        before = view.values.copy()
        with patch(
            "lighting20.change", side_effect=lambda k, v: {**view.values, k: v, "brightness": 3}
        ) as action:
            for key in ("battery_bar", "ac_bar"):
                b = view.controls[key]
                self.assertIs(view.childAt(b.geometry().center()), b)
                QTest.mouseClick(b, Qt.MouseButton.LeftButton)
                action.assert_called_with(key, not before[key])
                if key == "battery_bar":
                    self.assertEqual(view.values["ac_bar"], before["ac_bar"])
            self.assertEqual(action.call_count, 2)
