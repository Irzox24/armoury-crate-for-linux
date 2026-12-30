import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import installer


class Installation(unittest.TestCase):
    def test_unsupported_laptops_do_not_install(self):
        for vendor, board in [("ASUSTeK COMPUTER INC.", "G513GD"), ("other", "G531GD"), ("", "")]:
            with self.assertRaisesRegex(RuntimeError, "belum didukung"):
                installer.check_board(vendor, board)
        installer.check_board("ASUSTeK COMPUTER INC.", "G531GD")

    def test_release_version_matches_app_and_download_instructions(self):
        import ui20

        tag = "v" + ui20.VERSION
        for filename in ("README.md", "README.id.md"):
            doc = (installer.ROOT / filename).read_text()
            self.assertIn("releases/tag/" + tag, doc)
            self.assertIn("git clone --branch " + tag, doc)
        notes = (installer.ROOT / "docs/RELEASE.md").read_text()
        self.assertIn("Armoury Crate for Linux " + tag, notes)
        self.assertIn(f"armoury-crate-for-linux-{ui20.VERSION}.tar.gz", notes)

    def test_portable_install_and_remove(self):
        with tempfile.TemporaryDirectory(prefix="ROG test ") as folder:
            home = Path(folder)
            entries = list(installer.files(home))
            installer.deploy(entries)
            for name, parent in installer.LAUNCHERS.items():
                file = home / parent / name
                self.assertIn(str(home / installer.APP), file.read_text())
                self.assertNotIn("@APP_DIR@", file.read_text())
                if shutil.which("desktop-file-validate"):
                    subprocess.run(["desktop-file-validate", str(file)], check=True)
            app = home / installer.APP
            for item in (
                "edition20.py",
                "home20.py",
                "assets/windows/studio.png",
                "rog-native",
                "LICENSE",
                "NOTICE.md",
                "README.md",
                "README.id.md",
            ):
                self.assertTrue((app / item).is_file(), item)
            self.assertIn("### Aura Creator", (app / "GUIDE.md").read_text())
            self.assertFalse((home / ".local/share/applications/rog-control-center.desktop").exists())
            config = home / ".config/ROG-G531GD/Control.ini"
            config.parent.mkdir()
            config.write_text("sample")
            with patch("installer.subprocess.run"):
                installer.remove(home)
            self.assertEqual(config.read_text(), "sample")
            self.assertFalse(any(path.exists() for path, _, _ in entries))

    def test_unsafe_launcher_path_rejected(self):
        with self.assertRaises(RuntimeError):
            installer.launcher("rog-g531gd.desktop", Path("/tmp/test%f"))

    def test_theme_update_keeps_daemon(self):
        files = {path.name for path, _, _ in installer.files(Path("/tmp"), True)}
        self.assertNotIn("aura.py", files)
        self.assertNotIn(installer.UNIT, files)
