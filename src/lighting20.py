"""G531GD power policy. asusd owns the three persistent firmware switches.
The user service applies separate awake zones and the desktop idle overlay.
"""

import json
import logging
import os
import tempfile
from pathlib import Path

import dbus

import aura

logger = logging.getLogger(__name__)
NAME = "local.rog.G531GD.Lighting"
PATH = "/Lighting"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "ROG-G531GD/lighting.json"
AC = "/sys/class/power_supply/AC0/online"
BRIGHTNESS = "/sys/class/leds/asus::kbd_backlight/brightness"
TIMES = {
    0: "Never",
    30: "30 detik",
    60: "1 menit",
    120: "2 menit",
    180: "3 menit",
    300: "5 menit",
    600: "10 menit",
    900: "15 menit",
    1800: "30 menit",
    3600: "60 menit",
}
SOURCES = {"both": "Keduanya", "battery": "Baterai", "ac": "Adaptor"}
DEFAULTS = {
    "battery_keyboard": True,
    "battery_bar": True,
    "ac_keyboard": True,
    "ac_bar": True,
    "timeout": 0,
    "scope": "both",
}
FIRMWARE = ("boot", "awake", "sleep")


def validate(key, value):
    if key == "timeout":
        ok = type(value) is int and value in TIMES
    elif key == "scope":
        ok = type(value) is str and value in SOURCES
    else:
        ok = (key in DEFAULTS or key in FIRMWARE) and type(value) is bool
    if not ok:
        raise ValueError("Pilihan lampu tidak valid.")
    return value


def load():
    try:
        data = json.loads(CONFIG.read_text())
    except FileNotFoundError:
        return DEFAULTS.copy()
    if not isinstance(data, dict) or set(data) != set(DEFAULTS):
        raise ValueError("Periksa berkas lighting.json.")
    return {key: validate(key, v) for key, v in data.items()}


def save(data, target=None):
    target = target or CONFIG
    target.parent.mkdir(exist_ok=True, parents=True, mode=0o700)
    with tempfile.NamedTemporaryFile(mode="w", dir=target.parent, delete=False) as f:
        try:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name, target)
        finally:
            Path(f.name).unlink(missing_ok=True)


def source():
    value = aura.read(AC)
    if value not in ("0", "1"):
        raise RuntimeError("Sumber listrik AC0 tidak terdeteksi.")
    return "ac" if value == "1" else "battery"


def firmware(state):
    rows = state["LedPower"][0]
    if len(rows) != 1 or rows[0][0] not in (1, 5) or len(rows[0]) != 5:
        raise RuntimeError("Susunan zona daya Aura berubah.")
    return dict(zip(FIRMWARE, map(bool, rows[0][1:4])))


def write_firmware(obj, state, key, value):
    """Change only the declared zone. OldAuraPower has a shared boot/shutdown bit."""
    firmware(state)
    zone, boot, awake, sleep, shut = state["LedPower"][0][0]
    fields = [bool(boot), bool(awake), bool(sleep), bool(shut)]
    fields[FIRMWARE.index(key)] = value
    if key == "boot":
        fields[3] = value
    row = dbus.Struct((dbus.UInt32(zone), *map(dbus.Boolean, fields)), signature="ubbbb")
    power = dbus.Struct((dbus.Array([row], signature="(ubbbb)"),), signature="a(ubbbb)")
    props = aura.properties(obj)
    props.Set(aura.AURA, "LedPower", power, timeout=3)
    if props.Get(aura.AURA, "LedPower", timeout=3) != power:
        raise RuntimeError("asusd tidak mengonfirmasi perubahan zona.")
    return dict(state, LedPower=power)


def delay(config, supply):
    return config["timeout"] if config["scope"] in ("both", supply) else 0


def active(config, supply, awake, idle):
    if not awake or (idle and delay(config, supply)):
        return False, False
    return config[supply + "_keyboard"], config[supply + "_bar"]


def client():
    return dbus.Interface(dbus.SessionBus().get_object(NAME, PATH, introspect=False), NAME)


def change(key, value):
    validate(key, value)
    try:
        reply = json.loads(client().Change(key, json.dumps(value), timeout=10))
    except dbus.DBusException as exc:
        raise RuntimeError("Layanan lampu tidak merespons. Periksa rog-g531gd-lightbar.service.") from exc
    if "error" in reply:
        raise RuntimeError(reply["error"])
    return reply


def frame_mask():
    """Read the current policy for software-generated seven-zone frames."""
    if not CONFIG.exists():
        return True, True
    try:
        return tuple(map(bool, client().Mask(timeout=0.5)))
    except dbus.DBusException:
        return active(load(), source(), True, False)


