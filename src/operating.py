"""Power modes of the G531GD. Only an explicit Manual apply calls pkexec."""

import logging
import subprocess
from pathlib import Path

import dbus
from PyQt6.QtCore import QObject, QProcess, pyqtSignal

import panel
from aura import PLATFORM, properties, proxy, read

logger = logging.getLogger(__name__)
PROFILE = "/sys/firmware/acpi/platform_profile"
AC = "/sys/class/power_supply/AC0/online"
PSTATE = Path("/sys/devices/system/cpu/intel_pstate")
WORKER = Path(__file__).with_name("manual_worker.py")
# asus-wmi maps THROTTLE_THERMAL_POLICY_OVERBOOST to performance.
NAMES = {2: "Senyap", 0: "Performa", 1: "Turbo"}
TIPS = {2: "Profil ASUS Quiet", 0: "Profil ASUS Balanced", 1: "ASUS Overboost · membutuhkan adaptor"}


def on_ac():
    return read(AC) == "1"


def current():
    name = read(PROFILE)
    return next((k for k, v in panel.PROFILES.items() if v.lower() == name), None)


def automatic():
    suffix = "Ac" if on_ac() else "Battery"
    data = properties(proxy()).GetAll(PLATFORM, timeout=3)
    if not data["ChangePlatformProfileOn" + suffix]:
        return current()
    mode = int(data["PlatformProfileOn" + suffix])
    return 0 if mode == 1 and not on_ac() else mode


def select(key):
    if key not in NAMES or panel.PROFILES[key].lower() not in read(PROFILE + "_choices").split():
        raise RuntimeError("Profil tidak tersedia pada firmware ini.")
    if key == 1 and not on_ac():
        raise RuntimeError("Sambungkan adaptor untuk menggunakan Turbo.")
    panel.verified(proxy(), PLATFORM, "PlatformProfile", dbus.UInt32(key))
    if current() != key:
        raise RuntimeError("Linux belum mengonfirmasi profil " + NAMES[key] + ".")
    return "Mode " + NAMES[key] + " aktif."


def next_key():
    available = read(PROFILE + "_choices").split()
    keys = [k for k in NAMES if panel.PROFILES[k].lower() in available and (k != 1 or on_ac())]
    if not keys:
        raise RuntimeError("Profil ASUS tidak terdeteksi.")
    active = current()
    return keys[(keys.index(active) + 1) % len(keys)] if active in keys else keys[0]


def cycle(callback=select):
    try:
        message = callback(next_key())
        result = 0
    except Exception as exc:
        logger.debug("Mode hotkey could not switch the platform profile", exc_info=True)
        message, result = str(exc), 1
    try:
        subprocess.run(
            [
                "/usr/bin/notify-send",
                "-a",
                "Armoury Crate",
                "-t",
                "1800",
                "-h",
                "string:x-canonical-private-synchronous:rog-g531gd",
                "Mode Pengoperasian",
                message,
            ],
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass
    return result


def capability():
    if read("/sys/class/dmi/id/board_name") != "G531GD" or not WORKER.is_file():
        return False
    if not Path("/usr/bin/pkexec").is_file() or read(PSTATE / "status") != "active":
        return False
    if not all(read(PSTATE / k).isdigit() for k in ("min_perf_pct", "max_perf_pct", "no_turbo")):
        return False
    return any(
        read(d / "name") == "asus"
        and (d / "device").resolve().name == "asus-nb-wmi"
        and (d / "pwm1_enable").is_file()
        and not (d / "pwm1").exists()
        for d in Path("/sys/class/hwmon").glob("hwmon*")
    )


class ManualSession(QObject):
    """A pipe is held open only for the lifetime of this particular manual session."""

    changed = pyqtSignal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self.output)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.failed)
        self.active = False
        self.stopping = False
        self.available = capability()
        self.request = None
        self.error = ""

    @property
    def running(self):
        return self.process.state() != QProcess.ProcessState.NotRunning

    def apply(self, cap, boost, full, ac):
        if not self.available:
            raise RuntimeError("Kontrol Manual tidak tersedia pada kernel ini.")
        if (cap is None) != (boost is None):
            raise ValueError("Parameter CPU tidak lengkap.")
        # A fan-only request must stay fan-only even if the CPU policy changes
        # while the authorization dialog is open.
        cpu_args = ["keep", "keep"] if cap is None else [str(cap), str(int(boost))]
        if self.running:
            if not self.active:
                raise RuntimeError("Menunggu autentikasi sebelumnya.")
            self.stop()
        profile = read(PROFILE)
        if ac != read(AC) or profile not in ("quiet", "balanced", "performance"):
            raise RuntimeError("Sumber daya atau profil berubah. Buka kembali Manual.")
        self.stopping = False
        self.request = (cap, boost, full, ac)
        self.error = ""
        # No user-writable imports or script file are loaded by the elevated interpreter.
        args = [
            "/usr/bin/python3",
            "-I",
            "-S",
            "-B",
            "-u",
            "-c",
            WORKER.read_text(),
            *cpu_args,
            str(int(full)),
            ac,
            profile,
        ]
        self.process.start("/usr/bin/pkexec", args)
        return "Konfirmasikan pengaturan Manual di dialog otorisasi Linux."

    def output(self):
        while self.process.canReadLine():
            if bytes(self.process.readLine()).strip() == b"READY" and not self.stopping:
                self.active = True
                self.changed.emit("Mode Manual aktif.")

    def failed(self, code):
        if code == QProcess.ProcessError.FailedToStart:
            self.error = "Tidak bisa membuka dialog otorisasi Linux."
            self.changed.emit(self.error)

    def finished(self, code, status):
        was_active, self.active = self.active, False
        details = bytes(self.process.readAllStandardError()).decode(errors="replace").strip()
        if code or status != QProcess.ExitStatus.NormalExit:
            self.error = (
                "Izin Manual dibatalkan atau ditolak."
                if code in (126, 127)
                else details.splitlines()[-1][:150]
                if details
                else "Mode Manual gagal."
            )
        elif not was_active and not self.stopping:
            self.error = "Pengaturan Manual tidak dikonfirmasi."
        message = self.error or ("Mode Manual berakhir. Kipas kembali otomatis." if was_active else "")
        if not self.stopping:
            self.changed.emit(message)

    def stop(self):
        if not self.running:
            return
        self.stopping = True
        self.process.closeWriteChannel()
        if not self.process.waitForFinished(3000) and self.running:
            raise RuntimeError("Tutup dialog otorisasi Manual terlebih dahulu.")
        if self.error:
            raise RuntimeError(self.error)
