"""Native timeline, selection and drag editing for the G531GD Creator."""

import math
from copy import deepcopy

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QLinearGradient, QPen
from PyQt6.QtWidgets import QApplication, QInputDialog, QPushButton, QWidget

import layers20
import program20
import scroll20
import ui20

# Source scripts give the effect *queue*, not every row or the project file.
# Keep the visible gaps. Only layers targeting physical LEDs have controls.
SOURCE_NAMES = {"POLICE": [2, 1, 4, 3], "yt": [4, 3, 1, 1], "SaveFile": [4, 3, 1, 1], "1": [4, 3, 1, 1]}
FX_NAMES = {
    "Music": "Musik",
    "Comet": "Komet",
    "Static": "Statis",
    "Strobing": "Berkedip",
    "Star": "Bintang",
}


class EffectTile(QPushButton):
    def __init__(self, editor, name):
        super().__init__()
        self.editor = editor
        self.name = name
        self.setToolTip(name + " · Seret ke layer atau klik untuk memilih")
        self.setAccessibleName(name)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.clicked.connect(lambda: editor.effect(name))
        self.origin = None

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.origin = event.globalPosition().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        t = self.editor.timeline
        if (
            self.origin is not None
            and (event.globalPosition().toPoint() - self.origin).manhattanLength()
            >= QApplication.startDragDistance()
        ):
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            t.hover = t.drop_location(t.mapFromGlobal(event.globalPosition().toPoint()))
            t.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        t = self.editor.timeline
        point = event.globalPosition().toPoint()
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        t.hover = None
        t.update()
        dragging = (
            self.origin is not None
            and (point - self.origin).manhattanLength() >= QApplication.startDragDistance()
        )
        self.origin = None
        if dragging:
            self.setDown(False)
            target = t.drop_location(t.mapFromGlobal(point))
            if target is not None:
                t.insert(self.name, *target)
            return
        super().mouseReleaseEvent(event)