class Policy:
    def __init__(self, watcher):
        self.watcher = watcher
        self.config = load()
        self.supply = source()
        self.mask = (True, True)
        self.last = None
        self.check_boot = True
        self.watcher.set_timeout(1000 * delay(self.config, self.supply))

    def configure(self, data, supply):
        ms = 1000 * delay(data, supply)
        before = 1000 * delay(self.config, self.supply)
        if ms != before:
            self.watcher.set_timeout(ms)
        elif self.supply != supply:
            self.watcher.reset()
        self.config = data
        self.supply = supply

    def apply(self, obj, state, force=False):
        flags = firmware(state)
        mask = active(self.config, self.supply, flags["awake"], self.watcher.idle)
        packet = aura.zone_packet(*mask, flags["boot"], flags["sleep"])
        # asusd's DirectAddressingRaw can turn an unlit keyboard back on.
        # The master switch itself is already applied by Set LedPower.
        if not state["Brightness"] or not flags["awake"]:
            self.last = None
        elif force or self.last != packet:
            aura.raw_power(obj, packet)
            self.last = packet
        self.mask = mask

    def refresh(self, force=False):
        self.configure(self.config, source())
        obj, state = aura.controller()
        if self.check_boot:
            # Keep old clients compatible with the original six-key lighting.json.
            try:
                boot = validate("boot", json.loads(CONFIG.with_name("boot.json").read_text()))
            except FileNotFoundError:
                boot = None
            except (ValueError, OSError) as exc:
                print("Pilihan boot tidak dapat dibaca.", exc, flush=True)
                boot = None
            if boot is not None and firmware(state)["boot"] != boot:
                state = write_firmware(obj, state, "boot", boot)
            self.check_boot = False
        self.apply(obj, state, force=force)

    def set(self, key, value):
        validate(key, value)
        if key == "timeout" and value and not os.environ.get("WAYLAND_DISPLAY"):
            raise RuntimeError("KDE belum menyediakan deteksi aktivitas. Coba lagi setelah masuk Wayland.")
        obj, state = aura.controller()
        old = state["LedPower"]
        flags = firmware(state)
        previous = self.config
        data = self.config.copy()
        changed = key in FIRMWARE and flags[key] != value
        if key in DEFAULTS:
            data[key] = value
        try:
            self.configure(data, source())
            if changed:
                state = write_firmware(obj, state, key, value)
            self.apply(obj, state, force=changed)
            if key == "boot":
                save(value, CONFIG.with_name("boot.json"))
                self.check_boot = False
            if data != previous:
                save(data)
        except Exception as error:
            self.configure(previous, self.supply)
            try:
                if changed:
                    aura.properties(obj).Set(aura.AURA, "LedPower", old, timeout=3)
                self.refresh(True)
            except Exception as rollback:
                logger.debug("Lighting policy rollback failed", exc_info=True)
                raise RuntimeError(f"{error} Periksa lampu, pemulihan gagal. {rollback}") from error
            raise
        return dict(data, **firmware(state), brightness=int(state["Brightness"]))


def listen():
    from dbus import service
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib

    from idle20 import IdleWatcher

    DBusGMainLoop(set_as_default=True)
    system = dbus.SystemBus()
    bus = dbus.SessionBus()
    name = service.BusName(NAME, bus=bus, do_not_queue=True)
    timer = None
    policy = None
    sleeping = False

    def update(retries=3):
        nonlocal timer
        timer = None
        if sleeping or policy is None:
            return False
        try:
            policy.refresh(True)
        except (RuntimeError, OSError, ValueError, dbus.DBusException) as exc:
            print("Sinkronisasi Aura gagal.", exc, flush=True)
            if retries:
                timer = GLib.timeout_add(2200, update, retries - 1)
        return False

    def schedule(ms=100):
        nonlocal timer
        if timer:
            GLib.source_remove(timer)
        timer = GLib.timeout_add(ms, update)

    def wake(suspend):
        nonlocal sleeping
        sleeping = bool(suspend)
        if not sleeping:
            watcher.reset()
            schedule(1300)

    def changed(interface, values, invalidated, path=None):
        if (
            interface == aura.AURA
            and path.startswith(aura.ROOT + "/aura/1866_")
            and {"LedPower", "Brightness", "LedMode", "LedModeData"} & (set(values) | set(invalidated))
        ):
            schedule(200)

    watcher = IdleWatcher(0, lambda _: schedule(20))
    policy = Policy(watcher)

    class Endpoint(service.Object):
        @service.method(NAME, in_signature="ss", out_signature="s")
        def Change(self, key, encoded):
            try:
                if sleeping:
                    raise RuntimeError("Tunggu hingga laptop selesai bangun.")
                return json.dumps(policy.set(str(key), json.loads(encoded)))
            except (RuntimeError, OSError, ValueError, dbus.DBusException) as exc:
                return json.dumps({"error": str(exc)})

        @service.method(NAME, in_signature="", out_signature="bb")
        def Mask(self):
            return policy.mask

    endpoint = Endpoint(name, PATH)
    last_inputs = None

    def poll():
        nonlocal last_inputs
        inputs = (aura.read(AC), aura.read(BRIGHTNESS))
        if inputs != last_inputs and not sleeping:
            last_inputs = inputs
            schedule()
        return True

    system.add_signal_receiver(
        wake,
        "PrepareForSleep",
        "org.freedesktop.login1.Manager",
        "org.freedesktop.login1",
        "/org/freedesktop/login1",
    )

    def controller_changed(service, old, new):
        if new:
            policy.check_boot = True
            schedule(1200)

    system.add_signal_receiver(
        controller_changed,
        "NameOwnerChanged",
        dbus.BUS_DAEMON_IFACE,
        dbus.BUS_DAEMON_NAME,
        dbus.BUS_DAEMON_PATH,
        arg0=aura.SERVICE,
    )
    system.add_signal_receiver(changed, "PropertiesChanged", aura.PROPS, aura.SERVICE, path_keyword="path")
    GLib.timeout_add_seconds(1, poll)
    poll()
    try:
        GLib.MainLoop().run()
    finally:
        endpoint.remove_from_connection()
        watcher.close()
