"""Resume only the last applied Creator project on a fresh KDE login."""

import json
from copy import deepcopy

import dbus
from PyQt6.QtCore import QEvent, QTimer
from PyQt6.QtWidgets import QApplication, QWidget

import aura
import lighting20
import panel
import program20

PREF = "creator/resume"
RETRIES_MS = (1000, 2000, 4000, 8000, 12000)


def snapshot(prefs):
    from creator import valid

    try:
        record = json.loads(prefs.value(PREF, "null"))
        if (
            isinstance(record, dict)
            and isinstance(record.get("name"), str)
            and 1 <= len(record["name"]) <= 40
            and type(record.get("brightness")) is int
            and 1 <= record["brightness"] <= 3
            and valid(record.get("project"))
        ):
            program20.upgrade(record["project"])
            return record
    except (ValueError, TypeError, RecursionError):
        pass
    return None


def cancel(owner):
    pending = getattr(owner, "_login_restore", None)
    if pending is not None:
        pending.stop()
        QApplication.instance().removeEventFilter(pending)
        owner._login_restore = None
        pending.deleteLater()


def sync(prefs):
    prefs.sync()
    if prefs.status().value:
        raise OSError("Pengaturan pemulihan Aura Creator gagal disimpan.")


def remember(owner, key, project):
    """Call only after the engine has successfully delivered the first frame."""
    from creator import valid

    cancel(owner)
    if not valid(project) or not isinstance(key, str) or not 1 <= len(key) <= 40:
        raise ValueError("Profil Aura Creator tidak valid.")
    level = getattr(owner.engine.output, "level", None)
    if type(level) is not int or level not in (1, 2, 3):
        level = owner.bright.currentData()
    if level not in (1, 2, 3):
        level = 1
    record = {"name": key, "brightness": int(level), "project": project}
    owner.prefs.setValue(PREF, json.dumps(record, separators=(",", ":")))
    sync(owner.prefs)


def forget(owner):
    """Explicit stop or replacement, never a preview or application exit."""
    cancel(owner)
    if owner.prefs.contains(PREF):
        owner.prefs.remove(PREF)
        sync(owner.prefs)


def start_profile(owner, name, project):
    engine = owner.engine
    color = program20.keyboard(owner.prefs, name)
    if (
        engine.key == "creator"
        and getattr(engine.pattern, "profile_name", None) == name
        and engine.output is not None
        and engine.timer.isActive()
    ):
        engine.replace_project(project, color)
    else:
        engine.start("creator", project, keyboard=color)
        engine.pattern.profile_name = name
    if name == "yt" and owner.prefs.value(program20.METER_PREF, False, type=bool):
        engine.follow_yt()


class RestoreTimer(QTimer):
    def __init__(self, owner, record):
        super().__init__(owner)
        self.record = record
        self.delays = iter(RETRIES_MS)
        self.setSingleShot(True)
        self.timeout.connect(self.attempt)
        QApplication.instance().installEventFilter(self)

    def eventFilter(self, target, event):
        owner = self.parent()
        if (target is owner and event.type() == QEvent.Type.Close) or (
            event.type() in (QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.TouchBegin)
            and isinstance(target, QWidget)
            and target.window() is owner
        ):
            cancel(owner)
        return False

    def attempt(self):
        owner = self.parent()
        if owner._login_restore is not self:
            return
        editor = owner.creator
        name = self.record["name"]
        if (
            owner.engine.key is not None
            or editor.device is not None
            or editor.timer.isActive()
            or editor.profile.findText(name) < 0
            or snapshot(owner.prefs) != self.record
        ):
            cancel(owner)
            return
        try:
            obj, state = aura.controller()
            awake = lighting20.firmware(state)["awake"]
            zones = lighting20.active(lighting20.load(), lighting20.source(), awake, False)
            if not any(zones) or not any(lighting20.frame_mask()):
                cancel(owner)
                return
            if not state["Brightness"]:
                panel.verified(obj, aura.AURA, "Brightness", dbus.UInt32(self.record["brightness"]))
            project = self.record["project"]
            start_profile(owner, name, deepcopy(project))
        except (RuntimeError, OSError, ValueError, dbus.DBusException) as exc:
            delay = next(self.delays, None)
            if delay is not None:
                self.start(delay)
                return
            cancel(owner)
            owner.tray.showMessage("Aura Creator", f"Profil gagal dipulihkan. {exc}")
            return
        cancel(owner)
        # Restore an editable copy, preserving both the bundled references and saved profiles.
        editor.drafts[name] = deepcopy(project)
        if editor.profile.currentText() == name:
            editor.load(name)
        else:
            editor.profile.setCurrentText(name)
        owner.quick_profile.setCurrentIndex(editor.profile.currentIndex())
        if hasattr(owner, "bright"):
            owner.bright.setCurrentIndex(owner.bright.findData(owner.engine.output.level))
            owner.effect_view.update_state()


def restore(owner):
    cancel(owner)
    record = snapshot(owner.prefs)
    if record is None:
        return
    owner._login_restore = RestoreTimer(owner, record)
    owner._login_restore.start(700)
