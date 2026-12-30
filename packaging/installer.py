"""Per-user installer. Check compatibility before changing files or starting a service."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PACKAGING = Path(__file__).resolve().parent
ROOT = PACKAGING.parent
SOURCE = ROOT / "src"
sys.path.insert(0, str(SOURCE))
UNIT = "rog-g531gd-lightbar.service"
APP = Path(".local/share/rog-g531gd")
LAUNCHERS = {
    "rog-g531gd.desktop": ".local/share/applications",
    "rog-g531gd-login.desktop": ".config/autostart",
}
ICONS = {
    "assets/rog/fearless-eye.svg": ".local/share/icons/hicolor/scalable/apps/rog-fearless-eye.svg",
    "assets/rog/asus_notif_red.png": ".local/share/icons/hicolor/512x512/apps/rog-fearless-eye.png",
}


def check_board(vendor, board):
    if vendor != "ASUSTeK COMPUTER INC." or board != "G531GD":
        raise RuntimeError(
            f"Model {board or 'tidak dikenal'} belum didukung. Beta ini khusus ASUS G531GD. "
            "Menu, kontrol kipas, serta zona lampu dapat berbeda pada setiap laptop. "
            "Lihat CONTRIBUTING.md untuk mengusulkan dukungan model baru."
        )


def check_host():
    dmi = Path("/sys/class/dmi/id")
    check_board(*((dmi / name).read_text().strip() for name in ("sys_vendor", "board_name")))
    try:
        import aura

        __import__("gi")
        from PyQt6.QtGui import QImageReader

        __import__("edition20")
    except ImportError as exc:
        raise RuntimeError(f"Dependensi Python belum lengkap ({exc}). Lihat README.id.md.") from exc
    if b"svg" not in QImageReader.supportedImageFormats():
        raise RuntimeError("Plugin Qt SVG belum tersedia. Pasang libqt6svg6.")
    try:
        version = str(aura.properties(aura.proxy()).Get(aura.PLATFORM, "Version", timeout=3))
        if version != "6.3.2":
            raise RuntimeError(f"Versi asusd {version} belum diuji. Diperlukan 6.3.2.")
        aura.controller()
    except Exception as exc:
        raise RuntimeError(f"Periksa layanan asusd dan pengontrol Aura 1866. {exc}") from exc
    subprocess.run(["systemctl", "--user", "show-environment"], stdout=subprocess.DEVNULL, check=True)
    print("Pemeriksaan berhasil untuk ASUS G531GD, asusd 6.3.2 dan Aura 1866.")
    for name, feature in [
        ("parec", "Musik"),
        ("pactl", "Musik"),
        ("pkexec", "Manual"),
        ("nvidia-smi", "telemetri NVIDIA"),
        ("rog-control-center", "panel bawaan"),
    ]:
        if not shutil.which(name):
            print(f"Opsional, {name} tidak ditemukan ({feature}).")


def launcher(name, home):
    path = str(home / APP)
    if any(c in path for c in '\n\r"\\$%`'):
        raise RuntimeError("Lokasi HOME tidak sesuai dengan format peluncur desktop.")
    return (PACKAGING / (name + ".in")).read_text().replace("@APP_DIR@", path).encode()


def files(home, theme_only=False):
    for name, parent in LAUNCHERS.items():
        yield home / parent / name, launcher(name, home), 0o644
    for src, dst in ICONS.items():
        yield home / dst, (SOURCE / src).read_bytes(), 0o644
    if not theme_only:
        yield home / ".config/systemd/user" / UNIT, (PACKAGING / UNIT).read_bytes(), 0o644
    for item in (PACKAGING / "MANIFEST").read_text().splitlines():
        rel = Path(item)
        if rel.is_absolute() or ".." in rel.parts:
            raise RuntimeError("Entri MANIFEST tidak valid.")
        if theme_only and item == "aura.py":
            continue
        # Keep the installed layout stable across source tree reorganizations.
        base = SOURCE
        if item in ("LICENSE", "README.md", "README.id.md"):
            base = ROOT
        elif item in ("GUIDE.md", "NOTICE.md"):
            base = ROOT / "docs"
        yield home / APP / rel, (base / rel).read_bytes(), 0o755 if item == "rog-native" else 0o644


def deploy(entries):
    for path, data, mode in entries:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as staged:
            staged.write(data)
        os.chmod(staged.name, mode)
        os.replace(staged.name, path)


def remove(home):
    service = home / ".config/systemd/user" / UNIT
    entries = list(files(home))
    if service.exists() and service.read_bytes() == (PACKAGING / UNIT).read_bytes():
        subprocess.run(["systemctl", "--user", "disable", "--now", UNIT], check=True)
    for path, data, _ in entries:
        if path.is_symlink() or (path.exists() and path.read_bytes() != data):
            print(f"Berkas lokal dipertahankan {path.name}")
        elif path.is_file():
            path.unlink()
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    print("Profil dan konfigurasi pengguna dipertahankan.")


def main():
    parser = argparse.ArgumentParser(description="Armoury Crate for Linux untuk ASUS G531GD")
    actions = parser.add_mutually_exclusive_group()
    for action in ("check", "theme-only", "uninstall"):
        actions.add_argument("--" + action, action="store_true")
    args = parser.parse_args()
    if os.geteuid() == 0:
        raise RuntimeError("Jalankan dari sesi KDE sebagai pengguna biasa, tanpa sudo.")
    home = Path.home()
    if args.uninstall:
        remove(home)
    else:
        check_host()
        if args.theme_only and not (home / APP / "aura.py").is_file():
            raise RuntimeError("Jalankan ./install.sh terlebih dahulu.")
        entries = list(files(home, args.theme_only))
        if args.check:
            print("Berkas lengkap. Tidak ada perubahan.")
            return
        deploy(entries)
        if not args.theme_only:
            subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
            subprocess.run(["systemctl", "--user", "enable", UNIT], check=True)
            subprocess.run(["systemctl", "--user", "restart", UNIT], check=True)
        print("Buka ROG G531GD Control dari menu aplikasi KDE.")
    if shutil.which("kbuildsycoca6"):
        subprocess.run(["kbuildsycoca6", "--noincremental"], check=False)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Armoury Crate for Linux — {exc}")
