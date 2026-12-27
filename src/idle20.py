"""Idle transitions from KWin's ext-idle-notify-v1 on the GLib main thread.

Only wl_registry, wl_seat and idle notifications are requested. A seat is an
opaque argument here. We never request any keyboard, pointer or touch object.
"""

import logging
import os
import socket
from pathlib import Path
from struct import error as StructError
from struct import pack, unpack_from

from gi.repository import GLib

logger = logging.getLogger(__name__)

# Small, dedicated Wayland connection. No GUI toolkit or generated bindings are
# needed in the user daemon. Object IDs are local to each connection.
# https://wayland.freedesktop.org/docs/book/Protocol.html#wire-format
# https://wayland.app/protocols/ext-idle-notify-v1
DISPLAY, REGISTRY, SYNC, NOTIFIER = 1, 2, 3, 4
MANAGER = b"ext_idle_notifier_v1"
SEAT = b"wl_seat"


def _message(target, opcode, payload):
    return pack("=II", target, (8 + len(payload)) << 16 | opcode) + payload


def _bind(name, interface, version, obj):
    value = interface + b"\0"
    padded = value + bytes(-len(value) % 4)
    return _message(REGISTRY, 0, pack("=II", name, len(value)) + padded + pack("=II", version, obj))


class _Connection:
    def __init__(self, stream, timeout_ms):
        self.stream = stream
        self.timeout_ms = timeout_ms
        self.buffer = bytearray()
        self.globals = {}
        self.seats = {}
        self.stream.sendall(
            _message(DISPLAY, 1, pack("=I", REGISTRY)) + _message(DISPLAY, 0, pack("=I", SYNC))
        )

    def _subscribe(self):
        manager = next((n for n, (kind, _) in self.globals.items() if kind == MANAGER), None)
        seats = [n for n, (kind, _) in self.globals.items() if kind == SEAT]
        if manager is None or not seats:
            raise OSError("Wayland tidak menyediakan pemberitahuan idle untuk sesi ini.")
        version = min(2, self.globals[manager][1])
        requests = [_bind(manager, MANAGER, version, NOTIFIER)]
        for index, name in enumerate(seats):
            seat = 5 + 2 * index
            notification = seat + 1
            self.seats[notification] = False
            requests.append(_bind(name, SEAT, 1, seat))
            # v2 tracks actual user activity, even if an app inhibits screen
            # blanking. v1 uses the compositor's standard idle policy.
            params = pack("=III", notification, self.timeout_ms, seat)
            requests.append(_message(NOTIFIER, 2 if version == 2 else 1, params))
        self.stream.sendall(b"".join(requests))

    def _event(self, obj, opcode, payload):
        if obj == DISPLAY and opcode == 0:
            raise OSError("KWin menolak permintaan idle.")
        if obj == REGISTRY:
            name = unpack_from("=I", payload)[0]
            if opcode == 0:
                length = unpack_from("=I", payload, 4)[0]
                kind = payload[8 : 8 + length - 1]
                if kind not in (SEAT, MANAGER):
                    return
                self.globals[name] = (kind, unpack_from("=I", payload, len(payload) - 4)[0])
            elif name not in self.globals:
                return
            else:
                del self.globals[name]
            if self.seats:
                raise OSError("Daftar seat Wayland berubah.")
        elif obj == SYNC and opcode == 0:
            self._subscribe()
        elif obj in self.seats and opcode in (0, 1):
            self.seats[obj] = opcode == 0  # idled / resumed

    def receive(self):
        data = self.stream.recv(65536)
        if not data:
            raise OSError("Koneksi Wayland ditutup.")
        self.buffer.extend(data)
        while len(self.buffer) >= 8:
            obj, header = unpack_from("=II", self.buffer)
            size = header >> 16
            if size < 8 or size % 4:
                raise OSError("Pesan Wayland tidak valid.")
            if len(self.buffer) < size:
                break
            self._event(obj, header & 0xFFFF, bytes(self.buffer[8:size]))
            del self.buffer[:size]
        return bool(self.seats) and all(self.seats.values())


class IdleWatcher:
    """Call on_change(bool) only when all seats idle or any seat resumes.

    Timeouts are milliseconds. Zero disables monitoring. Connection loss,
    reset() and close() clear idle immediately so lights can be restored.
    """

    def __init__(self, timeout_ms, on_change):
        self.on_change = on_change
        self.idle = False
        self.timeout_ms = 0
        self._source = 0
        self._connection = None
        self.set_timeout(timeout_ms)

    @property
    def available(self):
        return bool(self._connection and self._connection.seats)

    def _set_idle(self, idle):
        if idle != self.idle:
            self.idle = idle
            try:
                self.on_change(idle)
            except Exception:
                logger.exception("Gagal memperbarui Aura saat status idle berubah.")

    def _disconnect(self):
        if self._source:
            GLib.source_remove(self._source)
            self._source = 0
        if self._connection:
            self._connection.stream.close()
            self._connection = None
        self._set_idle(False)

    def _retry(self):
        self._source = 0
        self._disconnect()
        if self.timeout_ms:
            self._source = GLib.timeout_add_seconds(5, self._connect)
        return GLib.SOURCE_REMOVE

    def _connect(self):
        self._source = 0
        display = os.environ.get("WAYLAND_DISPLAY") or "wayland-0"
        path = Path(os.environ.get("XDG_RUNTIME_DIR", "")) / display
        stream = None
        try:
            if not path.is_absolute():
                raise OSError("Sesi Wayland belum tersedia.")
            stream = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            stream.setblocking(False)
            stream.connect(str(path))
            self._connection = _Connection(stream, self.timeout_ms)
        except OSError:
            if stream is not None:
                stream.close()
            return self._retry()
        conditions = GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR | GLib.IO_NVAL
        self._source = GLib.io_add_watch(stream.fileno(), GLib.PRIORITY_DEFAULT, conditions, self._read)
        return GLib.SOURCE_REMOVE

    def _read(self, _, conditions):
        if conditions & (GLib.IO_HUP | GLib.IO_ERR | GLib.IO_NVAL):
            return self._retry()
        try:
            idle = self._connection.receive()
        except (OSError, StructError):
            return self._retry()
        self._set_idle(idle)
        return GLib.SOURCE_CONTINUE

    def set_timeout(self, timeout_ms):
        if not isinstance(timeout_ms, int) or not 0 <= timeout_ms <= 2**31 - 1:
            raise ValueError("Waktu idle dalam milidetik tidak valid.")
        if timeout_ms != self.timeout_ms:
            self.timeout_ms = timeout_ms
            self.reset()

    def reset(self):
        self._disconnect()
        if self.timeout_ms:
            self._connect()

    def close(self):
        self.set_timeout(0)
