"""G531GD pages with native input and read-only states for unexposed options."""

from pathlib import Path
from typing import ClassVar

import dbus
from PyQt6.QtCore import QPointF, QRectF, QSignalBlocker, QSize, Qt, QTimer
from PyQt6.QtGui import (
    QColor,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PyQt6.QtWidgets import QColorDialog, QComboBox

import aura
import lighting20
import operating
import scroll20
from artwork import draw
from effects20 import EffectSlider
from panel import number, read, unit
from ui20 import (
    ART,
    GOLD,
    INK,
    MUTED,
    VERSION,
    Surface,
    fill,
    font,
    gold,
    line,
    outline,
    paint,
    pix,
    stripe,
    tx,
)

UNAVAILABLE = "Tidak tersedia pada G531GD melalui asusd."


class Page(Surface):
    def __init__(self, w, expanded=False):
        super().__init__(w, 1610 if expanded else 1860, 980)
        self.offset = 310 if expanded else 60
        self.groups = {}
        self.index = 0
        self.setMouseTracking(True)

    def begin(self):
        p = paint(self, self.dw, self.dh)
        p.translate(-self.offset, -40)
        return p

    def hit(self, x, y, width, height, name, fn=None, group=None):
        b = self.spot(x - self.offset, y - 40, width, height, name, fn, shade=True)
        if group is not None:
            self.groups[b] = group
            b.setVisible(self.index in group)
        return b

    def switch(self, index):
        self.index = index
        for b, items in self.groups.items():
            b.setVisible(index in items)
        self.update()

    def tabs(self, labels, inactive=()):
        for i, title in enumerate(labels):
            action = None if i in inactive else lambda n=i: self.switch(n)
            self.hit(self.offset + 40 + i * 245, 147, 245, 63, title, action)

    def back(self, fn):
        self.hit(self.offset + 1, 46, 85, 70, "Kembali", fn)

    def keyPressEvent(self, event):
        super().keyPressEvent(event)


def toggle(p, x, y, state):
    if state is None:
        outline(p, x, y, 66, 26, "#595959")
        tx(p, x, y + 13, 66, "--", 16, "#aaa", "m")
        return
    # Text and switch outlines stay sharp at non-integral window scales.
    fg, bg = ("#101010", INK) if state else (INK, "#101010")
    border = "#555555" if getattr(p.device().owner, "light", False) else INK
    p.setPen(QPen(QColor(border), 1))
    p.setBrush(QColor(bg))
    p.drawRoundedRect(QRectF(x + 0.5, y + 0.5, 64, 24), 4, 4)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(fg))
    pad = 2 if state else 4
    p.drawRoundedRect(QRectF(x + (43 if state else pad), y + pad, 20 if state else 16, 25 - 2 * pad), 3, 3)
    tx(p, x + (1 if state else 22), y + 12.5, 41, "ON" if state else "OFF", 15, fg, "m")


def settings_panel(p, x, y, w, h):
    """Translucent panel with the clipped upper right corner of the 20th theme."""
    card = QPainterPath()
    card.moveTo(x, y + h)
    card.lineTo(x, y + 5)
    card.quadTo(x, y, x + 5, y)
    card.lineTo(x + w - 26, y)
    card.lineTo(x + w, y + 26)
    card.lineTo(x + w, y + h)
    card.closeSubpath()
    light = p.device().owner.light
    if h > 115:
        content = QPainterPath()
        content.addRoundedRect(QRectF(x + 45, y + 95, w - 90, h - 115), 5, 5)
        card.addPath(content)
        p.fillPath(content, QColor(255, 255, 255, 170) if light else QColor(16, 16, 16, 145))
    p.fillPath(card, QColor(0, 0, 0, 12) if light else QColor(255, 255, 255, 9))
    line(p, x, y + h - 0.5, x + w, y + h - 0.5, "#666")


def chevron(p, x, y, expanded=True, hover=False):
    dy = 6 if expanded else -6
    color = "#ff001b" if hover else p.device().owner.ink
    line(p, x - 11, y + dy, x, y - dy, color, 1.4)
    line(p, x, y - dy, x + 11, y + dy, color, 1.4)


