"""Read-only Linux telemetry for the G531GD dashboard."""

import csv
import math
import re
from dataclasses import dataclass
from pathlib import Path

NVIDIA = "0x10de"
GPU_FIELDS = (
    "utilization.gpu,temperature.gpu,memory.used,memory.total,"
    "clocks.gr,clocks.max.gr,clocks.mem,power.draw,name"
)


def _read(path):
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return ""


@dataclass(frozen=True)
class Laptop:
    name: str
    model: str

    @property
    def label(self):
        if self.model and self.model.casefold() not in self.name.casefold():
            return f"{self.name} ({self.model})"
        return self.name


def laptop_identity(dmi=Path("/sys/class/dmi/id"), prefs=None):
    """Read display labels once. Never use these aliases to authorize hardware access."""

    def clean(value):
        text = " ".join(value.split()) if isinstance(value, str) else ""
        if (
            text.casefold().rstrip(".")
            in {
                "unknown",
                "none",
                "default string",
                "to be filled by o.e.m",
                "system product name",
                "system family",
                "base board product name",
            }
            or "<" in text
            or ">" in text
        ):
            return ""
        return text[:80]

    family = clean(_read(dmi / "product_family"))
    product = clean(_read(dmi / "product_name"))
    board = clean(_read(dmi / "board_name"))
    # ASUS often repeats the board twice, e.g. "ROG Strix G15 G513RC_G513RC".
    product = re.sub(r"\b([A-Z0-9-]+)_\1$", r"\1", product, flags=re.IGNORECASE)
    model = board
    if not model:
        code = re.search(r"\b(G\d{3}[A-Z0-9]+)$", product, re.IGNORECASE)
        model = code.group(1).upper() if code else ""
    name = product
    if model:
        name = re.sub(rf"(?:^|[ _]){re.escape(model)}$", "", product, flags=re.IGNORECASE)
    if not name or family.casefold().startswith(name.casefold() + " "):
        name = family
    if (
        board.upper() == "G531GD"
        and _read(dmi / "sys_vendor").upper().startswith("ASUS")
        and name.casefold() in ("", "rog strix", "rog")
    ):
        name = "ROG Strix G"
    if prefs is not None and re.fullmatch(r"[A-Za-z0-9.-]+", board):
        name = clean(prefs.value(f"displayName/{board.upper()}", "")) or name
    return Laptop(name or model or "Laptop", model)


def cpu_model(cpuinfo=Path("/proc/cpuinfo")):
    """Read the processor brand string once, preserving the reported base frequency."""
    for line in _read(cpuinfo).splitlines():
        key, _, value = line.partition(":")
        if key.strip().lower() in {"model name", "cpu model"} and value.strip():
            return " ".join(value.split())
    return "CPU --"


def cpu_usage(stat, previous):
    fields = stat.partition("\n")[0].split()
    if len(fields) < 5 or fields[0] != "cpu":
        return None, None
    try:
        counters = list(map(int, fields[1:9]))
    except ValueError:
        return None, None
    total, idle = sum(counters), sum(counters[3:5])
    percent = None
    if previous and total > previous[0]:
        busy = 1 - (idle - previous[1]) / (total - previous[0])
        percent = round(100 * max(0, min(1, busy)))
    return percent, (total, idle)


def memory_gib(meminfo):
    values = dict(re.findall(r"^(MemTotal|MemAvailable):\s+(\d+) kB", meminfo, re.MULTILINE))
    total = int(values.get("MemTotal", 0))
    available = int(values.get("MemAvailable", -1))
    if total > 0 and 0 <= available <= total:
        return total / 2**20, available / 2**20
    return None


def configured_ram_rate(dmi=Path("/run/udev/data/+dmi:id")):
    """Report configured transfer rate, never the nominal rating on the DIMMs."""
    rates = {
        int(rate)
        for rate in re.findall(
            r"^E:MEMORY_DEVICE_\d+_CONFIGURED_SPEED_MTS=(\d+)$", _read(dmi), re.MULTILINE
        )
        if 0 < int(rate) < 65535
    }
    if len(rates) != 1:
        return "--"
    return f"{rates.pop()} MT/s (BIOS)"


def dram_clock(devfreq=Path("/sys/class/devfreq")):
    for device in devfreq.glob("*"):
        if _read(device / "name").lower() in {"dram", "ddr", "ddr4", "dmc"}:
            return device / "cur_freq"
    return None


def ram_rate(clock, configured):
    hz = _read(clock) if clock else ""
    if hz.isdigit() and int(hz) >= 1_000_000:
        return f"{round(int(hz) / 1_000_000)} MHz"
    return configured


def _rails(directory):
    for label in directory.glob("in[0-9]*_label"):
        rail = re.sub("[^a-z0-9]", "", _read(label).lower())
        yield rail, label.with_name(label.name.replace("_label", "_input"))


