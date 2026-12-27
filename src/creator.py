"""G531GD lighting editor. Source samples are immutable. Hardware playback is opt-in."""

import json
import logging
import re
import time
from copy import deepcopy
from pathlib import Path

from PyQt6.QtCore import QIODevice, QPointF, QRectF, QSaveFile, Qt, QTimer
from PyQt6.QtGui import (
    QColor,
    QIcon,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRegion,
    QShortcut,
)
from PyQt6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QFileDialog,
    QInputDialog,
    QMessageBox,
    QSpinBox,
    QStyle,
    QStyleOptionSpinBox,
    QWidget,
)

import board20
import layers20
import login20
import program20
import scroll20
import ui20
from live_aura import Output, from_hex
from timeline20 import EffectTile, Timeline

logger = logging.getLogger(__name__)
ART = Path(__file__).resolve().parent / "assets/windows"
NAMES = ["Keyboard", "Sisi kiri", "Sudut kiri", "Depan kiri", "Depan kanan", "Sudut kanan", "Sisi kanan"]
PREF = "creator/projects"
YT_LOCAL = "creator/ytSaved"
EXTRAS = ("hidden_layers", "layer_names", "source_indices")


def valid(project):
    if not isinstance(project, dict):
        return False
    frames = project.get("frames")
    speed = project.get("ms")
    hidden = project.get("hidden_layers", [])
    names = project.get("layer_names", {})
    if "source_indices" in project:
        indices = project["source_indices"]
        if not (
            project.get("source") == "yt"
            and isinstance(indices, list)
            and isinstance(frames, list)
            and len(indices) == len(frames)
            and all(type(n) is int and 0 <= n < len(program20.reference()[1]) for n in indices)
        ):
            return False
    if not isinstance(hidden, list) or not isinstance(names, dict):
        return False
    if (hidden or names) and project.get("source") != "yt":
        return False
    if (
        not all(type(i) is int and i in program20.LAPTOP_ROWS for i in hidden)
        or sorted(set(hidden)) != hidden
    ):
        return False
    if not all(
        k in {str(i) for i in program20.LAPTOP_ROWS} and isinstance(v, str) and 1 <= len(v.strip()) <= 40
        for k, v in names.items()
    ):
        return False
    return (
        type(speed) is int
        and 400 <= speed <= 3000
        and isinstance(frames, list)
        and 1 <= len(frames) <= 64
        and project.get("source") in (None, "yt", "1", "POLICE", "SaveFile")
        and layers20.valid_tracks(project.get("tracks", []), len(frames))
        and all(
            isinstance(f, list)
            and len(f) == len(NAMES)
            and all(isinstance(c, str) and re.fullmatch("#[0-9a-fA-F]{6}", c) for c in f)
            for f in frames
        )
    )


class ZoneTest:
    """Short, non-persistent seven-zone playback. Revert early on any error."""

    def __init__(self, engine=None):
        # Keep the output lock and audio source alive while testing. Only one
        # clock may write to the controller at any given time.
        self.engine = engine if engine is not None and engine.key is not None else None
        if self.engine is None:
            self.output = Output().start()
        else:
            if self.engine.output is None or not self.engine.timer.isActive():
                raise RuntimeError("Tunggu sampai efek aktif siap sebelum menguji zona.")
            self.output = self.engine.output
            self.engine.timer.stop()
        self.deadline = time.monotonic() + 30

    def send(self, frame):
        if self.engine is not None and self.engine.output is not self.output:
            raise RuntimeError("Efek aktif telah berubah.")
        if time.monotonic() >= self.deadline:
            raise RuntimeError("Batas uji 30 detik tercapai.")
        self.output.send([from_hex(c) for c in frame], False)

    def restore(self):
        if self.engine is None:
            self.output.close()
        elif self.engine.output is self.output:
            self.engine.timer.start()
            self.engine.tick()


