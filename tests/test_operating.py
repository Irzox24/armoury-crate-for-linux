"""Validate mode selection and the GUI pipe without requesting administrator access."""

import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import QProcess
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

import operating


class TestOperating(TestCase):
    def test_modes(self):
        with (
            patch("operating.read", return_value="performance balanced quiet"),
            patch("operating.on_ac") as ac,
            patch("operating.current") as current,
        ):
            for plugged, pairs in [(True, [(2, 0), (0, 1), (1, 2)]), (False, [(2, 0), (0, 2), (1, 2)])]:
                ac.return_value = plugged
                for k, expected in pairs:
                    current.return_value = k
                    self.assertEqual(operating.next_key(), expected)
            with patch("panel.verified") as write:
                with self.assertRaises(RuntimeError):
                    operating.select(1)
                write.assert_not_called()
                ac.return_value = True
                current.return_value = 0
                with self.assertRaises(RuntimeError):
                    operating.select(1)
                self.assertEqual(write.call_args.args[-1], 1)

    def test_process_pipe(self):
        self.app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            worker = Path(tmp) / "sim.py"
            worker.write_text(
                "import sys,os,stat\nassert stat.S_ISFIFO(os.fstat(0).st_mode)\nassert sys.argv[1:]==['71','0','1','1','quiet']\nprint('READY',flush=True)\nsys.stdin.buffer.read()"
            )
            with (
                patch("operating.WORKER", worker),
                patch("operating.capability", return_value=True),
                patch("operating.read", side_effect=lambda p: "1" if p == operating.AC else "quiet"),
            ):
                s = operating.ManualSession(None)
                invoke = QProcess.start

                def local_only(process, program, args):
                    self.assertEqual(program, "/usr/bin/pkexec")
                    self.assertEqual(args[0], "/usr/bin/python3")
                    invoke(process, args[0], args[1:])

                with patch.object(QProcess, "start", local_only):
                    s.apply(71, False, True, "1")
                    for _ in range(100):
                        if s.active:
                            break
                        QTest.qWait(10)
                    self.assertTrue(s.active, s.error)
                    s.stop()
                    self.assertFalse(s.active)
                    self.assertFalse(s.running)
                    self.assertFalse(s.error)

    def test_fan_only_args_do_not_capture_cpu_policy(self):
        self.app = QApplication.instance() or QApplication([])
        with (
            patch("operating.capability", return_value=True),
            patch("operating.read", side_effect=lambda p: "1" if p == operating.AC else "quiet"),
            patch.object(QProcess, "start") as start,
        ):
            s = operating.ManualSession(None)
            with self.assertRaises(ValueError):
                s.apply(None, True, True, "1")
            start.assert_not_called()
            s.apply(None, None, True, "1")
            self.assertEqual(start.call_args.args[-1][-5:], ["keep", "keep", "1", "1", "quiet"])
            self.assertEqual(s.request, (None, None, True, "1"))
