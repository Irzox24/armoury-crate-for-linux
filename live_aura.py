"""Temporary ASUS 1866 lighting via asusd. No persistent LED property changes."""

import fcntl
import os
import time
from pathlib import Path

import aura
import layers20
import lighting20
import program20

SPEED = {"Low": 225, "Med": 235, "High": 245}
DIRECTION = {"Right": 0, "Left": 1, "Up": 2, "Down": 3}
TEST = [(180, 180, 180), (240, 0, 0), (225, 110, 0), (0, 220, 0), (0, 225, 220), (0, 0, 245), (220, 0, 235)]


def rgb(c):
    if len(c) != 3 or not all(isinstance(v, int) and 0 <= v <= 255 for v in c):
        raise ValueError("Warna RGB tidak valid.")
    return bytes(c)


def zoned(frame, multi=False):
    """rog-aura keyboard/advanced.rs new_zoned, SingleZone and Lightbar*."""
    if len(frame) != 7:
        raise ValueError("Diperlukan 1 keyboard dan 6 zona lampu.")
    buf = bytearray(64)
    buf[:5] = bytes((0x5D, 0xBC, 1, 1, 4 if multi else 0))
    for off in (9, 12, 15, 18):
        buf[off : off + 3] = rgb(frame[0])
    for off, color in zip((42, 39, 36, 33, 30, 27), frame[1:]):
        buf[off : off + 3] = rgb(color)
    return bytes(buf)


def builtin(data):
    mode, zone, first, second, speed, direction = data
    if zone or mode not in (0, 1, 2, 3, 10):
        raise ValueError("Efek asli tidak bisa dipulihkan dengan aman.")
    return (
        bytes((0x5D, 0xB3, 0, mode))
        + rgb(first)
        + bytes((SPEED[str(speed)], DIRECTION[str(direction)], 0))
        + rgb(second)
        + bytes(4)
    )


def static(c):
    return builtin((0, 0, c, (0, 0, 0), "Med", "Right"))


def check(state):
    if not state["Brightness"] or not state["LedPower"][0][0][2]:
        raise RuntimeError("Lampu mati. Naikkan kecerahan keyboard terlebih dahulu.")
    if list(state["SupportedBasicZones"]) != [1, 2, 3, 4] or 0 not in state["SupportedBasicModes"]:
        raise RuntimeError("Profil Aura berubah. Uji zona perlu diperiksa.")
    if "multizone_on: true" in aura.read("/etc/asusd/aura_1866.ron"):
        raise RuntimeError("Mode multizona bawaan sedang aktif.")
    return builtin(state["LedModeData"])


