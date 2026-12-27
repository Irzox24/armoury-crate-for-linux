"""G531GD Manual session. Run isolated with pkexec and the panel's stdin pipe."""

import fcntl
import os
import select
import signal
import stat
import sys
from pathlib import Path

SYS = Path("/sys")


def read(path):
    return path.read_text(encoding="ascii").strip()


def set_checked(path, value):
    path.write_text(value + "\n", encoding="ascii")
    if read(path) != value:
        raise RuntimeError(f"Kernel tidak menerapkan {path.name}.")


def devices():
    dmi = SYS / "class/dmi/id"
    wmi = SYS / "devices/platform/asus-nb-wmi"
    cpu = SYS / "devices/system/cpu/intel_pstate"
    ac = SYS / "class/power_supply/AC0"
    if (
        read(dmi / "sys_vendor") != "ASUSTeK COMPUTER INC."
        or read(dmi / "board_name") != "G531GD"
        or (wmi / "driver").resolve() != SYS / "bus/platform/drivers/asus-nb-wmi"
        or read(cpu / "status") != "active"
        or read(ac / "type") != "Mains"
    ):
        raise RuntimeError("Mode Manual memerlukan G531GD, asus-nb-wmi dan intel_pstate aktif.")
    # asus-wmi exposes pwm1 on AGFN. Only SPEC83 uses 0=full, 2=auto here.
    fans = [p for p in (wmi / "hwmon").glob("hwmon[0-9]*") if read(p / "name") == "asus"]
    if (
        len(fans) != 1
        or (fans[0] / "pwm1").exists()
        or read(fans[0] / "fan1_label") != "cpu_fan"
        or read(fans[0] / "fan2_label") != "gpu_fan"
    ):
        raise RuntimeError("Kontrol kipas ASUS SPEC83 tidak terdeteksi.")
    return cpu, fans[0], ac / "online"


def session(args, stopped):
    fan_only = tuple(args[:2]) == ("keep", "keep")
    if (
        len(args) != 5
        or any(x not in ("0", "1") for x in args[2:4])
        or (
            not fan_only
            and (
                not 1 <= len(args[0]) <= 3
                or not args[0].isascii()
                or not args[0].isdigit()
                or args[1] not in ("0", "1")
            )
        )
        or args[4] not in ("quiet", "balanced", "performance")
    ):
        raise RuntimeError("Parameter mode Manual tidak valid.")
    cap, boost, full, online, profile = args
    cpu, fans, power = devices()
    limit, turbo = cpu / "max_perf_pct", cpu / "no_turbo"
    # Both fan controls address the same firmware bit on this model. The
    # driver's individual pwm*_enable readbacks are only cached requests.
    fan, other = fans / "pwm1_enable", fans / "pwm2_enable"
    desired = {fan: "0" if full == "1" else "2"}
    if not fan_only:
        desired[limit] = str(int(cap))
        desired[turbo] = "0" if boost == "1" else "1"
    # Share one lock with legacy Manual sessions. Only paths in desired
    # may be changed or restored, including on failure.
    with limit.open("r", encoding="ascii") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Sesi Manual lain masih aktif.") from None
        before = {p: read(p) for p in desired}
        floor = cpu / "min_perf_pct"
        # Disabling boost can implicitly lower a third-party minimum.
        policy = cpu.parent / "cpufreq/policy0"

        def can_disable_boost():
            return int(read(floor)) * int(read(policy / "cpuinfo_max_freq")) <= 100 * int(
                read(policy / "base_frequency")
            )

        if not fan_only:
            minimum = int(read(floor))
            if not (0 <= minimum <= int(cap) <= 100 and minimum <= int(before[limit]) <= 100):
                raise RuntimeError(f"Batas performa CPU harus {minimum}–100%.")
            if before[turbo] not in ("0", "1"):
                raise RuntimeError("Status awal Turbo Boost tidak dikenali.")
            if before[turbo] == "0" and desired[turbo] == "1" and not can_disable_boost():
                raise RuntimeError("Batas minimum CPU terlalu tinggi untuk menonaktifkan Turbo Boost.")
        peer = read(other)
        if before[fan] not in ("0", "2") or peer not in ("0", "2"):
            raise RuntimeError("Status awal kipas tidak dikenali.")

        def check():
            if read(power) != online or read(SYS / "firmware/acpi/platform_profile") != profile:
                raise RuntimeError("Sumber daya atau profil berubah. Mode Manual dihentikan.")
            if (
                (not fan_only and int(read(floor)) != minimum)
                or read(other) != peer
                or any(read(p) != v for p, v in expected.items())
            ):
                raise RuntimeError("Pengaturan CPU atau kipas berubah di luar aplikasi.")

        expected = before.copy()
        owned = []
        try:
            for path, value in desired.items():
                check()
                if stopped(0):
                    return
                if path == fan or before[path] != value:
                    owned.append(path)
                    set_checked(path, value)
                    expected[path] = value
            check()
            print("READY", flush=True)
            while not stopped(1000):
                check()
        finally:
            failed = []
            for path in reversed(owned):
                try:
                    if read(path) != desired[path] or (path == fan and read(other) != peer):
                        continue
                    if (path == limit and int(read(floor)) > int(before[limit])) or (
                        path == turbo and before[turbo] == "1" and not can_disable_boost()
                    ):
                        failed.append(path.name)
                        continue
                    set_checked(path, "2" if path == fan else before[path])
                except (OSError, RuntimeError, ValueError):
                    failed.append(path.name)
            if failed:
                raise RuntimeError("Gagal memulihkan " + ", ".join(failed) + ".")


def main():
    if os.geteuid() != 0 or not stat.S_ISFIFO(os.fstat(0).st_mode):
        raise RuntimeError("Buka mode Manual dari panel dengan izin administrator.")
    pipe = select.poll()
    pipe.register(0, select.POLLIN)
    ending = False

    def stop(*_):
        nonlocal ending
        ending = True

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, stop)
    if not pipe.poll(0):
        session(sys.argv[1:], lambda ms: ending or pipe.poll(ms) or ending)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError) as exc:
        message = str(exc)
        if isinstance(exc, OSError):
            name = Path(exc.filename).name if exc.filename else "sistem"
            message = f"Gagal mengakses {name} (kode {exc.errno})."
        elif isinstance(exc, ValueError):
            message = "Data sistem tidak dapat dibaca."
        print(message, file=sys.stderr, flush=True)
        sys.exit(1)
