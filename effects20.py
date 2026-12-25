"""Interactive controls over the original Aura panel artwork."""

import math
import random
import shutil

from PyQt6.QtCore import QPointF, QRectF, QSignalBlocker, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPen, QPolygonF
from PyQt6.QtWidgets import (
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QMenu,
    QSpinBox,
)

import scroll20
from artwork import draw
from ui20 import Surface, fill, line, outline, paint, tx


def available(key):
    if key in (11, 14):
        return bool(shutil.which("parec") and shutil.which("pactl"))
    if key == 13:
        try:
            import gi

            gi.require_version("Gst", "1.0")
            from gi.repository import Gst

            Gst.init(None)
            return all(
                Gst.ElementFactory.find(name)
                for name in ["pipewiresrc", "videoconvert", "videoscale", "appsink"]
            )
        except (ImportError, ValueError):
            return False
    return key in (10, 12, 15)


def thumb(p, x, y):
    p.setBrush(QColor("#f1f1f1"))
    p.setPen(QPen(QColor("#292929"), 1))
    p.drawPolygon(
        QPolygonF([QPointF(x + dx, y + dy) for dx, dy in ((0, -3), (7, 3), (7, 17), (-7, 17), (-7, 3))])
    )


class EffectSlider(scroll20.SeekSlider):
    """Keep the original pointer and rail proportions at every window size."""

    def __init__(self, tick_pad=0):
        super().__init__(Qt.Orientation.Horizontal)
        self.tick_pad = tick_pad
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sliderMoved.connect(lambda _: self.update())

    def seek(self, event):
        fraction = max(0, min(1, (event.position().x() * 394 / max(1, self.width()) - 7) / 380))
        self.setSliderPosition(self.minimum() + round(fraction * (self.maximum() - self.minimum())))

    def paintEvent(self, event):
        p = paint(self, 394, 40 + self.tick_pad)
        p.translate(0, self.tick_pad)
        ratio = (self.sliderPosition() - self.minimum()) / max(1, self.maximum() - self.minimum())
        end = 7 + 380 * ratio
        gradient = QLinearGradient(7, 0, end, 0)
        for pos, color in ((0, "#e9e1cb"), (0.5, "#eabf3c"), (1, "#faf6ee")):
            gradient.setColorAt(pos, QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#353535"))
        p.drawRoundedRect(QRectF(4.5, 14.5, 385, 5), 2.5, 2.5)
        if ratio:
            p.setBrush(gradient)
            p.drawRoundedRect(QRectF(4.5, 14.5, end - 2, 5), 2.5, 2.5)
        thumb(p, end, 17)
        p.end()


# ASUS shows five stops. Even indices map to Low/Med/High on asusd.
PERIOD = (8.0, 6.0, 4.0, 3.0, 2.0)
DIRECTIONS = {"Right": "Kanan", "Left": "Kiri", "Up": "Atas", "Down": "Bawah"}


def basic_frame(options, seconds):
    """Project an animated palette onto one keyboard and six ordered light bar segments."""
    from live_aura import blend, from_hex, hue

    mode = options["mode"]
    cycle = seconds / PERIOD[options["speed"]]
    phase = cycle % 1
    direction = options["direction"]
    # Positions are physical LED zone centres, not indices into virtual per-key RGB.
    coords = (
        (0.5, 0, 0.1, 0.3, 0.7, 0.9, 1) if direction in ("Right", "Left") else (0, 0.45, 1, 1, 1, 1, 0.45)
    )
    if direction == "Left":
        coords = (coords[0], *coords[:0:-1])
    elif direction == "Up":
        coords = tuple(1 - x for x in coords)
    if mode == 3:
        return [hue(phase - x * 5 / 6) for x in coords]
    first, second = map(from_hex, options["colors"])
    if options["palette"] == "random":
        # One new colour at the dark point, identical in preview and on the device.
        first = hue((int(cycle) * 0.61803398875 + options["seed"]) % 1)
    gradient = options["palette"] == "gradient"
    if mode == 1 and options["palette"] == "single":
        return [blend(first, second, (1 - math.cos(phase * math.tau)) / 2)] * 7
    level = 1
    if mode == 1:
        level = (1 - math.cos(phase * math.tau)) / 2
    elif mode in (9, 10):
        level = 1 - phase
    return [blend((0, 0, 0), blend(first, second, x) if gradient else first, level) for x in coords]


def inspector_background(p):
    # Reuse only the unlabelled border/background of the supplied reference.
    draw(p, "03-04", 1374, 250, 480, 610, (0, 0))
    draw(p, "cycle", 1396, 460, 435, 87, (22, 210))
    draw(p, "cycle", 1396, 585, 435, 91, (22, 335))
    draw(p, "03-09", 1396, 544, 435, 47, (22, 294))


class BasicPanel(Surface):
    """Keep the firmware choices and transient seven-zone effects separate."""

    def __init__(self, w, view):
        super().__init__(w, 480, 610)
        self.view = view
        self.key = None
        self.palette = "single"
        self.scheme = ["#ff0000", "#0000ff"]
        self.axis = "Right"
        self.seed = random.random()
        self.single = self.spot(35, 141, 188, 46, "Tunggal", lambda: self.choose("single"))
        self.random = self.spot(249, 141, 175, 46, "Acak", self.toggle_random)
        self.grad = self.spot(35, 268, 185, 48, "Gradien", lambda: self.choose("gradient"))
        self.chips = [
            self.spot(70 + i * 45, 353, 45, 49, f"Warna gradien {i + 1}", lambda n=i: self.pick(n))
            for i in range(2)
        ]
        self.axis_btn = self.spot(198, 355, 88, 47, "Arah gradien", self.choose_direction)
        self.pattern = self.spot(33, 135, 414, 50, "Pola pelangi", self.choose_direction)
        for i, b in enumerate(w.colors):
            self.put(b, 72 + i * 79, 200, 40, 40, "chip")
            b.setAccessibleName(f"Warna {i + 1}")
        self.speed = self.put(EffectSlider(tick_pad=18), 37, 455, 394, 58, "slider")
        self.speed.setRange(0, 4)
        self.speed.setPageStep(1)
        self.speed.setAccessibleName("Kecepatan efek")
        self.speed.setTracking(False)
        self.speed.valueChanged.connect(self.speed_changed)
        w.rate.valueChanged.connect(self.firmware_rate)

    def firmware_rate(self, value):
        with QSignalBlocker(self.speed):
            self.speed.setValue(2 * value)

    def speed_changed(self, value):
        if value % 2 == 0:
            self.owner.rate.setValue(value // 2)
        self.edit()

    def choose(self, palette):
        self.palette = palette
        self.edit()

    def toggle_random(self):
        if self.palette != "random":
            self.seed = random.random()
        self.choose("single" if self.palette == "random" else "random")

    def pick(self, i):
        color = QColorDialog.getColor(QColor(self.scheme[i]), self, f"Warna gradien {i + 1}")
        if color.isValid():
            self.scheme[i] = color.name()
            self.choose("gradient")

    def choose_direction(self):
        rainbow = self.key == 3
        anchor = self.pattern if rainbow else self.axis_btn
        current = self.owner.direction.currentData() if rainbow else self.axis
        menu = QMenu(self)
        for code, label in DIRECTIONS.items():
            action = menu.addAction(label)
            action.setData(code)
            action.setCheckable(True)
            action.setChecked(current == code)
        selection = menu.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))
        if selection:
            self.set_direction(selection.data())
        menu.deleteLater()

    def set_direction(self, code):
        if self.key == 3:
            box = self.owner.direction
            box.setCurrentIndex(box.findData(code))
        else:
            self.axis = code
            self.palette = "gradient"
        self.edit()

    def edit(self):
        self.view.dirty = True
        self.view.update_state()
        if self.isVisible() and self.isEnabled():
            self.owner.run(self.apply)

    def local(self):
        return (self.key in (0, 1, 9, 10) and self.palette != "single") or (
            self.key in (1, 3, 9, 10) and self.speed.value() % 2 == 1
        )

    def options(self):
        colors = self.scheme if self.palette == "gradient" else [c.name() for c in self.owner.palette_rgb]
        return dict(
            mode=self.key,
            colors=tuple(colors),
            palette=self.palette,
            seed=self.seed,
            speed=self.speed.value(),
            direction=self.owner.direction.currentData() if self.key == 3 else self.axis,
        )

    def playing(self):
        engine = self.owner.engine
        return engine.key == "aura_basic" and engine.pattern.opt == self.options()

    def apply(self):
        if not self.isVisible() or not self.isEnabled() or self.key != self.owner.mode.currentData():
            return
        if not self.local():
            self.owner.apply_effect()
        elif not self.playing():
            opts = self.options()
            engine = self.owner.engine
            if engine.key == "aura_basic":
                engine.pattern.opt = opts
                engine.tick()
            else:
                engine.start("aura_basic", opts)

    def resume(self):
        w = self.owner
        options = w.engine.pattern.opt
        index = w.mode.findData(options["mode"])
        if index < 0:
            return
        w.mode.setCurrentIndex(index)
        self.key = options["mode"]
        self.palette, self.seed = options["palette"], options["seed"]
        if self.palette == "gradient":
            self.scheme = list(options["colors"])
        else:
            w.palette_rgb = list(map(QColor, options["colors"]))
        self.axis = options["direction"]
        if self.key == 3:
            w.direction.setCurrentIndex(w.direction.findData(self.axis))
        if options["speed"] % 2 == 0:
            w.rate.setValue(options["speed"] // 2)
        with QSignalBlocker(self.speed):
            self.speed.setValue(options["speed"])
        self.view.dirty = True
        self.view.update_state()

    def refresh(self, key):
        w = self.owner
        if self.key != key:
            self.key, self.palette = key, "single"
            self.firmware_rate(w.rate.value())
        colored = key in (0, 1, 9, 10)
        for b in [self.single, self.grad, *self.chips, self.axis_btn]:
            b.setVisible(colored)
        self.random.setVisible(key in (1, 9, 10))
        self.pattern.setVisible(key == 3)
        self.axis_btn.setToolTip("Arah gradien · " + DIRECTIONS[self.axis])
        self.pattern.setToolTip("Pola pelangi · " + w.direction.currentText())
        self.speed.setVisible(key in (1, 3, 9, 10))
        self.speed.setToolTip(f"Kecepatan {self.speed.value() + 1} dari 5")
        self.anchors[self.speed] = (37, 236 if key == 3 else 455, 394, 58, "slider", 17)
        for i, b in enumerate(w.colors):
            b.setVisible(colored and self.palette == "single" and (not i or key == 1))
            if hasattr(w, "palette_rgb"):
                b.setToolTip("Pilih warna " + w.palette_rgb[i].name())
                b.setText("")
                b.setStyleSheet(
                    "QPushButton{border:0;background:transparent;padding:0;min-height:0}"
                    "QPushButton:hover,QPushButton:focus{border:1px solid #ebcb66;border-radius:3px}"
                )
        self.layout_controls()
        self.update()

    def paintEvent(self, event):
        if self.key is None:
            return
        w, k = self.owner, self.key
        p = paint(self, 480, 610)
        inspector_background(p)
        tx(
            p,
            34,
            49,
            407,
            {0: "Statis", 1: "Bernapas", 9: "Berkedip", 10: "Berkedip", 2: "Siklus warna", 3: "Pelangi"}[k],
            20,
            "#eee",
            bold="heavy",
        )

        def radio(y, on):
            p.setPen(QPen(QColor("#eee"), 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(59.5, y), 12, 12)
            if on:
                p.setBrush(QColor("#eee"))
                p.drawEllipse(QPointF(59.5, y), 7, 7)

        def chip(x, y, c, axis=None):
            width = 85 if axis else 40
            outline(p, x, y, width, 40, "#d7d7d7")
            if axis:
                paths = {
                    "Right": (0, 0, 25, 0),
                    "Left": (25, 0, 0, 0),
                    "Down": (0, 0, 0, 25),
                    "Up": (0, 25, 0, 0),
                }
                a, b, u, v = paths[axis]
                g = QLinearGradient(x + 15 + a, y + 8 + b, x + 15 + u, y + 8 + v)
                g.setColorAt(0, QColor(c[0]))
                g.setColorAt(1, QColor(c[1]))
                fill(p, x + 15, y + 8, 25, 25, g)
                draw(p, "static", 1627, 619, 17, 16, (x + 54, y + 12))
            else:
                fill(p, x + 8, y + 8, 25, 25, c)

        if k == 2:
            tx(p, 30, 306, 420, "Pengaturan tidak tersedia.", 21, "#eee", "m")
        elif k == 3:
            tx(p, 34, 115, 405, "Pola", 17, "#eee")
            draw(p, "03-09", 1408, 388, 410, 41, (34, 138))
        else:
            tx(p, 34, 115, 405, "Warna", 17, "#eee")
            radio(163.5, self.palette != "gradient")
            tx(p, 87, 164, 170, "Tunggal", 19, "#eee")
            if k != 0:
                outline(p, 259, 150, 25, 25, "#eee")
                if self.palette == "random":
                    line(p, 264, 162, 270, 168, "#eee", 2)
                    line(p, 270, 168, 280, 155, "#eee", 2)
                tx(p, 297, 164, 108, "Acak", 19, "#eee")
            p.setOpacity(1 if self.palette == "single" else 0.4)
            for j in range(2 if k == 1 else 1):
                chip(72 + j * 79, 200, w.palette_rgb[j])
            p.setOpacity(1)
            radio(291.5, self.palette == "gradient")
            tx(p, 87, 292, 190, "Gradien", 19, "#eee")
            tx(p, 72, 340, 115, "Skema warna", 14, "#eee")
            tx(p, 198, 340, 150, "Arah", 14, "#eee")
            line(p, 177, 360, 177, 394, "#888")
            p.setOpacity(1 if self.palette == "gradient" else 0.4)
            for j, c in enumerate(self.scheme):
                chip(72 + j * 45, 357, c)
            chip(198, 357, self.scheme, self.axis)
            p.setOpacity(1)
        if k in (1, 3, 9, 10):
            y = 271 if k == 3 else 490
            tx(p, 34, y - 54, 401, "Kecepatan", 17, "#eee")
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#bbb"))
            for x in [38, 138, 234, 330, 430]:
                p.drawEllipse(QPointF(x, y - 25), 4, 4)
        p.end()


class LivePanel(Surface):
    def __init__(self, w):
        super().__init__(w, 480, 610)
        self.options = {
            10: dict(base="#ff0080", star="#ff00ff", speed=100, background=True, random=False),
            11: dict(palette=2, color="#ff0000", sensitivity=100),
            12: dict(low=40, high=60),
            13: dict(region=(0, 0, 64, 30), mirror=False),
            14: dict(palette=0, color="#ff0000", sensitivity=50, decay=0),
            15: {},
        }
        self.key = None
        self.controls = {}
        self.sliders = {}

        def hit(k, x, y, width, height, label, fn):
            self.controls[self.spot(x, y, width, height, label, fn, shade=fn is None)] = k

        hit(11, 34, 138, 410, 40, "Gaya musik lain", None)
        hit(12, 34, 95, 410, 40, "Sumber data lain", None)
        for key in (11, 13, 14):
            hit(key, 398, 18, 62, 50, "Panduan", lambda n=key: w.effect_view.guide(n))
        hit(10, 39, 148, 45, 57, "Latar belakang", lambda: self.change("background", True))
        hit(10, 84, 148, 54, 57, "Warna latar", lambda: self.pick("base"))
        hit(10, 37, 222, 220, 56, "Nonaktif", lambda: self.change("background", False))
        hit(10, 37, 344, 47, 57, "Warna bintang", lambda: self.change("random", False))
        hit(10, 84, 344, 54, 57, "Pilih warna bintang", lambda: self.pick("star"))
        hit(10, 37, 422, 220, 57, "Warna acak", lambda: self.change("random", True))
        for key, cy in [(11, 263), (14, 161)]:
            for i, caption in enumerate(("Warna tunggal", "Siklus warna", "Gradasi")):
                hit(
                    key,
                    37,
                    cy + 60 * i - 26,
                    46 if not i else 305,
                    50,
                    caption,
                    lambda n=i: self.change("palette", n),
                )
            hit(key, 84, cy - 26, 54, 50, "Pilih warna", lambda: self.pick("color"))
        for key, name, y, label in [
            (10, "speed", 566, "Kecepatan"),
            (11, "sensitivity", 510, "Sensitivitas"),
            (14, "sensitivity", 408, "Sensitivitas"),
            (14, "decay", 530, "Laju peluruhan"),
        ]:
            bar = self.put(EffectSlider(tick_pad=18), 37, y - 35, 394, 58, "slider")
            bar.setRange(0, 100)
            bar.setValue(self.options[key][name])
            bar.setAccessibleName(label)
            bar.setToolTip(label)
            bar.valueChanged.connect(lambda v, item=name: self.change(item, v))
            self.controls[bar] = key
            self.sliders[key, name] = bar
        hit(13, 28, 445, 183, 46, "Sesuaikan area deteksi", self.region)
        hit(
            13,
            28,
            539,
            398,
            53,
            "Cerminkan pola warna",
            lambda: self.change("mirror", not self.opt["mirror"]),
        )
        hit(13, 28, 611, 409, 54, "Warna rata-rata", lambda: self.change("mirror", False))
        scroll20.bind(
            self,
            469,
            78,
            516,
            114,
            [b for b, key in self.controls.items() if key == 13 and self.anchors[b][1] > 70],
            "Gulir Warna Adaptif",
            step=54,
        )
        self.drag = None
        self.select(None)

    @property
    def opt(self):
        return self.options[self.key]

    def select(self, key):
        self.key = key
        self.rail.setVisible(key == 13)
        for b, k in self.controls.items():
            b.setVisible(k == key)
        self.setVisible(key is not None)
        self.refresh()

    def refresh(self):
        if self.key is None:
            return
        self.layout_controls()
        self.update()

    def activate(self):
        if self.key not in self.options or not self.isVisible():
            return
        if self.owner.engine.key != self.key:
            self.owner.engine.start(self.key, self.opt)

    def change(self, k, value):
        self.opt[k] = value
        self.update()

    def pick(self, name):
        c = QColorDialog.getColor(QColor(self.opt[name]), self, "Pilih warna")
        if c.isValid():
            self.opt[name] = c.name()
            if name == "color":
                self.opt["palette"] = 0
            if name == "star":
                self.opt["random"] = False
            if name == "base":
                self.opt["background"] = True
            self.update()

    def region(self):
        d = QDialog(self)
        d.setWindowTitle("Sesuaikan area deteksi")
        layout = QGridLayout(d)
        fields = []
        for i, (label, value, maximum) in enumerate(
            zip(("Kiri", "Atas", "Lebar", "Tinggi"), self.opt["region"], (96, 54, 96, 54))
        ):
            bar = QSpinBox()
            bar.setRange(
                0 if i < 2 else (6 if i == 2 else 1), maximum - (6 if i == 0 else 1 if i == 1 else 0)
            )
            bar.setSuffix(" px")
            bar.setSingleStep(20)
            bar.setRange(bar.minimum() * 20, bar.maximum() * 20)
            bar.setValue(value * 20)
            layout.addWidget(QLabel(label), i, 0)
            layout.addWidget(bar, i, 1)
            fields.append(bar)
        layout.addWidget(QLabel("Acuan 1920 × 1080. Area mengikuti ukuran sumber."), 4, 0, 1, 2)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        box.accepted.connect(d.accept)
        box.rejected.connect(d.reject)
        layout.addWidget(box, 5, 0, 1, 2)
        if d.exec():
            x, y, width, height = [round(b.value() / 20) for b in fields]
            region = (x, y, min(96 - x, width), min(54 - y, height))
            if self.opt["region"] != region:
                self.change("region", region)
                if self.owner.engine.key == 13:
                    self.owner.engine.start(13, self.opt)
        d.deleteLater()

    def mousePressEvent(self, e):
        if self.key != 12:
            return
        x = e.position().x() * 480 / self.width()
        y = e.position().y() * 610 / self.height()
        if e.button() == Qt.MouseButton.LeftButton and 22 <= x <= 454 and 251 <= y <= 342:
            self.drag = "low" if (x - 44) / 3.91 < (self.opt["low"] + self.opt["high"]) / 2 else "high"
            self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self.drag and self.key == 12:
            val = round((e.position().x() * 480 / self.width() - 44) / 3.91)
            a, b = (0, self.opt["high"] - 1) if self.drag == "low" else (self.opt["low"] + 1, 100)
            self.change(self.drag, max(a, min(b, val)))

    def mouseReleaseEvent(self, e):
        self.drag = None

    def paintEvent(self, event):
        if self.key is None:
            return
        k, o = self.key, self.opt
        p = paint(self, 480, 610)

        def clear(x, y, width, height, src="cycle"):
            # Blank region of the same inspector, including the ROG watermark.
            draw(p, src, 1374 + x, 250 + y, width, height, (x, y))

        titles = {
            10: "Malam berbintang",
            11: "Musik",
            12: "Cerdas",
            13: "Warna Adaptif",
            14: "Imersi",
            15: "Gelap (Mati)",
        }
        inspector_background(p)
        tx(p, 34, 49, 360, titles[k], 20, "#eee", bold="heavy")
        source = "panel-" + str(k)
        top = 259 if k >= 14 else 250
        if k in (11, 13, 14):
            draw(p, source, 1772, top + 18, 54, 50, (398, 18))
        if k == 13:
            p.setClipRect(QRectF(6, 78, 455, 516))
            p.translate(0, -self.rail.value())
        if k != 15:
            draw(p, source, 1380, top + 78, 455, 516, (6, 78))

        def caption(x, y, width, text, size=17):
            # The cycle reference has a status line in its middle. Use the
            # matching unlabelled strip from the rainbow pane at that height.
            src = "03-09" if 309 <= y <= 325 else "cycle"
            clear(x - 2, y - 15, width + 4, 30, src)
            tx(p, x, y, width, text, size, "#eee")

        def radio(x, y, selected):
            if y < 610:
                clear(x - 15, y - 15, 30, 30)
            p.setPen(QPen(QColor("#eee"), 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(x, y), 12, 12)
            if selected:
                p.setBrush(QColor("#eee"))
                p.drawEllipse(QPointF(x, y), 7, 7)

        def chip(y, c):
            fill(p, 92, y - 13, 27, 27, c)

        if k == 10:
            caption(34, 115, 310, "Latar belakang")
            caption(87, 250, 230, "Nonaktif", 19)
            caption(34, 314, 250, "Efek")
            caption(87, 449, 230, "Acak", 19)
            caption(34, 512, 310, "Kecepatan")
            radio(60, 175, o["background"])
            radio(60, 250, not o["background"])
            radio(60, 374, not o["random"])
            radio(60, 449, o["random"])
            chip(175, o["base"])
            chip(374, o["star"])
            clear(30, 556, 411, 35)
        if k in (11, 14):
            cy = 263 if k == 11 else 161
            caption(34, cy - 46, 310, "Warna")
            caption(87, cy + 60, 250, "Siklus warna", 19)
            chip(cy, o["color"])
            for i in range(3):
                radio(60, cy + 60 * i, o["palette"] == i)
            for name, y in [("sensitivity", 510)] if k == 11 else [("sensitivity", 408), ("decay", 530)]:
                caption(34, y - 54, 290, self.sliders[k, name].accessibleName())
                clear(30, y - 10, 411, 35)
                clear(379, y - 67, 70, 35)
                tx(p, 383, y - 54, 62, str(o[name]) + "%", 17, "#bbb")
            if k == 11:
                caption(34, 115, 250, "Gaya")
                fill(p, 37, 142, 338, 32, "#121212")
                tx(p, 49, 158, 312, "Air Terjun", 17, "#888")
                fill(p, 34, 138, 410, 40, "#70121212")
        if k == 12:
            fill(p, 37, 99, 338, 32, "#121212")
            tx(p, 49, 115, 312, "Menurut penggunaan CPU", 17, "#888")
            fill(p, 34, 95, 410, 40, "#70121212")
            clear(57, 160, 226, 73)
            tx(p, 59, 179, 125, "Titik Rendah :", 16, "#eee")
            tx(p, 59, 216, 116, "Titik Tinggi :", 16, "#eee")
            for name, x, y, c in (("low", 190, 179, "#13ed65"), ("high", 180, 216, "#ff2b37")):
                tx(p, x, y, 89, str(o[name]) + "%", 19, c)
            clear(22, 240, 435, 28)
            for i, x in enumerate((42, 121, 200, 278, 356, 435)):
                tx(p, x - 21, 255, 42, str(i * 20), 15, "#bbb", "m")
            clear(29, 291, 421, 35, "03-09")
            x, y = [44 + o[v] * 3.91 for v in ("low", "high")]
            for start, end, c in [(44, x, "#10ed48"), (x, y, "#ebd42c"), (y, 435, "#ec1721")]:
                line(p, start, 300, end, 300, c, 5)
            for pos in (x, y):
                thumb(p, pos, 300)
        if k == 13:
            caption(34, 101, 310, "Area deteksi")
            clear(31, 116, 417, 100)
            for row, label in enumerate(
                (
                    "Klik tombol “Sesuaikan” untuk memilih area deteksi.",
                    "Aplikasi akan menangkap satu warna di area yang",
                    "dipilih pada layar dan menampilkannya di",
                    "perangkat secara bersamaan.",
                )
            ):
                tx(p, 34, 130 + row * 23, 410, label, 15, "#bbb")
            fill(p, 38, 455, 146, 20, "#161616")
            tx(p, 38, 466, 146, "Sesuaikan", 15, "#eee", "m")
            caption(34, 518, 310, "Warna")
            caption(87, 568, 360, "Cerminkan pola warna di area deteksi", 17)
            x, y, width, height = o["region"]
            clear(32, 232, 356, 58)
            clear(32, 290, 356, 142, "03-09")
            fill(p, 34, 234, 350, 195, "#0dffffff")
            outline(p, 34, 234, 350, 195, "#777")
            outline(
                p, 34 + x * 350 / 96, 234 + y * 195 / 54, width * 350 / 96, height * 195 / 54, "#14c0ee"
            )
            radio(60, 568, o["mirror"])
            radio(60, 637, not o["mirror"])
            tx(p, 87, 637, 339, "Warna rata-rata", 18, "#eee")
        if k == 15:
            for row, label in enumerate(
                (
                    "Saat diatur ke Gelap (Mati), efek",
                    "pencahayaan untuk semua perangkat yang",
                    "disinkronkan melalui Aura Sync akan",
                    "dinonaktifkan.",
                )
            ):
                tx(p, 26, 257 + row * 30, 428, label, 19, "#eee", "m")
        p.end()
