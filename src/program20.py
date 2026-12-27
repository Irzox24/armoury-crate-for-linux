"""G531GD lighting data from the Windows yt script. Wallpaper is a separate device."""

import colorsys
import json
import math
import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets/windows"
FRAME_MS = 25
NOMINAL_SECONDS = 0.6
METER_PREF = "creator/ytOutput"
KEYBOARD_PREF = "creator/ytKeyboard"
LAPTOP_ROWS = (0, 1, 5, 6, 7, 8, 9)


def keyboard(prefs, name):
    if name != "yt":
        return None
    color = prefs.value(KEYBOARD_PREF, "")
    return color if isinstance(color, str) and re.fullmatch("#[0-9a-fA-F]{6}", color) else None


def extract(lab, out):
    """Bundle only the light targets and color controls of the original lighting queue."""
    script = json.loads((lab / "profil/profil-yt.json").read_text())
    data = []
    for fx in script["animation"]["effects"]:
        ids = next(z["led"] for z in fx["zones"] if z["target"] == "NB_Keyboard_LED")
        if not ids:
            continue
        params = fx["params"]
        color = params["initColor"]
        entry = {
            "id": fx["id"],
            "zones": [0 if x == 0 else x - 1 for x in ids],
            "hls": [float(color[k]) for k in ("hue", "lightness", "saturation")],
            "waves": {},
        }
        if "animelist" in params:
            entry["audio"] = {k: int(v) for k, v in params["animelist"].items()}
        for w in params["waveList"]["wave"]:
            if w["type"] == "ConstantWave":
                continue
            slot = w["bindToSlot"]["slot"][0]["@key"]
            nodes = w.get("customized", {}).get("node", [])
            entry["waves"][slot] = {
                "kind": w["type"],
                "hz": float(w["freq"]),
                "min": float(w["min"]),
                "max": float(w["max"]),
                "nodes": [[float(n["phase"]), float(n["fx"])] for n in nodes],
            }
        data.append(entry)
    assert {z for row in data for z in row["zones"]} == set(range(7))
    (out / "yt-program.json").write_text(json.dumps(data, indent=2) + "\n")


@lru_cache(maxsize=1)
def program():
    return json.loads((ASSETS / "yt-program.json").read_text())


def linear(w, t):
    phase = (t * w["hz"]) % 1
    a, x = w["nodes"][0]
    for b, y in w["nodes"][1:]:
        if phase <= b and b > a:
            delta = y - x
            if w["kind"] == "ShortPathLinearWave":
                delta = (delta + 0.5) % 1 - 0.5
            return (
                (x + delta * (phase - a) / (b - a)) % 1
                if w["kind"] == "ShortPathLinearWave"
                else x + delta * (phase - a) / (b - a)
            )
        a, x = b, y
    return x


def mix(old, new, amount):
    return tuple(a + (b - a) * amount for a, b in zip(old, new))


def fade_color(first: str, second: str, weight: float) -> str:
    channels = mix(bytes.fromhex(first[1:]), bytes.fromhex(second[1:]), weight)
    return "#" + bytes(round(v) for v in channels).hex()


def yt(t, levels=(0.0, 0.0), hidden=()):
    """Evaluate from absolute time, including across the reference timeline boundary.

    RMS envelopes approximate Music's private audio types. Static, target pairs,
    color ramps, and SineWave parameters come from profil-yt.json.
    """
    out = [(0.0, 0.0, 0.0)] * 7
    for row, layer in reversed(tuple(zip(LAPTOP_ROWS, program()))):
        if row in hidden:
            continue
        h, l, s = layer["hls"]
        waves = layer["waves"]
        if "HUE" in waves:
            h = linear(waves["HUE"], t)
            l = linear(waves["LIGHTNESS"], t)
        base = colorsys.hls_to_rgb(h, l, s)
        for z in layer["zones"]:
            if z == 0 and row == 5:
                # Static5 is fully opaque over Star8 on the only keyboard zone.
                out[0] = base
                continue
            if "audio" not in layer:
                # A fixed shuffled phase per zone keeps editor and LEDs in step.
                wave = waves["LIGHTNESS"]
                phase = (t * wave["hz"] + z * 0.61803399) % 1
                level = 0.5 - 0.5 * math.cos(2 * math.pi * phase)
                light = wave["min"] + (wave["max"] - wave["min"]) * level
                out[z] = mix(out[z], colorsys.hls_to_rgb(h, light, s), level)
                continue
            audio = layer["audio"]
            side = 0 if z <= 3 else 1
            energy = 0.82 * levels[side] + 0.18 * levels[1 - side]
            # Type 15 includes a separate side-light brightness multiplier.
            kind = audio["audiotype"]
            if kind == 15:
                amount = (0.42 + 0.58 * energy) * audio["brightness"] / 255
            elif kind == 23:
                amount = 0.36 + 0.5 * energy
            elif kind == 21:
                amount = 0.12 + 0.85 * energy
            else:
                amount = 0.09 + 0.91 * energy
            out[z] = mix(out[z], base, min(1, amount))
    return ["#" + bytes(round(v * 255) for v in rgb).hex() for rgb in out]


@lru_cache(maxsize=1)
def reference():
    old = json.loads((ASSETS / "profiles.json").read_text())["yt"]["frames"]
    return old, [yt(i * NOMINAL_SECONDS) for i in range(len(old))]


def upgrade(project):
    """Replace only a pristine sampled yt base, preserving handwritten frames and clips."""
    if project.get("source") == "yt" and project["frames"] == reference()[0]:
        project["frames"] = deepcopy(reference()[1])
    return project


def is_yt(project):
    return project.get("source") == "yt" and (
        "source_indices" in project or project["frames"] == reference()[1]
    )


def keep_source(project):
    # Retain a link to the original keyframe for *each* manual color edit,
    # including insertions and deletions. Unedited zones keep following audio.
    if is_yt(project):
        return project.setdefault("source_indices", list(range(len(project["frames"]))))


def overlay_edits(project, pos, colors):
    indices = project.get("source_indices")
    if indices is None:
        return
    frames = project["frames"]
    original = reference()[1]
    i = int(pos)
    j = (i + 1) % len(frames)
    part = pos - i
    weight = part * part * (3 - 2 * part)
    for zone, live in enumerate(colors):
        a = frames[i][zone]
        b = frames[j][zone]
        if a == original[indices[i]][zone]:
            a = live
        if b == original[indices[j]][zone]:
            b = live
        if a != live or b != live:
            colors[zone] = fade_color(a, b, weight)


def ease(previous, levels, dt):
    def step(a, b):
        b = min(1, max(0, b))
        tau = 0.044 if b > a else 0.145
        return b + (a - b) * math.exp(-max(0, dt) / tau)

    return tuple(step(a, b) for a, b in zip(previous, levels))