class Device(Page):
    BASIC: ClassVar[dict[int | None, str]] = {
        0: "Statis",
        1: "Bernapas",
        9: "Berkedip",
        2: "Siklus warna",
        None: "Aura Sync",
    }

    def __init__(self, w):
        super().__init__(w)
        self.back(lambda: w.go("Devices"))
        self.tab_titles = [
            "Konfigurasi Sistem",
            "Memori",
            "Performa GPU",
            "Pencahayaan",
            "Monitor Sumber Daya",
        ]
        self.tabs(self.tab_titles)
        for i, n in enumerate(("Tombol Win", "Tombol AC", "Touch Pad", "Suara Boot Up")):
            self.hit(108 + 374 * i, 248, 356, 293, n, self.boot if i == 3 else None, [0])
        self.hit(250, 272, 1145, 113, "Pilih proses", None, [1])
        self.hit(1398, 307, 165, 40, "Kosongkan", None, [1])
        self.hit(1575, 272, 158, 113, "Pilih proses", None, [1])
        self.hit(1371, 424, 173, 40, "Hentikan semua", None, [2])
        self.hit(1550, 417, 190, 60, "Segarkan", None, [2])
        self.hit(114, 276, 1633, 92, "Pemberitahuan GPU Windows", None, [2])
        self.hit(1744, 401, 105, 92, "Proses GPU", None, [2])
        self.lighting_controls(w)
        self.hit(1415, 868, 405, 40, "Pengaturan Monitor Real-time", None, [4])
        self.hit(1050, 238, 317, 52, "Rekam dan impor", None, [4])
        self.hit(1415, 295, 405, 40, "Level Monitor manual", None, [4])
        self.metrics = [
            "FPS",
            "Frekuensi CPU",
            "Frekuensi GPU",
            "Penggunaan CPU",
            "Penggunaan GPU",
            "Daya CPU",
            "Temperatur CPU",
            "Temperatur GPU",
            "Penggunaan RAM",
            "Kipas CPU",
            "Kipas GPU",
        ]
        self.enabled_lines = {1, 2}
        self.gradient = True
        self.labels = ["--"] * len(self.metrics)
        self.series = [[] for _ in self.metrics]
        fixed = set(self.anchors)
        for i, title in enumerate(self.metrics):
            y = 346 + i * 56
            select = None if title in ("FPS", "Daya CPU") else lambda j=i: self.select_line(j)
            self.hit(1410, y, 280, 54, title, select, [4])
            self.hit(1695, y + 8, 125, 40, "Warna grafik " + title, None, [4])
        extent = (len(self.metrics) - 6) * 56
        scroll20.bind(
            self, 1781, 302, 337, extent, set(self.anchors) - fixed, "Gulir daftar sensor", step=56
        )
        self.rail.hide()
        self.hit(1404, 706, 416, 75, "Efek gradien", self.toggle_gradient, [4])
        self.hit(1415, 803, 405, 52, "Monitor Real-time", None, [4])

    def boot(self):
        b = self.owner.switches["boot_sound"]
        if not b.isEnabled():
            return UNAVAILABLE
        b.click()
        self.update()

    def lighting_controls(self, w):
        # Rendering a stored mode is read-only. Only an explicit user action
        # can take control of the lights from a running Aura stream.
        self.basic_key = None
        self.basic_colors = []
        self.basic_buttons = {}
        self.basic_icons = {
            key: [QIcon(str(ART / f"{name}_{state}.svg")) for state in ("n", "s")]
            for key, name in [(0, "static"), (1, "breathing"), (9, "strobing"), (2, "colorcycle")]
        }
        self.hit(1420, 232, 198, 47, "Pengaturan", self.open_zone, [3])
        self.hit(1640, 232, 199, 47, "Reset ke default", None, [3])
        self.hit(275, 789, 215, 45, "Aura Creator", w.open_creator, [3])
        for i, (key, title) in enumerate(self.BASIC.items()):
            btn = self.hit(110 + 150 * i, 287, 150, 180, title, lambda k=key: self.activate_basic(k), [3])
            btn.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.basic_buttons[key] = btn
            if key == 9:
                btn.setToolTip("Berkedip · Pulse dari asusd")
        self.sync_link = self.hit(1396, 492, 410, 203, "Sinkronkan Perangkat", self.open_sync, [3])
        self.chips = [
            self.hit(1434 + 62 * i, 491, 53, 53, f"Pilih warna {i + 1}", lambda n=i: self.pick(n), [3])
            for i in (0, 1)
        ]
        self.speed = self.put(EffectSlider(tick_pad=18), 1336, 582, 410, 58, "slider")
        self.speed.setRange(0, 2)
        self.speed.setPageStep(1)
        self.speed.setAccessibleName("Kecepatan efek")
        self.speed.setTracking(False)
        self.speed.sliderMoved.connect(lambda _: self.update())
        self.speed.actionTriggered.connect(lambda _: self.change_rate(self.speed.sliderPosition()))
        self.hit(1394, 784, 412, 48, "Kecerahan keyboard", self.focus_brightness, [3])
        self.brightness = self.put(EffectSlider(tick_pad=18), 1336, 795, 410, 58, "slider")
        self.brightness.setAccessibleName("Kecerahan keyboard")
        self.brightness.setRange(0, 3)
        self.brightness.setTracking(False)
        self.brightness.setPageStep(1)
        self.brightness.actionTriggered.connect(lambda _: self.level(self.brightness.sliderPosition()))
        self.brightness.sliderMoved.connect(lambda _: self.update())
        for b in (self.speed, self.brightness):
            self.groups[b] = [3]
            b.hide()

    def level(self, value):
        if not self.isVisible() or self.index != 3 or not self.brightness.isEnabled():
            return
        w = self.owner
        if value == w.bright.currentData():
            return

        def change():
            w.bright.setCurrentIndex(w.bright.findData(value))
            w.brightness()

        w.run(change)
        self.read_level()

    def read_level(self):
        value = self.owner.bright.currentData() or 0
        with QSignalBlocker(self.brightness):
            self.brightness.setValue(value)
        self.brightness.setToolTip(f"Kecerahan keyboard · {round(value * 100 / 3)}%")
        self.update()

    def focus_brightness(self):
        self.brightness.setFocus()

    def open_zone(self):
        self.owner.go("Zone")

    def open_sync(self):
        self.owner.go("Aura Sync")
        self.owner.section(0)

    def mode_id(self, key):
        mode = self.owner.mode
        if key == 9 and mode.findData(9) < 0:
            return 10
        return key

    def basic(self, key):
        w = self.owner
        self.basic_key = key
        if key is not None:
            _, _, c1, c2, speed, _ = w.effects[self.mode_id(key)]
            self.basic_colors = [QColor(*c1), QColor(*c2)]
            with QSignalBlocker(self.speed):
                self.speed.setValue(w.speed.findData(str(speed)))
            self.speed.setToolTip("Kecepatan · " + w.speed.itemText(self.speed.value()))
            for b, c in zip(self.chips, self.basic_colors):
                b.setToolTip(f"{b.accessibleName()} · {c.name().upper()}")
        self.sync_link.setVisible(key is None)
        self.chips[0].setVisible(key in (0, 1, 9))
        self.chips[1].setVisible(key == 1)
        self.speed.setVisible(key in (1, 9, 2))
        self.update()

    def pick(self, index):
        key = self.basic_key
        colors = list(self.basic_colors)
        color = QColorDialog.getColor(
            colors[index], self, "Pilih warna Aura", QColorDialog.ColorDialogOption.DontUseNativeDialog
        )
        if color.isValid() and color != colors[index] and self.basic_key == key:
            colors[index] = color
            return self.activate_basic(key, colors=colors)

    def change_rate(self, index):
        key = self.basic_key
        if self.speed.isVisible() and key in (1, 9, 2) and index != self.speed.value():
            self.owner.run(lambda: self.activate_basic(key, rate=index))

    def activate_basic(self, key, *, colors=None, rate=None):
        if not self.isVisible() or self.index != 3:
            return
        if key is None:
            self.basic(None)
            return
        w = self.owner
        mode = self.mode_id(key)
        if not w.creator.available or w.mode.findData(mode) < 0:
            return UNAVAILABLE
        previous = w.mode.currentIndex()
        try:
            if not w.bright.currentData():
                raise RuntimeError("Naikkan kecerahan dahulu untuk menerapkan efek.")
            w.mode.setCurrentIndex(w.mode.findData(mode))
            if colors is not None:
                w.palette_rgb = colors
                w.paint_colors()
            if rate is not None:
                w.speed.setCurrentIndex(rate)
            w.apply_effect()
        except Exception:
            # The shared controls may already have moved, but the firmware
            # data is updated only after a confirmed write.
            w.mode.setCurrentIndex(previous)
            w.select_effect()
            self.basic(self.basic_key)
            raise
        self.basic(key)

    def reload(self):
        w = self.owner
        try:
            w.load_aura()
        finally:
            available = w.creator.available
            self.brightness.setEnabled(available)
            for key, b in self.basic_buttons.items():
                b.setEnabled(key is None or (available and w.mode.findData(self.mode_id(key)) >= 0))
            if not available:
                self.basic(None)
        self.read_level()
        mode = w.mode.currentData()
        key = 9 if mode == 10 else mode
        synced = w.sync.isChecked() and self.basic_key != key
        self.basic(None if w.engine.key is not None or synced or key not in self.BASIC else key)

    @staticmethod
    def aura_icon(p, x, y, color):
        # Vector outlines of the two equal 60 x 52 Aura Sync marks in 02-03.
        p.save()
        p.translate(x, y)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color))
        for shape in [
            [
                (26, 0),
                (33, 0),
                (47, 24),
                (31, 52),
                (4, 52),
                (0, 45),
                (26, 0),
                (30, 8),
                (9, 44),
                (27, 44),
                (38, 24),
                (30, 8),
            ],
            [(50, 29), (60, 45), (56, 52), (37, 52)],
        ]:
            p.drawPolygon(QPolygonF([QPointF(*point) for point in shape]))
        p.restore()

    def draw_lighting(self, p):
        w = self.owner
        key = self.basic_key
        ink, muted = w.ink, w.muted
        stripe(p, 147, 255, "Efek Dasar", ink)
        for i, (k, caption) in enumerate(self.BASIC.items()):
            x = 110 + 150 * i
            b = self.basic_buttons[k]
            on = k == key
            p.save()
            if not b.isEnabled():
                p.setOpacity(0.42)
            if k is None:
                self.aura_icon(p, 754, 325, "#e0be62" if on or b.underMouse() else muted)
            else:
                icon = self.basic_icons[k][on or b.underMouse()]
                side = max(1, round(90 * p.deviceTransform().m11()))
                pix(p, icon.pixmap(side, side), x + 30, 305, 90, 90)
            tx(p, x, 428, 150, caption, 17, muted, "m")
            p.restore()
        for x, title in [(1426, "Pengaturan"), (1646, "Reset ke default")]:
            outline(p, x, 235, 190, 40, "#858585")
            tx(p, x, 256, 190, title, 19, ink, "m")
        stripe(p, 147, 749, "Efek lanjutan", ink)
        draw(p, "deviceLight", 147, 812, 98, 86)
        outline(p, 282, 791, 200, 40, "#858585")
        tx(p, 282, 812, 200, "Aura Creator", 19, ink, "m")
        for i, label in enumerate(
            (
                "Gunakan AURA Creator untuk membuat efek",
                "pencahayaan yang unik di antara perangkat yang",
                "tersinkron.",
            )
        ):
            tx(p, 282, 862 + i * 24, 480, label, 17, ink)
        # No captured switch, brightness, selected effect or device status.
        fill(p, 1366, 305, 470, 615, QColor(255, 255, 255, 45) if w.light else QColor(0, 0, 0, 55))
        outline(p, 1366, 305, 470, 615)
        line(p, 1396, 376, 1806, 376, "#525252", 1.5)
        line(p, 1396, 780, 1806, 780, "#3e3e3e")
        tx(p, 1396, 815, 230, "Kecerahan", 19, ink)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(muted))
        for x in (1400, 1535, 1667, 1802):
            p.drawEllipse(QPointF(x, 846), 4, 4)
        if key is None:
            self.aura_icon(p, 1571, 564, "#e0be62")
            tx(p, 1396, 646, 410, "Menyinkronkan perangkat dengan AURA", 17, ink, "m")
            tx(p, 1396, 670, 410, "Sync...", 17, ink, "m")
        else:
            tx(p, 1396, 348, 405, self.BASIC[key], 19, ink, bold="heavy")
            if key != 2:
                tx(p, 1396, 414, 410, "Warna", 18, ink)
                tx(p, 1448, 461, 350, "Dua warna" if key == 1 else "Tunggal", 19, ink)
                p.setPen(QPen(QColor(ink), 1.25))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(1422, 461), 12, 12)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(ink))
                p.drawEllipse(QPointF(1422, 461), 7.5, 7.5)
                for i in range(2 if key == 1 else 1):
                    x = 1440 + 62 * i
                    outline(p, x, 498, 40, 40, "#b3b3b3")
                    fill(p, x + 7, 505, 26, 26, self.basic_colors[i])
            if key != 0:
                tx(p, 1396, 601, 266, "Kecepatan", 18, ink)
                tx(p, 1662, 601, 144, w.speed.itemText(self.speed.sliderPosition()), 17, muted, "r")
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(muted))
                for x in (1401, 1601, 1801):
                    p.drawEllipse(QPointF(x, 632), 4, 4)
        value = self.brightness.sliderPosition()
        level = f"{round(value * 100 / 3)}%" if self.brightness.isEnabled() else "--"
        tx(p, 1640, 814, 164, level, 19, muted, "r")

    def switch(self, index):
        super().switch(index)
        self.rail.setVisible(index == 4)
        self.brightness.setVisible(index == 3)
        if index == 3:
            self.owner.run(self.reload)
        if index == 0:
            self.owner.attr_state("boot_sound")
        if index == 4:
            self.owner.tick()
            self.sample()

    def select_line(self, j):
        self.enabled_lines.symmetric_difference_update({j})
        self.update()

    def toggle_gradient(self):
        self.gradient = not self.gradient
        self.update()

    def sample(self):
        # Follow physical brightness keys without overriding an active slider drag.
        if (
            self.index == 3
            and self.isVisible()
            and not self.owner.isMinimized()
            and not self.brightness.isSliderDown()
            and self.brightness.isEnabled()
        ):
            value = number(lighting20.BRIGHTNESS)
            if value in range(4) and value != self.brightness.value():
                self.owner.bright.setCurrentIndex(self.owner.bright.findData(value))
                self.read_level()
        if self.index != 4:
            return
        w = self.owner
        if w.isMinimized():
            return

        def integer(widget):
            text = widget.text().strip().split()[0].strip("%") if widget.text().strip() else ""
            return int(text) if text.isdigit() else None

        cpu, ct = w.tiles["CPU"][:2]
        gpu, gt = w.tiles["GPU"][:2]
        clock, cap, _ = w.clocks
        for i, (val, limit, suffix) in enumerate(
            [
                (None, None, " FPS"),
                (w.cpu_mhz, w.cpu_max_mhz, " MHz"),
                (clock, cap, " MHz"),
                (integer(cpu), 100, "%"),
                (integer(gpu), 100, "%"),
                (None, None, " W"),
                (integer(ct), 100, " °C"),
                (integer(gt), 100, " °C"),
                (integer(w.tiles["RAM"][0]), 100, "%"),
                (number(w.hw.get("asus", Path("/nonexistent")) / "fan1_input"), 8000, " RPM"),
                (w.gpu_fan, 8000, " RPM"),
            ]
        ):
            self.labels[i] = unit(val, suffix) if val is not None else "--"
            vals = self.series[i]
            vals.append(min(1, max(0, val / limit)) if val is not None and limit else None)
            del vals[:-60]
        self.update()

    def plot(self, p):
        draw(p, "monitor", 1052, 238, 314, 51)
        for i in range(5):
            line(p, 130, 330 + i * 145, 1354, 330 + i * 145, "#373737")
        line(p, 130, 330, 130, 910, "#585858")
        outline(p, 1384, 240, 466, 710, "#8c8c8c")
        draw(p, "monitor", 1401, 252, 424, 89)
        for j, color in enumerate(
            (
                "#ff0000",
                "#ff733a",
                "#e7d91b",
                "#36c957",
                "#1d989c",
                "#2ce3ee",
                "#c700fe",
                "#ab80f4",
                "#33a1ff",
                "#f484b5",
                "#3888cc",
            )
        ):
            p.save()
            p.setClipRect(QRectF(1400, 342, 433, 337))
            y = 374 + j * 56 - self.rail.value()
            on = j in self.enabled_lines
            draw(p, "monitor", 1426, 361 if on else 529, 28, 28, (1426, y - 13))
            tx(p, 1465, y - 6, 215, self.metrics[j], 17, INK)
            tx(p, 1465, y + 14, 212, self.labels[j], 14, MUTED)
            outline(p, 1695, y - 19, 124, 40, "#777")
            swatch = QLinearGradient(0, y - 10, 0, y + 14)
            swatch.setColorAt(0, QColor(color))
            swatch.setColorAt(0.15, QColor(color).darker(200))
            swatch.setColorAt(1, QColor("#181818"))
            fill(p, 1710, y - 11, 65, 24, swatch)
            draw(p, "monitor", 1787, 366, 23, 18, (1787, y - 9))
            p.restore()
            if not on:
                continue
            vals = self.series[j]
            path = QPainterPath()
            start = None
            for i, v in enumerate([*vals, None]):
                x = 1354 - (len(vals) - 1 - i) * 1224 / 59
                if v is not None:
                    y0 = 910 - 580 * v
                    if start is None:
                        path.moveTo(x, y0)
                        start = x
                    else:
                        path.lineTo(x, y0)
                    p.setPen(QPen(QColor(color), 2))
                    p.drawPoint(QPointF(x, y0))
                    end = x
                elif start is not None:
                    p.strokePath(path, QPen(QColor(color), 2))
                    if self.gradient:
                        path.lineTo(end, 910)
                        path.lineTo(start, 910)
                        path.closeSubpath()
                        g = QLinearGradient(0, 330, 0, 910)
                        c = QColor(color)
                        c.setAlpha(78)
                        g.setColorAt(0, c)
                        c.setAlpha(8)
                        g.setColorAt(1, c)
                        p.fillPath(path, g)
                    start = None
                    path = QPainterPath()
        draw(p, "monitor", 1407, 697, 420, 32)
        draw(p, "monitor", 1407, 729, 300, 52)
        toggle(p, 1743, 731, self.gradient)
        draw(p, "monitor", 1393, 781, 441, 148)

    def paintEvent(self, event):
        p = self.begin()
        w = self.owner
        key = ["config", "02-08", "02-07", "deviceLight", "monitor"][self.index]
        if self.index == 3:
            line(p, 136, 69, 124, 81, w.ink, 1.5)
            line(p, 124, 81, 136, 92, w.ink, 1.5)
            tx(p, 160, 78, 900, "Pengaturan Sistem", 29, w.ink, bold="heavy")
            line(p, 100, 209.5, 1325, 209.5, "#333")
            gold(p, 835, 147, 245, 63, "#ff001b")
            for i, caption in enumerate(self.tab_titles):
                tx(
                    p,
                    100 + 245 * i,
                    181,
                    245,
                    caption,
                    19,
                    w.ink if i == self.index else w.muted,
                    "m",
                    True,
                )
        else:
            draw(p, key, 76, 49, 520, 70)
            draw(p, key, 99, 143, 1229, 72)
        if self.index == 0:
            for i in range(4):
                x = 108 + 374 * i
                draw(p, "config", x - 2, 246, 361, 300)
                if i == 3:
                    b = w.switches["boot_sound"]
                    if not b.isChecked() or not b.isEnabled():
                        draw(p, "config", 108, 445, 357, 99, (x, 445))
                    if not b.isEnabled():
                        fill(p, x, 248, 356, 293, "#80181818")
        elif self.index == 1:
            draw(p, key, 250, 272, 1486, 113)
        elif self.index == 2:
            draw(p, key, 111, 241, 1646, 126)
            draw(p, key, 126, 392, 1734, 120)
        elif self.index == 3:
            self.draw_lighting(p)
        else:
            self.plot(p)
        p.end()


