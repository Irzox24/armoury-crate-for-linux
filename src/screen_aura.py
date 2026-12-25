"""Request one KDE portal stream. Only seven RGB averages leave this process."""

import os
import secrets
import sys
from time import monotonic


def averages(raw, region):
    # A tightly packed 96x54 RGB buffer from the GStreamer pipeline.
    if len(raw) != 96 * 54 * 3:
        raise ValueError("Format stream tidak cocok.")
    x, y, w, h = region
    if not (0 <= x < x + w <= 96 and 0 <= y < y + h <= 54 and w >= 6):
        raise ValueError("Area tidak valid.")

    def mean(start, end):
        r = g = b = 0
        for row in range(y, y + h):
            for col in range(start, end):
                pos = 3 * (96 * row + col)
                r += raw[pos]
                g += raw[pos + 1]
                b += raw[pos + 2]
        n = h * (end - start)
        return bytes((r // n, g // n, b // n))

    return mean(x, x + w) + b"".join(mean(x + i * w // 6, x + (i + 1) * w // 6) for i in range(6))


def capture(region):
    import dbus
    import gi
    from dbus.mainloop.glib import DBusGMainLoop

    gi.require_version("Gst", "1.0")
    from gi.repository import GLib, Gst

    Gst.init(None)
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    service = "org.freedesktop.portal.Desktop"
    obj = bus.get_object(service, "/org/freedesktop/portal/desktop")
    portal = dbus.Interface(obj, "org.freedesktop.portal.ScreenCast")

    def request(method, *args, **options):
        token = "g531" + secrets.token_hex(8)
        sender = bus.get_unique_name()[1:].replace(".", "_")
        loop = GLib.MainLoop()
        result = []

        def receive(code, data):
            if not code:
                result.append(data)
            loop.quit()

        match = bus.add_signal_receiver(
            receive,
            "Response",
            "org.freedesktop.portal.Request",
            bus_name=service,
            path="/org/freedesktop/portal/desktop/request/" + sender + "/" + token,
        )
        try:
            method(*args, dict(handle_token=token, **options), timeout=8)
            loop.run()
        finally:
            match.remove()
        if not result:
            raise RuntimeError("Pilihan layar dibatalkan.")
        return result[0]

    session = dbus.ObjectPath(
        request(portal.CreateSession, session_handle_token="screen" + secrets.token_hex(8))[
            "session_handle"
        ]
    )
    pipe = None
    try:
        request(
            portal.SelectSources,
            session,
            types=dbus.UInt32(3),
            multiple=dbus.Boolean(False),
            cursor_mode=dbus.UInt32(1),
        )
        streams = request(portal.Start, session, "")["streams"]
        node = int(streams[0][0])
        fd = portal.OpenPipeWireRemote(session, dbus.Dictionary({}, signature="sv")).take()
        pipe = Gst.parse_launch(
            f"pipewiresrc fd={fd} path={node} ! queue max-size-buffers=1 leaky=downstream ! videoconvert ! videoscale ! video/x-raw,format=RGB,width=96,height=54,pixel-aspect-ratio=1/1 ! appsink name=palette sync=false max-buffers=1 drop=true"
        )
        sink = pipe.get_by_name("palette")
        pipe.set_state(Gst.State.PLAYING)
        next_time = 0
        while True:
            sample = sink.emit("try-pull-sample", Gst.SECOND)
            if pipe.get_bus().pop_filtered(Gst.MessageType.ERROR | Gst.MessageType.EOS):
                break
            if sample and monotonic() >= next_time:
                buf = sample.get_buffer()
                os.write(1, averages(buf.extract_dup(0, buf.get_size()), region))
                next_time = monotonic() + 0.11
    finally:
        if pipe:
            pipe.set_state(Gst.State.NULL)
        dbus.Interface(bus.get_object(service, session), "org.freedesktop.portal.Session").Close(timeout=1)


if __name__ == "__main__":
    capture(tuple(map(int, sys.argv[1:])))