def voltage_inputs(hwmon):
    """Match only named core rails. BAT0/in0_input and CPU VID are not Vcore."""
    cpu = gpu = None
    for name, directory in hwmon.items():
        if name in {"nvidia", "nouveau", "amdgpu", "i915", "xe"}:
            # Probing a PCI GPU's hwmon can wake it even before runtime_status is checked.
            continue
        for rail, path in _rails(directory):
            if rail in {"vcore", "cpuvcore", "vcorecpu", "cpucorevoltage", "vddcrcpu"}:
                cpu = path
            elif rail in {"gpuvcore", "vcoregpu", "gpucorevoltage", "vgpu"}:
                gpu = path
    return cpu, gpu


def gpu_voltage(device, board_rail):
    """Check the discrete GPU's own hwmon only after a successful active query."""
    for directory in device.glob("hwmon/hwmon*"):
        for rail, path in _rails(directory):
            if rail in {"vcore", "vddgfx", "vddc", "gpuvcore", "gpucorevoltage"}:
                value = voltage(path)
                if value != "--":
                    return value
    return voltage(board_rail)


def voltage(channel):
    millivolts = _read(channel) if channel else ""
    if millivolts.isdigit() and 0 < int(millivolts) < 3000:
        return f"{int(millivolts) / 1000:.3f} V"
    return "--"


def display_device(pci=Path("/sys/bus/pci/devices")):
    """Use the monitor's NVIDIA adapter, falling back to a 3D controller or other display."""
    candidates = []
    for device in pci.glob("*"):
        kind = _read(device / "class")
        if not kind.startswith("0x03"):
            continue
        if _read(device / "vendor") == NVIDIA:
            priority = 0
        elif kind.startswith("0x0302") or (device / "mem_info_vram_total").exists():
            priority = 1
        else:
            priority = 2
        candidates.append((priority, device))
    return min(candidates)[1] if candidates else None


def pci_gpu_name(device, udev=Path("/run/udev/data")):
    """Use the cached PCI description even when the graphics driver is asleep."""
    if device is None:
        return ""
    data = _read(udev / ("+pci:" + device.name))
    match = re.search(r"^E:ID_MODEL_FROM_DATABASE=(.+)$", data, re.MULTILINE)
    if not match:
        return ""
    model = match.group(1).strip()
    # Prefer the bracketed model over the chip's internal code.
    marketing = re.search(r"\[([^\]]+)\]$", model)
    if marketing:
        model = marketing.group(1)
    vendor = {NVIDIA: "NVIDIA", "0x1002": "AMD", "0x8086": "Intel"}.get(_read(device / "vendor"))
    if vendor and not model.lower().startswith(vendor.lower()):
        return f"{vendor} {model}"
    return model


def drm_vram_mib(device):
    """Read the driver's total VRAM, never the visible aperture or shared system RAM."""
    size = _read(device / "mem_info_vram_total")
    if size.isdecimal() and int(size) >= 2**20:
        return int(size) // 2**20
    return None


def gpu_caption(name, total_mib):
    capacity = "--"
    if total_mib:
        capacity = f"{total_mib // 1024} GiB" if total_mib % 1024 == 0 else f"{total_mib} MiB"
    return f"{name or 'GPU --'} · VRAM {capacity}"


def gpu_unavailable(device):
    """Empty only if it is appropriate to start a query for this PCI device."""
    if device is not None:
        runtime = _read(device / "power/runtime_status")
        state = _read(device / "power_state")
        if runtime == "active" and state in {"D0", ""}:
            return ""
        if runtime in {"suspending", "suspended", "resuming"} or state.startswith("D3"):
            return "Nonaktif"
    return "Tidak tersedia"


@dataclass(frozen=True)
class GpuSample:
    load: int | None
    temperature: int | None
    memory: str
    clocks: tuple[int | None, int | None, int | None]
    power: str
    name: str
    total_mib: int | None


def parse_gpu(output):
    """A single unavailable NVIDIA field must not blank the other live readings."""
    lines = output.strip().splitlines()
    if len(lines) != 1:
        return None
    try:
        fields = next(csv.reader(lines, skipinitialspace=True, strict=True))
    except csv.Error:
        return None
    if len(fields) != 9:
        return None

    def integer(field):
        return int(field) if field.strip().isdigit() else None

    load, temp, used, total, core, maximum, memory = map(integer, fields[:7])
    if load is not None and load > 100:
        load = None
    vram = f"{used} / {total} MiB" if total and used is not None and used <= total else "—"
    try:
        watts = float(fields[7])
    except ValueError:
        watts = None
    power = f"{watts:.1f} W" if watts is not None and math.isfinite(watts) and watts >= 0 else "--"
    name = " ".join(fields[8].split())
    if name.strip("[]").lower() in {"n/a", "not supported", "unknown"}:
        name = ""
    return GpuSample(load, temp, vram, (core, maximum, memory), power, name, total or None)