class Zones(Page):
    """Native controls over the two observed positions of Pengaturan Umum."""

    SWITCHES: ClassVar[dict[str, tuple[int, int, str]]] = {
        "boot": (1741, 261, "Boot up, Shut down"),
        "awake": (1665, 370, "Bangun"),
        "battery_keyboard": (1710, 514, "Keyboard saat memakai baterai"),
        "battery_bar": (1710, 569, "Zona Lampu Laptop saat memakai baterai"),
        "ac_keyboard": (1710, 692, "Keyboard saat memakai adaptor"),
        "ac_bar": (1710, 748, "Zona Lampu Laptop saat memakai adaptor"),
        "sleep": (1741, 1087, "Tidur"),
    }

    def __init__(self, w):
        super().__init__(w)
        self.back(lambda: w.system_page(3))
        self.values = dict(lighting20.DEFAULTS, boot=False, awake=True, sleep=False)
        self.expanded = True
        fixed = set(self.anchors)
        self.controls = {}
        for key, (x, y, name) in self.SWITCHES.items():
            b = self.hit(x - 15, y - 22, 96, 44, name, lambda k=key: self.commit(k, not self.values[k]))
            b.setCheckable(True)
            self.controls[key] = b
        self.controls["awake"].setToolTip(
            "Nyalakan atau matikan semua lampu saat laptop aktif. Pilihan tiap zona tetap tersimpan."
        )
        self.arrow = self.hit(1768, 330, 64, 82, "Buka atau lipat pengaturan Bangun", self.collapse)
        self.hit(115, 330, 1500, 82, "Rincian Bangun", self.collapse)
        self.sleep_info = self.hit(183, 1065, 45, 44, "Informasi lampu tidur", self.sleep_tip)
        self.sleep_info.setToolTip(self.sleep_tip())
        self.boot_info = self.hit(312, 240, 48, 44, "Informasi lampu boot", self.boot_tip)
        self.boot_info.setToolTip(self.boot_tip())
        self.menus = {}
        for key, y, name, options in [
            ("timeout", 882, "Matikan pencahayaan setelahnya", lighting20.TIMES),
            ("scope", 953, "Preferensi Mode Power", lighting20.SOURCES),
        ]:
            menu = self.put(QComboBox(), 1538 - self.offset, y - 60, 250, 40, size=19)
            for value, title in options.items():
                menu.addItem(title, value)
            menu.setAccessibleName(name)
            menu.setPlaceholderText("--")
            menu.setToolTip(
                "Waktu tanpa aktivitas sebelum lampu padam."
                if key == "timeout"
                else "Berlaku untuk pengatur waktu pemadaman lampu."
            )
            menu.activated.connect(
                lambda i, m=menu, k=key: self.owner.run(lambda: self.commit(k, m.itemData(i)))
            )
            self.menus[key] = menu
        self.sleep_anchors = {b: self.anchors[b] for b in (self.controls["sleep"], self.sleep_info)}
        scroll20.bind(self, 1849, 80, 900, 115, set(self.anchors) - fixed, "Gulir pengaturan zona", step=57)
        self.poll = QTimer(self, interval=2000)
        self.poll.timeout.connect(self.read_changes)
        self.obj = None

    def boot_tip(self):
        return "Mengatur lampu saat laptop dinyalakan dan dimatikan. Kedua tahap memakai satu sakelar firmware ASUS."

    def sleep_tip(self):
        return "Mengatur lampu ketika laptop dalam kondisi tidur. Pengatur waktu tanpa aktivitas berada di bagian Bangun."

    def showEvent(self, event):
        super().showEvent(event)
        self.poll.start()

    def hideEvent(self, event):
        self.poll.stop()
        super().hideEvent(event)

    def collapse(self):
        self.expanded = not self.expanded
        self.rail.setValue(0)
        self.rail.setVisible(self.expanded and self.rail.maximum() > 0)
        for b, (x, y, *rest) in self.sleep_anchors.items():
            self.anchors[b] = (x, y if self.expanded else y - 607, *rest)
        for k, b in self.controls.items():
            if k not in lighting20.FIRMWARE:
                b.setVisible(self.expanded)
        for b in self.menus.values():
            b.setVisible(self.expanded)
        self.layout_controls()
        self.update()

    def switch(self, index):
        if not self.expanded:
            self.collapse()
        self.rail.setValue(115 if index else 0)

    def render_state(self, values):
        self.values = values
        for k, b in self.controls.items():
            b.setChecked(values[k])
            b.setEnabled(True)
        for k, m in self.menus.items():
            m.setCurrentIndex(m.findData(values[k]))
            m.setEnabled(True)
        self.update()

    def unavailable(self):
        self.obj = None
        for menu in self.menus.values():
            menu.setCurrentIndex(-1)
            menu.setEnabled(False)
        for button in self.controls.values():
            button.setEnabled(False)
        self.update()

    def refresh(self):
        self.unavailable()
        obj, state = aura.controller()
        self.render_state(dict(lighting20.load(), **lighting20.firmware(state)))
        self.obj = obj

    def read_changes(self):
        if (
            not self.isVisible()
            or self.owner.isMinimized()
            or any(m.view().isVisible() for m in self.menus.values())
        ):
            return
        try:
            if self.obj is None:
                self.refresh()
                return
            power = aura.properties(self.obj).Get(aura.AURA, "LedPower", timeout=1)
            values = dict(lighting20.load(), **lighting20.firmware({"LedPower": power}))
            if self.values != values:
                self.render_state(values)
        except (OSError, ValueError, RuntimeError, dbus.DBusException):
            self.unavailable()

    def commit(self, key, value):
        try:
            data = lighting20.change(key, value)
            brightness = data.pop("brightness")
            self.render_state(data)
            if key == "awake" and not value:
                self.owner.engine.stop()
            if not brightness and value is True:
                return "Pilihan tersimpan. Naikkan kecerahan keyboard untuk melihat lampu."
            if key not in lighting20.FIRMWARE and not data["awake"] and value is True:
                return "Pilihan tersimpan. Aktifkan Bangun untuk melihat lampu."
        except Exception:
            self.render_state(self.values)
            raise

    def paintEvent(self, event):
        p = self.begin()
        ink = self.owner.ink
        muted = self.owner.muted
        line(p, 96, 69, 84, 81, ink, 1.5)
        line(p, 84, 81, 96, 92, ink, 1.5)
        tx(p, 120, 81, 1050, "Pengaturan Umum", 29, ink, bold="heavy")
        p.setClipRect(QRectF(72, 120, 1815, self.rail.pageStep()))
        p.translate(0, -self.rail.value())
        tx(p, 90, 165, 1540, "Pilih dan atur status zona lampu Anda berdasarkan status sistem.", 19, ink)
        sleep_y = 1087 if self.expanded else 480
        settings_panel(p, 90, 212, 1773, 95)
        settings_panel(p, 90, 322, 1773, 702 if self.expanded else 95)
        settings_panel(p, 90, sleep_y - 48, 1773, 95)
        tx(p, 135, 261, 190, self.SWITCHES["boot"][2], 19, ink, bold=True)
        tx(p, 135, 371, 550, self.SWITCHES["awake"][2], 19, ink, bold=True)
        tx(p, 135, sleep_y, 59, self.SWITCHES["sleep"][2], 19, ink, bold=True)
        for x, y in ((338, 260), (205, sleep_y - 1)):
            p.setPen(QPen(QColor(GOLD), 1.3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(x, y), 10, 10)
            line(p, x, y - 1, x, y + 5, GOLD, 1.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(GOLD))
            p.drawEllipse(QPointF(x, y - 4), 1.25, 1.25)
        chevron(p, 1803, 370, self.expanded, self.expanded or self.arrow.underMouse())
        if self.expanded:
            for y, caption in [
                (461, "Menggunakan daya baterai"),
                (639, "Saat dicolokkan ke stopkontak"),
                (818, "Mode Tidur Pencahayaan"),
            ]:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(GOLD))
                p.drawEllipse(QPointF(170, y), 5, 5)
                tx(p, 190, y + 1, 1200, caption, 19, ink, bold=True)
            for key in ("battery_keyboard", "battery_bar", "ac_keyboard", "ac_bar"):
                _, y, name = self.SWITCHES[key]
                tx(p, 190, y + 1, 1200, name.partition(" saat ")[0], 17, muted)
            for menu in self.menus.values():
                tx(p, 190, self.anchors[menu][1] + 60, 1200, menu.accessibleName(), 17, muted)
        for key, (x, y, _) in self.SWITCHES.items():
            if not self.expanded and key not in lighting20.FIRMWARE:
                continue
            if not self.expanded and key == "sleep":
                y = 480
            b = self.controls[key]
            toggle(
                p,
                x + int(key != "boot" and key != "sleep"),
                y - 12,
                self.values[key] if b.isEnabled() else None,
            )
        p.end()


