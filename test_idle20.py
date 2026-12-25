"""Test the Aura daemon against an isolated fake compositor, with no input devices."""

import os
import socket
import time
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from gi.repository import GLib

from idle20 import IdleWatcher, _bind, _message


def announce(name, interface, version):
    value = interface + b"\0"
    payload = pack("=II", name, len(value)) + value + bytes(-len(value) % 4)
    return _message(2, 0, payload + pack("=I", version))


class IdleTest(TestCase):
    def setUp(self):
        display = str(Path(self.enterContext(TemporaryDirectory())) / "wayland-test")
        self.enterContext(patch.dict(os.environ, WAYLAND_DISPLAY=display))
        self.server = self.enterContext(socket.socket(socket.AF_UNIX, socket.SOCK_STREAM))
        self.server.bind(display)
        self.server.listen()
        self.server.settimeout(0.5)
        self.states = []
        self.watch = IdleWatcher(0, self.states.append)
        self.addCleanup(self.watch.close)

    def pump(self):
        context = GLib.MainContext.default()
        deadline = time.monotonic() + 0.5
        while context.pending():
            self.assertLess(time.monotonic(), deadline)
            context.iteration(False)

    def connect(self):
        self.watch.set_timeout(30000)
        stream = self.enterContext(self.server.accept()[0])
        stream.settimeout(0.5)
        self.assertEqual(
            stream.recv(1024),
            _message(1, 1, pack("=I", 2)) + _message(1, 0, pack("=I", 3)),
        )
        return stream

    def subscribe(self, seats=1, version=2):
        stream = self.connect()
        reply = announce(99, b"unrelated", 1)
        requests = _bind(33, b"ext_idle_notifier_v1", version, 4)
        for i in range(seats):
            seat = 5 + 2 * i
            reply += announce(50 + i, b"wl_seat", 10)
            requests += _bind(50 + i, b"wl_seat", 1, seat)
            requests += _message(4, version, pack("=III", seat + 1, 30000, seat))
        reply += announce(33, b"ext_idle_notifier_v1", version) + _message(3, 0, pack("=I", 9))
        stream.sendall(reply[:11])
        self.pump()
        self.assertFalse(self.watch.available)
        stream.sendall(reply[11:])
        self.pump()
        self.assertTrue(self.watch.available)
        self.assertEqual(stream.recv(2048), requests)
        return stream

    def test_idle_requires_all_seats_resume_requires_only_one(self):
        stream = self.subscribe(2)
        stream.sendall(_message(6, 0, b""))
        self.pump()
        self.assertEqual(self.states, [])
        stream.sendall(_message(8, 0, b""))
        self.pump()
        self.assertTrue(self.watch.idle)
        stream.sendall(_message(6, 1, b"") + _message(8, 1, b""))
        self.pump()
        self.assertEqual(self.states, [True, False])

    def test_same_timeout_keeps_state_and_disable_restores(self):
        stream = self.subscribe(version=1)
        stream.sendall(_message(6, 0, b""))
        self.pump()
        self.watch.set_timeout(30000)
        self.assertTrue(self.watch.idle)
        self.watch.set_timeout(0)
        self.assertFalse(self.watch.available)
        self.assertEqual(self.states, [True, False])
        self.assertEqual(stream.recv(1), b"")

    def test_disconnect_recovers_and_reset_reconnects(self):
        stream = self.subscribe()
        stream.sendall(_message(6, 0, b""))
        self.pump()
        stream.close()
        self.pump()
        self.assertEqual(self.states, [True, False])
        self.assertFalse(self.watch.available)
        self.watch.reset()
        self.subscribe()

    def test_missing_extension_does_not_report_idle(self):
        stream = self.connect()
        stream.sendall(announce(8, b"wl_seat", 5) + _message(3, 0, pack("=I", 13)))
        self.pump()
        self.assertFalse(self.watch.available)
        self.assertEqual(self.states, [])

    def test_invalid_timeout(self):
        for value in (-1, 1.5, 2**31):
            with self.assertRaises(ValueError):
                self.watch.set_timeout(value)
