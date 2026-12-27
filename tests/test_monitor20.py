"""Exercise output meter process lifetimes without launching audio clients."""

import os
from unittest import TestCase
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtCore import QObject, QProcess, pyqtSignal
from PyQt6.QtWidgets import QApplication

import live_aura
import monitor20


class PlaybackMonitorTest(TestCase):
    def test_only_exact_output_monitor_in_source_name_column_is_accepted(self):
        rows = "speaker.monitor\n1\tmicrophone\tspeaker.monitor\n2\tspeaker.monitor.other\tPipeWire\n"
        with patch("live_aura.subprocess.check_output") as query:
            query.side_effect = ["speaker\n", rows, "speaker\n", rows + "3\tspeaker.monitor\tPipeWire\n"]
            with self.assertRaisesRegex(RuntimeError, "Monitor keluaran audio tidak ditemukan"):
                live_aura.playback_monitor()
            self.assertEqual(live_aura.playback_monitor(), "speaker.monitor")

    def test_missing_sink_stops_before_listing_sources(self):
        with patch("live_aura.subprocess.check_output", return_value="\n") as query:
            with self.assertRaisesRegex(RuntimeError, "Keluaran audio tidak tersedia"):
                live_aura.playback_monitor()
            query.assert_called_once_with(["pactl", "get-default-sink"], text=True, timeout=2)


class FakeProcess(QObject):
    ExitStatus = QProcess.ExitStatus
    ProcessState = QProcess.ProcessState
    finished = pyqtSignal(int, object)
    readyReadStandardOutput = pyqtSignal()
    errorOccurred = pyqtSignal(object)

    def setStandardErrorFile(self, path):
        self.errors = path

    def start(self, program, args):
        self.running = True
        self.program = program
        self.args = args
        self.data = b""

    def finish(self, text="", code=0):
        self.data = text.encode()
        self.running = False
        self.finished.emit(code, self.ExitStatus.NormalExit)

    def readAllStandardOutput(self):
        return self.data

    def state(self):
        return self.ProcessState.Running if self.running else self.ProcessState.NotRunning

    def kill(self):
        self.finish(code=1)

    def waitForFinished(self, _):
        return not self.running


class MeterTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.enterContext(patch("monitor20.QProcess", FakeProcess))
        self.m = monitor20.OutputMeter(None)
        self.addCleanup(self.m.stop)
        self.addCleanup(self.m.deleteLater)

    def attach(self, sink="bluez_output.A_1"):
        m = self.m
        m.start()
        m._check()
        self.assertEqual(m._query.args, ["get-default-sink"])
        m._query.finish(sink + "\n")
        self.assertEqual(m._query.args, ["list", "short", "sources"])
        m._query.finish(f"2\talsa_input.mic\tPipeWire\n5\t{sink}.monitor\tPipeWire\n")
        self.assertEqual(m._reader.program, "parec")
        self.assertIn("--device=" + sink + ".monitor", m._reader.args)
        return m._reader

    def test_no_default_input_fallback(self):
        m = self.m
        self.assertIsNone(m._query)
        self.assertIsNone(m._reader)
        m.start()
        m._query.finish("speaker")
        m._query.finish("1\tmicrophone\tPipeWire\n2\tspeaker.monitor.other\tPipeWire\n")
        self.assertIsNone(m._reader)
        m._check()
        m._query.finish("bad\nname")
        self.assertIsNone(m._query)
        self.assertEqual(m.levels(), (0, 0))

    def test_fragments_silence_and_staleness(self):
        child = self.attach()
        with (
            patch("monitor20.monotonic", return_value=10.0) as clock,
            patch("monitor20.stereo", return_value=(0.55, 0.9)) as level,
        ):
            child.data = bytes(3)
            child.readyReadStandardOutput.emit()
            level.assert_not_called()
            child.data = bytes(5)
            child.readyReadStandardOutput.emit()
            level.assert_called_once_with(bytes(8))
            self.assertEqual(self.m.levels(), (0.55, 0.9))
            clock.return_value = 10.2
            self.assertEqual(self.m.levels(), (0, 0))
            child.data = bytes(10000)
            child.readyReadStandardOutput.emit()
            level.assert_called_with(bytes(2560))
            self.m.stop()
            self.assertEqual(self.m.levels(), (0, 0))
            self.assertFalse(child.running)

    def test_change_default_exit_and_resume(self):
        m = self.m
        first = self.attach("local")
        m._check()
        m._query.finish("local")
        self.assertIs(first, m._reader)
        second = self.attach("bluetooth")
        self.assertFalse(first.running)
        second.finish(code=1)
        self.assertIsNone(m._reader)
        third = self.attach("local")
        m._check()
        m._timeout.timeout.emit()
        self.assertFalse(third.running)
        self.assertIsNone(m._query)
        self.assertIsNone(m._reader)

    def test_stop_during_discovery(self):
        m = self.m
        m.start()
        m._query.finish("local")
        pending = m._query
        m.stop()
        self.assertFalse(pending.running)
        pending.finish("1\tlocal.monitor\tPipeWire")
        m._poll.timeout.emit()
        self.assertFalse(m._poll.isActive())
        self.assertFalse(m._timeout.isActive())
        self.assertIsNone(m._reader)
        self.assertIsNone(m._query)