class Output:
    def __init__(self):
        self.lock = None
        self.dirty = False
        self.last = None
        self.next_check = 0
        self.refresh_at = 0
        self.mask = (True, True)
        self.timings = [] if os.environ.get("G531GD_AURA_STATS") == "1" else None

    def start(self):
        path = Path(os.environ["XDG_RUNTIME_DIR"]) / "rog-g531gd-lighting.lock"
        self.lock = path.open("a")
        try:
            try:
                fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError("Hentikan efek aktif di jendela lain terlebih dahulu.")
            if str(aura.properties(aura.proxy()).Get(aura.PLATFORM, "Version", timeout=2)) != "6.3.2":
                raise RuntimeError("Versi asusd belum diuji.")
            self.obj, s = aura.controller()
            self.original = check(s)
            self.level = int(s["Brightness"])
            # The stored brightness can be high even with both LEDs unlit.
            # Reassert the awake zones once, under the same lock as playback.
            self.mask = lighting20.frame_mask()
            flags = lighting20.firmware(s)
            aura.raw_power(self.obj, aura.zone_packet(*self.mask, flags["boot"], flags["sleep"]))
        except Exception:
            self.close()
            raise
        return self

    def send(self, frame, multi=None):
        if self.lock is None:
            raise RuntimeError("Keluaran Aura sudah berhenti.")
        now = time.monotonic()
        if now >= self.next_check:
            state = aura.properties(self.obj).GetAll(aura.AURA, timeout=1)
            if check(state) != self.original:
                raise RuntimeError("Pengaturan perangkat berubah. Efek langsung dihentikan.")
            if self.level != int(state["Brightness"]):
                self.level = int(state["Brightness"])
                self.last = None
            self.mask = lighting20.frame_mask()
            self.next_check = now + 0.7
        if not any(self.mask):
            self.last = None
            return [(0, 0, 0)] * 7
        if not all(self.mask):
            frame = [color if self.mask[int(i > 0)] else (0, 0, 0) for i, color in enumerate(frame)]
            if multi is None:
                multi = False
        packet = static(frame[0]) if multi is None else zoned(frame, multi)
        if packet != self.last or now >= self.refresh_at:
            self.dirty = True
            self.obj.DirectAddressingRaw([packet], dbus_interface=aura.AURA, timeout=1)
            self.last = packet
            self.refresh_at = now + 3
            if self.timings is not None:
                # Only the first ten seconds of successful writes. No colors or audio.
                self.timings.append(time.monotonic())
                elapsed = self.timings[-1] - self.timings[0]
                if elapsed >= 10:
                    gaps = sorted((b - a) * 1000 for a, b in zip(self.timings, self.timings[1:]))
                    print(
                        f"Aura: {len(gaps) / elapsed:.1f} writes/s, p95 {gaps[int(len(gaps) * 0.95)]:.1f} ms, max {max(gaps):.1f} ms",
                        flush=True,
                    )
                    self.timings = None
        return frame

    def close(self, *, restore=True):
        try:
            if self.dirty and restore:
                obj, state = aura.controller()
                if state["Brightness"] and state["LedPower"][0][0][2]:
                    obj.DirectAddressingRaw([check(state)], dbus_interface=aura.AURA, timeout=2)
        finally:
            self.dirty = False
            if self.lock:
                self.lock.close()
            self.lock = None
            self.last = None


import colorsys
import math
import random
import subprocess
import sys
from array import array

from PyQt6.QtCore import QObject, QProcess, Qt, QTimer, pyqtSignal


def hue(x):
    return tuple(round(channel * 255) for channel in colorsys.hsv_to_rgb(x % 1, 1, 1))


def blend(a, b, t):
    t = max(0, min(1, t))
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def from_hex(color):
    if len(color) != 7 or not color.startswith("#"):
        raise ValueError("Kode warna tidak valid.")
    return tuple(rgb(tuple(bytes.fromhex(color[1:]))))


