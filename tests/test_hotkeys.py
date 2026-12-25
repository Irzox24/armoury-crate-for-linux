"""Exercise KDE shortcut installation without invoking the session bus."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from PyQt6.QtCore import Qt

from hotkeys import AUDIO_KEYS, COMPONENT, install, keycode, remove


class HotkeysTest(TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.app = root / "ROG Control" / "edition20.py"
        self.app.parent.mkdir()
        self.app.touch()
        self.target = root / "kglobalaccel" / COMPONENT
        self.audio = {keycode(k): ("kmix", k) for k in AUDIO_KEYS}
        self.actions = self.audio.copy()
        self.kde = Mock()
        self.kde.action.side_effect = lambda k: self.actions.get(k, ())
        self.kde.isGlobalShortcutAvailable.side_effect = lambda k, _: k not in self.actions
        self.kde.setShortcut.side_effect = lambda ids, keys, flags: self.actions.setdefault(
            keys[0], tuple(ids[:2])
        )
        self.kde.unregister.side_effect = self.unregister

    def unregister(self, component, action):
        for k, ids in list(self.actions.items()):
            if ids == (component, action):
                del self.actions[k]

    def install(self):
        install(self.kde, self.target, self.app)

    def test_five_keys_install_twice_then_remove(self):
        self.install()
        self.install()
        self.assertEqual(self.kde.doRegister.call_count, 2)
        self.assertEqual(
            self.actions,
            {
                **self.audio,
                Qt.Key.Key_Launch4.value: (COMPONENT, "Mode"),
                Qt.Key.Key_Launch1.value: (COMPONENT, "_launch"),
            },
        )
        command = f'Exec=/usr/bin/python3 -B "{self.app}"'
        self.assertIn(command + "\nX-KDE-Shortcuts=Launch (1)", self.target.read_text())
        self.assertIn(command + " --cycle-mode\nX-KDE-Shortcuts=Launch (4)", self.target.read_text())
        remove(self.kde, self.target, self.app)
        self.assertFalse(self.target.exists())
        self.assertEqual(self.actions, self.audio)

    def test_conflict_on_last_key_prevents_partial_install(self):
        self.actions[keycode("Launch (1)")] = ("other", "action")
        with self.assertRaises(RuntimeError):
            self.install()
        self.kde.doRegister.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_failure_rolls_back(self):
        self.kde.doRegister.side_effect = [None, RuntimeError("KDE")]
        with self.assertRaises(RuntimeError):
            self.install()
        self.assertEqual(self.actions, self.audio)
        self.assertFalse(self.target.exists())

    def test_preserve_user_disabled_shortcuts(self):
        self.install()
        del self.actions[keycode("Launch (4)")]
        with self.assertRaises(RuntimeError):
            self.install()
        self.assertNotIn(keycode("Launch (4)"), self.actions)

    def test_protect_edited_file(self):
        self.install()
        self.target.write_text("edited")
        with self.assertRaises(RuntimeError):
            self.install()
        with self.assertRaises(RuntimeError):
            remove(self.kde, self.target, self.app)
        self.kde.unregister.assert_not_called()
        self.assertEqual(self.target.read_text(), "edited")
