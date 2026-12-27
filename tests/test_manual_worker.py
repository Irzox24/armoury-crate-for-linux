"""Manual mode tests. Every sysfs path points into a temporary directory."""

import io
import select
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import manual_worker as worker

ARGS = ["65", "0", "1", "1", "balanced"]


class ManualTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.object(worker, "SYS", self.root))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        wmi = self.root / "devices/platform/asus-nb-wmi"
        fans = wmi / "hwmon/hwmon32"
        cpu = self.root / "devices/system/cpu/intel_pstate"
        policy = cpu.parent / "cpufreq/policy0"
        dmi = self.root / "class/dmi/id"
        self.online = self.root / "class/power_supply/AC0/online"
        self.profile = self.root / "firmware/acpi/platform_profile"
        self.limit, self.turbo = cpu / "max_perf_pct", cpu / "no_turbo"
        self.fan, self.peer = fans / "pwm1_enable", fans / "pwm2_enable"
        values = {
            dmi / "sys_vendor": "ASUSTeK COMPUTER INC.",
            dmi / "board_name": "G531GD",
            fans / "name": "asus",
            fans / "fan1_label": "cpu_fan",
            fans / "fan2_label": "gpu_fan",
            self.online.parent / "type": "Mains",
            self.online: "1",
            self.profile: "balanced",
            cpu / "status": "active",
            cpu / "min_perf_pct": "19",
            policy / "cpuinfo_max_freq": "4100000",
            policy / "base_frequency": "2400000",
            self.limit: "95",
            self.turbo: "0",
            self.fan: "2",
            self.peer: "0",
        }
        for path, value in values.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value + "\n")
        (wmi / "driver").symlink_to(self.root / "bus/platform/drivers/asus-nb-wmi")

    def state(self):
        return tuple(worker.read(p) for p in (self.limit, self.turbo, self.fan, self.peer))

    def command(self):
        # Keep the real pipe lifecycle while isolating sysfs in the child process.
        source = """
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, sys.argv.pop(1))
import manual_worker

manual_worker.SYS = Path(sys.argv.pop(1))
with patch.object(manual_worker.os, "geteuid", return_value=0):
    manual_worker.main()
"""
        return [
            sys.executable,
            "-I",
            "-S",
            "-B",
            "-u",
            "-c",
            source,
            Path(worker.__file__).parent,
            self.root,
            *ARGS,
        ]

    def test_closed_before_authorization(self):
        # A nonexistent board would cause an error if the worker even probed it.
        (self.root / "class/dmi/id/board_name").unlink()
        result = subprocess.run(self.command(), input=b"", capture_output=True, timeout=3, check=False)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))

    def test_pipe_lifetime(self):
        for payload in (b"", b"stop"):
            with subprocess.Popen(
                self.command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
            ) as p:
                try:
                    self.assertTrue(select.select([p.stdout], [], [], 3)[0])
                    self.assertEqual(p.stdout.readline(), b"READY\n")
                    self.assertEqual(self.state(), ("65", "1", "0", "0"))
                    if payload:
                        p.stdin.write(payload)
                        p.stdin.flush()
                    else:
                        p.stdin.close()
                    self.assertEqual(p.wait(timeout=3), 0)
                    self.assertEqual(p.stderr.read(), b"")
                    self.assertEqual(self.state(), ("95", "0", "2", "0"))
                finally:
                    if p.poll() is None:
                        p.kill()

    def test_automatic_even_if_cached(self):
        with patch.object(worker, "set_checked", wraps=worker.set_checked) as write:
            worker.session(["95", "1", "0", "1", "balanced"], bool)
        self.assertEqual(write.call_args_list[0].args, (self.fan, "2"))
        self.assertEqual(self.output.getvalue(), "READY\n")

    def test_fans_only_never_owns_or_restores_cpu_policy(self):
        def poll(ms):
            if not ms:
                return False
            self.assertEqual(self.state(), ("95", "0", "0", "0"))
            self.limit.write_text("74")
            self.turbo.write_text("1")
            return True

        with patch.object(worker, "set_checked", wraps=worker.set_checked) as write:
            worker.session(["keep", "keep", "1", "1", "balanced"], poll)
        self.assertEqual([c.args for c in write.call_args_list], [(self.fan, "0"), (self.fan, "2")])
        self.assertEqual(self.state(), ("74", "1", "2", "0"))

    def test_fans_only_restores_auto_on_ac_disconnect(self):
        def poll(ms):
            if ms:
                self.online.write_text("0")
            return False

        with self.assertRaisesRegex(RuntimeError, "Sumber daya"):
            worker.session(["keep", "keep", "1", "1", "balanced"], poll)
        self.assertEqual(self.state(), ("95", "0", "2", "0"))

    def test_reject_before_write(self):
        with patch.object(worker, "set_checked") as write:
            for args in (
                ARGS[:-1],
                ["18", *ARGS[1:]],
                ["101", *ARGS[1:]],
                ["-1", *ARGS[1:]],
                ["65", "2", *ARGS[2:]],
                [*ARGS[:3], "0", "balanced"],
                [*ARGS[:4], "quiet"],
                ["keep", *ARGS[1:]],
                ["65", "keep", *ARGS[2:]],
                ["keep", "keep", "2", *ARGS[3:]],
            ):
                with self.subTest(args=args), self.assertRaises(RuntimeError):
                    worker.session(args, bool)
            worker.session(ARGS, lambda _: True)
            (self.fan.parent / "pwm1").touch()
            with self.assertRaisesRegex(RuntimeError, "SPEC83"):
                worker.session(ARGS, bool)
            write.assert_not_called()
        self.assertEqual(self.output.getvalue(), "")

    def test_conflicting_session(self):
        lock = self.enterContext(self.limit.open())
        worker.fcntl.flock(lock, worker.fcntl.LOCK_EX)
        with self.assertRaisesRegex(RuntimeError, "lain masih aktif"):
            worker.session(ARGS, bool)
        self.assertEqual(self.state(), ("95", "0", "2", "0"))

    def test_protect_minimum(self):
        floor = self.limit.with_name("min_perf_pct")
        floor.write_text("60")
        with self.assertRaisesRegex(RuntimeError, "Turbo Boost"):
            worker.session(ARGS, bool)
        self.assertEqual(self.state(), ("95", "0", "2", "0"))

    def test_failed_readback(self):
        write = Path.write_text

        def ignore_limit(path, *args, **kwargs):
            if path != self.limit:
                return write(path, *args, **kwargs)

        with (
            patch.object(Path, "write_text", ignore_limit),
            self.assertRaisesRegex(RuntimeError, "max_perf_pct"),
        ):
            worker.session(ARGS, bool)
        self.assertEqual(self.output.getvalue(), "")
        self.assertEqual(self.state(), ("95", "0", "2", "0"))

    def test_partial_failure(self):
        original = worker.set_checked

        def write(path, value):
            if path == self.turbo:
                raise OSError("simulasi")
            original(path, value)

        with patch.object(worker, "set_checked", write), self.assertRaises(OSError):
            worker.session(ARGS, bool)
        self.assertEqual(self.output.getvalue(), "")
        self.assertEqual(self.state(), ("95", "0", "2", "0"))

    def test_external_changes(self):
        for path, new in (
            (self.online, "0"),
            (self.profile, "quiet"),
            (self.limit, "80"),
            (self.turbo, "0"),
            (self.fan, "2"),
            (self.limit.with_name("min_perf_pct"), "25"),
        ):
            original = worker.read(path)

            def poll(ms, path=path, new=new):
                if ms:
                    self.assertEqual(ms, 1000)
                    self.assertNotEqual(worker.read(path), new)
                    path.write_text(new)
                return False

            with self.subTest(path=path), self.assertRaisesRegex(RuntimeError, "berubah"):
                worker.session(ARGS, poll)
            self.assertEqual(worker.read(path), new)
            path.write_text(original)
            self.assertEqual(self.state(), ("95", "0", "2", "0"))


if __name__ == "__main__":
    main()