class FrameDuration(QSpinBox):
    """Keep Fusion's spin controls visible against the dark editor."""

    def paintEvent(self, event):
        super().paintEvent(event)
        opt = QStyleOptionSpinBox()
        self.initStyleOption(opt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        for control, direction, enabled in (
            (QStyle.SubControl.SC_SpinBoxUp, -1, self.value() < self.maximum()),
            (QStyle.SubControl.SC_SpinBoxDown, 1, self.value() > self.minimum()),
        ):
            r = self.style().subControlRect(QStyle.ComplexControl.CC_SpinBox, opt, control, self)
            center = QRectF(r).center()
            radius = min(4, r.width() * 0.28, r.height() * 0.36)
            p.setBrush(QColor("#ddd" if enabled and self.isEnabled() else "#555"))
            triangle = ((-1, -0.5), (1, -0.5), (0, 0.6))
            points = [center + QPointF(dx * radius, dy * radius * direction) for dx, dy in triangle]
            p.drawPolygon(QPolygonF(points))
        p.end()


class Board(QWidget):
    """Seven interactive regions over the unlit G531GD illustration."""

    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.zoom = 1
        self.offset = QPointF()
        self.arranging = False
        self.origin = None
        self.box = None
        self.last_live = None
        self.dots = [QPointF(x, y) for y in range(134, 704, 20) for x in range(350, 1592, 20)]
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Ctrl+klik atau seret untuk memilih beberapa zona. Ctrl+gulir untuk memperbesar.")

        def area(*rects):
            shape = QPainterPath()
            for r in rects:
                part = QPainterPath()
                part.addRect(QRectF(*r))
                shape = shape.united(part)
            return shape

        self.regions = [
            area((455, 345, 315, 134)),
            area((410, 326, 6, 235)),
            area((410, 564, 6, 27), (410, 585, 27, 6)),
            area((440, 585, 167, 6)),
            area((617, 585, 167, 6)),
            area((786, 585, 28, 6), (808, 564, 6, 27)),
            area((808, 326, 6, 235)),
        ]

    def change_zoom(self, delta):
        self.zoom = max(0.65, min(1.65, self.zoom + delta))
        self.update()

    def update_lights(self, colors):
        # At 40 Hz, repaint only changed LEDs instead of the entire studio.
        dirty = QRegion()
        for i, path in enumerate(self.regions):
            if self.last_live and self.last_live[i] == colors[i]:
                continue
            r = path.boundingRect()
            x = (612 - 326 + self.offset.x() + (r.x() - 612) * self.zoom) * self.width() / 1268
            y = (411 - 116 + self.offset.y() + (r.y() - 411) * self.zoom) * self.height() / 588
            bounds = QRectF(
                x,
                y,
                r.width() * self.zoom * self.width() / 1268,
                r.height() * self.zoom * self.height() / 588,
            )
            dirty = dirty.united(QRegion(bounds.toAlignedRect().adjusted(-3, -3, 3, 3)))
        self.last_live = tuple(colors)
        if not dirty.isEmpty():
            self.update(dirty)

    def wheelEvent(self, event):
        self.change_zoom(0.1 if event.angleDelta().y() > 0 else -0.1)

    def design_point(self, pos):
        point = (
            QPointF(326 + pos.x() * 1268 / self.width(), 116 + pos.y() * 588 / self.height()) - self.offset
        )
        point = (point - QPointF(612, 411)) / self.zoom + QPointF(612, 411)
        return point

    def hit(self, pos):
        point = self.design_point(pos)
        for i, path in enumerate(self.regions):
            if path.intersects(QRectF(point.x() - 4, point.y() - 4, 8, 8)):
                return i

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.origin = event.position()
        self.anchor = QPointF(self.offset)
        self.previous = (
            self.editor.selection.copy()
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier
            else set()
        )

    def mouseMoveEvent(self, event):
        if self.origin is None:
            return
        if self.arranging:
            delta = event.position() - self.origin
            x = self.anchor.x() + delta.x() * 1268 / self.width()
            y = self.anchor.y() + delta.y() * 588 / self.height()
            self.offset = QPointF(max(-180, min(860, x)), max(-190, min(185, y)))
            self.update()
            return
        if (event.position() - self.origin).manhattanLength() > 4:
            self.box = QRectF(
                self.design_point(self.origin), self.design_point(event.position())
            ).normalized()
            self.update()

    def mouseReleaseEvent(self, event):
        if self.origin is None:
            return
        self.mouseMoveEvent(event)
        if self.arranging:
            self.origin = None
            return
        i = self.hit(event.position())
        if self.box is not None:
            chosen = self.previous | {n for n, path in enumerate(self.regions) if path.intersects(self.box)}
        elif i is not None:
            chosen = self.previous ^ {i}
        else:
            chosen = set()
        self.origin = self.box = None
        e = self.editor
        e.timeline.selected = None
        e.timeline.row = -1
        e.selection = chosen
        if chosen:
            e.zone = i if i in chosen else min(chosen)
        e.inspector(bool(chosen))
        e.refresh()

    def mouseDoubleClickEvent(self, event):
        if self.arranging:
            return
        i = self.hit(event.position())
        if i is not None:
            self.editor.select(i, True)
            self.editor.pick()

    def paintEvent(self, event):
        e = self.editor
        p = ui20.paint(self, 1268, 588)
        p.translate(-326, -116)
        ui20.fill(p, 326, 116, 1268, 588, "#181818")
        p.setPen(QPen(QColor("#acacac"), 1.4))
        p.drawPoints(self.dots)
        p.save()
        p.translate(self.offset)
        p.translate(612, 411)
        p.scale(self.zoom, self.zoom)
        p.translate(-612, -411)
        # Individual parts exclude the floating device toolbar in the source.
        ref = e.owner.studio_art
        ui20.pix(p, ref, 379, 174, 355, 28, (379, 174, 355, 28))
        ui20.fill(p, 733, 175, 96, 26, "#060606")
        ui20.pix(p, ref, 379, 201, 461, 396, (379, 201, 461, 396))
        colors = e.output_colors()
        for i, path in enumerate(self.regions):
            if not (e.inspecting or e.timer.isActive() or e.index or e.edited() or e.playing()):
                break
            color = QColor(colors[i])
            if i == 0:
                board20.draw_keyboard(p, ref, color)
            else:
                p.fillPath(path, color)
            if i in e.selection and e.inspecting:
                ui20.pen(p, "#eee", 2)
                p.drawPath(path)
        if self.box is not None:
            p.setBrush(QColor("#3048a4ff"))
            p.setPen(QPen(QColor("#8ccaff"), 1))
            p.drawRect(self.box)
        p.restore()
        ui20.pen(p, "#373737", 2)
        p.drawRect(QRectF(327, 117, 1266, 586))
        for x, y, w, h in (
            (732, 153, 459, 49),
            (932, 202, 101, 71),
            (327, 359, 22, 100),
            (1573, 359, 21, 100),
            (910, 682, 102, 22),
            (491, 648, 101, 42),
        ):
            ui20.pix(p, ref, x, y, w, h, (x, y, w, h))
        # Retain the original tab borders and zoom chevron but render the labels
        # at the current viewport scale, independently of the device zoom.
        ui20.fill(p, 760, 165, 186, 27, "#ccc")
        ui20.tx(p, 760, 177, 190, "Perangkat", 19, "#101010", "m")
        ui20.fill(p, 969, 165, 211, 27, "#101010")
        ui20.tx(p, 970, 177, 220, "Komponen PC", 19, "#737373", "m")
        ui20.pix(p, ref, 362, 648, 121, 42, (362, 648, 121, 42))
        ui20.fill(p, 374, 656, 59, 26, "#131313")
        ui20.tx(p, 380, 670, 65, f"{round(32 * self.zoom)} %", 18, ui20.INK)
        p.end()


class Creator(ui20.Surface):
    def __init__(self, owner):
        super().__init__(owner, 1920, 980)
        self.owner = owner
        self.device = None
        self.zone = self.index = 0
        self.fraction = 0
        self.selection = {0}
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.advance)
        self.available = False
        self.original = json.loads((ART / "profiles.json").read_text())
        self.original["yt"]["frames"] = deepcopy(program20.reference()[1])
        try:
            local = json.loads(owner.prefs.value(YT_LOCAL, "null"))
        except (TypeError, ValueError, RecursionError):
            local = None
        self.local_yt = local if valid(local) and program20.is_yt(local) else None
        self.original["Baru"] = {"frames": [["#ff00ff"] * len(NAMES) for _ in range(12)]}
        try:
            saved = json.loads(owner.prefs.value(PREF, "{}"))
        except (ValueError, TypeError):
            saved = {}
        self.saved = (
            {k: v for k, v in saved.items() if k not in self.original and valid(v)}
            if isinstance(saved, dict)
            else {}
        )
        self.drafts = {}
        self.history = {}
        self.redo_history = {}
        self.zoom = scroll20.SeekSlider(Qt.Orientation.Horizontal)
        self.zoom.setRange(0, 100)
        self.zoom.setToolTip("Skala lini waktu")
        self.zoom.setAccessibleName("Skala lini waktu")

        self.profile = QComboBox()
        self.profile.setMinimumWidth(100)
        self.profile.setMaximumWidth(200)
        self.profile.addItems([*self.original, *self.saved])
        self.profile.currentTextChanged.connect(self.load)
        self.profile.activated.connect(self.activate_profile)
        self.board = Board(self)
        self.timeline = Timeline(self)
        self.zoom.valueChanged.connect(self.timeline.update)
        b = owner.button
        self.play = b("", self.toggle)
        self.swatch = b("", self.pick)
        self.remove = b("", self.timeline.delete)
        self.save_btn = b("Smpn && terapkan", self.save_apply)
        self.save_btn.setToolTip("Simpan salinan lokal lalu putar di keyboard dan enam segmen light bar")
        self.inspecting = False
        self.shortcuts = []
        for combo, action in (("Ctrl+C", "copy"), ("Ctrl+V", "paste"), ("Delete", "delete")):
            key = QShortcut(QKeySequence(combo), self)
            key.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            key.activated.connect(lambda k=action: self.timeline.shortcut(k))
            self.shortcuts.append(key)
        self.put(self.board, 326, 76, 1268, 588, "custom")
        self.put(self.timeline, 0, 666, 1920, 270, "custom")
        self.spot(25, 17, 275, 40, "Perangkat tersedia", self.device_menu)
        self.add_layer = self.spot(351, 17, 165, 40, "Atur sebagai layer", self.timeline.add_layer)
        self.spot(540, 17, 168, 40, "Susun perangkat", self.arrange_device)
        self.undo_btn = self.spot(1203, 12, 48, 53, "Urungkan", lambda: self.restore_edit(False))
        self.redo_btn = self.spot(1252, 12, 48, 53, "Ulangi", lambda: self.restore_edit(True))
        self.undo_btn.setShortcut("Ctrl+Z")
        self.redo_btn.setShortcut("Ctrl+Y")
        self.put(self.save_btn, 1306, 17, 172, 40)
        self.spot(1498, 17, 38, 40, "Panduan Aura Creator", owner.guide)
        self.spot(1548, 17, 42, 40, "Pengaturan Aura Creator", None, shade=True)
        self.put(self.profile, 1637, 17, 226, 40)
        self.spot(1872, 12, 46, 52, "Kelola profil", self.profile_menu)
        self.spot(492, 609, 42, 41, "Pusatkan perangkat", lambda: self.fit(True))
        self.spot(546, 609, 42, 41, "Sesuaikan ukuran", self.fit)
        self.spot(1573, 319, 21, 100, "Panel kanan", None, shade=True)
        self.spot(327, 319, 22, 100, "Panel kiri", None, shade=True)
        self.spot(910, 642, 102, 22, "Panel lini waktu", None, shade=True)
        self.spot(363, 609, 121, 42, "Skala perangkat", self.zoom_menu)
        self.spot(738, 115, 220, 48, "Perangkat G531GD", None)
        self.spot(959, 115, 230, 48, "Komponen PC", None)
        self.spot(7, 668, 44, 43, "Bingkai sebelumnya", lambda: self.step(-1))
        self.put(self.play, 54, 668, 44, 43, "hit")
        self.spot(99, 668, 44, 43, "Bingkai berikutnya", lambda: self.step(1))
        self.remove.setAccessibleName("Hapus blok atau layer")
        self.put(self.remove, 265, 937, 57, 42, "hit")
        self.put(self.zoom, 389, 941, 212, 34, "custom")
        self.spot(332, 937, 53, 42, "Perkecil skala", lambda: self.zoom.setValue(self.zoom.value() - 10))
        self.spot(612, 937, 56, 42, "Perbesar skala", lambda: self.zoom.setValue(self.zoom.value() + 10))
        # Each supplied SVG has different inner padding. These viewport sizes
        # keep the visible glyphs 45 pixels across in the Windows reference.
        self.effect_list = [
            (title, QIcon(str(ART / f"{asset}_n.svg")), size)
            for title, asset, size in [
                ("Statis", "static", 60),
                ("Bernapas", "breathing", 54),
                ("Siklus warna", "colorcycle", 67),
                ("Pelangi", "rainbow", 59),
                ("Berkedip", "strobing", 57),
                ("Komet", "comet", 64),
                ("Bintang", "starrynight", 59),
                ("Gradasi", "rainbow", 59),
            ]
        ]
        self.effect_buttons = []
        for i, (title, _, _) in enumerate(self.effect_list):
            top = 148 + i * 93
            self.effect_buttons.append(self.put(EffectTile(self, title), 0, top, 306, 86, "hit"))
        scroll20.bind(self, 315, 137, 527, 235, self.effect_buttons, "Gulir daftar efek", step=70)
        self.spot(0, 77, 320, 61, "Daftar efek", None, shade=True)
        self.put(self.swatch, 1613, 202, 138, 42, "custom")
        from effects20 import EffectSlider

        self.block_color = self.put(
            owner.button("", lambda: self.change_color("color")), 1614, 201, 129, 41, "custom"
        )
        self.block_second = self.put(
            owner.button("", lambda: self.change_color("second")), 1761, 201, 138, 41, "custom"
        )
        self.block_speed = self.put(EffectSlider(tick_pad=18), 1613, 294, 288, 63, "slider")
        self.block_speed.setRange(1, 5)
        self.block_speed.setPageStep(1)
        self.block_speed.setTracking(False)
        self.block_speed.setAccessibleName("Kecepatan blok")
        self.block_speed.valueChanged.connect(lambda value: self.edit_block("speed", value))
        self.reverse = self.put(owner.button("Balik arah", self.reverse_block), 1613, 372, 288, 40, size=16)
        self.block_fields = []
        for x, field, title in ((1613, "start", "Mulai"), (1761, "end", "Selesai")):
            spin = FrameDuration()
            spin.setAccessibleName(title + " blok dalam milidetik")
            spin.setKeyboardTracking(False)
            spin.setSuffix(" ms")
            spin.valueChanged.connect(lambda value, k=field: self.adjust_time(k, value))
            self.block_fields.append(self.put(spin, x, 464, 140, 44, size=14))
        self.clip_controls = [
            self.block_color,
            self.block_second,
            self.block_speed,
            self.reverse,
            *self.block_fields,
        ]
        self.footer = {b: r for b, r in self.anchors.items() if r[1] >= 936}
        self.load(self.profile.currentText())
        record = login20.snapshot(owner.prefs)
        if record and self.profile.findText(record["name"]) >= 0:
            self.profile.setCurrentText(record["name"])

    def expand_tracks(self, spare):
        """Keep the board at its original aspect and reveal extra timeline rows."""
        extra = max(0, min(197, int(spare)))
        if self.dh != 980 + extra:
            self.dh = 980 + extra
            rail = self.timeline.rail
            rail.setPageStep(223 + extra)
            self.timeline.update_extent()
            self.anchors[self.timeline] = (0, 666, 1920, 270 + extra, "custom", 18)
            for b, (x, y, *rest) in self.footer.items():
                self.anchors[b] = (x, y + extra, *rest)
        return extra

    def layout_controls(self):
        super().layout_controls()
        scale = min(self.width() / self.dw, self.height() / self.dh)
        size = max(8, round(15 * scale))
        if self.swatch.property("captionSize") == size:
            return
        self.swatch.setProperty("captionSize", size)
        self.zoom.setStyleSheet(
            "QSlider::groove:horizontal{background:#555;"
            f"height:{max(2, size // 3)}px}}"
            "QSlider::handle:horizontal{background:#ddd;border:1px solid #777;"
            f"border-radius:2px;width:{size - 2}px;margin:-{size // 2}px 0}}"
        )
        self.update_swatch()
        if self.inspecting:
            self.sync_inspector()

    def update_swatch(self):
        color = QColor(self.output_colors()[self.zone])
        ink = "#111" if color.lightness() > 135 else "#fff"
        size = self.swatch.property("captionSize") or 15
        self.swatch.setText(color.name().upper())
        style = (
            f"QPushButton {{background:{color.name()};color:{ink};"
            f"padding:0;min-height:0;font:{size}px {ui20.CSS_FONTS};}}"
        )
        if self.swatch.styleSheet() != style:
            self.swatch.setStyleSheet(style)

    @property
    def tracks(self):
        return self.drafts[self.key].setdefault("tracks", [])

    def output_colors(self):
        if not self.timer.isActive() and self.playing() and self.owner.engine.colors is not None:
            return ["#" + bytes(rgb).hex() for rgb in self.owner.engine.colors]
        pos = self.index + self.fraction
        levels = (0.0, 0.0)
        if self.active_profile():
            pattern = self.owner.engine.pattern
            levels = pattern.meter
            pos = pattern.last_time * 1000 / self.frame_ms
        if self.timer.isActive() and hasattr(self, "_preview_pos"):
            pos = self._preview_pos
            if self.device is not None and self.active_profile() and self.owner.engine.creator_meter:
                levels = self.owner.engine.creator_meter.levels()
        return layers20.render(
            self.drafts[self.key], pos, levels, keyboard=program20.keyboard(self.owner.prefs, self.key)
        )

    def display_live(self):
        if (
            self.timer.isActive()
            or not self.isVisible()
            or self.window().isMinimized()
            or not self.active_profile()
        ):
            return
        self.board.update_lights(self.output_colors())
        if self.swatch.isVisible():
            self.update_swatch()

    def _show_position(self, pos):
        self._preview_pos = pos
        local = pos % len(self.frames)
        self.index = int(local)
        self.fraction = local - self.index
        self.timeline.update()

    def inspector(self, show):
        self.inspecting = show
        self.sync_inspector()
        self.board.update()
        self.timeline.update()
        self.update()

    def sync_inspector(self):
        clip = self.timeline.current() if self.inspecting else None
        self.swatch.setVisible(
            self.inspecting and not clip and self.timeline.row < 0 and len(self.selection) == 1
        )
        self.swatch.setAccessibleName("Warna " + NAMES[self.zone])
        for b in self.clip_controls:
            b.setVisible(bool(clip))
            b.setEnabled(not self.timer.isActive())
        if not clip:
            return
        for b, field in ((self.block_color, "color"), (self.block_second, "second")):
            color = QColor(clip[field])
            b.setText(color.name().upper())
            b.setStyleSheet(
                f"background:{color.name()};color:{'#111' if color.lightnessF() > 0.59 or color.green() > 175 else '#fff'};font:{max(8, round(16 * self.width() / 1920))}px {ui20.CSS_FONTS};padding:0;min-height:0"
            )
        self.block_color.setVisible(clip["fx"] not in ("Siklus warna", "Pelangi"))
        self.block_second.setVisible(clip["fx"] == "Gradasi")
        self.block_speed.setVisible(clip["fx"] not in ("Statis", "Gradasi"))
        self.block_speed.blockSignals(True)
        self.block_speed.setValue(clip["speed"])
        self.block_speed.blockSignals(False)
        self.reverse.setVisible(clip["fx"] in ("Pelangi", "Komet", "Gradasi"))
        self.reverse.setText("Arah kiri" if clip["reverse"] else "Arah kanan")
        row, j = self.timeline.selected
        clips = self.tracks[row]["clips"]
        lo = clips[j - 1]["end"] if j else 0
        hi = clips[j + 1]["start"] if j + 1 < len(clips) else len(self.frames)
        unit = self.frame_ms
        for b, k, a, z in (
            (self.block_fields[0], "start", lo, clip["end"] - 1),
            (self.block_fields[1], "end", clip["start"] + 1, hi),
        ):
            b.blockSignals(True)
            b.setRange(a * unit, z * unit)
            b.setSingleStep(unit)
            b.setValue(clip[k] * unit)
            b.blockSignals(False)

    def edit_block(self, field, value):
        clip = self.timeline.current()
        if clip is not None and not self.timer.isActive() and value != clip[field]:
            self.remember()
            clip[field] = value
            self.refresh()

    def adjust_time(self, key, ms):
        self.edit_block(key, round(ms / self.frame_ms))
        self.sync_inspector()

    def change_color(self, field):
        clip = self.timeline.current()
        if clip:
            c = QColorDialog.getColor(
                QColor(clip[field]), self, "Warna blok", QColorDialog.ColorDialogOption.DontUseNativeDialog
            )
            if c.isValid():
                self.edit_block(field, c.name())

    def reverse_block(self):
        clip = self.timeline.current()
        if clip:
            self.edit_block("reverse", not clip["reverse"])

    def step(self, delta):
        self.seek((self.index + delta) % len(self.frames))
        self.refresh()

    def seek(self, index):
        self.index = max(0, min(len(self.frames) - 1, int(index)))
        self.fraction = 0
        if self.timer.isActive():
            self._preview_pos = self.index
            self._origin = time.monotonic() - self.index * self.frame_ms / 1000

    def arrange_device(self):
        self.board.arranging = not self.board.arranging
        self.board.setCursor(
            Qt.CursorShape.SizeAllCursor if self.board.arranging else Qt.CursorShape.PointingHandCursor
        )
        self.update()

    def fit(self, center=False):
        if self.board.arranging:
            self.arrange_device()
        self.board.zoom = 1
        self.board.offset = QPointF(348, 0) if center else QPointF()
        self.board.update()
        self.inspector(False)

    def menu(self, items):
        from PyQt6.QtGui import QCursor
        from PyQt6.QtWidgets import QMenu

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu{background:#181818;color:white} QMenu::item{padding:9px 18px} QMenu::item:selected{background:#413827}"
        )
        for title, fn in items:
            item = menu.addAction(title, lambda checked=False, action=fn: self.owner.run(action))
            if title in ui20.LAPTOP_NAMES:
                item.setFont(ui20.fitted_font(15, 480, title))
        menu.aboutToHide.connect(menu.deleteLater)
        menu.popup(QCursor.pos())

    def zoom_menu(self):
        def scale(value):
            self.board.zoom = value / 32
            self.board.update()

        self.menu([(f"{n} %", lambda v=n: scale(v)) for n in (25, 32, 40, 50)])

    def device_menu(self):
        def choose():
            if self.board.arranging:
                self.arrange_device()
            self.select(0, True)
            self.selection = set(range(7))
            self.refresh()

        self.menu([("ROG Strix G531GD", choose)])

    def is_yt_draft(self) -> bool:
        return self.key == "yt" and program20.is_yt(self.drafts[self.key])

    def profile_menu(self):
        options = [
            ("Baru", lambda: self.profile.setCurrentText("Baru")),
            ("Simpan salinan", self.save),
            ("Impor profil lokal…", self.import_local),
            ("Ekspor profil lokal…", self.export_local),
        ]
        if self.is_yt_draft():
            active = self.owner.prefs.value(program20.METER_PREF, False, type=bool)
            label = "Berhenti mengikuti audio keluaran" if active else "Ikuti audio keluaran"
            options.append((label, lambda: self.audio_yt(not active)))
        self.menu(options)

    def keyboard_yt(self, reset=False):
        if not self.is_yt_draft():
            return
        prefs = self.owner.prefs
        old = program20.keyboard(prefs, self.key)
        engine = self.owner.engine
        pattern = engine.pattern if self.active_profile() else None

        def apply(color):
            if pattern is not None and engine.pattern is pattern:
                pattern.keyboard = color

        if reset:
            color = None
            prefs.remove(program20.KEYBOARD_PREF)
        else:
            picker = QColorDialog(QColor(old or self.original["yt"]["frames"][0][0]), self)
            picker.setWindowTitle("Warna keyboard yt")
            picker.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog)
            picker.currentColorChanged.connect(lambda c: apply(c.name()))
            try:
                if not picker.exec():
                    apply(old)
                    return
                color = picker.currentColor().name()
            finally:
                picker.deleteLater()
            prefs.setValue(program20.KEYBOARD_PREF, color)
        apply(color)
        login20.sync(prefs)
        self.refresh()

    def audio_yt(self, enabled):
        self.owner.prefs.setValue(program20.METER_PREF, enabled)
        login20.sync(self.owner.prefs)
        eng = self.owner.engine
        if eng.key == "creator" and getattr(eng.pattern, "profile_name", None) == "yt":
            eng.follow_yt(enabled)
        return "yt mengikuti level audio keluaran." if enabled else "yt berjalan tanpa mengikuti audio."

    def export_local(self):
        name, _ = QFileDialog.getSaveFileName(
            self, "Ekspor profil lokal", "Aura-G531GD.json", "Profil G531GD (*.json)"
        )
        if not name:
            return
        data = json.dumps({"format": "G531GD-1", "project": self.drafts[self.key]}, indent=2).encode()
        output = QSaveFile(name)
        if (
            not output.open(QIODevice.OpenModeFlag.WriteOnly)
            or output.write(data) != len(data)
            or not output.commit()
        ):
            raise OSError("Ekspor profil gagal.")
        return "Profil lokal diekspor."

    def import_local(self):
        name, _ = QFileDialog.getOpenFileName(self, "Impor profil lokal", "", "Profil G531GD (*.json)")
        if not name:
            return
        with Path(name).open("rb") as f:
            raw = f.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError("Ukuran profil melebihi 1 MiB.")
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError) as exc:
            raise ValueError("Berkas profil tidak dapat dibaca.") from exc
        if not isinstance(data, dict) or data.get("format") != "G531GD-1" or not valid(data.get("project")):
            raise ValueError("Pilih profil JSON hasil ekspor G531GD.")
        project = data["project"]
        return self.save(
            {k: project[k] for k in ("frames", "ms", "source", "tracks", *EXTRAS) if k in project},
            Path(name).stem[:40],
        )

    def effect(self, name):
        if self.timer.isActive():
            return
        if self.timeline.current():
            self.edit_block("fx", name)
        elif 0 <= self.timeline.row < len(self.tracks):
            self.timeline.insert(name, self.timeline.row, self.index)
        else:
            self.owner.run(lambda: "Pilih zona dan tekan Atur sbg layer, lalu seret efek ke layer.")

    def inspector_title(self):
        clip = self.timeline.current()
        if clip:
            return clip["fx"]
        row = self.timeline.row
        if 0 <= row < len(self.tracks):
            return self.tracks[row]["name"]
        if row >= len(self.tracks):
            originals = self.timeline.originals()
            source = row - len(self.tracks)
            if source < len(originals):
                return originals[source][1] or originals[source][0]
        return NAMES[self.zone] if len(self.selection) == 1 else ""

    def paintEvent(self, event):
        p = ui20.paint(self, 1920, self.dh)
        ui20.fill(p, 0, 0, 1920, self.dh, "#181818")
        ref = self.owner.studio_art

        def piece(x, y, w, h):
            ui20.pix(p, ref, x, y - 40, w, h, (x, y, w, h))

        for rect in [
            (12, 47, 319, 60),
            (340, 47, 382, 60),
            (1206, 53, 92, 53),
            (1489, 45, 135, 65),
            (1870, 51, 49, 52),
            (0, 116, 325, 60),
        ]:
            piece(*rect)
        for x, y, width, caption in (
            (30, 37, 265, "Prngkt tersedia"),
            (355, 38, 155, "Atur sbg layer"),
            (544, 38, 157, "Selesai" if self.board.arranging else "Susun perangkat"),
        ):
            ui20.fill(p, x, y - 15, width, 30, "#131313")
            ui20.tx(p, x, y, width, caption, 19, ui20.INK, "m")
        ui20.fill(p, 58, 86, 112, 38, "#222")
        ui20.tx(p, 65, 105, 200, "Efek", 19, ui20.INK, bold=True)
        for index, button in enumerate((self.undo_btn, self.redo_btn)):
            if button.isEnabled():
                ui20.fill(p, 1205 + index * 48, 12, 47, 52, "#181818")
                ui20.tx(p, 1205 + index * 48, 37, 47, "↷" if index else "↶", 28, ui20.INK, "m")
        p.save()
        title_selected = self.inspector_title() if self.inspecting else ""
        p.setClipRect(QRectF(0, 137, 306, 527))
        p.translate(0, -self.rail.value())
        for i, (title, icon, size) in enumerate(self.effect_list):
            cy = 193 + 93 * i
            # Paint the vector directly into the final screen-sized rectangle.
            box = QRectF(54 - size / 2, cy - 1 - size / 2, size, size)
            target = p.worldTransform().mapRect(box).toRect()
            p.save()
            p.resetTransform()
            icon.paint(p, target)
            p.restore()
            ui20.tx(
                p, 99, cy, 195, title, 19, "#b3b3b3" if self.effect_buttons[i].isEnabled() else "#676767"
            )
            if title_selected == title:
                ui20.fill(p, 0, cy - 42, 325, 84, "#23ffffff")
                ui20.fill(p, 0, cy - 42, 4, 84, "#f00025")
        p.restore()
        if title_selected:
            ui20.tx(p, 1613, 120, 289, title_selected, 20, ui20.INK, bold=True)
            if self.swatch.isVisible():
                ui20.tx(p, 1613, 178, 280, "Warna", 18, ui20.INK, bold=True)
            ui20.line(p, 1613, 148, 1902, 148)
            clip = self.timeline.current()
            if clip:
                if self.block_color.isVisible():
                    ui20.tx(p, 1613, 178, 280, "Warna", 18, ui20.INK, bold=True)
                if self.block_speed.isVisible():
                    ui20.tx(p, 1613, 275, 280, "Kecepatan", 18, ui20.INK)
                    for j in range(5):
                        ui20.fill(p, 1618 + j * 69, 304, 5, 5, "#aaa")
                for x, title in ((1613, "Mulai"), (1761, "Selesai")):
                    ui20.tx(p, x, 443, 140, title, 17, ui20.INK)
        p.translate(0, self.dh - 980)
        ui20.tx(
            p, 15, 958, 250, f"{len(self.tracks) + len(self.timeline.originals())}  Layer(s)", 16, ui20.INK
        )
        p.setOpacity(1 if self.remove.isEnabled() else 0.35)
        piece(273, 977, 53, 42)
        p.setOpacity(1)
        piece(326, 977, 58, 42)
        piece(613, 977, 62, 42)
        p.end()

    @property
    def frame_ms(self):
        return self.drafts[self.key]["ms"]

    @property
    def frames(self):
        return self.drafts[self.key]["frames"]

    @property
    def colors(self):
        return self.frames[self.index]

    def load(self, key):
        self.stop()
        self.key = key
        self.timeline.selected = self.timeline.drag = None
        self.timeline.row = -1
        self.timeline.rail.setValue(0)
        if key not in self.drafts:
            project = self.original.get(key) or self.saved[key]
            if key == "yt" and self.local_yt:
                project = self.local_yt
            self.drafts[key] = {
                "frames": [f.copy() for f in project["frames"]],
                "ms": project.get("ms", 600),
                "source": project.get("source", key if key in self.original and key != "Baru" else None),
                "tracks": deepcopy(project.get("tracks", [])),
            }
            for field in EXTRAS:
                if field in project:
                    self.drafts[key][field] = deepcopy(project[field])
        self.drafts[key].setdefault("tracks", [])
        self.index = 0
        self.inspector(False)
        self.select(0)

    def reset(self):
        if (
            QMessageBox.question(
                self,
                "Muat ulang",
                "Buang suntingan yang belum disimpan?",
                defaultButton=QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.drafts.pop(self.key)
            self.history.pop(self.key, None)
            self.redo_history.pop(self.key, None)
            self.load(self.key)

    def edited(self):
        return bool(self.history.get(self.key)) or self.key not in self.original or self.key == "Baru"

    def snapshot(self):
        return deepcopy(self.drafts[self.key]), self.index

    def remember(self):
        states = self.history.setdefault(self.key, [])
        states.append(self.snapshot())
        del states[:-64]
        self.redo_history.pop(self.key, None)

    def restore_edit(self, redo):
        src, dest = (self.redo_history, self.history) if redo else (self.history, self.redo_history)
        if self.timer.isActive() or self.device or not src.get(self.key):
            return
        dest.setdefault(self.key, []).append(self.snapshot())
        project, self.index = src[self.key].pop()
        self.drafts[self.key] = project
        self.timeline.selected = None
        self.timeline.row = -1
        self.refresh()

    def save_apply(self):
        if self.is_yt_draft() or self.save():
            return self.apply_live(replace=True)

    def active_profile(self):
        engine = getattr(self.owner, "engine", None)
        return (
            engine is not None
            and engine.key == "creator"
            and getattr(engine.pattern, "profile_name", None) == self.key
        )

    def playing(self):
        return self.active_profile() and self.owner.engine.pattern.opt == self.drafts[self.key]

    def activate_profile(self, index):
        # Selecting a saved name is an explicit action. Merely visiting the
        # editor, syncing combo boxes or creating a blank project is not.
        if (
            self.isVisible()
            and self.available
            and index == self.profile.currentIndex()
            and self.key != "Baru"
        ):
            self.owner.run(lambda: self.apply_live(replace=True))

    def apply_live(self, replace=False):
        if self.playing():
            return
        if not self.available or not valid(self.drafts[self.key]):
            raise RuntimeError("Profil atau pengontrol tidak tersedia.")
        self.stop()
        project = deepcopy(self.drafts[self.key])
        login20.start_profile(self.owner, self.key, project)
        self.owner.effect_view.update_state()
        if replace and self.key == "yt" and program20.is_yt(project):
            self.local_yt = deepcopy(project)
            self.owner.prefs.setValue(YT_LOCAL, json.dumps(self.local_yt, separators=(",", ":")))
        login20.remember(self.owner, self.key, project)

    def save(self, project=None, suggestion=None):
        self.stop()
        name, ok = QInputDialog.getText(
            self, "Simpan salinan lokal", "Nama baru", text=suggestion or self.key + " - salinan"
        )
        if not ok:
            return
        name = name.strip()
        if not name or len(name) > 40 or self.profile.findText(name) >= 0:
            raise ValueError("Pilih nama baru sepanjang 1–40 karakter.")
        self.owner.prefs.sync()
        existing = json.loads(self.owner.prefs.value(PREF, "{}"))
        if not isinstance(existing, dict) or name in existing:
            raise ValueError("Data tersimpan berubah. Coba nama lain atau buka ulang panel.")
        saved = {**existing, name: self.drafts[self.key] if project is None else project}
        self.owner.prefs.setValue(PREF, json.dumps(saved))
        self.owner.prefs.sync()
        if self.owner.prefs.status().value:
            raise OSError("Profil tidak dapat disimpan.")
        self.saved[name] = json.loads(json.dumps(saved[name]))
        self.profile.addItem(name)
        self.profile.setCurrentText(name)
        return "Salinan lokal tersimpan. Profil Windows tetap utuh."

    def select(self, index, inspect=False):
        self.zone = index
        self.selection = {index}
        self.timeline.selected = None
        self.timeline.row = -1
        if inspect:
            self.inspector(True)
        self.refresh()

    def refresh(self):
        self.board.update()
        self.timeline.update_extent()
        self.sync_inspector()
        busy = self.timer.isActive() or self.device is not None
        self.play.setToolTip(
            "Akhiri uji dan lanjutkan efek" if self.device else "Jeda pratinjau" if busy else "Putar"
        )
        self.save_btn.setToolTip(
            "Simpan dan terapkan yt di laptop ini"
            if self.key == "yt"
            else "Simpan salinan lokal lalu putar di keyboard dan enam segmen light bar"
        )
        self.play.setAccessibleName(self.play.toolTip())
        self.update()
        for w in (self.swatch, self.profile, *self.effect_buttons):
            w.setEnabled(not busy)
        self.undo_btn.setEnabled(not busy and bool(self.history.get(self.key)))
        self.redo_btn.setEnabled(not busy and bool(self.redo_history.get(self.key)))
        self.save_btn.setEnabled(self.available and not busy)
        self.add_layer.setEnabled(
            bool(self.selection) and not busy and len(self.tracks) < layers20.MAX_TRACKS
        )
        editable = 0 <= self.timeline.row < len(self.tracks)
        self.remove.setEnabled(not busy and editable)
        self.remove.setToolTip(
            "Hapus blok atau layer" if editable else "Pilih blok atau layer yang dapat disunting."
        )
        self.update_swatch()

    def pick(self):
        if self.timer.isActive() or self.device is not None:
            return
        if self.zone == 0 and self.is_yt_draft():
            return self.keyboard_yt()
        c = QColorDialog.getColor(QColor(self.output_colors()[self.zone]), self, NAMES[self.zone])
        if c.isValid():
            self.remember()
            program20.keep_source(self.drafts[self.key])
            self.colors[self.zone] = c.name()
            self.refresh()

    def copy_frame(self):
        if len(self.frames) < 64:
            self.remember()
            indices = program20.keep_source(self.drafts[self.key])
            if indices is not None:
                indices.insert(self.index + 1, indices[self.index])
            layers20.resize_frames(self.tracks, self.index, True)
            self.frames.insert(self.index + 1, self.colors.copy())
            self.index += 1
            self.refresh()

    def remove_frame(self):
        if self.tracks:
            self.timeline.delete()
            return
        if len(self.frames) > 1:
            self.remember()
            indices = program20.keep_source(self.drafts[self.key])
            if indices is not None:
                del indices[self.index]
            del self.frames[self.index]
            self.index = min(self.index, len(self.frames) - 1)
            self.refresh()

    def interval(self):
        return program20.FRAME_MS

    def start_clock(self):
        self._preview_pos = self.index + self.fraction
        self._origin = time.monotonic() - self._preview_pos * self.frame_ms / 1000
        self.timer.start(self.interval())
        self.refresh()

    def toggle(self):
        if self.timer.isActive() or self.device:
            self.stop()
        else:
            self.start_clock()

    def try_device(self):
        if not self.available or self.timer.isActive() or not self.isVisible():
            return
        if not valid(self.drafts[self.key]):
            raise ValueError("Profil tidak valid.")
        if (
            QMessageBox.question(
                self,
                "Uji lampu keyboard",
                "Putar sekali pada keyboard dan enam segmen light bar? Warna bisa berkedip. "
                "Efek sebelumnya akan dilanjutkan saat uji selesai atau setelah maksimal 30 detik.",
                defaultButton=QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.index = 0
        if not self.isVisible():
            return
        self.device = ZoneTest(self.owner.engine)
        self.start_clock()
        self.render_frame()
        if self.device:
            return "Uji 7 zona berjalan. Tekan Jeda untuk kembali ke efek sebelumnya."

    def render_frame(self):
        if self.device:
            try:
                self.device.send(self.output_colors())
            except Exception as exc:
                logger.debug("Creator device preview failed", exc_info=True)
                self.stop()
                msg = "Uji dihentikan. " + str(exc)
                self.owner.run(lambda: msg)
                return
        self.board.update()
        if self.swatch.isVisible():
            self.update_swatch()

    def advance(self):
        now = time.monotonic()
        pos = max(0, (now - self._origin) * 1000 / self.frame_ms)
        if self.device and (pos + 1e-9 >= len(self.frames) or now >= self.device.deadline):
            self.stop()
            self.owner.status.setText("Uji 7 zona selesai.")
            return
        self._show_position(pos)
        self.render_frame()

    def stop(self):
        self.fraction = 0
        self.timer.stop()
        if self.device:
            device, self.device = self.device, None
            try:
                device.restore()
            except Exception as exc:
                logger.debug("Creator preview could not restore the previous effect", exc_info=True)
                QMessageBox.warning(self, "Pemulihan gagal", f"{exc}\nTerapkan kembali efek di Efek Aura.")
        if getattr(self, "key", None) in self.drafts:
            self.refresh()

    def hideEvent(self, event):
        self.stop()
        super().hideEvent(event)