class Manual(Page):
    """The G531GD exposes one shared automatic/full fan control."""

    def __init__(self, w):
        super().__init__(w)
        self.back(lambda: w.go("Home"))
        self.hit(122, 277, 120, 46, "CPU", lambda: self.switch(0))
        self.hit(243, 277, 120, 46, "GPU", lambda: self.switch(1))
        self.slot = self.put(QComboBox(), 1364, 20, 250, 40, size=19)
        self.slot.addItems(["Manual mode 1", "Manual mode 2", "Manual mode 3"])
        self.slot.activated.connect(self.load)
        self.slot.setAccessibleName("Profil manual")
        self.hit(1690, 60, 50, 40, "Opsi profil manual")
        self.full = False
        self.ac = read(operating.AC)
        self.auto = self.hit(730, 355, 200, 65, "Kedua kipas otomatis atau penuh", self.toggle_fans)
        self.hit(123, 354, 577, 70, "Penyesuaian kecepatan kipas")
        self.hit(122, 907, 264, 50, "Reset ke default", self.reset)
        self.save_btn = self.put(w.button("Simpan", self.save), 1410, 870, 165, 40, size=19)
        self.apply_btn = self.put(w.button("Terapkan", self.apply, True), 1625, 870, 165, 40, "primary", 19)
        self.end = self.put(w.button("Akhiri Manual", self.end_session), 1197, 869, 175, 40)
        self.end.hide()
        self.apply_btn.setEnabled(w.session.available)

    def open(self):
        self.ac = read(operating.AC)
        self.switch(0)
        session = self.owner.session
        if session.active and session.request[-1] == self.ac:
            self.full = session.request[2]
        else:
            self.load()
        self.sample()

    def sample(self):
        session = self.owner.session
        self.end.setVisible(session.active)
        self.apply_btn.setEnabled(
            session.available and (not session.running or session.active) and read(operating.AC) == self.ac
        )
        self.update()

    def key(self):
        return f"manual/{self.ac}/{self.slot.currentIndex()}"

    def load(self):
        cfg, key = self.owner.prefs, self.key()
        self.full = cfg.value(key + "/full", False, type=bool)
        self.update()

    def save(self):
        cfg, key = self.owner.prefs, self.key()
        cfg.setValue(key + "/full", self.full)
        cfg.sync()
        if cfg.status() != cfg.Status.NoError:
            raise RuntimeError("Profil Manual gagal disimpan.")
        return "Profil Manual disimpan. Tekan Terapkan untuk mengaktifkannya."

    def reset(self):
        self.full = False
        self.update()
        return "Pilihan awal dipulihkan. Tekan Terapkan untuk mengaktifkannya."

    def toggle_fans(self):
        self.full = not self.full
        self.update()

    def apply(self):
        # Older slots can still contain CPU limits. Neither load nor reapply
        # them from a screen that now edits only the shared fan setting.
        return self.owner.session.apply(None, None, self.full, self.ac)

    def end_session(self):
        self.owner.session.stop()
        self.sample()
        return "Mode Manual berakhir. Kipas kembali otomatis."

    def paintEvent(self, event):
        p = self.begin()
        source = "06-02" if self.index else "manual"
        draw(p, source, 93, 47, 58, 71)
        tx(p, 160, 81, 1040, "Edit Mode Manual", 29, INK, bold="heavy")
        draw(p, source, 1690, 60, 50, 40)
        outline(p, 130, 910, 250, 40, "#bbb")
        tx(p, 138, 930, 234, "Reset ke default", 18, INK, "m")
        p.setPen(QPen(QColor("#ac8d45"), 1))
        p.setBrush(QColor("#282419"))
        p.drawRoundedRect(QRectF(130.5, 150.5, 1719, 111), 10, 10)
        tx(
            p,
            155,
            181,
            1400,
            "Kedua kipas berbagi satu pengaturan. Matikan Otomatis untuk menjalankan keduanya pada kecepatan penuh.",
            18,
            INK,
        )
        tx(
            p,
            155,
            211,
            1420,
            "Simpan profil terpisah untuk adaptor dan baterai. Terapkan memerlukan izin administrator Linux.",
            18,
            INK,
        )
        tx(
            p,
            155,
            239,
            1420,
            "Sesi berakhir saat aplikasi ditutup, profil daya berganti, atau sumber listrik berubah.",
            18,
            INK,
        )
        if self.ac == "1":
            draw(p, source, 1669, 187, 52, 42)
            tx(p, 1725, 206, 110, "Terpasang", 18, INK, "m")
        else:
            tx(p, 1584, 205, 230, "Baterai", 19, INK, "r")
        for index, name in enumerate(("CPU", "GPU")):
            x = 130 + 115 * index
            selected = index == self.index
            if selected:
                fill(p, x, 287, 115, 30, INK)
                fill(p, x + (104 if index else 3), 290, 8, 24, "#111")
            tx(p, x, 302, 115, name, 19, "#111" if selected else INK, "m")
        line(p, 130, 326, 360, 326, "#383838")
        tx(p, 139, 375, 250, "Fan Speed", 19, INK)
        line(p, 721, 370, 721, 410, "#777")
        tx(p, 732, 390, 101, "Otomatis", 17, INK, "r")
        if self.full:
            tx(p, 493, 375, 191, "100 / 100", 18, INK, "r")
            draw(p, source, 134, 395, 566, 32)
        else:
            line(p, 139, 402, 680, 402, "#555", 4)
            tx(p, 481, 375, 203, "—", 17, INK, "r")
        toggle(p, 843, 377, not self.full)
        if self.ac != read(operating.AC):
            tx(
                p,
                139,
                621,
                1450,
                "Sumber listrik berubah. Buka kembali Manual untuk memuat profil yang sesuai.",
                19,
                GOLD,
            )
        p.end()


