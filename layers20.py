"""Timed Aura Creator blocks. The same compositor drives preview and the seven physical outputs."""

import colorsys
import math
import re

import program20

EFFECTS = ("Statis", "Bernapas", "Siklus warna", "Pelangi", "Berkedip", "Komet", "Gradasi", "Bintang")
MAX_TRACKS = 32
MAX_CLIPS = 64


def valid_tracks(rows, count):
    if not isinstance(rows, list) or len(rows) > MAX_TRACKS:
        return False
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"name", "zones", "visible", "clips"}:
            return False
        if (
            not isinstance(row["name"], str)
            or not 1 <= len(row["name"]) <= 40
            or type(row["visible"]) is not bool
        ):
            return False
        zones = row["zones"]
        if (
            not isinstance(zones, list)
            or not 1 <= len(zones) <= 7
            or not all(type(i) is int and 0 <= i < 7 for i in zones)
            or sorted(set(zones)) != zones
        ):
            return False
        if not isinstance(row["clips"], list) or len(row["clips"]) > MAX_CLIPS:
            return False
        end = 0
        for clip in row["clips"]:
            if not isinstance(clip, dict) or set(clip) != {
                "fx",
                "start",
                "end",
                "color",
                "second",
                "speed",
                "reverse",
            }:
                return False
            if clip["fx"] not in EFFECTS or not all(
                type(clip[k]) is int for k in ("start", "end", "speed")
            ):
                return False
            if (
                not end <= clip["start"] < clip["end"] <= count
                or not 1 <= clip["speed"] <= 5
                or type(clip["reverse"]) is not bool
            ):
                return False
            if not all(
                isinstance(clip[k], str) and re.fullmatch("#[0-9a-fA-F]{6}", clip[k])
                for k in ("color", "second")
            ):
                return False
            end = clip["end"]
    return True


def new_track(name, zones):
    return dict(name=name, zones=sorted(set(zones)), visible=True, clips=[])


def block(fx, start, end, color):
    return dict(fx=fx, start=start, end=end, color=color, second="#0055ff", speed=3, reverse=False)


def color_at(clip, pos, rank, count):
    """pos is a fractional frame coordinate. Intervals are half-open."""
    fx = clip["fx"]
    phase = (pos - clip["start"]) / (clip["end"] - clip["start"])
    if clip["reverse"]:
        rank = count - 1 - rank
    t = phase * (0.25, 0.5, 1, 2, 4)[clip["speed"] - 1]
    offset = rank / count
    if fx in ("Pelangi", "Siklus warna"):
        hue = (t - (offset if fx == "Pelangi" else 0)) % 1
        return "#%02x%02x%02x" % tuple(round(c * 255) for c in colorsys.hsv_to_rgb(hue, 1, 1))
    base = bytes.fromhex(clip["color"][1:])
    other = (0, 0, 0)
    if fx == "Gradasi":
        other = bytes.fromhex(clip["second"][1:])
        level = 1 - (1 - phase if clip["reverse"] else phase)
    elif fx == "Bernapas":
        level = 0.5 + 0.5 * math.cos(2 * math.pi * t)
    elif fx == "Berkedip":
        level = float((t % 1) < 0.5)
    elif fx == "Komet":
        level = math.exp(-5 * ((t - offset) % 1))
    elif fx == "Bintang":
        level = (0.5 + 0.5 * math.cos(2 * math.pi * (t * (1 + rank % 3) + rank * 0.618))) ** 5
    else:
        return clip["color"]
    return "#%02x%02x%02x" % tuple(round(a * level + b * (1 - level)) for a, b in zip(base, other))


def render(project, position, levels=(0.0, 0.0), keyboard=None):
    frames = project["frames"]
    pos = position % len(frames)
    if program20.is_yt(project):
        hidden = project.get("hidden_layers", ())
        colors = program20.yt(position * program20.NOMINAL_SECONDS, levels, hidden)
        if keyboard is not None and 5 not in hidden:
            colors[0] = keyboard
        program20.overlay_edits(project, pos, colors)
    else:
        colors = frames[int(pos)].copy()
        # Cross-fade sampled motion through the loop seam. A strobe or an
        # explicitly stepped sequence must retain its hard boundaries.
        part = pos - int(pos)
        if part and len(frames) > 1 and project.get("source") in ("1", "SaveFile"):
            other = frames[(int(pos) + 1) % len(frames)]
            weight = part * part * (3 - 2 * part)
            for i, (a, b) in enumerate(zip(colors, other)):
                mixed = program20.mix(bytes.fromhex(a[1:]), bytes.fromhex(b[1:]), weight)
                colors[i] = "#%02x%02x%02x" % tuple(round(v) for v in mixed)
    # Rows higher up in the editor have priority over lower rows.
    for row in reversed(project.get("tracks", ())):
        if not row["visible"]:
            continue
        for clip in row["clips"]:
            if clip["start"] <= pos < clip["end"]:
                for i, zone in enumerate(row["zones"]):
                    colors[zone] = color_at(clip, pos, i, len(row["zones"]))
                break
    return colors


def resize_frames(rows, at, insert):
    """Keep blocks aligned when the underlying frame at 'at' is copied or removed."""
    for row in rows:
        for clip in row["clips"]:
            for field in ("start", "end"):
                if clip[field] > at:
                    clip[field] += 1 if insert else -1
        row["clips"] = [c for c in row["clips"] if c["start"] < c["end"]]
