"""Qt navigation tests using live sensor reads and mocked hardware updates."""

import os
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from unittest import TestCase, main
from unittest.mock import patch

from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtGui import QFontInfo, QFontMetrics, QTextLayout
from PyQt6.QtTest import QTest

import ui20
from edition20 import Edition, QApplication, application


class EditionTests(TestCase):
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

    def tearDown(self):
        self.w.close()
        self.app.processEvents()

    def click(self, name, region="sidebar"):
        b = next(
            b for b, _, _, r in self.w.hits if r == region and b.isVisible() and b.accessibleName() == name
        )
        self.assertIs(self.w.childAt(b.geometry().center()), b)
        QTest.mouseClick(b, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_nav(self):
        for size in [(1538, 826), (1010, 610), (1920, 1010)]:
            self.w.resize(*size)
            self.app.processEvents()
            for title in (
                "Devices",
                "Aura Sync",
                "Games Library",
                "Scenario Profile",
                "Settings",
                "Home",
            ):
                self.click(title)
                self.assertEqual(self.w.page, title)
                self.assertEqual(self.w.pages.isVisible(), title in self.w.embedded)
                self.assertTrue(self.w.pages.size().height() >= self.w.pages.minimumSizeHint().height())
                self.assertFalse(self.w.grab().isNull())
            self.click("Menu")
            self.click("Aura Sync")
            self.assertTrue(self.w.aura_page.isEnabled())
            self.click("Home")
        self.assertFalse(self.w.status.isVisible())

    def test_modes(self):
        with (
            patch("panel.verified") as write,
            patch("operating.on_ac", return_value=True),
            patch("operating.current") as mode,
            patch("operating.automatic", return_value=0),
        ):
            self.w.tick()
            for t, val in [("Balanced", 0), ("Silence", 2), ("Performance", 0), ("Turbo", 1)]:
                mode.return_value = val
                self.click(t, "content")
                self.assertEqual(write.call_args.args[-1], val)
            self.click("Manual", "content")
            self.assertEqual(write.call_count, 4)
            self.assertEqual(self.w.page, "Manual")
            with patch.object(self.w.session, "apply") as apply:
                m = self.w.manual
                m.full = False
                m.auto.click()
                m.switch(1)
                self.assertTrue(m.full)
                m.save_btn.click()
                m.reset()
                m.load()
                self.assertTrue(m.full)
                apply.assert_not_called()
                m.apply_btn.click()
                apply.assert_called_once_with(None, None, True, m.ac)
        with patch("operating.on_ac", return_value=False), patch("panel.verified") as write:
            self.w.go("Home")
            self.assertFalse(self.w.modes[1].isEnabled())
            self.click("Turbo", "content")
            write.assert_not_called()

    def test_resize_fullscreen(self):
        w = self.w
        for width, height in [(1920, 1080), (1366, 768), (850, 480), (960, 850), (1733, 520), (2560, 1440)]:
            w.resize(width, height)
            self.app.processEvents()
            self.assertEqual(w.frame.width, width)
            self.assertEqual(w.frame.title + w.frame.height, height)
            self.assertEqual(w.frame.home.stacked, width == 960)
            self.assertGreaterEqual(w.frame.title, 30)
            self.assertTrue(w.rect().contains(w.modes[3].geometry()))
            self.assertIs(w.childAt(w.modes[3].geometry().center()), w.modes[3])
            self.click("Edit Mode Manual", "content")
            self.assertTrue(w.rect().contains(w.pages.geometry()))
            self.assertAlmostEqual(w.pages.width() / 1860, w.pages.height() / 980, delta=0.001)
            self.assertIs(w.manual.childAt(w.manual.apply_btn.geometry().center()), w.manual.apply_btn)
            self.click("Home")
        self.assertEqual(len(w.grips), 8)
        QTest.keyClick(w, Qt.Key.Key_F11)
        self.app.processEvents()
        self.assertTrue(w.isFullScreen())
        self.assertFalse(any(g.isVisible() for g in w.grips))
        QTest.keyClick(w, Qt.Key.Key_Escape)
        self.app.processEvents()
        self.assertFalse(w.isFullScreen())

    def test_shell_and_home_targets(self):
        w = self.w
        for width, height in [(850, 480), (910, 845), (1366, 768), (1450, 550), (1920, 1080), (2560, 1440)]:
            w.resize(width, height)
            for folded in (True, False):
                w.folded = folded
                w.go("Home")
                self.app.processEvents()
                for btn, _, page, region in w.hits:
                    if not btn.isVisible():
                        continue
                    box = btn.geometry()
                    with self.subTest(size=(width, height), folded=folded, button=btn.accessibleName()):
                        self.assertTrue(w.rect().contains(box))
                        if region == "sidebar":
                            self.assertEqual(box.left(), 0)
                            self.assertGreaterEqual(box.top(), w.frame.title)
                        if btn.accessibleName() == "Close":
                            self.assertEqual(box.right(), width - 1)
                        self.assertIs(w.childAt(box.center()), btn)
                self.assertFalse(w.grab().isNull())
                self.click("View all", "content")
                self.click("G531GD", "native")
                self.assertEqual(w.page, "System")
                self.assertTrue(w.rect().contains(w.pages.geometry()))

    def test_rog_only_for_laptop_names(self):
        def glyph_counts(face, caption):
            layout = QTextLayout(caption, face)
            layout.beginLayout()
            layout.createLine()
            layout.endLayout()
            counts = {}
            for run in layout.glyphRuns():
                family = run.rawFont().familyName()
                counts[family] = counts.get(family, 0) + len(run.glyphIndexes())
            return counts

        self.assertIn(self.w.rogfont, ("Selawik", "ROG Fonts"))
        for control in (self.w.quick_profile, self.w.creator.save_btn, self.w.creator.swatch):
            self.assertEqual(glyph_counts(control.font(), "Layer 4"), {"Selawik": 7})
        title = "ROG Strix G15"
        face = ui20.fitted_font(18, 350, title, laptop=True)
        self.assertEqual(glyph_counts(face, title), {self.w.rogfont: len(title)})
        for name in ("ROG Strix", "G531GD", "ROG Strix G531GD"):
            face = ui20.fitted_font(18, 350, name)
            self.assertEqual(glyph_counts(face, name), {self.w.rogfont: len(name)})
        for px, width, label in (
            (29, 1140, "Pencahayaan & Aura Sync"),
            (19, 225, "Sinkronkan Perangkat"),
            (9, 62, "Berbintang"),
            (9, 80, "Edit Mode Manual"),
            (17, 126, "4000 MHz"),
            (16, 120, "87 °C"),
            (16, 182, "6.5 / 15.5 GiB"),
            (15, 210, "0123456789 RPM"),
            (14, 120, "00:02.40"),
            (16, 85, "100%"),
        ):
            with self.subTest(label=label):
                face = ui20.fitted_font(px, width, label)
                self.assertEqual(QFontInfo(face).family(), ui20.TEXT_FAMILY)
                self.assertEqual(set(glyph_counts(face, label)), {"Selawik"})
                self.assertLessEqual(QFontMetrics(face).horizontalAdvance(label), width)

    def test_reopening_closed_panel_resumes_sensor_samples_and_animation(self):
        from instance20 import Actions

        w = self.w
        actions = Actions(w)
        for action in ("show", "restore"):
            self.assertTrue(w.close())
            self.assertFalse(w.timer.isActive())
            self.assertFalse(w.motion.timer.isActive())
            with patch("telemetry.cpu_usage", side_effect=[(None, (0, 0)), (64, (100, 36))]):
                actions.perform(action)
                self.assertTrue(w.timer.isActive())
                self.assertEqual(w.timer.interval(), 1000)
                self.assertEqual(w.last_cpu, (0, 0))
                w.timer.timeout.emit()
                self.assertEqual(w.motion.values["cpu_load"].text, "64%")
            with patch("telemetry.cpu_usage", return_value=(12, (200, 124))):
                w.timer.timeout.emit()
                self.assertTrue(w.motion.timer.isActive())
                self.assertEqual(w.motion.moves["cpu_load"][1].text, "12%")

    def test_home_renders_detected_hardware_in_the_existing_text_rows(self):
        w = self.w
        w.cpu_name = "AMD Ryzen 9 7945HX with Radeon Graphics"
        w.gpu_name = "NVIDIA GeForce RTX 4070 Laptop GPU"
        w.vram_mib = 8192
        with patch("ui20.tx", wraps=ui20.tx) as draw:
            self.assertFalse(w.grab().isNull())
        expected = [w.cpu_name, "NVIDIA GeForce RTX 4070 Laptop GPU · VRAM 8 GiB"]
        rows = [c for c in draw.call_args_list if len(c.args) > 4 and c.args[4] in expected]
        self.assertEqual([c.args[4] for c in rows], expected)
        self.assertLess(rows[0].args[2], rows[1].args[2])
        self.assertTrue(all(not c.kwargs.get("laptop") for c in rows))

    def test_display_name_only_on_home(self):
        w = self.w
        home = next(b for b, key, page, _ in w.hits if key == "device" and page == "Home")
        self.assertEqual(home.accessibleName(), w.laptop.label)
        self.assertEqual(w.findChild(ui20.SyncPage).device.accessibleName(), "G531GD")
        with patch.object(w.creator, "menu") as menu:
            w.creator.device_menu()
            self.assertEqual(menu.call_args.args[0][0][0], "ROG Strix G531GD")

    def test_assets_and_devices(self):
        self.assertTrue(all(not v.isNull() for v in self.w.images.values()))
        self.click("View all", "content")
        self.assertEqual(self.w.page, "Devices")
        self.assertTrue(any(b.accessibleName() == "G531GD" and b.isVisible() for b, *_ in self.w.hits))
        self.click("G531GD", "native")
        self.assertEqual(self.w.page, "System")
        for i, title in enumerate(
            ["Konfigurasi Sistem", "Memori", "Performa GPU", "Pencahayaan", "Monitor Sumber Daya"]
        ):
            view = self.w.system_view
            btn = next(b for b in view.anchors if b.accessibleName() == title and b.isVisible())
            self.assertIs(view.childAt(btn.geometry().center()), btn)
            QTest.mouseClick(btn, Qt.MouseButton.LeftButton)
            self.app.processEvents()
            self.assertEqual(view.index, i)
            self.assertEqual(view.brightness.isVisible(), i == 3)
        self.click("Feature Set")
        self.assertEqual(self.w.page, "System")
        self.click("Aura Sync")
        self.assertEqual(self.w.pages.currentIndex(), 1)
        self.assertEqual(self.w.mode.count(), 5)
        self.w.escape()
        self.assertEqual(self.w.page, "Home")


if __name__ == "__main__":
    main()
