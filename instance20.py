"""KDE shortcuts can address the existing window, even when minimized."""

from PyQt6.QtCore import QObject, Qt, pyqtSlot
from PyQt6.QtDBus import QDBus, QDBusConnection, QDBusMessage
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

import login20
import operating

# The older Edition20 preview can still own the live Aura output.
# Use one stable name for all tray-aware launches, including the two hotkeys.
NAME = "local.rog.G531GD.ArmouryCrate"
PATH = "/Edition"


class Actions(QObject):
    @pyqtSlot(str)
    def perform(self, action):
        w = self.parent()
        if action == "cycle":
            operating.cycle(w.choose)
            return
        if getattr(w, "_waiting_in_tray", False):
            w._waiting_in_tray = False
            w.timer.start()
            w.tick()
        if action == "creator":
            w.open_creator()
        elif action == "show" and hasattr(w, "leave_creator"):
            w.leave_creator()
        if w.isMinimized():
            w.setWindowState(w.windowState() & ~Qt.WindowState.WindowMinimized)
        if action == "fullscreen" and not w.isFullScreen():
            w.fullscreen()
        w.show()
        w.raise_()
        w.activateWindow()
        if w.windowHandle():
            w.windowHandle().requestActivate()


class PanelTray(QSystemTrayIcon):
    """One icon for the main process, independent of the native GPU tray."""

    def __init__(self, window, actions):
        # The desktop resolves the themed icon at the panel size. A direct
        # SVG fallback also works when the app is run from a source checkout.
        super().__init__(QIcon.fromTheme("rog-fearless-eye", window.windowIcon()), window)
        self.actions = actions
        self.setToolTip("Armoury Crate · ROG G531GD")
        menu = QMenu(window)
        self.restore = menu.addAction("Tampilkan Armoury Crate")
        self.restore.triggered.connect(self.open_panel)
        self.minimize = menu.addAction("Minimalkan")
        self.minimize.triggered.connect(window.showMinimized)
        menu.addSeparator()
        self.exit_action = menu.addAction("Keluar")
        # Use the regular close path so any running Manual session is restored.
        self.exit_action.triggered.connect(self.exit_panel)
        self.setContextMenu(menu)
        self.activated.connect(self.on_activation)

    def open_panel(self):
        self.actions.perform("show")

    def exit_panel(self):
        window = self.parent()
        hidden = not window.isVisible()
        if window.close() and hidden:
            # A startup process has never shown a window, so closing it cannot
            # trigger Qt's usual lastWindowClosed signal.
            QApplication.quit()

    def on_activation(self, reason):
        if reason in (self.ActivationReason.Trigger, self.ActivationReason.DoubleClick):
            self.actions.perform("restore")


def launch(app, factory, args):
    bus = QDBusConnection.sessionBus()
    startup = "--restore-lighting" in args
    action = (
        "cycle"
        if "--cycle-mode" in args
        else "creator"
        if "--creator" in args
        else "fullscreen"
        if "--fullscreen" in args
        else "show"
    )
    remote = bus.isConnected() and bus.interface().isServiceRegistered(NAME).value()
    if startup:
        from features import settings

        # Never disturb a panel launched by the user or invent an initial profile.
        if remote or not bus.isConnected() or login20.snapshot(settings()) is None:
            return 0
    if remote:
        msg = QDBusMessage.createMethodCall(NAME, PATH, "", "perform")
        msg.setArguments([action])
        answer = bus.call(msg, QDBus.CallMode.Block, 9000)
        if answer.type() == QDBusMessage.MessageType.ErrorMessage:
            print(answer.errorMessage())
            return 1
        return 0
    if action == "cycle":
        return operating.cycle()
    app.setApplicationName("Armoury Crate")
    app.setApplicationDisplayName("Armoury Crate")
    w = factory()
    actions = Actions(w)
    if bus.isConnected():
        bus.registerObject(PATH, actions, QDBusConnection.RegisterOption.ExportAllSlots)
        if not bus.registerService(NAME):
            return 1
    # Register after acquiring the single-instance name. QSystemTrayIcon
    # will also re-register when Plasma starts later or is restarted.
    w.tray = PanelTray(w, actions)
    w.tray.show()
    app.aboutToQuit.connect(w.tray.hide)
    if startup:
        # There is no need to keep sampling dashboard sensors in the tray.
        w.timer.stop()
        w._waiting_in_tray = True
        login20.restore(w)
    else:
        actions.perform(action)
    app.aboutToQuit.connect(w.creator.stop)
    return app.exec()
