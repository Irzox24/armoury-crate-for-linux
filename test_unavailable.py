"""Exercise inactive controls with a private Qt window and no changes to the laptop."""

import os
import tempfile
from unittest import TestCase, main
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtGui import QHelpEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QTextBrowser

import ui20
from edition20 import ID, Edition, application


class UnavailableTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application()

    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        config = QSettings(temp + "/settings.ini", QSettings.Format.IniFormat)
        self.enterContext(patch("edition20.settings", return_value=config))
        self.guards = [
            self.enterContext(patch(target))
            for target in (
                "PyQt6.QtCore.QProcess.startDetached",
                "edition20.QDesktopServices.openUrl",
                "panel.verified",
                "lighting20.change",
                "operating.ManualSession.apply",
            )
        ]
        self.w = Edition()
        self.w.show()
        self.app.processEvents()
        self.addCleanup(self.w.close)

    def tearDown(self):
        for guard in self.guards:
            guard.assert_not_called()

    def target(self, name, region="sidebar"):
        b = next(b for b, _, _, r in self.w.hits if b.accessibleName() == name and region == r)
        self.assertTrue(b.isVisible())
        self.assertIs(self.w.childAt(b.geometry().center()), b)
        return b

    def explain(self, b):
        w = self.w
        before = (w.page, w.pages.currentWidget(), w.status.text(), w.windowTitle())
        self.assertEqual(b.cursor().shape(), Qt.CursorShape.ForbiddenCursor)
        self.assertIn("Fitur belum dikembangkan", b.accessibleDescription())
        self.assertIn(ID.get(b.accessibleName(), b.accessibleName()), b.toolTip())
        self.assertNotIn("↗", b.toolTip())
        self.assertFalse(b.isEnabled())
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        point = b.rect().center()
        self.app.sendEvent(b, QHelpEvent(QHelpEvent.Type.ToolTip, point, b.mapToGlobal(point)))
        self.app.processEvents()
        self.assertEqual(before, (w.page, w.pages.currentWidget(), w.status.text(), w.windowTitle()))
        self.assertTrue(w.unavailable_hint.isVisible())
        self.assertEqual(w.unavailable_hint.text(), b.toolTip())
        self.assertIn("Fitur belum dikembangkan", w.unavailable_hint.text())
        self.assertTrue(w.rect().contains(w.unavailable_hint.geometry()))
        self.assertTrue(w.unavailable_hint.timer.isActive())

    def test_grey_menu_preserves_manual_edits(self):
        w = self.w
        w.go("Manual")
        m = w.manual
        m.slot.setCurrentIndex(2)
        m.full = True
        m.switch(1)
        w.status.setText("Mode Manual aktif.")
        keys = w.prefs.allKeys()
        with patch.object(w.session, "stop") as end, patch.object(w.engine, "stop") as stop:
            for width, height in [(850, 480), (1473, 912), (1920, 1080)]:
                w.resize(width, height)
                for folded in [False, True]:
                    w.folded = folded
                    w.arrange()
                    self.app.processEvents()
                    for name in [
                        "Display Settings",
                        "Feature Set",
                        "Macro",
                        "Wallpaper",
                        "Account",
                        "Content Platform",
                        "Offers",
                    ]:
                        with self.subTest(name=name, width=width, folded=folded):
                            self.explain(self.target(name))
                            self.assertEqual(
                                (m.index, m.slot.currentIndex(), m.full),
                                (1, 2, True),
                            )
            end.assert_not_called()
            stop.assert_not_called()
        self.assertEqual(w.prefs.allKeys(), keys)
        self.target("Devices").click()
        self.assertEqual(w.page, "Devices")
        self.assertFalse(w.unavailable_hint.isVisible())

    def test_home_header_and_keyboard(self):
        w = self.w
        for light in (False, True):
            w.apply_theme("ROG Light" if light else "ROG 20th", save=False)
            for name in ("System Info", "Audio Settings", "Perangkat seluler"):
                self.explain(self.target(name, "header"))
            b = self.target("Display Settings")
            w.hide_unavailable()
            point = b.rect().center()
            self.app.sendEvent(b, QHelpEvent(QHelpEvent.Type.ToolTip, point, b.mapToGlobal(point)))
            self.assertTrue(w.unavailable_hint.isVisible())
            self.assertIn("Pengaturan Tampilan", w.unavailable_hint.text())
            w.hide_unavailable()
            QTest.keyClick(b, Qt.Key.Key_Space)
            self.assertFalse(w.unavailable_hint.isVisible())
            self.assertEqual(w.page, "Home")
        self.target("Devices").click()
        self.assertEqual(w.page, "Devices")
        self.assertFalse(w.unavailable_hint.isVisible())

    def test_embedded_settings_device_and_aura(self):
        w = self.w
        w.go("Settings")

        def button(view, title):
            return next(b for b in view.anchors if b.isVisible() and b.accessibleName() == title)

        self.explain(button(w.appearance, "Pusat Pembaruan"))
        self.assertEqual(w.appearance.index, 0)
        button(w.appearance, "Tentang").click()
        self.assertEqual(w.appearance.index, 2)
        self.assertIn(ui20.VERSION, dict(w.appearance.about)["Versi aplikasi"])
        self.assertFalse(w.appearance.landing.isVisible())
        self.assertFalse(w.appearance.rail.isVisible())
        w.system_page(0)
        self.explain(button(w.system_view, "Tombol Win"))
        w.go("Aura Sync")
        w.section(0)
        self.explain(self.target("Pencahayaan Aura AI", "native"))
        self.assertEqual(w.aura_page.currentIndex(), 0)
        sync = w.aura_page.currentWidget()
        self.explain(button(sync, "Wallpaper Aura"))
        sync.set_scroll(True)
        self.explain(sync.hue)
        w.open_creator()
        self.explain(button(w.creator, "Komponen PC"))
        button(w.creator, "Panduan Aura Creator").click()
        self.app.processEvents()
        dialog = w.findChild(QDialog)
        self.assertTrue(dialog.isVisible())
        text = dialog.findChild(QTextBrowser)
        self.assertIn("Atur sbg layer", text.toPlainText())
        self.assertNotIn("Pengujian dan pemulihan", text.toPlainText())
        self.assertFalse(text.openLinks())
        self.assertGreater(text.verticalScrollBar().maximum(), 0)
        dialog.close()
        self.assertTrue(w.in_studio())


if __name__ == "__main__":
    main()