class Appearance(Page):
    """The three observed scroll positions share a single set of theme controls."""

    def __init__(self, w):
        super().__init__(w, True)
        self.scroll = 0
        self.tab_titles = ["Umum", "Pusat Pembaruan", "Tentang"]
        self.tabs(self.tab_titles, inactive=(1,))
        self.about = (
            ("Versi aplikasi", f"{VERSION} · Linux"),
            ("Model", read("/sys/class/dmi/id/board_name") or "—"),
            ("Versi BIOS", read("/sys/class/dmi/id/bios_version") or "—"),
        )
        self.landing = self.put(QComboBox(), 1227, 228, 250, 40, size=19)
        self.landing.setAccessibleName("Luncurkan dengan")
        self.landing.activated.connect(self.set_landing)
        self.choices = []
        for name, x, y in [
            ("ROG", 505, 525),
            ("TUF GAMING", 835, 525),
            ("PRIME", 1165, 525),
            ("ProArt", 1495, 525),
            ("ROG 20th", 505, 645),
            ("ROG Light", 505, 810),
            ("System", 505, 976),
        ]:
            b = self.hit(x - 48, y, 302, 91, name, lambda n=name: self.choose(n), [0])
            self.choices.append((b, name, x, y))
        self.style_notes = [
            self.hit(x, 1250, 308, 257, "Gaya gambar perangkat Windows", None, [0]) for x in (454, 786)
        ]
        self.style_notes.append(self.hit(1409, 1155, 303, 40, "Muat ulang gambar perangkat", None, [0]))
        scroll20.bind(
            self,
            1600,
            199,
            710,
            602,
            [self.landing, *self.style_notes, *[row[0] for row in self.choices]],
            "Gulir pengaturan umum",
            step=103,
        )
        self.hit(1636, 240, 197, 40, "Periksa Pembaruan", None, [1])
        self.hit(1547, 323, 165, 40, "Perbarui", None, [1])
        self.hit(1547, 817, 165, 40, "Perbarui Semua", None, [1])
        self.switch(0)

    def setup(self, labels):
        w = self.owner
        for i in range(w.landing.count()):
            key = w.landing.itemData(i)
            self.landing.addItem(labels.get(key, key), key)
        self.landing.setCurrentIndex(w.landing.currentIndex())

    def set_landing(self, index):
        self.owner.landing.setCurrentIndex(index)
        self.owner.set_landing()

    def choose(self, name):
        if name == "System":
            from PyQt6.QtWidgets import QApplication

            name = "ROG Light" if QApplication.styleHints().colorScheme() == Qt.ColorScheme.Light else "ROG"
        self.owner.apply_theme(name)
        self.update()

    def switch(self, index):
        self.scroll = 0
        super().switch(index)
        self.refresh()

    def refresh(self):
        self.landing.setVisible(not self.index)
        self.rail.setVisible(not self.index and self.rail.maximum() > 0)
        self.rail.setValue((0, 412, 602)[self.scroll])
        self.layout_controls()
        self.update()

    def paintEvent(self, event):
        p = self.begin()
        ink, muted = self.owner.ink, self.owner.muted
        tx(p, 350, 81, 1000, "Pengaturan", 29, ink, bold="heavy")
        line(p, 350, 209.5, 1085, 209.5, "#333")
        gold(p, 350 + 245 * self.index, 146, 245, 64, "#f00019" if self.index else self.owner.accent)
        for i, label in enumerate(self.tab_titles):
            tx(p, 350 + 245 * i, 181, 245, label, 19, ink if i == self.index else muted, "m", True)
        p.setClipRect(QRectF(350, 239, 1525, self.rail.pageStep()))
        p.translate(0, -self.rail.value())
        if self.index == 2:
            settings_panel(p, 380, 240, 1452, 312)
            tx(p, 425, 288, 950, "Armoury Crate", 21, ink, bold=True)
            for i, (label, value) in enumerate(self.about):
                y = 371 + 60 * i
                tx(p, 460, y, 620, label, 18, muted)
                tx(p, 1100, y, 650, value, 18, ink, "r")
        elif self.index == 1:
            # Keep Windows-only actions visibly disabled. Never draw captured package versions.
            self.action_label(p, 1636, 240, 197, "Periksa Pembaruan")
            for y, height, title, action in [
                (295, 480, "Aplikasi UWP & Layanan Inti", "Perbarui"),
                (790, 480, "Perangkat & Komponen", "Perbarui Semua"),
            ]:
                settings_panel(p, 380, y, 1452, height)
                tx(p, 425, y + 48, 950, title, 19, ink, bold=True)
                self.action_label(p, 1547, y + 28, 165, action)
                chevron(p, 1772, y + 48)
                outline(p, 470, y + 121, 1270, 32)
                tx(p, 494, y + 137, 1170, "Pembaruan Windows tidak tersedia pada Linux.", 16, muted)
        else:
            settings_panel(p, 380, 240, 1452, 95)
            tx(p, 425, 275, 950, "Luncurkan dengan", 19, ink, bold=True)
            tx(p, 425, 301, 950, "Pilih halaman awal Armoury Crate.", 17, muted)
            settings_panel(p, 380, 350, 1452, 762)
            tx(p, 425, 399, 950, "Kustomisasi Tema", 19, ink, bold=True)
            chevron(p, 1772, 398)
            for y, caption in [(496, "Mode gelap"), (781, "Mode terang"), (947, "Ikuti sistem")]:
                stripe(p, 458, y, caption, ink)
            for _, name, x, y in self.choices:
                # Only the theme samples are images. The radio state is local.
                if name == "System":
                    draw(p, "09-03", x, y - 602, 250, 90, (x, y))
                else:
                    draw(p, "settings", x, y, 250, 90)
                p.setPen(QPen(QColor(muted), 2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(x - 25, y + 25), 12, 12)
                if self.owner.theme == name:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(ink))
                    p.drawEllipse(QPointF(x - 25, y + 25), 8, 8)
            settings_panel(p, 380, 1127, 1452, 425)
            tx(p, 425, 1162, 950, "Gaya Gambar Perangkat", 19, ink, bold=True)
            tx(
                p,
                425,
                1189,
                940,
                "Pilih gaya tampilan. Jika foto tidak dapat dimuat, gambar sketsa akan ditampilkan.",
                17,
                muted,
            )
            self.action_label(p, 1409, 1155, 303, "Muat Ulang Gambar Perangkat")
            chevron(p, 1772, 1175)
            for x in (454, 786):
                draw(p, "09-03", x, 648, 308, 257, (x, 1250))
        p.end()

    @staticmethod
    def action_label(p, x, y, width, caption):
        outline(p, x, y, width, 40, p.device().owner.muted)
        tx(p, x + 4, y + 20, width - 8, caption, 18, p.device().owner.ink, "m")


