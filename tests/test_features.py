"""Exercise the Edition workflow in a private config file without launching programs."""

import os
import tempfile
from unittest import TestCase, main
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtGui import QContextMenuEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from edition20 import Edition, application
from features import ACCENTS, EFFECTS


class FeatureTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or application()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        cfg = QSettings(directory.name + "/settings.ini", QSettings.Format.IniFormat)
        stub = patch("edition20.settings", return_value=cfg)
        stub.start()
        self.addCleanup(stub.stop)
        self.w = Edition()
        self.w.show()
        self.app.processEvents()
        self.addCleanup(self.w.close)

    def test_theme_and_start(self):
        w = self.w
        w.go("Settings")
        for theme in ACCENTS:
            w.apply_theme(theme)
            self.assertTrue(not w.grab().isNull())
            self.assertEqual(w.theme, theme)
        w.landing.setCurrentText("Games Library")
        w.set_landing()
        other = Edition()
        self.addCleanup(other.close)
        self.assertEqual(other.page, "Games Library")
        self.assertEqual(other.theme, "ROG Light")

    def test_effect_selection_does_not_apply_or_open_an_extra_panel(self):
        w = self.w
        w.resize(1366, 768)
        w.go("Aura Sync")
        with patch("panel.verified") as write, patch("aura.synchronize"):
            for b in w.effect_buttons:
                b.click()
                self.app.processEvents()
                self.assertEqual(w.effect_name.text(), EFFECTS[b.key])
                self.assertGreaterEqual(b.height(), 105)
                self.assertTrue(w.effect_view.basic.isVisible())
                self.assertFalse(w.effect_view.notice.isVisible())
            self.assertEqual(write.call_count, len(w.effect_buttons))

    def test_missing_effect_keeps_creator_selection(self):
        w = self.w
        w.go("Aura Sync")
        w.quick_profile.setCurrentIndex(0)
        w.effect_view.choose_profile()
        b = w.tiles_aura[-1]
        self.assertEqual(b.key, 16)
        self.assertEqual(b.cursor().shape(), Qt.CursorShape.ForbiddenCursor)
        self.assertIn("Fitur belum dikembangkan", b.toolTip())
        self.assertIn("Fitur belum dikembangkan", b.accessibleDescription())
        self.assertIn("setiap model ROG", b.accessibleDescription())
        with patch("ui20.show_unavailable") as hint, patch.object(w.engine, "stop") as stop:
            QTest.mouseClick(b, Qt.MouseButton.LeftButton)
            QTest.keyClick(b, Qt.Key.Key_Space)
            event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, b.rect().center())
            self.app.sendEvent(b, event)
            self.assertFalse(b.isEnabled())
            self.assertEqual(hint.call_count, 1)
            hint.assert_called_with(b)
            stop.assert_not_called()
        self.assertEqual(w.quick_profile.currentIndex(), 0)
        self.assertTrue(w.effect_view.advanced)
        self.assertIsNone(w.effect_view.read_only)
        self.assertFalse(w.effect_view.notice.isVisible())

    def test_audit_read_only_panels(self):
        w = self.w
        w.go("Aura Sync")
        key = w.mode.currentData()
        with patch("panel.verified") as write, patch("aura.synchronize") as sync:
            for b in w.tiles_aura[5:]:
                if b.software:
                    continue
                b.show_reference(b.key)
                self.app.processEvents()
                self.assertEqual(w.effect_view.read_only, b.key)
                self.assertTrue(w.effect_view.notice.isVisible())
                self.assertFalse(hasattr(w, "apply_fx"))
                self.assertFalse(w.colors[0].isVisible())
                self.assertEqual(w.mode.currentData(), key)
                self.assertIn("hanya baca", w.windowTitle())
            next(b for b in w.effect_buttons if b.key == key).reveal()
            self.assertIsNone(w.effect_view.read_only)
            self.assertFalse(hasattr(w, "apply_fx"))
            next(b for b in w.effect_buttons if b.key != key).reveal()
            self.assertFalse(hasattr(w, "apply_fx"))
            write.assert_not_called()
            sync.assert_not_called()

    def test_profile_picker(self):
        w = self.w
        w.go("Scenario Profile")
        lib = w.library
        editor = lib.editor
        self.assertTrue(lib.app_list.isHidden())
        lib.app_list.setCurrentIndex(0)
        key = lib.app_list.currentData()
        lib.title.setText("Kerja")
        lib.save()
        lib.app_list.setCurrentIndex(-1)
        editor.picker(True)
        self.app.processEvents()
        b = editor.dialog.buttons[0]
        self.assertEqual(b.accessibleName(), "Kerja")
        self.assertTrue(b.isVisible())
        b.click()
        self.assertFalse(editor.dialog.isVisible())
        self.assertEqual(lib.app_list.currentData(), key)
        self.assertEqual(lib.title.text(), "Kerja")
        editor.picker(True)
        w.escape()
        self.assertFalse(editor.dialog.isVisible())
        self.assertEqual(w.page, "Scenario Profile")

    def test_device_views_without_writes(self):
        w = self.w
        with patch("panel.verified") as write, patch("aura.synchronize") as sync:
            w.system_page(3)
            view = w.system_view
            self.assertTrue(view.brightness.isVisible())
            w.go("Zone")
            w.zone_view.switch(1)
            w.escape()
            self.assertEqual(view.index, 3)
            view.switch(4)
            for _ in range(65):
                view.sample()
            self.assertTrue(all(len(values) == 60 for values in view.series))
            view.select_line(3)
            self.assertIn(3, view.enabled_lines)
            self.assertFalse(view.grab().isNull())
            w.go("Manual")
            self.assertFalse(w.system_timer.isActive())
            w.manual.switch(1)
            self.assertNotIn("hanya baca", w.windowTitle())
            self.assertFalse(w.session.running)
            self.assertTrue(w.manual.auto.isVisible())
            write.assert_not_called()
            sync.assert_not_called()

    def test_game_filter(self):
        w = self.w
        w.go("Games Library")
        lib = w.library
        self.assertTrue(lib.view.gate.isVisible())
        lib.view.gate.click()
        self.assertFalse(lib.view.gate.isVisible())
        lib.category.setCurrentIndex(lib.category.findData("all"))
        lib.query.setText("zz-nonexistent-rog-zz")
        self.assertFalse(lib.play_button.isEnabled())
        lib.query.clear()
        self.assertGreater(lib.grid.count(), 0)
        lib.edit_selected()
        self.assertEqual(w.page, "Scenario Profile")
        self.assertEqual(lib.selected(), lib.app_list.currentData())

    def test_unverified_game_and_profile_controls_do_not_navigate_or_reset(self):
        w = self.w
        lib = w.library

        def check_disabled(page, names):
            for name in names:
                b = next(b for b in page.anchors if b.accessibleName() == name)
                self.assertIs(page.childAt(b.geometry().center()), b)
                self.assertFalse(b.isEnabled())
                self.assertIn("Fitur belum dikembangkan", b.toolTip())
                QTest.mouseClick(b, Qt.MouseButton.LeftButton)
                self.assertIs(w.pages.currentWidget(), page)

        w.go("Games Library")
        lib.view.gate.click()
        self.app.processEvents()
        with patch.object(lib, "refresh") as refresh:
            check_disabled(lib.view, ["Tampilan daftar game", "Opsi perpustakaan game"])
            refresh.assert_not_called()
        w.go("Scenario Profile")
        lib.app_list.setCurrentIndex(0)
        lib.title.setText("Tersimpan")
        lib.save()
        self.assertTrue(lib.remove_button.isHidden())
        lib.title.setText("Draf")
        self.app.processEvents()
        with patch.object(w.engine, "stop") as stop:
            check_disabled(lib.editor, ["Opsi profil", "Edit konfigurasi", "Reset konfigurasi"])
            stop.assert_not_called()
        self.assertEqual(lib.title.text(), "Draf")
        self.assertEqual(lib.recipes[lib.app_list.currentData()]["name"], "Tersimpan")

    def test_profile_saved_and_applied(self):
        w = self.w
        w.go("Scenario Profile")
        lib = w.library
        self.assertIsNone(lib.app_list.currentData())
        self.assertFalse(lib.editor.save_btn.isEnabled())
        lib.app_list.setCurrentIndex(0)
        key = lib.app_list.currentData()
        lib.title.setText("Gaming")
        lib.ac.setCurrentIndex(lib.ac.findData(1))
        lib.dc.setCurrentIndex(lib.dc.findData(2))
        lib.fx.setCurrentIndex(lib.fx.findData(3))
        with patch.object(w, "choose") as choose, patch.object(w, "apply_effect") as effect:
            lib.save()
            choose.assert_not_called()
            effect.assert_not_called()
            self.assertEqual(lib.load_map("profiles")[key]["name"], "Gaming")
            with patch("features.read", return_value="1"):
                lib.apply(key)
            choose.assert_called_once_with(1)
            self.assertEqual(w.mode.currentData(), 3)
            effect.assert_called_once()
            with patch("features.read", return_value="0"):
                lib.apply(key)
            choose.assert_called_with(2)
        w.go("Games Library")
        lib.view.gate.click()
        lib.category.setCurrentIndex(1)
        self.assertEqual(lib.selected(), key)
        app = Mock()
        app.get_display_name.return_value = "Demo"
        with (
            patch.dict(lib.apps, {key: app}),
            patch.object(lib, "apply") as apply,
            patch.object(lib, "populate"),
        ):
            lib.play()
            apply.assert_called_once_with(key)
            app.launch.assert_called_once_with([], None)

    def test_removed_routes_do_not_override_navigation_or_login(self):
        w = self.w
        w.go("Devices")
        for key in ("Feature Set", "Light Bar", "Display Settings", "Account", "Content Platform"):
            self.assertEqual(w.landing.findText(key), -1)
            w.go(key)
            self.assertEqual(w.page, "Devices")
        w.prefs.setValue("landing", "Feature Set")
        other = Edition()
        self.addCleanup(other.close)
        self.assertEqual(other.page, "Home")


if __name__ == "__main__":
    main()
