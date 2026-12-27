"""Home-only presentation of sensor samples. Animation never polls hardware."""

import re
from dataclasses import dataclass
from time import monotonic

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QRegion

from panel import unit

MODES = (("Linux", -1), ("Senyap", 2), ("Performa", 0), ("Turbo", 1), ("Manual", 3))


@dataclass(frozen=True)
class Reading:
    value: float | None
    suffix: str = ""
    decimals: int = 0
    ratio: float = 0.0

    @property
    def text(self):
        if self.value is None:
            return self.suffix
        return f"{self.value:.{self.decimals}f}{self.suffix}"

    def compatible(self, other):
        return (
            self.value is not None
            and other.value is not None
            and self.suffix == other.suffix
            and self.decimals == other.decimals
        )

    def toward(self, target, fraction):
        if fraction >= 1:
            return target
        t = fraction * fraction * (3 - 2 * fraction)
        return Reading(
            self.value + (target.value - self.value) * t,
            self.suffix,
            self.decimals,
            self.ratio + (target.ratio - self.ratio) * t,
        )


def reading(text, maximum=None):
    """Only the first number moves. Units, precision and memory totals stay fixed."""
    match = re.fullmatch(r"(\d+(?:\.(\d+))?)(.*)", text)
    if not match:
        return Reading(None, text)
    value = float(match[1])
    ratio = min(1.0, value / maximum) if maximum and maximum > 0 else 0.0
    return Reading(value, match[3], len(match[2] or ""), ratio)


def snapshot(w):
    cpu, ct, cf, _ = w.tiles["CPU"]
    gpu, gt, gf, _ = w.tiles["GPU"]
    ram, rt, rf, _ = w.tiles["RAM"]
    speed, maximum, memfreq = w.clocks
    disk = w.disk_usage
    used = rf.text().partition(" GiB")[0]
    memory = reading(f"{used} / {rt.text()}" if rt.text() != "--" else "--")
    storage = Reading(None, "--")
    if disk and disk.total:
        storage = Reading(
            round(disk.used / 2**30, 1),
            f" / {disk.total / 2**30:.1f} GiB",
            1,
            round(disk.used / disk.total, 4),
        )
    mode = w.active_mode()
    return {
        "cpu_clock": reading(unit(w.cpu_mhz, " MHz"), w.cpu_max_mhz),
        "cpu_load": reading(cpu.text(), 100),
        "cpu_ram": reading(w.ram_rate),
        "cpu_temp": reading(ct.text()),
        "cpu_voltage": reading(w.cpu_voltage),
        "gpu_clock": reading(unit(speed, " MHz"), maximum),
        "gpu_load": reading(gpu.text(), 100),
        "gpu_ram": reading(unit(memfreq, " MHz")),
        "gpu_temp": reading(gt.text()),
        "gpu_voltage": reading(w.gpu_voltage),
        "gpu_power": reading(w.gpu_power),
        "fan_cpu": reading(cf.text().split("   ")[-1], 8000),
        "fan_gpu": reading(gf.text().split("   ")[-1], 8000),
        "storage": storage,
        "ram": Reading(memory.value, memory.suffix, memory.decimals, reading(ram.text(), 100).ratio),
        "mode": Reading(next((i for i, (_, key) in enumerate(MODES) if key == mode), None)),
    }


def dirty_region(d, keys):
    """Limit repainting to changed rows in the *current* responsive layout."""
    area = QRegion()
    pad = max(12, round(17 * d.scale) + 2)
    for prefix, x, first, last in (
        ("cpu_", d.x, 261, 426),
        ("gpu_", d.second, 261, 453),
        ("fan_", d.x, 579, 659),
        (("storage", "ram"), d.second, 579, 659),
    ):
        if any(key.startswith(prefix) for key in keys):
            rect = QRectF(x - 3, d.y(first) - pad, d.col + 6, d.y(last) - d.y(first) + 2 * pad)
            area |= QRegion(rect.toAlignedRect())
    if "mode" in keys:
        rect = QRectF(d.x - 3, d.y(911) - 3, 5 * d.mode_width + 6, 59 * d.sy + 6)
        area |= QRegion(rect.toAlignedRect())
    return area


class Motion:
    """One short, elapsed-time transition per changed reading, driven by one Qt timer."""

    def __init__(self, owner):
        self.owner = owner
        self.values = {}
        self.moves = {}
        self.timer = QTimer(owner)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.frame)

    def visible(self):
        return self.owner.page == "Home" and self.owner.isVisible() and not self.owner.isMinimized()

    def finish(self):
        self.timer.stop()
        for key, (_, target, _) in self.moves.items():
            self.values[key] = target
        self.moves.clear()

    def sample(self):
        self.retarget(snapshot(self.owner), monotonic())

    def retarget(self, readings, now):
        animate = self.visible()
        for key, target in readings.items():
            previous = self.values.get(key)
            move = self.moves.get(key)
            if move and move[1] == target and animate:
                # A later GPU callback must not restart an in-flight CPU transition.
                continue
            if animate and previous and previous != target and previous.compatible(target):
                self.moves[key] = previous, target, now
            else:
                self.moves.pop(key, None)
                self.values[key] = target
        if self.moves and not self.timer.isActive():
            self.timer.start()
        elif not self.moves:
            self.timer.stop()

    def frame(self):
        if not self.visible():
            self.finish()
            return
        now = monotonic()
        area = dirty_region(self.owner.frame.home, self.moves)
        for key, (start, target, began) in list(self.moves.items()):
            duration = 0.22 if key == "mode" else 0.42
            progress = max(0.0, (now - began) / duration)
            self.values[key] = start.toward(target, progress)
            if progress >= 1:
                del self.moves[key]
        if not self.moves:
            self.timer.stop()
        self.owner.update(area)
