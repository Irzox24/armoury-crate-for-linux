"""Output monitor selection and stereo levels for Aura Sync and Aura Creator."""

import math
import os
import re
import sys
from array import array
from time import monotonic

from PyQt6.QtCore import QObject, QProcess, QTimer

SILENCE = (0.0, 0.0)


def has_monitor(rows: str, name: str) -> bool:
    """Match the source name column from pactl list short sources exactly."""
    for row in rows.splitlines():
        fields = row.split("\t", 2)
        if len(fields) > 1 and fields[1] == name:
            return True
    return False


def stereo(raw: bytes) -> tuple[float, float]:
    """RMS of 16-bit stereo playback on the selected output monitor."""
    samples = array("h")
    samples.frombytes(raw[: len(raw) // 4 * 4])
    if sys.byteorder != "little":
        samples.byteswap()

    def level(values):
        return min(1, math.sqrt(sum(x * x for x in values) / max(1, len(values))) / 6200)

    return level(samples[::2]), level(samples[1::2])


class OutputMeter(QObject):
    """Follow the default sink without blocking the lighting timer on audio discovery."""

    def __init__(self, parent):
        super().__init__(parent)
        self._query = self._reader = self._monitor = None
        self._levels = SILENCE
        self._received = 0.0
        self._tail = b""
        self._poll = QTimer(self)
        self._poll.timeout.connect(self._check)
        self._timeout = QTimer(self, singleShot=True)
        self._timeout.timeout.connect(self._cancel_query)

    def start(self):
        if not self._poll.isActive():
            self._poll.start(3000)
            self._check()

    def levels(self):
        return self._levels if monotonic() - self._received <= 0.15 else SILENCE

    def stop(self):
        self._poll.stop()
        self._cancel_query()
        self._disconnect()

    @staticmethod
    def _dispose(child):
        if child is None:
            return
        if child.state() != QProcess.ProcessState.NotRunning:
            child.kill()
            child.waitForFinished(300)
        child.deleteLater()

    def _cancel_query(self):
        self._timeout.stop()
        child, self._query = self._query, None
        self._dispose(child)
        if child is not None:
            self._disconnect()

    def _disconnect(self):
        child, self._reader = self._reader, None
        self._monitor = None
        self._levels = SILENCE
        self._tail = b""
        self._dispose(child)

    def _check(self):
        if self._poll.isActive() and self._query is None:
            self._pactl(["get-default-sink"], self._sink)

    def _pactl(self, args, callback):
        child = self._query = QProcess(self)

        def complete(code, status):
            if self._query is not child:
                return
            self._timeout.stop()
            self._query = None
            child.deleteLater()
            if code == 0 and status == QProcess.ExitStatus.NormalExit:
                callback(bytes(child.readAllStandardOutput()).decode("utf-8", "replace"))
            else:
                self._disconnect()

        child.finished.connect(complete)
        self._timeout.start(1500)
        child.start("pactl", args)

    def _sink(self, text):
        sink = text.strip()
        if not re.fullmatch(r"[a-zA-Z0-9_.:-]+", sink):
            self._disconnect()
            return
        name = sink + ".monitor"
        if name == self._monitor:
            return
        self._disconnect()
        self._pactl(["list", "short", "sources"], lambda rows: self._connect(name, rows))

    def _connect(self, name, rows):
        if not has_monitor(rows, name):
            return
        child = self._reader = QProcess(self)
        self._monitor = name
        child.setStandardErrorFile(os.devnull)
        child.readyReadStandardOutput.connect(lambda: self._read(child))
        child.finished.connect(lambda *_: self._ended(child))
        child.errorOccurred.connect(lambda *_: self._ended(child))
        child.start(
            "parec",
            [
                "--raw",
                "--format=s16le",
                "--rate=16000",
                "--channels=2",
                "--latency-msec=30",
                "--process-time-msec=15",
                "--property=node.dont-fallback=true",
                "--property=node.dont-reconnect=true",
                "--property=node.dont-move=true",
                "--device=" + name,
            ],
        )

    def _ended(self, child):
        if self._reader is child:
            self._disconnect()

    def _read(self, child):
        if child is not self._reader:
            return
        raw = self._tail + bytes(child.readAllStandardOutput())
        end = len(raw) - len(raw) % 4
        self._tail = raw[end:]
        if end:
            # Discard old backlog after a delayed Qt event. Keep at most 40 ms for RMS.
            self._levels = stereo(raw[max(0, end - 2560) : end])
            self._received = monotonic()
