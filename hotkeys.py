"""Manage the two extra G531GD keys in KDE Plasma, without reading input events."""

import argparse
import os
from pathlib import Path
import sys

import dbus
from PyQt6.QtGui import QKeySequence


COMPONENT = "rog-g531gd-hotkeys.desktop"
TITLE = "ROG G531GD Control"
MODE = "Ganti mode pengoperasian"
# KEY_PROG4 (fan) and KEY_PROG1 (ROG) on the ASUS N-KEY HID interface.
ROG_KEYS = {"Launch (4)": ("Mode", MODE), "Launch (1)": ("_launch", TITLE)}
AUDIO_KEYS = ("Volume Down", "Volume Up", "Microphone Mute")


def keycode(name):
    return QKeySequence.fromString(name)[0].toCombined()


def desktop(app):
    # Exec fields use desktop-entry escaping, not shell quoting.
    path = str(app)
    if any(char in path for char in '\n\r"\\$%\x60'):
        raise ValueError("Lokasi aplikasi tidak cocok untuk peluncur KDE.")
    command = f'/usr/bin/python3 -B "{path}"'
    return f"""#!/usr/bin/env xdg-open
[Desktop Entry]
Type=Application
Name={TITLE}
Icon=rog-control-center
Exec={command}
X-KDE-Shortcuts=Launch (1)
Actions=Mode;

[Desktop Action Mode]
Name={MODE}
Exec={command} --cycle-mode
X-KDE-Shortcuts=Launch (4)
"""


def owner(accel, name):
    return tuple(accel.action(keycode(name))[:2])


def check_file(target, app):
    if target.is_symlink() or (target.exists() and target.read_text() != desktop(app)):
        raise RuntimeError(f"Berkas pintasan sudah diubah. Periksa {target}")


def remove(accel, target, app):
    check_file(target, app)
    if not target.exists():
        return
    for action, _ in ROG_KEYS.values():
        accel.unregister(COMPONENT, action)
    target.unlink()


def install(accel, target, app):
    if not app.is_file():
        raise RuntimeError(f"Pasang aplikasi lebih dulu. {app} belum ada.")
    check_file(target, app)
    # Check both before writing anything. Never steal another action or reset a
    # shortcut the user edited in System Settings.
    for name, (action, _) in ROG_KEYS.items():
        current = owner(accel, name)
        if current == (COMPONENT, action):
            continue
        if current or not accel.isGlobalShortcutAvailable(keycode(name), ""):
            raise RuntimeError(f"{name} dipakai pintasan lain. Periksa Pengaturan Sistem KDE.")
        if target.exists():
            raise RuntimeError(f"{name} diubah di KDE. Pintasan Anda dipertahankan.")
    if target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    content = desktop(app)
    with target.open("x") as f:
        f.write(content)
        # KIO would otherwise rewrite the file on the first key press.
        os.fchmod(f.fileno(), 0o700)
    try:
        for name, (action, title) in ROG_KEYS.items():
            # Load the desktop file now. KDE may have loaded its other action
            # already. SetPresent (2) keeps Plasma's normal autoload behavior.
            if owner(accel, name) != (COMPONENT, action):
                identity = [COMPONENT, action, TITLE, title]
                accel.doRegister(identity)
                accel.setShortcut(identity, [keycode(name)], 2)
            if owner(accel, name) != (COMPONENT, action):
                raise RuntimeError(f"KDE gagal mendaftarkan {name}.")
    except (dbus.DBusException, RuntimeError):
        remove(accel, target, app)
        raise


def main():
    parser = argparse.ArgumentParser(description="Pintasan tombol ROG G531GD di KDE Plasma")
    parser.add_argument("command", choices=["status", "install", "remove"], default="status", nargs="?")
    args = parser.parse_args()
    app = Path.home() / ".local/share/rog-g531gd/edition20.py"
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    target = data / "kglobalaccel" / COMPONENT
    bus = dbus.SessionBus()
    accel = dbus.Interface(
        bus.get_object("org.kde.kglobalaccel", "/kglobalaccel"), "org.kde.KGlobalAccel"
    )
    if args.command == "install":
        install(accel, target, app)
    elif args.command == "remove":
        remove(accel, target, app)
    for name in (*AUDIO_KEYS, *ROG_KEYS):
        mapping = " / ".join(owner(accel, name)) or "belum terpasang"
        print(f"{name:<16}  {mapping}")


if __name__ == "__main__":
    try:
        main()
    except (dbus.DBusException, OSError, RuntimeError, ValueError) as error:
        sys.exit(str(error))