class Timeline(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.rail = scroll20.Scroll(self, 197, 223, "Gulir layer", 60)
        self.rail.valueChanged.connect(self.update)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.drag = self.hover = self.selected = self.clipboard = None
        self.row = -1
        self.icons = {}
        targets = {entry["id"]: set(entry["zones"]) for entry in program20.program()}
        self.yt_zones = {int(i): targets[fx] for i, fx in editor.original["yt"]["layers"] if fx in targets}

    @property
    def design_height(self):
        return 47 + self.rail.pageStep()

    @property
    def top(self):
        return self.rail.value() // 60

    @top.setter
    def top(self, row):
        self.rail.setValue(row * 60)

    def originals(self):
        e = self.editor
        project = e.drafts[e.key]
        source = project.get("source")
        if source not in SOURCE_NAMES:
            return []
        names = SOURCE_NAMES[source]
        labels = project.get("layer_names", {})
        queue = {
            int(n): FX_NAMES.get(fx.rstrip("0123456789"), "") for n, fx in e.original[source]["layers"]
        }
        return [
            (labels.get(str(i), f"Layer {names[i] if i < len(names) else i + 1}"), queue.get(i, ""))
            for i in range(12 if source == "POLICE" else 11)
        ]

    def source_zones(self):
        e = self.editor
        return self.yt_zones if program20.is_yt(e.drafts[e.key]) else {}

    def update_extent(self):
        n = len(self.editor.tracks) + len(self.originals())
        self.rail.setMaximum(max(0, n * 60 - self.rail.pageStep()))
        self.rail.setVisible(self.rail.maximum() > 0)
        self.setToolTip(
            "Klik mata untuk mengatur visibilitas layer atau pensil untuk mengubah nama. "
            "Geser penanda waktu untuk melihat bagian lain tanpa menghentikan pemutaran."
        )
        self.update()

    def resizeEvent(self, event):
        y = round(self.height() * 47 / self.design_height)
        width = max(13, round(self.width() / 100))
        self.rail.setGeometry(self.width() - width, y, width, self.height() - y)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            z = self.editor.zoom
            z.setValue(z.value() + (10 if event.angleDelta().y() > 0 else -10))
            return
        self.rail.wheelEvent(event)

    def span(self):
        e = self.editor
        count = len(e.frames)
        window = max(1, math.ceil(count / (1 + e.zoom.value() / 25)))
        return min(count - window, e.index // window * window), window

    def track_width(self):
        return max(1, self.rail.x() * 1920 / max(1, self.width()) - 326)

    def coords(self, point):
        x = point.x() * 1920 / self.width()
        y = point.y() * self.design_height / self.height()
        left, n = self.span()
        row = int((y - 47 + self.rail.value()) // 60) if y >= 47 else -1
        return x, row, left + (x - 326) * n / self.track_width()

    def drop_location(self, point):
        if self.editor.timer.isActive() or not self.rect().contains(point):
            return None
        x, row, pos = self.coords(point)
        if not 0 <= row < len(self.editor.tracks) or x < 326:
            return None
        return row, min(len(self.editor.frames) - 1, int(pos))

    def show_row(self, i):
        self.row = i
        pos = self.rail.value()
        if i * 60 < pos:
            self.rail.setValue(i * 60)
        elif (i + 1) * 60 > pos + self.rail.pageStep():
            self.rail.setValue((i + 1) * 60 - self.rail.pageStep())

    def current(self):
        if self.selected is not None:
            i, j = self.selected
            if i < len(self.editor.tracks) and j < len(self.editor.tracks[i]["clips"]):
                return self.editor.tracks[i]["clips"][j]
        return None

    def focus_row(self, i, j=None):
        e = self.editor
        self.show_row(i)
        self.selected = (i, j) if j is not None else None
        e.selection = set(e.tracks[i]["zones"])
        e.zone = min(e.selection)
        e.inspector(True)
        e.refresh()
        self.setFocus()

    def add_layer(self):
        e = self.editor
        if not e.selection or len(e.tracks) >= layers20.MAX_TRACKS or e.timer.isActive():
            return
        e.remember()
        self.push_row()
        self.focus_row(0)

    def push_row(self):
        e = self.editor
        names = {r["name"] for r in e.tracks}
        n = 1 + len(self.originals()) + len(e.tracks)
        while f"Layer {n}" in names:
            n += 1
        e.tracks.insert(0, layers20.new_track(f"Layer {n}", e.selection or {e.zone}))
        self.update_extent()

    def insert(self, name, row, start, copy=None):
        e = self.editor
        if e.timer.isActive() or name not in layers20.EFFECTS:
            return
        new = row >= len(e.tracks)
        if new and len(e.tracks) >= layers20.MAX_TRACKS:
            return
        if not new and len(e.tracks[row]["clips"]) >= layers20.MAX_CLIPS:
            return
        start = min(len(e.frames) - 1, max(0, start))
        length = copy["end"] - copy["start"] if copy else max(1, len(e.frames) // 2)
        if not new:
            clips = e.tracks[row]["clips"]
            # Don't overwrite existing blocks when dropping or pasting inside one.
            for c in clips:
                if c["start"] <= start < c["end"]:
                    start = c["end"]
            if start >= len(e.frames):
                e.owner.run(lambda: "Tidak ada ruang kosong di sini. Geser atau pendekkan blok dahulu.")
                return
        e.remember()
        if new:
            self.push_row()
            row = 0
        clips = e.tracks[row]["clips"]
        end = min([start + length, len(e.frames)] + [c["start"] for c in clips if c["start"] > start])
        clip = (
            layers20.block(name, start, end, e.colors[e.zone])
            if copy is None
            else dict(copy, start=start, end=end)
        )
        clips.append(clip)
        clips.sort(key=lambda c: c["start"])
        e.index = start
        self.focus_row(row, clips.index(clip))

    def delete(self):
        e = self.editor
        if e.timer.isActive() or not 0 <= self.row < len(e.tracks):
            return
        e.remember()
        if self.current():
            i, j = self.selected
            e.tracks[i]["clips"].pop(j)
        else:
            e.tracks.pop(self.row)
        self.selected = None
        self.row = -1
        e.inspector(False)
        e.refresh()

    def shortcut(self, key):
        if key == "copy" and self.current():
            self.clipboard = deepcopy(self.current())
        elif key == "paste" and self.clipboard and 0 <= self.row < len(self.editor.tracks):
            self.insert(
                self.clipboard["fx"],
                self.row,
                self.current()["end"] if self.current() else self.editor.index,
                self.clipboard,
            )
        elif key == "delete":
            self.delete()

    def locate(self, i, pos):
        if not 0 <= i < len(self.editor.tracks):
            return None
        padding = min(0.28, 8 * self.span()[1] / max(1, self.rail.x() - self.width() * 326 / 1920))
        for j, c in enumerate(self.editor.tracks[i]["clips"]):
            if c["start"] - padding <= pos < c["end"] + padding:
                mode = (
                    "start"
                    if abs(pos - c["start"]) <= padding
                    else "end"
                    if abs(pos - c["end"]) <= padding
                    else "move"
                )
                return j, mode
        return None

    def layer_action(self, row, rename):
        """Reference row numbers are local to the script, even with extra rows above."""
        e = self.editor
        project = e.drafts[e.key]
        source = row - len(e.tracks)
        if source >= 0 and source not in self.source_zones():
            e.owner.run(lambda: "Fitur belum dikembangkan")
            return
        if rename:
            current = self.originals()[source][0] if source >= 0 else e.tracks[row]["name"]
            name, ok = QInputDialog.getText(self, "Ubah nama layer", "Nama layer", text=current)
            name = name.strip()
            if not ok or not 0 < len(name) <= 40 or name == current or project is not e.drafts[e.key]:
                return
            e.remember()
            if source >= 0:
                project.setdefault("layer_names", {})[str(source)] = name
            else:
                e.tracks[row]["name"] = name
        else:
            e.remember()
            if source >= 0:
                hidden = set(project.get("hidden_layers", [])) ^ {source}
                if hidden:
                    project["hidden_layers"] = sorted(hidden)
                else:
                    project.pop("hidden_layers", None)
            else:
                e.tracks[row]["visible"] = not e.tracks[row]["visible"]
        e.refresh()

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        e = self.editor
        x, i, pos = self.coords(event.position())
        self.drag = None
        self.setFocus()
        if 0 <= i < len(e.tracks) + len(self.originals()) and (x < 56 or 218 <= x < 265):
            self.layer_action(i, x >= 218)
            return
        if 0 <= i < len(e.tracks):
            hit = self.locate(i, pos) if x >= 326 else None
            if hit and not e.timer.isActive():
                j, mode = hit
                self.focus_row(i, j)
                self.drag = (pos, mode, dict(self.current()), False)
                return
            self.focus_row(i)
        elif len(e.tracks) <= i < len(e.tracks) + len(self.originals()):
            zones = self.source_zones().get(i - len(e.tracks))
            if zones:
                self.selected = None
                self.row = i
                e.selection = zones.copy()
                e.zone = min(zones)
                e.inspector(True)
                e.refresh()
            else:
                e.owner.run(lambda: "Fitur belum dikembangkan")
                return
        if x >= 326:
            self.selected = None
            self.drag = (None, "scrub", self.span(), False)
            e.seek(min(len(e.frames) - 1, max(0, int(pos))))
            e.refresh()

    def mouseMoveEvent(self, event):
        e = self.editor
        x, i, pos = self.coords(event.position())
        if self.drag is None:
            hit = self.locate(i, pos) if x >= 326 and not e.timer.isActive() else None
            self.setCursor(
                Qt.CursorShape.SizeHorCursor
                if hit and hit[1] != "move"
                else Qt.CursorShape.PointingHandCursor
            )
            return
        origin, mode, before, saved = self.drag
        if mode == "scrub":
            left, n = before
            e.seek(max(left, min(left + n - 1, int(left + (x - 326) * n / self.track_width()))))
        elif self.current() and not e.timer.isActive():
            row, j = self.selected
            clips = e.tracks[row]["clips"]
            start, end = before["start"], before["end"]
            lo = clips[j - 1]["end"] if j else 0
            hi = clips[j + 1]["start"] if j + 1 < len(clips) else len(e.frames)
            delta = round(pos - origin)
            if mode == "move":
                delta = max(lo - start, min(hi - end, delta))
                start, end = start + delta, end + delta
            elif mode == "start":
                start = max(lo, min(end - 1, start + delta))
            else:
                end = max(start + 1, min(hi, end + delta))
            if (start, end) != (self.current()["start"], self.current()["end"]):
                if not saved:
                    e.remember()
                    self.drag = (origin, mode, before, True)
                self.current().update(start=start, end=end)
        e.refresh()

    def mouseReleaseEvent(self, event):
        if self.drag:
            self.mouseMoveEvent(event)
            self.drag = None

    def paintEvent(self, event):
        e = self.editor
        p = ui20.paint(self, 1920, self.design_height)
        ui20.fill(p, 0, 0, 1920, self.design_height, "#181818")
        ui20.fill(p, 0, 0, 326, 46, "#343434")
        ui20.pix(p, e.owner.studio_art, 0, 0, 145, 44, (0, 708, 145, 44))
        if e.timer.isActive() or e.device is not None:
            ui20.fill(p, 54, 0, 44, 44, "#343434")
            for x in (69, 79):
                ui20.fill(p, x, 12, 4, 21, "#eee")
        t = (e.index + e.fraction) * e.frame_ms / 1000
        ui20.tx(p, 167, 24, 147, f"{int(t // 60):02}:{t % 60:05.2f}", 15, ui20.INK, "r")
        left, n = self.span()
        width = self.track_width()
        dx = width / n
        g = QLinearGradient(326, 0, 1920, 0)
        for j in range(7):
            g.setColorAt(j / 6, QColor.fromHsv(j * 48, 230, 255))
        ui20.fill(p, 326, 43, 1594, 3, g)
        for i in range(n):
            x = 326 + i * dx
            ui20.line(p, x, 32, x, 43, "#aaa")
            if i % max(1, math.ceil(104 / dx)) == 0 and x + 70 <= 1920:
                time = (left + i) * e.frame_ms / 1000
                ui20.tx(p, x + 4, 33, 120, f"{int(time // 60):02}:{time % 60:05.2f}", 15, ui20.INK)
        originals = self.originals()
        targets = self.source_zones()
        hidden = e.drafts[e.key].get("hidden_layers", ())
        for i in range(self.top, len(e.tracks) + len(originals)):
            y = 47 + 60 * i - self.rail.value()
            if y > self.design_height:
                break
            sample = i >= len(e.tracks)
            enabled = not sample or i - len(e.tracks) in targets
            if sample:
                source = i - len(e.tracks)
                name, fx = originals[source]
                on = source not in hidden
                clips = [{"start": 0, "end": len(e.frames), "fx": fx}] if fx else []
            else:
                row = e.tracks[i]
                name, on, clips = row["name"], row["visible"], row["clips"]
            p.save()
            p.setClipRect(QRectF(0, 47, 326 + width, self.rail.pageStep()))
            selected = enabled and self.row == i and (not sample or self.hasFocus())
            ui20.fill(p, 0, y, 325, 58, "#404040" if selected else "#303030")
            ui20.fill(p, 326, y + 8, width, 47, "#202020")
            color = "#888" if not enabled or not on else ui20.INK
            ui20.line(p, 60, y + 17, 60, y + 43, "#555")
            ui20.tx(p, 76, y + 31, 143, name, 17, color)
            if not enabled:
                p.setOpacity(0.32)
            ui20.pix(p, e.owner.studio_art, 12, y + 15, 36, 34, (12, 834 if on else 774, 36, 34))
            ui20.pix(p, e.owner.studio_art, 225, y + 15, 33, 34, (225, 774, 33, 34))
            p.setPen(QPen(QColor(color), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(291, y + 31), 12, 12)
            if selected:
                p.setBrush(QColor(ui20.INK))
                p.drawEllipse(QPointF(291, y + 31), 6, 6)
            if not enabled or not on:
                p.setOpacity(0.55)
            p.setClipRect(QRectF(326, 47, width, self.rail.pageStep()))
            for j, c in enumerate(clips):
                a = 326 + (c["start"] - left) * dx
                b = 326 + (c["end"] - left) * dx
                active = not sample and self.selected == (i, j)
                if b <= 326 or a >= 326 + width:
                    continue
                ui20.fill(p, a + 1, y + 7, b - a - 2, 47, "#393939" if active else "#242424")
                if active:
                    ui20.line(p, a + 1, y + 7, b - 1, y + 7, "#aaa")
                    ui20.line(p, a + 1, y + 53, b - 1, y + 53, "#aaa")
                if not sample:
                    ui20.fill(p, a + 1, y + 7, 5, 47, c["color"])
                    ui20.fill(p, b - 5, y + 7, 4, 47, "#ddd" if active else "#666")
                start = max(326, a) + 14
                if b - start > 51:
                    fx = c["fx"]
                    asset = {
                        "Musik": "musiceffect",
                        "Bintang": "starrynight",
                        "Berkedip": "strobing",
                        "Komet": "comet",
                        "Statis": "static",
                        "Bernapas": "breathing",
                        "Siklus warna": "colorcycle",
                    }.get(fx, "rainbow")
                    if asset not in self.icons:
                        self.icons[asset] = QIcon(str(ui20.ART / (asset + "_n.svg")))
                    self.icons[asset].paint(p, QRectF(start, y + 14, 32, 32).toRect())
                    ui20.tx(p, start + 47, y + 31, min(160, b - start - 51), fx, 16, color)
                    if b - start > 200:
                        p.setPen(QPen(QColor("#aaa" if on else "#444"), 2))
                        p.drawPoints(
                            [
                                QPointF(x, y + 31)
                                for x in range(round(start + 181), round(min(1920, b - 8)), 19)
                            ]
                        )
            if self.hover and self.hover[0] == i:
                ui20.fill(p, 326 + (self.hover[1] - left) * dx, y + 5, 3, 51, ui20.GOLD)
            p.restore()
        x = 326 + (e.index + e.fraction - left) * dx
        ui20.line(p, x, 20, x, self.design_height, "#aaa", 2)
        ui20.pix(p, e.owner.studio_art, x - 8, 1, 18, 27, (362, 707, 18, 27))
        p.end()
