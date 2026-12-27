"""ASUS G531GD, N-KEY 1866. Use only asusd 6.3.2 lighting operations."""

import re
from pathlib import Path

import dbus

SERVICE = "xyz.ljones.Asusd"
ROOT = "/xyz/ljones"
AURA = "xyz.ljones.Aura"
PLATFORM = "xyz.ljones.Platform"
ARMOURY = "xyz.ljones.AsusArmoury"
PROPS = "org.freedesktop.DBus.Properties"


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def proxy(path=ROOT):
    return dbus.SystemBus().get_object(SERVICE, path)


def properties(obj):
    return dbus.Interface(obj, PROPS)


def controller():
    if read("/sys/class/dmi/id/board_name") != "G531GD":
        raise RuntimeError("Fitur Aura ini khusus G531GD.")
    path = ROOT + "/aura"
    xml = proxy(path).Introspect(dbus_interface=dbus.INTROSPECTABLE_IFACE, timeout=3)
    names = re.findall(r'<node name="(1866_[0-9_]+)"', xml)
    if len(names) != 1:
        raise RuntimeError("Pengontrol Aura 1866 tidak terdeteksi dengan jelas.")
    obj = proxy(path + "/" + names[0])
    state = properties(obj).GetAll(AURA, timeout=3)
    if state["DeviceType"] != 1:
        raise RuntimeError("Tipe pengontrol Aura tidak sesuai.")
    return obj, state


def zone_packet(keyboard, bar, boot, sleep):
    # rog-aura 6.3.2 keyboard/power.rs, OldAuraPower. No independent shutdown bit.
    flags = (0x080000 if keyboard else 0) | (0x040500 if bar else 0)
    if keyboard or bar:
        flags |= 2
    if boot:
        flags |= 0xC31209
    if sleep:
        flags |= 0x300804
    return bytes((0x5D, 0xBD, 0x01)) + flags.to_bytes(3, "big") + bytes(1)


def power_packet(state, both):
    rows = state["LedPower"][0]
    if len(rows) != 1 or rows[0][0] not in (1, 5):
        raise RuntimeError("Konfigurasi zona daya berbeda dari G531GD.")
    zone, boot, awake, sleep, _ = rows[0]
    return zone_packet(awake, awake and (both or (both is None and zone == 5)), boot, sleep)


def raw_power(obj, packet):
    if properties(proxy()).Get(PLATFORM, "Version", timeout=3) != "6.3.2":
        raise RuntimeError("Kontrol zona ini hanya untuk asusd 6.3.2.")
    obj.DirectAddressingRaw([packet], dbus_interface=AURA, timeout=3)


def send_power(obj, state, both):
    if not state["Brightness"] or not state["LedPower"][0][0][2]:
        raise RuntimeError("Aktifkan lampu keyboard dan naikkan kecerahan dahulu.")
    raw_power(obj, power_packet(state, both))


def white_test():
    obj, state = controller()
    send_power(obj, state, True)
    # Temporarily preview global static white. No persistent LedModeData write.
    white = bytes([0x5D, 0xB3, 0, 0, 255, 255, 255, 0xEB]) + bytes(9)
    obj.DirectAddressingRaw([white], dbus_interface=AURA, timeout=3)


def restore():
    obj, state = controller()
    # Reapply the current daemon mode (including any multizone settings).
    properties(obj).Set(AURA, "LedPower", state["LedPower"], timeout=3)
    if state["Brightness"]:
        properties(obj).Set(AURA, "LedMode", state["LedMode"], timeout=3)


def synchronize(reload_effect=False):
    obj, state = controller()
    if not state["Brightness"] or not state["LedPower"][0][0][2]:
        return "Lampu keyboard mati, sinkronisasi ditunda."
    import lighting20

    keyboard, bar = lighting20.frame_mask()
    if keyboard:
        send_power(obj, state, bar)
    else:
        flags = lighting20.firmware(state)
        raw_power(obj, zone_packet(keyboard, bar, flags["boot"], flags["sleep"]))
    if reload_effect:
        properties(obj).Set(AURA, "LedMode", state["LedMode"], timeout=3)
    return "Perintah sinkronisasi light bar terkirim."


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["listen", "sync", "restore", "test"])
    action = parser.parse_args().action
    if action == "listen":
        from lighting20 import listen

        listen()
    elif action == "restore":
        restore()
    elif action == "sync":
        print(synchronize(True))
    elif action == "test":
        import time

        try:
            white_test()
            time.sleep(8)
        finally:
            restore()
            print(synchronize(True))