class ProfilePicker(Surface):
    def __init__(self, editor):
        super().__init__(editor.owner, 1610, 980)
        self.editor = editor
        self.spot(989, 251, 156, 53, "Buat baru", lambda: self.pick(-1))
        self.spot(949, 682, 191, 64, "Batal", lambda: editor.picker(False))
        self.buttons = []
        for i in range(15):
            self.buttons.append(
                self.spot(
                    464 + 139 * (i % 5), 310 + 116 * (i // 5), 129, 110, "Profil", lambda n=i: self.pick(n)
                )
            )
        self.offset = 0
        self.keys = []

    def populate(self):
        lib = self.editor.lib
        self.keys = [k for k in lib.recipes if k in lib.apps] or [None]
        self.offset = min(self.offset, 5 * ((len(self.keys) - 1) // 15) * 3)
        for i, b in enumerate(self.buttons):
            idx = i + self.offset
            b.setVisible(idx < len(self.keys))
            if idx < len(self.keys):
                key = self.keys[idx]
                title = lib.recipes[key]["name"] if key else lib.title.text()
                b.setAccessibleName(title)
                b.setToolTip(title + (" · " + lib.apps[key].get_display_name() if key else ""))
        self.update()

    def wheelEvent(self, event):
        self.offset = max(0, self.offset + (15 if event.angleDelta().y() < 0 else -15))
        self.populate()

    def pick(self, n):
        lib = self.editor.lib
        self.editor.picker(False)
        key = self.keys[n + self.offset] if n >= 0 else None
        if key:
            lib.app_list.setCurrentIndex(lib.app_list.findData(key))
            lib.show_profile()
        elif n < 0:
            lib.app_list.setCurrentIndex(-1)
            lib.show_profile()
            self.editor.choose_app()

    def paintEvent(self, event):
        p = paint(self, 1610, 980)
        fill(p, 0, 0, 1610, 980, "#ce000000")
        p.translate(-310, -40)
        fill(p, 740, 235, 750, 591, "#101010")
        outline(p, 740, 235, 750, 591, "#676767")
        draw(p, "07-01", 750, 241, 720, 99)
        draw(p, "07-01", 1254, 721, 199, 71)
        for i, b in enumerate(self.buttons):
            if b.isHidden():
                continue
            x = 800 + 139 * (i % 5)
            y = 360 + 116 * (i // 5)
            draw(p, "07-01", 800, 360, 81, 79, (x, y))
            font(p, 15)
            name = QFontMetrics(p.font()).elidedText(b.accessibleName(), Qt.TextElideMode.ElideRight, 125)
            tx(p, x - 24, y + 90, 129, name, 15, INK, "m")
        p.end()


class Scenario(Page):
    def __init__(self, w, lib):
        super().__init__(w, True)
        self.lib = lib
        self.choosing = False
        self.put(lib.title, 190, 151, 350, 40, "line", 23)
        lib.title.setAccessibleName("Nama Profil")
        self.put(lib.app_list, 100, 298, 411, 43, size=16)
        # The old "unlink" action deleted the entire saved profile.
        lib.remove_button.setParent(self)
        lib.remove_button.hide()
        self.put(lib.dc, 1221, 475, 300, 40, size=19)
        self.put(lib.ac, 1221, 540, 300, 40, size=19)
        self.put(lib.fx, 1221, 677, 300, 40, size=19)
        lib.dc.setAccessibleName("Mode Pengoperasian Baterai")
        lib.ac.setAccessibleName("Mode Pengoperasian Dicolokkan Listrik")
        lib.fx.setAccessibleName("Aura Sync")
        self.save_btn = self.put(w.button("Simpan", lib.save), 1142, 895, 165, 40)
        self.apply_btn = self.put(w.button("Terapkan && Simpan", lib.save_apply), 1337, 895, 203, 40)
        self.hit(690, 285, 130, 35, "Lihat Opsi", self.choose_app)
        self.hit(1605, 44, 72, 73, "Pilih profil", lambda: self.picker(True))
        self.hit(1690, 43, 55, 75, "Opsi profil")
        self.hit(1750, 255, 51, 52, "Edit konfigurasi")
        self.hit(1801, 255, 59, 52, "Reset konfigurasi")
        blocked = [
            self.hit(945, 372, 905, 130, "Tombol Win dan touchpad"),
            self.hit(945, 769, 905, 130, "GameVisual dan kecerahan profil"),
            self.hit(945, 899, 905, 65, "Hapus Cache"),
        ]
        scroll20.bind(
            self,
            1599,
            290,
            575,
            90,
            [lib.dc, lib.ac, lib.fx, *blocked],
            "Gulir konfigurasi profil",
            step=46,
        )
        self.dialog = self.put(ProfilePicker(self), 0, 0, 1610, 980, "custom")
        self.dialog.hide()
        self.selection()

    def choose_app(self):
        self.lib.app_list.show()
        self.lib.app_list.showPopup()
        self.update()

    def selection(self):
        k = self.lib.app_list.currentData()
        self.lib.app_list.setVisible(bool(k))
        self.save_btn.setEnabled(bool(k))
        self.apply_btn.setEnabled(bool(k))
        self.update()

    def picker(self, show):
        self.choosing = show
        if show:
            self.dialog.offset = 0
            self.dialog.populate()
            self.dialog.raise_()
        self.dialog.setVisible(show)

    def switch(self, index):
        self.rail.setValue(90 if index else 0)

    def paintEvent(self, event):
        p = self.begin()
        for x, y, w, h in [
            (345, 48, 514, 72),
            (1600, 47, 143, 72),
            (380, 149, 91, 92),
            (493, 147, 362, 40),
            (384, 277, 458, 51),
            (879, 249, 976, 71),
        ]:
            draw(p, "scenario", x, y, w, h)
        if self.lib.app_list.isHidden():
            draw(p, "scenario", 402, 353, 435, 74)
        outline(p, 379, 259, 472, 646, "#828282")
        p.setClipRect(QRectF(897, 330, 975, 575))
        p.translate(0, -self.rail.value())
        draw(p, "scenario", 944, 330, 587, 574)
        draw(p, "07-03", 944, 814, 587, 91, (944, 904))
        # Extend the alternating row backgrounds underneath the native controls.
        # Omit captured values, including the Windows-only switches.
        draw(p, "scenario", 1831, 330, 20, 574)
        for y in (372, 502, 704, 834):
            fill(p, 1531, y, 300, 65, "#8c1f1f1f")
        for y in (405, 470, 933):
            toggle(p, 1741, y - 12, None)
        for y in (800, 867):
            tx(p, 1540, y, 273, "--", 17, MUTED, "r")
        p.end()


class Games(Page):
    def __init__(self, w, lib):
        super().__init__(w, True)
        self.lib = lib
        self.put(lib.category, 160, 140, 336, 41)
        self.put(lib.order, 726, 140, 336, 41)
        self.put(lib.query, 1093, 140, 336, 41, "line")
        lib.category.setAccessibleName("Kategori")
        lib.order.setAccessibleName("Urutkan berdasarkan")
        lib.query.setAccessibleName("Cari game")
        self.hit(1751, 177, 48, 46, "Tampilan daftar game")
        self.hit(1807, 177, 48, 46, "Opsi perpustakaan game")
        self.put(lib.grid, 54, 220, 1500, 610, "grid")
        self.put(lib.link_button, 1100, 862, 243, 44)
        self.put(lib.play_button, 1365, 862, 156, 44)
        self.put(lib.hint, 70, 856, 975, 50, "label")
        self.gate = self.spot(735, 577, 322, 56, "Temukan dan Cantumkan Game", self.start)
        self.intro = True
        self.items = [b for b in self.anchors if b != self.gate]
        self.refresh()

    def layout_controls(self):
        super().layout_controls()
        scale = min(self.width() / self.dw, self.height() / self.dh)
        grid = self.lib.grid
        cell = QSize(round(332 * scale), round(195 * scale))
        if grid.gridSize() != cell:
            grid.setIconSize(QSize(round(306 * scale), round(146 * scale)))
            grid.setGridSize(cell)
        q = max(9, round(17 * scale))
        if grid.property("gameFontSize") != q:
            grid.setProperty("gameFontSize", q)
            grid.setStyleSheet(f"QListWidget#games{{font-size:{q}px}}")
            self.lib.hint.setStyleSheet(f"font-size:{q}px")

    def start(self):
        self.intro = False
        self.refresh()
        self.lib.refresh()

    def refresh(self):
        for b in self.items:
            b.setVisible(not self.intro)
        self.gate.setVisible(self.intro)
        self.update()

    def paintEvent(self, event):
        p = self.begin()
        draw(p, "games", 341, 46, 492, 69)
        if self.intro:
            fill(p, 350, 150, 1530, 870, "#030303")
            draw(p, "games", 365, 172, 1499, 56)
            draw(p, "games", 809, 457, 614, 256)
        else:
            tx(p, 380, 201, 85, "Kategori", 19, INK)
            tx(p, 837, 201, 193, "Urutkan berdasarkan", 19, INK)
            for i in range(3):
                y = 185 + 12 * i
                fill(p, 1760, y, 6, 6, MUTED)
                fill(p, 1772, y + 2, 18, 2, MUTED)
                fill(p, 1828, y, 6, 6, MUTED)
        p.end()


class Catalog(Page):
    """Windows-only content is visible for comparison. No login form or network calls."""

    def __init__(self, w, account=False):
        super().__init__(w, True)
        self.account = account
        if account:
            self.hit(1615, 293, 165, 40, "Login akun ASUS")
            self.hit(380, 486, 357, 320, "Daftarkan produk baru")
            scroll20.bind(self, 1600, 80, 900, 22, list(self.anchors), "Gulir Pusat Pengguna")
        else:
            self.hit(333, 143, 900, 67, "Konten Windows")
            self.hit(1188, 225, 710, 43, "Cari konten")
            self.hit(332, 283, 1570, 344, "Katalog Windows")
            self.hit(332, 748, 1551, 254, "Unggulan")
        self.setToolTip("Konten referensi Windows. Layanan ASUS tidak terhubung.")

    def paintEvent(self, event):
        p = self.begin()
        src = "09-06" if self.account else "09-05"
        if self.account:
            draw(p, src, 310, 40, 1590, 80)
            p.setClipRect(QRectF(310, 120, 1590, 900))
            p.translate(0, -self.rail.value())
            draw(p, src, 310, 120, 1590, 900)
        else:
            # This catalog is expressly a read-only reference. Render whole
            # cards so neither the outer artwork nor the text is cut off.
            draw(p, src, 310, 40, 1610, 980)
        p.end()
