"""Desktop controls for the local ROG Strix G531GD."""

import logging
import shutil
import subprocess
import sys
from collections import deque
from pathlib import Path

import dbus
from PyQt6.QtCore import QProcess, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QColorDialog,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

import aura
import lighting20
import telemetry
from aura import ARMOURY, AURA, PLATFORM, properties, proxy, read

logger = logging.getLogger(__name__)
UNIT = "rog-g531gd-lightbar.service"
ICON = str(Path(__file__).resolve().parent / "assets/rog/fearless-eye.svg")
PROFILES = {2: "Quiet", 0: "Balanced", 1: "Performance"}
MODES = {0: "Statis", 1: "Bernapas", 2: "Siklus pelangi", 3: "Gelombang pelangi", 9: "Denyut", 10: "Denyut"}
SPEED = {"Low": "Lambat", "Med": "Sedang", "High": "Cepat"}
DIRECTION = {"Right": "Kanan", "Left": "Kiri", "Up": "Atas", "Down": "Bawah"}
BAT = Path("/sys/class/power_supply/BAT0")
STYLE = """
QWidget { color:#f2f3f8; font: 14px "Inter"; }
QWidget#window { background:#101116; }
QFrame#card { background:#1b1d25; border:1px solid #2b2e38; border-radius:14px; }
QLabel#title { font: 700 21px "Inter"; }
QLabel#heading { font: 600 16px "Inter"; }
QLabel#dim { color:#adb2c3; font-size:13px; }
QLabel#caption { color:#b7bbcb; font: 600 12px "Inter"; }
QLabel#error { color:#ff8c9a; }
QPushButton, QSpinBox, QComboBox { background:#292c37; border:1px solid #393d4b;
  border-radius:8px; padding:8px 13px; min-height:18px; font-weight:500; }
QComboBox QAbstractItemView { background:#252833; selection-background-color:#7c2440; }
QPushButton:hover, QComboBox:hover { background:#373b49; border-color:#697185; }
QPushButton:checked { color:#ff9bb1; background:#462332; border:1px solid #ce4766; }
QPushButton#primary { background:#cf254d; border-color:#e63861; font-weight:600; }
QPushButton#primary:hover { background:#eb325c; }
QPushButton:disabled,QComboBox:disabled { color:#84889a; background:#21232a; border-color:#2b2d33; }
QPushButton:focus, QSpinBox:focus, QComboBox:focus { border-color:#e890a5; }
"""


def label(text, kind=""):
    w = QLabel(text)
    w.setObjectName(kind)
    return w


def layout(kind, *items, gap=12):
    box = kind()
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(gap)
    for w in items:
        if w is None:
            box.addStretch()
        elif isinstance(w, QWidget):
            box.addWidget(w)
        else:
            box.addLayout(w)
    return box


def row(*items, gap=12):
    return layout(QHBoxLayout, *items, gap=gap)


def column(*items, gap=12):
    return layout(QVBoxLayout, *items, gap=gap)


def card(*items):
    frame = QFrame()
    frame.setObjectName("card")
    box = column(*items, gap=13)
    box.setContentsMargins(19, 17, 19, 17)
    frame.setLayout(box)
    return frame


def combo(choices):
    w = QComboBox()
    for key, title in choices.items():
        w.addItem(title, key)
    return w


def number(path, divisor=1):
    try:
        return round(int(read(path)) / divisor)
    except ValueError:
        return None


def unit(value, suffix):
    return "—" if value is None else f"{value}{suffix}"