def stereo(raw):
    """RMS of 16-bit stereo playback on the selected output monitor."""
    samples = array("h")
    samples.frombytes(raw[: len(raw) // 4 * 4])
    if sys.byteorder != "little":
        samples.byteswap()

    def level(values):
        return min(1, math.sqrt(sum(x * x for x in values) / max(1, len(values))) / 6200)

    return level(samples[::2]), level(samples[1::2])


def cpu_sample():
    row = list(map(int, aura.read("/proc/stat").splitlines()[0].split()[1:9]))
    return sum(row), sum(row[3:5])


def cpu_color(value, lo, hi):
    if value <= lo:
        return (0, 235, 55)
    if value >= hi:
        return (255, 0, 12)
    t = (value - lo) / (hi - lo)
    return hue((1 - t) / 3)


def playback_monitor():
    name = subprocess.check_output(["pactl", "get-default-sink"], text=True, timeout=2).strip()
    if not name:
        raise RuntimeError("Keluaran audio tidak tersedia.")
    monitor = name + ".monitor"
    rows = subprocess.check_output(["pactl", "list", "short", "sources"], text=True, timeout=2)
    if monitor not in [r.split("\t")[1] for r in rows.splitlines() if "\t" in r]:
        raise RuntimeError("Monitor keluaran audio tidak ditemukan.")
    return monitor


class Pattern:
    """One RGB triple for the keyboard and six in physical left-to-right order."""

    def __init__(self, key, options):
        self.key = key
        self.opt = options
        self.cpu = cpu_sample() if key == 12 else None
        self.cpu_percent = 0
        self.meter = (0, 0)
        self.waterfall = [0.0] * 7
        self.previous = [(0, 0, 0)] * 7
        self.stars = [(random.random(), hue(random.random())) for _ in range(7)]
        self.last_time = 0
        self.keyboard = None

    def render(self, t, levels=(0, 0), screen=None):
        o = self.opt
        delta = max(0, t - self.last_time)
        self.last_time = t
        if self.key == "aura_basic":
            from effects20 import basic_frame

            return basic_frame(o, t)
        if self.key == "creator":
            self.meter = program20.ease(self.meter, levels, delta)
            return [from_hex(c) for c in layers20.render(o, t * 1000 / o["ms"], self.meter, self.keyboard)]
        if self.key == 15:
            return [(0, 0, 0)] * 7
        if self.key == 13:
            if not screen:
                return None
            return list(screen) if o["mirror"] else [screen[0]] * 7
        if self.key == 12:
            total, idle = cpu_sample()
            elapsed = total - self.cpu[0]
            if elapsed > 0:
                self.cpu_percent = 100 * (1 - (idle - self.cpu[1]) / elapsed)
                self.cpu = total, idle
            return [cpu_color(self.cpu_percent, o["low"], o["high"])] * 7
        if self.key == 10:
            bg = from_hex(o["base"]) if o["background"] else (0, 0, 0)
            colors = []
            for index, (phase, color) in enumerate(self.stars):
                phase += delta * (0.17 + 0.57 * o["speed"] / 100)
                if phase >= 1:
                    phase %= 1
                    color = hue(random.random())
                self.stars[index] = (phase, color)
                colors.append(
                    blend(
                        bg,
                        color if o["random"] else from_hex(o["star"]),
                        max(0, math.sin(phase * math.pi)) ** 6,
                    )
                )
            return colors
        if self.key not in (11, 14):
            raise ValueError("Efek belum tersedia.")
        gain = o["sensitivity"] / 50
        decay = 0.10 + o.get("decay", 0) * 0.012
        self.meter = tuple(
            max(min(1, v * gain), old * math.exp(-delta / decay)) for v, old in zip(levels, self.meter)
        )
        left, right = self.meter
        mid = (left + right) / 2
        if self.key == 14:
            strength = [
                mid,
                left,
                left,
                0.75 * left + 0.25 * right,
                0.75 * right + 0.25 * left,
                right,
                right,
            ]
        else:
            self.waterfall = [mid] + self.waterfall[:-1]
            strength = [mid] + [self.waterfall[d] for d in (3, 2, 1, 1, 2, 3)]
        out = []
        for i, a in enumerate(strength):
            color = from_hex(o["color"])
            if o["palette"] == 1:
                color = hue(t / 7 + i / 19)
            if o["palette"] == 2:
                color = blend((250, 0, 255), (38, 0, 255), 0.5 + 0.5 * math.sin(t + i))
            out.append(blend((0, 0, 0), color, a))
        return out


class Engine(QObject):
    changed = pyqtSignal()
    presented = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.key = None
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.creator_meter = None
        self.source = None
        self.output = None
        self.pattern = None
        self.colors = None

    def start(self, key, options, *, keyboard=None):
        if key == 15 and self.output is not None:
            # Go straight to black on the open controller. Restoring the
            # firmware effect between streams would flash the previous colour.
            dark = Pattern(key, options)
            frame = dark.render(0)
            self.output.send(frame, False)
            self.timer.stop()
            self.release_sources()
            self.key, self.pattern, self.colors = key, dark, frame
            self.started = self.received = time.monotonic()
            self.timer.start(800)
            self.changed.emit()
            return
        self.stop()
        self.pattern = Pattern(key, options)
        self.pattern.keyboard = keyboard
        self.key = key
        self.levels = (0, 0)
        self.screen = None
        self.buffer = b""
        self.colors = None
        self.started = self.received = time.monotonic()
        try:
            if key in (11, 14):
                self.launch(
                    "parec",
                    [
                        "--raw",
                        "--format=s16le",
                        "--rate=16000",
                        "--channels=2",
                        "--latency-msec=60",
                        "--device=" + playback_monitor(),
                    ],
                )
            elif key == 13:
                self.launch(
                    sys.executable,
                    ["-B", str(Path(__file__).with_name("screen_aura.py")), *map(str, options["region"])],
                )
            else:
                self.emit_frame(self.pattern.render(0))
            self.timer.start({"creator": program20.FRAME_MS, 12: 500, 15: 800}.get(key, 120))
            self.changed.emit()
        except Exception:
            self.stop()
            raise

    def replace_project(self, project, keyboard):
        # Keep the current timing, device lock and audio meter until the
        # replacement has successfully delivered a frame.
        previous = self.pattern
        candidate = Pattern("creator", project)
        candidate.keyboard = keyboard
        candidate.profile_name = previous.profile_name
        candidate.meter = previous.meter
        candidate.last_time = previous.last_time
        colors = candidate.render(previous.last_time)
        self.pattern = candidate
        try:
            self.emit_frame(colors)
        except Exception:
            self.pattern = previous
            raise
        self.changed.emit()

    def follow_yt(self, enabled=True):
        from monitor20 import OutputMeter

        if not enabled:
            if self.creator_meter is not None:
                self.creator_meter.stop()
                self.creator_meter.deleteLater()
                self.creator_meter = None
        elif self.creator_meter is None and self.key == "creator" and program20.is_yt(self.pattern.opt):
            self.creator_meter = OutputMeter(self)
            self.creator_meter.start()

    def launch(self, program, args):
        child = QProcess(self)
        self.source = child
        child.readyReadStandardOutput.connect(lambda: self.read_source(child))
        child.start(program, args)
        if not child.waitForStarted(1500):
            raise RuntimeError("Sumber efek tidak dapat dibuka.")

    def read_source(self, child):
        if child is not self.source:
            return
        raw = self.buffer + bytes(child.readAllStandardOutput())
        size = 21 if self.key == 13 else 4
        end = len(raw) // size * size
        self.buffer = raw[end:]
        if not end:
            return
        self.received = time.monotonic()
        if self.key == 13:
            self.screen = [tuple(raw[i : i + 3]) for i in range(end - 21, end, 3)]
        else:
            v = stereo(raw[max(0, end - 8192) : end])
            self.levels = tuple(max(a, b) for a, b in zip(v, self.levels))

    def emit_frame(self, colors):
        if colors is None:
            return
        if not self.output:
            self.output = Output().start()
        emitted = self.output.send(colors, False)
        self.colors = emitted if isinstance(emitted, list) else colors
        if self.key == "creator":
            self.presented.emit()

    def tick(self):
        try:
            now = time.monotonic()
            if self.source:
                if self.source.state() == QProcess.ProcessState.NotRunning:
                    raise RuntimeError(
                        "Berbagi layar ditutup atau tidak tersedia."
                        if self.key == 13
                        else "Keluaran audio terputus."
                    )
                if now - self.received > (90 if self.key == 13 else 15) and self.screen is None:
                    raise RuntimeError("Tidak ada data dari sumber efek.")
                if self.received == self.started:
                    return
            levels = self.creator_meter.levels() if self.creator_meter else self.levels
            frame = self.pattern.render(now - self.started, levels, self.screen)
            self.levels = (0, 0)
            self.emit_frame(frame)
        except Exception as exc:
            self.stop()
            self.failed.emit(str(exc))

    def release_sources(self):
        if self.creator_meter is not None:
            self.follow_yt(False)
        child, self.source = self.source, None
        if child:
            child.terminate()
            if not child.waitForFinished(600):
                child.kill()
                child.waitForFinished(600)
            child.deleteLater()
        self.screen = None
        self.buffer = b""
        self.levels = (0, 0)

    def stop(self, *, restore=True):
        self.timer.stop()
        self.release_sources()
        output, self.output = self.output, None
        dark = self.key == 15
        self.key = None
        self.colors = None
        if output:
            try:
                if dark or not restore:
                    output.close(restore=False)
                else:
                    output.close()
            except Exception as exc:
                self.failed.emit("Gagal memulihkan efek. " + str(exc))
        self.changed.emit()
