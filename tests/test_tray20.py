"""Exercise the Armoury tray without a desktop, an ASUS device or a real profile."""

import os
from unittest import TestCase
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon, QWidget

import instance20
import panel


class TrayTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or panel.application()

    def setUp(self):
        self.w = QWidget()
        # Match Panel's SVG fallback even if another test created a bare QApplication.
        self.w.setWindowIcon(QIcon(panel.ICON))
        self.addCleanup(self.w.close)
        self.actions = instance20.Actions(self.w)
        self.tray = instance20.PanelTray(self.w, self.actions)
        self.w.show()
        self.app.processEvents()

    def test_minimize_and_activate(self):
        self.assertFalse(self.tray.icon().isNull())
        self.assertIn("Armoury Crate", self.tray.toolTip())
        self.tray.minimize.trigger()
        self.app.processEvents()
        self.assertTrue(self.w.isMinimized())
        self.tray.activated.emit(QSystemTrayIcon.ActivationReason.Context)
        self.assertTrue(self.w.isMinimized())
        self.tray.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
        self.app.processEvents()
        self.assertFalse(self.w.isMinimized())
        self.assertTrue(self.w.isVisible())

    def test_restore_and_exit(self):
        for state in (Qt.WindowState.WindowFullScreen, Qt.WindowState.WindowMaximized):
            self.w.setWindowState(state | Qt.WindowState.WindowMinimized)
            self.tray.restore.trigger()
            self.app.processEvents()
            self.assertTrue(self.w.windowState() & state)
            self.assertFalse(self.w.isMinimized())
        self.tray.exit_action.trigger()
        self.app.processEvents()
        self.assertFalse(self.w.isVisible())

    def test_second_launch_reuses_existing_tray(self):
        with patch("instance20.QDBusConnection") as connection, patch("instance20.PanelTray") as icon:
            factory = Mock()
            bus = connection.sessionBus.return_value
            bus.isConnected.return_value = True
            bus.interface.return_value.isServiceRegistered.return_value.value.return_value = True
            for args in ([], ["--creator"], ["--fullscreen"]):
                self.assertEqual(instance20.launch(self.app, factory, args), 0)
            self.assertEqual(bus.call.call_count, 3)
            factory.assert_not_called()
            icon.assert_not_called()