def service(*args):
    r = subprocess.run(
        ["/usr/bin/systemctl", "--user", *args, UNIT],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    if r.returncode and args[0] != "is-active":
        raise RuntimeError(r.stderr.strip() or "Gagal mengubah layanan light bar.")
    return not r.returncode


def verified(obj, interface, prop, value):
    pr = properties(obj)
    pr.Set(interface, prop, value, timeout=4)
    if pr.Get(interface, prop, timeout=3) != value:
        raise RuntimeError("Perangkat tidak mengonfirmasi perubahan " + prop + ".")


class Chart(QWidget):
    def __init__(self, color):
        super().__init__()
        self.values = deque(maxlen=60)
        self.color = QColor(color)
        self.setMinimumHeight(40)
        self.setMaximumHeight(66)

    def sample(self, value):
        self.values.append(value)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height() - 5
        p.setPen(QColor("#313440"))
        for y in (3, h // 2, h + 2):
            p.drawLine(0, y, w, y)
        line = QPainterPath()
        current = False
        for i, v in enumerate(self.values):
            if v is None:
                current = False
                continue
            x = 2 + (self.values.maxlen - len(self.values) + i) * (w - 4) / (self.values.maxlen - 1)
            y = 2 + h * (1 - max(0, min(v, 100)) / 100)
            if current:
                line.lineTo(x, y)
            else:
                line.moveTo(x, y)
            current = True
        p.setPen(QPen(self.color, 2.5))
        p.drawPath(line)
        if current:
            p.setBrush(self.color)
            p.drawEllipse(QRectF(x - 2, y - 2, 4, 4))
        p.end()


class Lighting(QWidget):
    def __init__(self):
        super().__init__()
        self.color = QColor("magenta")
        self.rainbow = False
        self.bar = True
        self.setMinimumHeight(124)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(min(1, self.width() / 340), 1)
        grad = QLinearGradient(-140, 0, 140, 0)
        colors = (
            ["#ff3252", "#ffa731", "#75f59c", "#2dbeff", "#9755ff", "#ff52c3"]
            if self.rainbow
            else [self.color] * 2
        )
        for i, color in enumerate(colors):
            grad.setColorAt(i / (len(colors) - 1), QColor(color))
        p.setPen(QPen(QColor("#464958"), 1.2))
        p.setBrush(QColor("#111217"))
        p.drawRoundedRect(QRectF(-155, -58, 310, 112), 10, 10)
        p.setBrush(grad)
        p.setPen(Qt.PenStyle.NoPen)
        for y in range(5):
            for x in range(18):
                if y == 4 and 4 <= x < 9:
                    continue
                p.drawRoundedRect(
                    QRectF(-143 + x * 16, -47 + y * 13, 92 if (x, y) == (3, 4) else 12, 9), 2, 2
                )
        p.setBrush(QColor("#2c303d"))
        p.drawRoundedRect(QRectF(-70, 21, 74, 24), 3, 3)
        if self.bar:
            p.setBrush(grad)
            for size, alpha in [(12, 0.12), (7, 0.24), (3, 1)]:
                p.setOpacity(alpha)
                p.drawRoundedRect(QRectF(-146, 54 - size / 2, 292, size), 2, 2)
        p.end()


class Panel(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("window")
        self.setWindowTitle("ROG G531GD • Control Center")
        self.setWindowIcon(QIcon(ICON))
        self.resize(940, 600)
        self.status = label("", "dim")
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(21)
        self.status.setMinimumWidth(50)
        self.cpu_name = telemetry.cpu_model()
        self.gpu_device = telemetry.display_device()
        self.gpu_name = telemetry.pci_gpu_name(self.gpu_device)
        self.vram_mib = None
        self.uses_nvidia = (
            self.gpu_device is not None and read(self.gpu_device / "vendor") == telemetry.NVIDIA
        )
        self.pages = QStackedWidget()
        self.pages.addWidget(self.dashboard())
        self.pages.addWidget(self.lighting())
        self.pages.addWidget(self.power())
        self.aura_page.setEnabled(False)
        tabs = []
        self.nav = QButtonGroup(self)
        for i, name in enumerate(["Monitor", "Aura RGB", "Daya dan layar"]):
            b = self.button(name, lambda idx=i: self.show_tab(idx))
            b.setCheckable(True)
            self.nav.addButton(b, i)
            tabs.append(b)
        tabs[0].setChecked(True)
        self.setup_window(tabs)
        self.last_cpu = None
        self.hw = {read(d / "name"): d for d in Path("/sys/class/hwmon").glob("hwmon*")}
        self.cpu_mhz = self.cpu_max_mhz = self.gpu_fan = None
        self.cpu_rail, self.gpu_rail = telemetry.voltage_inputs(self.hw)
        self.cpu_voltage = self.gpu_voltage = self.gpu_power = "--"
        self.dram_clock = telemetry.dram_clock()
        self.ram_rate = self.configured_rate = telemetry.configured_ram_rate()
        self.disk_usage = None
        self.disk_free = self.mem_free = "--"
        self.fan_peaks = {}
        self.fan_cpu_peak = self.fan_gpu_peak = "--"
        self.clocks = (None, None, None)
        self.gpu = QProcess(self)
        self.gpu.finished.connect(self.gpu_done)
        self.gpu.errorOccurred.connect(self.gpu_error)
        self.gpu_timer = QTimer(self, singleShot=True)
        self.gpu_timer.timeout.connect(self.gpu.kill)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.run(self.load_platform)
        self.tick()

    def setup_window(self, tabs):
        logo = QLabel()
        logo.setPixmap(
            QPixmap(ICON).scaled(
                50, 50, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
        )
        brand = column(label("ROG Strix G", "title"), label("G531GD    /    Kali Linux", "dim"), gap=3)
        header = row(logo, brand, None, *tabs, gap=9)
        native = self.button("ROG Control Center  ↗", self.open_native)
        native.setFixedWidth(208)
        main = column(header, self.pages, row(self.status, native), gap=16)
        main.setContentsMargins(22, 16, 22, 16)
        self.setLayout(main)

    def button(self, text, action, primary=False):
        b = QPushButton(text)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda _: self.run(action))
        if primary:
            b.setObjectName("primary")
        return b

    def run(self, action):
        try:
            message = action()
            if isinstance(message, str):
                self.status.setStyleSheet("color:#adb2c3")
                self.status.setText(message)
        except Exception as exc:
            logger.debug("Panel action failed", exc_info=True)
            self.status.setStyleSheet("color:#ff95a8")
            self.status.setText(str(exc)[:155])

    def open_native(self):
        if not QProcess.startDetached(str(Path(__file__).resolve().with_name("rog-native")), [])[0]:
            raise RuntimeError("ROG Control Center gagal dibuka.")

    def show_tab(self, i):
        if self.pages.currentIndex() != i:
            self.last_cpu = None
            for _, _, _, chart in self.tiles.values():
                chart.values.clear()
        self.pages.setCurrentIndex(i)
        if i == 1:
            return self.load_aura()
        if not i:
            self.tick()
        return self.load_platform()

    def dashboard(self):
        self.tiles = {}
        self.details = {}
        tiles = row()
        self.tile_names = {}
        for key, name, accent in [
            ("CPU", self.cpu_name, "#ff597a"),
            ("GPU", self.gpu_name or "--", "#52dfcc"),
            ("RAM", "Memori sistem", "#ad90ff"),
        ]:
            value, detail, foot = label("—"), label("—", "dim"), label("—", "dim")
            value.setStyleSheet(f'color:{accent}; font:700 32px "Inter";')
            chart = Chart(accent)
            self.tiles[key] = (value, detail, foot, chart)
            self.details[key] = label("—", "dim")
            title = self.tile_names[key] = label(name, "heading")
            title.setTextFormat(Qt.TextFormat.PlainText)
            title.setWordWrap(True)
            tiles.addWidget(
                card(
                    row(label(key, "heading"), None, detail), value, chart, title, self.details[key], foot
                ),
                1,
            )
        self.profiles = {}
        choices = row()
        for key, name in PROFILES.items():
            b = self.button(name, lambda k=key: self.set_profile(k))
            b.setCheckable(True)
            self.profiles[key] = b
            choices.addWidget(b, 1)
        self.battery = label("", "heading")
        self.source = label("", "dim")
        page = QWidget()
        profile = card(
            label("Profil performa", "heading"),
            choices,
            label("Kipas mengikuti profil firmware ASUS.", "dim"),
        )
        power = card(
            row(label("Baterai", "heading"), None, self.battery),
            self.source,
            self.button("Atur daya dan layar", lambda: self.nav.button(2).click()),
        )
        lower = row()
        lower.addWidget(profile, 3)
        lower.addWidget(power, 2)
        page.setLayout(column(tiles, lower))
        return page

    def tile(self, key, load, detail, foot):
        value, info, sub, chart = self.tiles[key]
        value.setText(unit(load, "%"))
        info.setText(detail)
        sub.setText(foot)
        chart.sample(load)

    def tick(self):
        if (self.pages.currentIndex() and not getattr(self, "monitor_active", False)) or self.isMinimized():
            self.last_cpu = None
            return
        self.sample_cpu_and_fans()
        self.sample_memory()
        self.query_gpu()
        current = read("/sys/firmware/acpi/platform_profile")
        for key, b in self.profiles.items():
            b.setChecked(current == PROFILES[key].lower())
        self.battery.setText(unit(number(BAT / "capacity"), "%"))
        source = "Adaptor" if read("/sys/class/power_supply/AC0/online") == "1" else "Baterai"
        self.source.setText(
            f"{source}    /    Batas pengisian {read(BAT / 'charge_control_end_threshold')}%"
        )

    def sample_cpu_and_fans(self):
        pct, self.last_cpu = telemetry.cpu_usage(read("/proc/stat"), self.last_cpu)
        temp = number(self.hw.get("coretemp", Path("/nonexistent")) / "temp1_input", 1000)
        fans = self.hw.get("asus", Path("/nonexistent"))
        cpu_fan = number(fans / "fan1_input")
        self.gpu_fan = number(fans / "fan2_input")
        for key, rpm in (("CPU", cpu_fan), ("GPU", self.gpu_fan)):
            if rpm is not None and rpm >= 0:
                self.fan_peaks[key] = max(rpm, self.fan_peaks.get(key, 0))
        self.fan_cpu_peak = unit(self.fan_peaks.get("CPU"), " RPM")
        self.fan_gpu_peak = unit(self.fan_peaks.get("GPU"), " RPM")
        self.cpu_voltage = telemetry.voltage(self.cpu_rail)
        freq = self.cpu_mhz = number("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq", 1000)
        self.cpu_max_mhz = number("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq", 1000)
        self.details["CPU"].setText(
            f"CPU 0    {freq / 1000:.2f} GHz" if freq else "Frekuensi tidak tersedia"
        )
        self.tile("CPU", pct, unit(temp, " °C"), "Kipas CPU   " + unit(cpu_fan, " RPM"))

    def sample_memory(self):
        self.ram_rate = telemetry.ram_rate(self.dram_clock, self.configured_rate)
        mem = telemetry.memory_gib(read("/proc/meminfo"))
        if mem:
            total, available = mem
            used = total - available
            self.mem_free = f"{available:.1f} GiB"
            self.details["RAM"].setText(self.mem_free + " tersedia")
            self.tile("RAM", round(100 * used / total), f"{total:.1f} GiB", f"{used:.1f} GiB terpakai")
        else:
            self.mem_free = "--"
            self.details["RAM"].setText("Tidak tersedia")
            self.tile("RAM", None, "--", "--")
        try:
            self.disk_usage = shutil.disk_usage("/")
            self.disk_free = f"{self.disk_usage.free / 2**30:.1f} GiB"
        except OSError:
            self.disk_usage = None
            self.disk_free = "--"

    def query_gpu(self):
        if self.gpu.state() != QProcess.ProcessState.NotRunning:
            return
        reason = telemetry.gpu_unavailable(self.gpu_device)
        if reason:
            self.gpu_values(None, None, reason)
            return
        if not self.uses_nvidia:
            if self.vram_mib is None:
                self.vram_mib = telemetry.drm_vram_mib(self.gpu_device)
            self.gpu_values(None, None, "Tidak tersedia")
            return
        self.gpu_timer.start(1700)
        self.gpu.start(
            "/usr/bin/nvidia-smi",
            [
                "-i",
                self.gpu_device.name,
                "--query-gpu=" + telemetry.GPU_FIELDS,
                "--format=csv,noheader,nounits",
            ],
        )

    def gpu_values(self, load, temp, reason="", memory="—"):
        if reason:
            self.clocks = (None, None, None)
            self.gpu_voltage = self.gpu_power = "--"
        self.details["GPU"].setText("VRAM    " + memory)
        self.tile("GPU", load, reason or unit(temp, " °C"), "Kipas GPU   " + unit(self.gpu_fan, " RPM"))

    def gpu_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.gpu_timer.stop()
            self.gpu_values(None, None, "Tidak tersedia")

    def gpu_done(self, exit_code, exit_status):
        self.gpu_timer.stop()
        self.gpu.readAllStandardError()
        output = bytes(self.gpu.readAllStandardOutput()).decode("utf-8", "replace")
        reason = telemetry.gpu_unavailable(self.gpu_device)
        sample = telemetry.parse_gpu(output)
        if reason or exit_code or exit_status != QProcess.ExitStatus.NormalExit or sample is None:
            self.gpu_values(None, None, reason or "Tidak tersedia")
            return
        # Keep the last valid identification when a sensor temporarily returns N/A.
        if sample.name and sample.name != self.gpu_name:
            self.gpu_name = sample.name
            self.tile_names["GPU"].setText(self.gpu_name)
        self.vram_mib = sample.total_mib or self.vram_mib
        self.clocks = sample.clocks
        self.gpu_power = sample.power
        self.gpu_voltage = telemetry.gpu_voltage(self.gpu_device, self.gpu_rail)
        self.gpu_values(sample.load, sample.temperature, memory=sample.memory)

    def showEvent(self, event):
        super().showEvent(event)
        # The tray may still own this window after closeEvent stopped the sampler.
        if not self.timer.isActive() and not self.isMinimized():
            self.last_cpu = None
            self.timer.start()
            self.tick()

    def closeEvent(self, event):
        self.timer.stop()
        if self.gpu.state() != QProcess.ProcessState.NotRunning:
            self.gpu.kill()
            self.gpu.waitForFinished(500)
        super().closeEvent(event)

    def set_profile(self, key):
        try:
            verified(proxy(), PLATFORM, "PlatformProfile", dbus.UInt32(key))
        finally:
            self.tick()
        return f"Profil {PROFILES[key]} aktif."

    def lighting(self):
        self.preview = Lighting()
        self.sync = self.button("Ikuti keyboard", self.toggle_sync)
        self.sync.setCheckable(True)
        self.power_text = label("", "dim")
        self.power_text.setWordWrap(True)
        self.mode = combo({})
        self.mode.currentIndexChanged.connect(self.select_effect)
        self.colors = [self.button("", lambda i=i: self.pick(i)) for i in range(2)]
        self.speed, self.direction = combo(SPEED), combo(DIRECTION)
        self.bright = combo({0: "Mati", 1: "Rendah", 2: "Sedang", 3: "Tinggi"})
        self.bright.activated.connect(lambda _: self.run(self.brightness))
        self.resync = self.button("Sinkronkan ulang", lambda: aura.synchronize(True))
        left = card(
            label("Pratinjau Aura", "heading"),
            self.preview,
            row(label("Kecerahan"), None, self.bright),
            row(label("Light bar", "heading"), None, self.sync),
            self.power_text,
            self.resync,
        )
        right = card(
            label("Efek keyboard", "heading"),
            self.mode,
            row(*self.colors),
            row(label("Kecepatan"), None, self.speed),
            row(label("Arah"), None, self.direction),
            None,
            self.button("Terapkan efek", self.apply_effect, True),
        )
        self.aura_page = QWidget()
        self.aura_page.setLayout(row(left, right))
        return self.aura_page

    def load_aura(self):
        self.aura_page.setEnabled(False)
        obj, state = aura.controller()
        self.effects = obj.AllModeData(dbus_interface=AURA, timeout=3)
        self.mode.blockSignals(True)
        self.mode.clear()
        for k in self.effects:
            if k in MODES and (
                k in state["SupportedBasicModes"] or (k == 9 and 10 in state["SupportedBasicModes"])
            ):
                self.mode.addItem(MODES[k], int(k))
        selected = self.mode.findData(int(state["LedMode"]))
        if selected < 0 and 10 == state["LedMode"]:
            selected = self.mode.findData(9)
        self.mode.setCurrentIndex(selected)
        self.mode.blockSignals(False)
        if selected < 0:
            raise RuntimeError("Mode Aura belum didukung panel ini.")
        self.bright.setCurrentIndex(self.bright.findData(int(state["Brightness"])))
        self.select_effect()
        self.sync_state()
        self.aura_page.setEnabled(True)
        return "Kecerahan langsung berubah. Klik Terapkan efek untuk menyimpan warna."

    def sync_state(self):
        on = service("is-active") and lighting20.load()[lighting20.source() + "_bar"]
        self.sync.setChecked(on)
        self.sync.setText("Ikuti keyboard" if on else "Aktifkan sinkronisasi")
        self.resync.setEnabled(on)
        if self.preview is not None:
            self.preview.bar = on
            self.preview.update()
        self.power_text.setText(
            "Zona lampu aktif untuk sumber listrik ini."
            if on
            else "Zona lampu nonaktif untuk sumber listrik ini."
        )

    def toggle_sync(self):
        on = self.sync.isChecked()
        try:
            lighting20.change(lighting20.source() + "_bar", on)
            return "Light bar aktif." if on else "Light bar nonaktif."
        finally:
            self.sync_state()

    def brightness(self):
        obj, _ = aura.controller()
        try:
            verified(obj, AURA, "Brightness", dbus.UInt32(self.bright.currentData()))
        finally:
            self.bright.setCurrentIndex(int(properties(obj).Get(AURA, "Brightness", timeout=3)))
        return "Kecerahan diperbarui."

    def select_effect(self, *_):
        k = self.mode.currentData()
        if k is None:
            return
        _, _, c1, c2, speed, direction = self.effects[k]
        self.palette_rgb = [QColor(*c1), QColor(*c2)]
        self.speed.setCurrentIndex(self.speed.findData(str(speed)))
        self.direction.setCurrentIndex(self.direction.findData(str(direction)))
        self.speed.setEnabled(k != 0)
        self.direction.setEnabled(k == 3)
        self.colors[0].setEnabled(k not in (2, 3))
        self.colors[1].setEnabled(k == 1)
        if self.preview is not None:
            self.preview.rainbow = k in (2, 3)
        self.paint_colors()

    def pick(self, i):
        color = QColorDialog.getColor(self.palette_rgb[i], self, "Pilih warna Aura")
        if color.isValid():
            self.palette_rgb[i] = color
            self.paint_colors()

    def paint_colors(self):
        for i, (b, c) in enumerate(zip(self.colors, self.palette_rgb)):
            b.setText(c.name().upper() if b.isEnabledTo(self.aura_page) else "—")
            ink = "#101116" if c.red() * 0.299 + c.green() * 0.587 + c.blue() * 0.114 > 100 else "white"
            b.setStyleSheet(
                "QPushButton:enabled {background:"
                + c.name()
                + ";color:"
                + ink
                + ";border:1px solid #777b88;}"
            )
            b.setToolTip("Pilih warna " + str(i + 1))
        if self.preview is not None:
            self.preview.color = self.palette_rgb[0]
            self.preview.update()

    def apply_effect(self):
        k = self.mode.currentData()
        obj, state = aura.controller()
        if k is None or k not in self.effects:
            raise RuntimeError("Pilih efek yang didukung.")
        if not state["Brightness"]:
            raise RuntimeError("Naikkan kecerahan dahulu untuk menerapkan efek.")
        colors = [dbus.Struct(tuple(map(dbus.Byte, c.getRgb()[:3]))) for c in self.palette_rgb]
        value = dbus.Struct(
            (
                dbus.UInt32(k),
                dbus.UInt32(0),
                *colors,
                self.speed.currentData(),
                self.direction.currentData(),
            ),
            signature="uu(yyy)(yyy)ss",
        )
        verified(obj, AURA, "LedModeData", value)
        self.effects[k] = value
        if service("is-active"):
            aura.synchronize()
        return "Efek Aura tersimpan."

    def power(self):
        self.limit = QSpinBox()
        self.limit.setRange(20, 100)
        self.limit.setSuffix(" %")
        self.limit.setMinimumWidth(108)
        self.limit.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.limit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        presets = row()
        for n in (60, 80, 100):
            presets.addWidget(self.button(f"{n}%", lambda n=n: self.limit.setValue(n)), 1)
        self.amount = label("", "title")
        self.full = label("", "dim")
        self.auto = {}
        lines = []
        for key, name in [("Ac", "Dengan adaptor"), ("Battery", "Dengan baterai")]:
            self.auto[key] = combo({None: "Tetap", **PROFILES})
            lines.append(row(label(name), None, self.auto[key]))
        left = card(
            label("Baterai", "heading"),
            self.amount,
            self.full,
            row(label("Batas pengisian"), None, self.limit),
            presets,
            self.button("Simpan batas", self.set_limit),
            None,
        )
        self.switches = {}
        attrs = []
        for name, title in [("panel_overdrive", "Panel overdrive"), ("boot_sound", "Suara saat boot")]:
            b = self.button("", lambda n=name: self.toggle_attr(n))
            b.setCheckable(True)
            self.switches[name] = b
            attrs.append(row(label(title), None, b))
        right = column(
            card(
                label("Profil otomatis", "heading"),
                *lines,
                self.button("Simpan profil", self.set_auto, True),
            ),
            card(label("Pengaturan perangkat", "heading"), *attrs),
        )
        self.power_page = QWidget()
        self.power_page.setLayout(row(left, right))
        return self.power_page

    def load_platform(self):
        self.power_page.setEnabled(False)
        for button in self.profiles.values():
            button.setEnabled(False)
        data = properties(proxy()).GetAll(PLATFORM, timeout=3)
        for key, b in self.profiles.items():
            b.setEnabled(key in data["PlatformProfileChoices"])
        for key, w in self.auto.items():
            for i in range(1, w.count()):
                w.model().item(i).setEnabled(w.itemData(i) in data["PlatformProfileChoices"])
            w.setCurrentIndex(
                w.findData(int(data["PlatformProfileOn" + key]))
                if data["ChangePlatformProfileOn" + key]
                else 0
            )
        self.limit.setValue(data["ChargeControlEndThreshold"])
        self.amount.setText(unit(number(BAT / "capacity"), "%") + " terisi")
        energy = number(BAT / "energy_full", 1000)
        design = number(BAT / "energy_full_design", 1000)
        if energy and design:
            self.full.setText(
                f"Kapasitas penuh   {energy / 1000:.1f} Wh\nKapasitas desain   {design / 1000:.1f} Wh"
            )
        for name in self.switches:
            self.attr_state(name)
        self.power_page.setEnabled(True)
        if not self.pages.currentIndex():
            return "Grafik penggunaan selama 60 detik terakhir. Pembaruan setiap detik."
        return "Pilih Tetap untuk mempertahankan profil saat sumber daya berubah."

    def set_limit(self):
        verified(proxy(), PLATFORM, "ChargeControlEndThreshold", dbus.Byte(self.limit.value()))
        return "Batas pengisian tersimpan."

    def set_auto(self):
        obj = proxy()
        data = properties(obj).GetAll(PLATFORM, timeout=3)
        active = "Ac" if read("/sys/class/power_supply/AC0/online") == "1" else "Battery"
        desired = {key: w.currentData() for key, w in self.auto.items()}
        # asusd 6.3.2 applies a new AC preference even on battery.
        # Restore the appropriate live profile after editing an inactive source.
        live = data["PlatformProfile"]
        touched = False
        try:
            for key, value in desired.items():
                flag, prop = "ChangePlatformProfileOn" + key, "PlatformProfileOn" + key
                enabled = value is not None
                profile_changed = enabled and value != data[prop]
                if profile_changed:
                    touched = True
                    verified(obj, PLATFORM, prop, dbus.UInt32(value))
                if bool(data[flag]) != enabled:
                    verified(obj, PLATFORM, flag, dbus.Boolean(enabled))
                if key == active and enabled and (profile_changed or not data[flag]):
                    live = value
                    touched = True
        finally:
            if touched and properties(obj).Get(PLATFORM, "PlatformProfile", timeout=3) != live:
                verified(obj, PLATFORM, "PlatformProfile", dbus.UInt32(live))
        return "Profil otomatis tersimpan."

    def attr_state(self, name):
        b = self.switches[name]
        try:
            attrs = properties(proxy(aura.ROOT + "/asus_armoury/" + name)).GetAll(ARMOURY, timeout=3)
            b.setEnabled(set(attrs["PossibleValues"]) == {0, 1})
            b.setChecked(bool(attrs["CurrentValue"]))
            b.setText("Aktif" if b.isChecked() else "Mati")
        except dbus.DBusException:
            b.setEnabled(False)
            b.setText("Tidak tersedia")

    def toggle_attr(self, name):
        obj = proxy(aura.ROOT + "/asus_armoury/" + name)
        try:
            verified(obj, ARMOURY, "CurrentValue", dbus.Int32(int(self.switches[name].isChecked())))
        finally:
            self.attr_state(name)
        return "Pengaturan perangkat diperbarui."


def application():
    app = QApplication(sys.argv)
    app.setDesktopFileName("rog-g531gd")
    app.setWindowIcon(QIcon(ICON))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    return app


if __name__ == "__main__":
    app = application()
    panel = Panel()
    panel.show()
    sys.exit(app.exec())
