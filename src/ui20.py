"""Geometry in the native 1920 x 1020 coordinate space of the G531GD references."""

from functools import cache, lru_cache
from pathlib import Path

from PyQt6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QComboBox,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QToolTip,
    QWidget,
)

import scroll20
import telemetry
from artwork import blit, draw
from home20 import MODES

ART = Path(__file__).resolve().parent / "assets/windows"
# Original Selawik 1.01 faces, including digits. Reserve ROG for the laptop name.
TEXT_FAMILY = "Selawik"
CSS_FONTS = f"'{TEXT_FAMILY}', 'Noto Sans'"
LAPTOP_NAMES = {"ROG Strix", "G531GD", "ROG Strix G531GD"}
GOLD = "#e7c561"
INK = "#f2f2f2"
MUTED = "#bfbfbf"
VERSION = "20.16.0-beta.2"
NOT_READY = "Fitur belum dikembangkan. Ketersediaan menu berbeda pada setiap model ROG."
INACTIVE_MENU = frozenset(
    {"Wallpaper", "Macro", "Display Settings", "Content Platform", "Offers", "Account", "Feature Set"}
)


def show_unavailable(button):
    """Give feedback inside the current page without touching its status or running an action."""
    window = button.window()
    hint = getattr(window, "unavailable_hint", None)
    if hint is None:
        hint = window.unavailable_hint = QLabel(window)
        hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        hint.setTextFormat(Qt.TextFormat.PlainText)
        hint.setStyleSheet(
            f"background:#262626;color:#ededed;font:13px {CSS_FONTS};border:1px solid #646464;"
            "border-radius:4px;padding:8px 12px"
        )
        hint.timer = QTimer(hint, singleShot=True)
        hint.timer.timeout.connect(hint.hide)
    QToolTip.hideText()
    hint.setText(button.toolTip() if NOT_READY in button.toolTip() else NOT_READY)
    hint.adjustSize()
    origin = button.mapTo(window, button.rect().topLeft())
    x = origin.x() + button.width() + 10
    y = origin.y() + (button.height() - hint.height()) // 2
    if x + hint.width() + 8 > window.width():
        x = origin.x() - hint.width() - 10
        if x < 8:
            x = (window.width() - hint.width()) // 2
            y = origin.y() + button.height() + 6
    hint.move(max(8, x), max(8, min(y, window.height() - hint.height() - 8)))
    hint.show()
    hint.raise_()
    hint.timer.start(2800)


class UnavailableButton(QPushButton):
    """A grey control that only explains why it cannot be used."""

    def __init__(self, title, parent=None, shade=False):
        super().__init__(parent)
        self.setObjectName("hit")
        self.setProperty("unavailable", True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName(title)
        self.setAccessibleDescription(NOT_READY)
        self.setToolTip(f"{title} · {NOT_READY}")
        self.setCursor(Qt.CursorShape.ForbiddenCursor)
        background = "rgba(20,20,20,123)" if shade else "transparent"
        self.setStyleSheet(
            "QPushButton#hit, QPushButton#hit:hover, QPushButton#hit:pressed {"
            f"background:{background};border:none;padding:0;min-height:0;}}"
            "QPushButton#hit:focus {border:1px dotted #808080}"
        )
        self.setEnabled(False)

    def event(self, event):
        if event.type() in (QEvent.Type.ToolTip, QEvent.Type.ContextMenu):
            show_unavailable(self)
            return True
        return super().event(event)


def art(name):
    return QPixmap(str(ART / (name + ".png")))


def pix(p, img, x, y, w, h, src=None):
    blit(p, img, QRectF(x, y, w, h), QRectF(*src) if src else QRectF(img.rect()))


def pen(p, c, width=1):
    p.setPen(QPen(QColor(c), width))
    p.setBrush(Qt.BrushStyle.NoBrush)


def line(p, x, y, u, v, c="#555", width=1):
    pen(p, c, width)
    p.drawLine(QPointF(x, y), QPointF(u, v))


def fill(p, x, y, w, h, c):
    p.fillRect(QRectF(x, y, w, h), QColor(c) if isinstance(c, str) else c)


@cache
def register_font():
    """Register the app's own fonts without changing KDE's font configuration."""
    for path in sorted((ART.parent / "text").glob("selawk*.ttf")):
        QFontDatabase.addApplicationFont(str(path))
    # The optional vendor font is not redistributed with the public package.
    local = ART.parent / "rog.ttf"
    if local.is_file():
        font_id = QFontDatabase.addApplicationFont(str(local))
        families = QFontDatabase.applicationFontFamilies(font_id)
        if "ROG Fonts" in families:
            return "ROG Fonts"
    return "ROG Fonts" if "ROG Fonts" in QFontDatabase.families() else TEXT_FAMILY


@lru_cache(maxsize=512)
def fitted_font(px, width, caption, bold=False, *, laptop=False):
    """Typeset desktop labels and numeric readouts with the same fallback as Qt widgets."""
    rog = register_font()
    face = QFont()
    if laptop or caption in LAPTOP_NAMES:
        face.setFamilies([rog, TEXT_FAMILY])
        if rog == TEXT_FAMILY:
            face.setWeight(QFont.Weight.Bold)
    else:
        face.setFamilies([TEXT_FAMILY, "Noto Sans"])
        if bold:
            face.setWeight(QFont.Weight.Bold if bold == "heavy" else QFont.Weight.DemiBold)
    face.setHintingPreference(QFont.HintingPreference.PreferVerticalHinting)
    face.setPixelSize(px)
    advance = QFontMetrics(face).horizontalAdvance(caption)
    if advance > width:
        face.setStretch(max(76, int(99 * width / advance)))
        while px > 8 and QFontMetrics(face).horizontalAdvance(caption) > width:
            px -= 1
            face.setPixelSize(px)
    return face


def font(p, size, bold=False):
    p.setFont(fitted_font(size, 0, "", bold))


def tx(p, x, cy, w, s, size=17, c=MUTED, a="l", bold=False, *, laptop=False):
    """Lay out at final size, with the baseline aligned to a screen pixel."""
    caption = str(s)
    if not caption or w <= 0:
        return
    transform = p.worldTransform()
    center = transform.map(QPointF(x, cy))
    width = abs(transform.m11()) * w
    px = max(9 if size >= 14 else 8, round(abs(transform.m22()) * size))
    p.save()
    p.resetTransform()
    p.setFont(fitted_font(px, round(width), caption, bold, laptop=laptop))
    fm = p.fontMetrics()
    advance = fm.horizontalAdvance(caption)
    if advance > width + 1:
        caption = fm.elidedText(caption, Qt.TextElideMode.ElideRight, max(1, round(width)))
        advance = fm.horizontalAdvance(caption)
    left = center.x() + {"l": 0, "m": 0.5, "r": 1}[a] * (width - advance)
    baseline = center.y() + fm.capHeight() / 2
    ratio = p.device().devicePixelRatioF()
    p.setPen(QColor(c))
    p.drawText(QPointF(round(left * ratio) / ratio, round(baseline * ratio) / ratio), caption)
    p.restore()


def paint(widget, width, height):
    p = QPainter(widget)
    p.scale(widget.width() / width, widget.height() / height)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    return p


def gold(p, x, y, w, h, accent=GOLD):
    g = QLinearGradient(x, y, x, y + h)
    c = QColor(accent)
    c.setAlpha(0)
    g.setColorAt(0, c)
    c.setAlpha(45)
    g.setColorAt(1, c)
    fill(p, x, y, w, h, g)
    fill(p, x, y + h - 3, w, 3, accent)


def stripe(p, x, cy, label, c=INK, offset=58):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#f00019"))
    for j in range(3):
        for i in range(j + 1):
            fill(p, x + i * 6, cy - 8 + j * 6, 3, 3, "#f00019")
    for i in (10, 21):
        p.drawPolygon(
            QPolygonF([QPointF(x + i + dx, cy + dy) for dx, dy in [(0, -8), (6, -8), (22, 7), (16, 7)]])
        )
    tx(p, x + offset, cy, 460, label, 19, c, bold=True)


def outline(p, x, y, w, h, c="#707070"):
    pen(p, c)
    p.drawRoundedRect(QRectF(x + 0.5, y + 0.5, w - 1, h - 1), 6, 6)


def chrome(w, p, labels):
    """Pin navigation to the frame, then transform each page independently."""
    f = w.frame
    studio = w.in_studio()
    side = 60 if w.folded else 310
    p.save()
    fill(p, 0, 0, w.width(), w.height(), "#181818")
    title = w.studio_art if studio else w.home_art
    ts = f.ts
    pix(p, title, 0, 0, w.width(), f.title, (900, 0, 16, 40))
    if studio:
        pix(p, title, 0, 0, 48 * ts, f.title, (0, 0, 48, 40))
        tx(p, 55 * ts, f.title / 2, 300, "Aura Creator", max(12, round(15 * ts)), INK)
    else:
        icon = w.windowIcon().pixmap(f.title, f.title)
        pix(p, icon, 11 * ts, 0, f.title, f.title)
        tx(p, 60 * ts, f.title / 2, 300, "Armoury Crate", max(12, round(15 * ts)), INK)
    pix(p, title, w.width() - 174 * ts, 0, 174 * ts, f.title, (1746, 0, 174, 40))
    if studio:
        p.restore()
        return
    p.save()
    p.translate(0, f.title)
    p.scale(f.side / side, f.nav)
    p.translate(0, -40)
    selected = {"System": "Devices", "Zone": "Devices", "Manual": "Home"}.get(w.page, w.page)
    menu = "home" if w.folded else "nav"
    draw(p, menu, 0, 40, 60, 58)
    if not w.folded:
        for cy, category in [(229, "Playground"), (380, "Asisten"), (638, "Konten")]:
            tx(p, 13, cy, 285, category, 17, w.accent)
    else:
        for cy in (229, 380, 637):
            line(p, 15, cy, 46, cy, "#474747")
    line(p, 15, 793, side - 15, 793, "#474747")
    for cy, key in w.side:
        on = selected == key
        if key in INACTIVE_MENU:
            p.setOpacity(0.44)
        if on:
            g = QLinearGradient(0, 0, side, 0)
            g.setColorAt(0, QColor("#473e2a") if w.theme == "ROG 20th" else QColor(w.accent).darker(307))
            g.setColorAt(1, QColor("#212121"))
            fill(p, 0, cy - 27, side, 53, g)
            fill(p, 1, cy - 27, 5, 53, w.accent)
        p.save()
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Lighten)
        draw(p, "settings" if key == "Home" else "nav", 9, cy - 19, 42, 38)
        p.restore()
        if not w.folded:
            tx(p, 66, cy, 235, labels.get(key, key), 19, INK if on else "#b6b6b6")
        p.setOpacity(1)
    p.restore()
    p.setClipRect(QRectF(f.side, f.title, f.space, f.height))
    fill(p, f.side, f.title, f.space, f.height, "#f4f4f4" if w.light else "#101010")
    if w.theme == "ROG 20th":
        bg = min(f.space / 1594, f.height / 980)
        pix(p, w.rd, w.width() - 1594 * bg, w.height() - 980 * bg, 1594 * bg, 980 * bg)
        p.save()
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Lighten)
        pix(p, w.lu, f.side, f.title, 1594 * bg, 980 * bg)
        p.restore()
    if w.page == "Home":
        p.save()
        f.header.apply(p)
        p.setOpacity(0.44)
        draw(p, menu, 1605, 40, 142, 82)
        draw(p, menu, 1747, 40, 173, 82)
        p.restore()
        tx(
            p,
            f.side + 46 * f.banner,
            f.title + 41 * f.banner,
            270,
            "Beranda",
            max(17, round(29 * f.banner)),
            w.ink,
            "l",
            "heavy",
        )
        home(w, p)
        p.restore()
        return
    if w.page not in ("Devices", "Aura Sync"):
        if w.page not in w.special or w.pages.currentIndex() == 2:
            f.tools.apply(p)
            tx(p, 35, 34, 1050, labels.get(w.page, w.page), 24, w.ink, "l", "heavy")
        p.restore()
        return
    f.page.apply(p)
    p.translate(-60, -40)
    tx(p, 103, 81, 1140, labels.get(w.page, w.page), 29, w.ink, "l", "heavy")
    if w.page == "Aura Sync":
        active = w.aura_page.currentIndex()
        line(p, 100, 209, 835, 209, "#464646")
        gold(p, 100 + 245 * active, 143, 245, 67, w.accent)
        for i, caption in enumerate(("Sinkronkan Perangkat", "Efek Aura", "Pencahayaan Aura AI")):
            tx(
                p,
                110 + 245 * i,
                181,
                225,
                caption,
                19,
                w.ink if active == i else w.muted if i < 2 else "#727272",
                "m",
                True,
            )
    if w.page == "Devices":
        draw(p, "devices", 108, 192, 254, 224)
        tx(p, 109, 453, 252, "G531GD", 17, w.muted, "m")
    p.restore()


def device_card(p, d, fg, dim):
    """Native text and lines for the accessory area in each menu width."""
    p.save()
    p.translate(d.card_x, d.card_y)
    p.scale(d.card_scale, d.card_scale)
    width = d.card[2]
    compact = width < 600
    draw(p, "home", 113, 656, 46, 33, (8, 7))
    tx(p, 55, 25, 245, "Perangkat (0)", 17, fg)
    tx(p, width - 211, 25, 155, "Lihat Semua", 17, dim, "r")
    for x0, y0, x1, y1 in [(width - 42, 31, width - 28, 17), (width - 28, 17, width - 14, 31)]:
        line(p, x0, y0, x1, y1, dim, 4)
    p.save()
    path = QPainterPath()
    path.addRect(QRectF(0, 40, width, 33))
    path.addRect(QRectF(0, 288, width, 34))
    p.setClipPath(path, Qt.ClipOperation.IntersectClip)
    pen(p, "#747474", 2)
    p.drawRoundedRect(QRectF(5, 45, width - 10, 272), 7, 7)
    p.restore()
    center = 89 if compact else 101
    span = 54 if compact else 64
    for dx in (-1, 1):
        for dy in (-1, 1):
            x, y = center + dx * span, 191 + dy * span
            line(p, x, y, x - dx * 11, y, "#656565", 3)
            line(p, x, y, x, y - dy * 11, "#656565", 3)
        line(p, center - 23, 191 + dx * span, center + 23, 191 + dx * span, "#414141")
        line(p, center + dx * span, 168, center + dx * span, 214, "#414141")
    line(p, center - span / 2, 191, center + span / 2, 191, "#737373", 4)
    line(p, center, 191 - span / 2, center, 191 + span / 2, "#737373", 4)
    left = 159 if compact else 180
    room = width - left - 9
    px = 17 if compact else 20
    tx(p, left, 155, room, "Tidak Ada Perangkat Terhubung", px, fg, "m", True)
    tx(p, left, 191, room, "Pastikan perangkat terhubung dengan benar. Untuk", px, dim, "m")
    link = 394 if compact else 492
    tx(p, left, 218, link - left - 5, "produk ASUS terbaru, kunjungi", px, dim, "r")
    tx(p, link, 218, width - link - 5, "[ASUS official].", px, "#ff162f")
    line(p, link, 229, link + (124 if compact else 141), 229, "#ff162f")
    p.restore()


def paint_home(w, p, labels, region):
    """Keep a single, native-resolution layer for the artwork and fixed captions."""
    ratio = w.devicePixelRatioF()
    key = (w.frame, ratio, w.theme, w.laptop.name, w.cpu_name, w.gpu_name, w.vram_mib, w.session.available)
    if w.home_cache is None or w.home_cache[0] != key:
        layer = QPixmap(w.size() * ratio)
        layer.setDevicePixelRatio(ratio)
        bg = QPainter(layer)
        bg.setRenderHints(p.renderHints())
        chrome(w, bg, labels)
        bg.end()
        w.home_cache = key, layer
    p.drawPixmap(0, 0, w.home_cache[1])
    home_values(w, p, region)


def home(w, p):
    fg, dim = w.ink, w.muted
    d = w.frame.home
    src = d.source
    base_x, second_x, col = d.x, d.second, d.col
    k = d.scale

    def image(box, x, y, scale):
        p.save()
        p.translate(x, y)
        p.scale(scale, scale)
        draw(p, src, *box, (0, 0))
        p.restore()

    def heading(y, label):
        x = d.stripe_x
        p.save()
        p.translate(x, d.y(y))
        p.scale(k, k)
        draw(p, src, d.base - 29, y - 14, 46, 28, (0, -14))
        p.restore()
        tx(p, x + 57 * k, d.y(y), d.col + 25 * k, label, max(11, round(19 * k)), fg, bold=True)

    s = d.device_scale
    image(d.laptop, d.cx - d.laptop[2] * s / 2, d.device_y, s)
    width = min(470 * max(0.6, s), w.frame.space * 0.415)
    for offset, caption, px in [
        (372, w.laptop.name, max(13, round(28 * s))),
        (403, w.cpu_name, max(9, round(15 * s))),
        (430, telemetry.gpu_caption(w.gpu_name, w.vram_mib), max(9, round(15 * s))),
    ]:
        tx(
            p,
            d.cx - width / 2,
            d.device_y + offset * s,
            width,
            caption,
            px,
            fg if offset == 372 else dim,
            "m",
            laptop=offset == 372,
        )
    device_card(p, d, fg, dim)
    heading(155, "Penggunaan Sistem")

    def title(x, y, label):
        tx(p, x, d.y(y), col - 85 * k, label, max(17, round(38 * k)), fg)
        end = d.base + (d.step if x == d.second else 0) + d.original_col
        image((end - 81, y - 15, 81, 30), x + col - 81 * k, d.y(y) - 15 * k, k)

    title(base_x, 214, "CPU")
    title(second_x, 214, "GPU")
    title(base_x, 532, "Kipas")
    title(second_x, 532, "Memori")
    heading(816, "Mode Pengoperasian")
    p.setOpacity(1 if w.session.available else 0.43)
    bw, bh = d.button_width, d.button_height
    bx, by = d.end - bw, d.y(816) - bh / 2
    fill(p, bx, by, bw, bh, button_gradient(by, bh))
    outline(p, bx, by, bw, bh, "#bbb")
    tx(p, bx + 4, d.y(816), bw - 8, "Edit Mode Manual", max(9, round(15 * k)), INK, "m")
    p.setOpacity(1)


def home_values(w, p, region):
    d = w.frame.home
    fg, dim = w.ink, w.muted
    base_x, second_x, col = d.x, d.second, d.col
    k = d.scale
    fs = max(11 if d.stacked and d.sy >= 0.45 else 10, round(17 * k))
    values = w.motion.values

    def pair(x, y, label, value):
        face = fitted_font(fs, round(col - 8), label + value)
        px = face.pixelSize()
        metric = QFontMetrics(face)
        left = metric.horizontalAdvance(label)
        right = metric.horizontalAdvance(value)
        split = (col - 6) * left / max(1, left + right)
        tx(p, x, d.y(y), split, label, px, dim)
        tx(
            p,
            x + split + 6,
            d.y(y),
            col - split - 6,
            value,
            px,
            "#848484" if value in ("--", "—") else dim,
            "r",
        )

    def meter(x, y, label, key):
        sample = values[key]
        pair(x, y, label, sample.text)
        by = round(d.y(y + 20))
        line(p, x, by, x + col, by, "#666")
        width = col * max(0, min(sample.ratio, 1))
        if width > 0:
            g = QLinearGradient(x, by, x + width, by)
            g.setColorAt(0, QColor("#fff5d6"))
            g.setColorAt(1, QColor(w.accent))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            h = max(2, 5 * k)
            p.drawPolygon(
                QPolygonF(
                    [
                        QPointF(x + u, by + v)
                        for u, v in [(0, -h), (max(0, width - h), -h), (width, 0), (0, 0)]
                    ]
                )
            )

    for x, key in [(base_x, "cpu"), (second_x, "gpu")]:
        if not region.intersects(d.targets[key]):
            continue
        meter(x, 261, "Frekuensi", key + "_clock")
        meter(x, 321, "Penggunaan", key + "_load")
        pair(x, 372, "Frekuensi Memori", values[key + "_ram"].text)
        pair(x, 399, "Temperatur", values[key + "_temp"].text)
        pair(x, 426, "Tegangan", values[key + "_voltage"].text)
        if key == "gpu":
            pair(x, 453, "TGP", values["gpu_power"].text)
    if region.intersects(d.targets["fans"]):
        meter(base_x, 579, "Kipas CPU", "fan_cpu")
        meter(base_x, 639, "Kipas GPU", "fan_gpu")
    if region.intersects(d.targets["memory"]):
        meter(second_x, 579, "Penyimpanan", "storage")
        meter(second_x, 639, "RAM", "ram")
    if region.intersects(QRectF(base_x - 2, d.y(690) - fs, d.end - base_x + 4,
                               d.y(717) - d.y(690) + 2 * fs).toAlignedRect()):
        for x in (base_x, second_x):
            pair(x, 690, "--", "--")
            pair(x, 717, "--", "--")
    if not region.intersects(d.targets[0].united(d.targets[4])):
        return
    line(p, base_x, d.y(969), d.end, d.y(969), "#666")
    position = values["mode"].value
    if position is not None:
        gold(p, base_x + position * d.mode_width, d.y(911), d.mode_width, 59 * d.sy, w.accent)
    for i, (label, key) in enumerate(MODES):
        x = base_x + i * d.mode_width
        active = key == w.active_mode()
        if not w.modes[key].isEnabled():
            p.setOpacity(0.43)
        icon_size = max(19, round(41 * k))
        icon = w.mode_icons[i][0].pixmap(icon_size, icon_size)
        pix(p, icon, x + (d.mode_width - icon_size) / 2, d.y(891) - icon_size / 2, icon_size, icon_size)
        tx(p, x, d.y(941), d.mode_width, label, max(10, round(19 * k)), fg if active else dim, "m", active)
        p.setOpacity(1)


def button_gradient(y, h):
    g = QLinearGradient(0, y, 0, y + h)
    g.setColorAt(0, QColor("#383838"))
    g.setColorAt(1, QColor("#101010"))
    return g


def size_control(b, kind, size, width, height, scale):
    if kind == "hit":
        if b.objectName() != "hit":
            b.setObjectName("hit")
            b.setStyleSheet(
                "QPushButton{background:transparent;border:none;padding:0;min-height:0}"
                "QPushButton:hover{background:rgba(255,220,160,15)}"
                "QPushButton:focus{border:1px dotted #a48c52}"
            )
        return
    if kind == "slider" and type(b) in (QSlider, scroll20.SeekSlider):
        groove = max(2, round(4 * scale))
        handle = max(5, round(10 * scale))
        if b.property("handle") != handle:
            b.setProperty("handle", handle)
            b.setStyleSheet(f"""QSlider::groove:horizontal{{height:{groove}px;background:#555}}
                QSlider::sub-page:horizontal{{background:#e4c36a}}
                QSlider::handle:horizontal{{background:#eee;width:{handle}px;margin:-{max(2, round(6 * scale))}px 0;}}""")
        return
    if kind not in ("normal", "primary", "plain", "line"):
        return
    combo = isinstance(b, QComboBox)
    arrow = max(15, round(36 * scale)) if combo else 0
    pad = max(3, round(12 * scale)) if combo or kind == "line" else 1
    radius = max(2, round(5 * scale))
    px = max(8, min(round(size * scale), round(height * 0.65)))
    if isinstance(b, QPushButton):
        label = b.text().replace("&&", "&")
    elif combo:
        label = b.currentText()
    else:
        label = ""
    face = fitted_font(px, max(1, int(width) - 2 * pad - arrow - 5), label)
    px = face.pixelSize()
    token = f"{kind}-{px}-{face.stretch()}-{pad}-{arrow}-{radius}"
    if b.property("uiSize") == token:
        return
    b.setProperty("uiSize", token)
    bg = "rgba(12,12,12,185)" if kind != "plain" else "transparent"
    edge = "#999" if kind != "plain" else "transparent"
    path = ART.parent / "chevron.svg"
    selector = "QLineEdit" if kind == "line" else "QPushButton,QComboBox,QSpinBox,QCheckBox"
    css = f"""{selector} {{font:{px}px {CSS_FONTS};color:#f0f0f0;min-width:0;min-height:0;max-height:1000px;
        padding:0 {pad}px;border:1px solid {edge};border-radius:{radius}px;background:{bg};}}
        QPushButton:hover,QComboBox:hover,QSpinBox:hover,QPushButton:checked {{border-color:#ebcb66;background:#3c3625;}}
        QPushButton:disabled,QComboBox:disabled{{color:#777;border-color:#444;}}
        QPushButton#primary{{border-color:#b29551;}}"""
    if combo:
        css += f"""QComboBox {{padding-right:{arrow}px;}}
            QComboBox::drop-down {{width:{arrow}px;border:none;}}
            QComboBox::down-arrow {{image:url("{path}");width:{max(7, round(12 * scale))}px;height:{max(5, round(8 * scale))}px;}}
            QComboBox QAbstractItemView {{font:{max(12, px)}px {CSS_FONTS};background:#181818;color:white;selection-background-color:#59471f;}}"""
    if isinstance(b, QSpinBox):
        css += f"QSpinBox QLineEdit {{ font:{px}px {CSS_FONTS};min-height:0;padding:0;border:0;background:transparent; }}"
    b.setStyleSheet(css)
    b.setFont(face)


class Surface(QWidget):
    """Position native widgets using the same transform as their painted labels."""

    def __init__(self, owner, width, height):
        super().__init__()
        register_font()
        self.owner = owner
        self.dw = width
        self.dh = height
        self.anchors = {}

    def put(self, widget, x, y, w, h, style="normal", size=18):
        widget.setParent(self)
        widget.setMinimumSize(0, 0)
        widget.setMaximumSize(16500, 16500)
        self.anchors[widget] = (x, y, w, h, style, size)
        widget.show()
        return widget

    def spot(self, x, y, w, h, title, fn, *, shade=False):
        if fn is None:
            b = UnavailableButton(title, shade=shade)
        else:
            b = self.owner.button("", fn)
            b.setToolTip(title)
            b.setAccessibleName(title)
        return self.put(b, x, y, w, h, "hit")

    def layout_controls(self):
        sx, sy = self.width() / self.dw, self.height() / self.dh
        for b, (x, y, w, h, kind, size) in self.anchors.items():
            size_control(b, kind, size, w * sx, h * sy, min(sx, sy))
            scroll20.place(self, b, x, y, w, h, sx, sy)

    def eventFilter(self, child, event):
        return scroll20.wheel_filter(self, child, event) or super().eventFilter(child, event)

    def wheelEvent(self, event):
        if hasattr(self, "rail") and not self.rail.isHidden():
            self.rail.wheelEvent(event)
        else:
            event.ignore()

    def resizeEvent(self, event):
        self.layout_controls()

    def showEvent(self, event):
        self.layout_controls()


class Lighting(Surface):
    """Aura Sync with an inline inspector. Unsupported modes have no output."""

    def __init__(self, w):
        super().__init__(w, 1860, 810)
        self.read_only = None
        self.loaded_effect = None
        self.dirty = False
        self.advanced = False
        self.games = w.prefs.value("game_lighting", True, type=bool)
        for i, b in enumerate(w.tiles_aura):
            # Each tile retains its own click, focus, tooltip and selected state.
            self.put(b, 36 + (i % 8) * 150, 28 + (i // 8) * 192, 149, 176, "icon")
        self.put(w.quick_profile, 208, 493, 380, 41)
        # Keep the shared profile indices, but only Creator can create a blank draft.
        blank = w.quick_profile.findText("Baru")
        if blank >= 0:
            w.quick_profile.view().setRowHidden(blank, True)
        w.quick_profile.setCurrentIndex(-1)
        w.quick_profile.activated.connect(self.activate_profile)
        self.spot(1027, 491, 195, 46, "Aura Creator", lambda: w.section(2))
        self.reset = self.spot(1597, 0, 193, 36, "Reset ke default", None)
        from effects20 import BasicPanel, LivePanel

        self.basic = self.put(BasicPanel(w, self), 1314, 40, 480, 610, "custom")
        self.grad = self.basic.grad
        self.random = self.basic.random
        for widget in (w.rate, w.direction, w.speed):
            widget.setParent(self)
            widget.hide()
        self.game_list = self.spot(1373, 741, 166, 47, "Daftar game", None, shade=True)
        self.spot(1585, 744, 79, 41, "Gunakan efek saat membuka game dari panel", self.toggle_games)
        self.game_details = self.spot(1690, 735, 92, 55, "Efek Pencahayaan Dalam Game", None, shade=True)
        self.notice = self.spot(
            1319,
            47,
            473,
            604,
            "Efek referensi Windows",
            None,
        )
        self.notice.hide()
        self.live = self.put(LivePanel(w), 1314, 40, 480, 610, "custom")
        self.live.hide()
        w.rate.valueChanged.connect(self.mark_dirty)
        w.direction.activated.connect(self.mark_dirty)
        w.bright.setParent(self)
        w.bright.hide()
        scroll20.bind(self, 1807, 0, 810, 35, list(self.anchors), "Gulir Efek Aura", base=35, step=25)
        self.rail.setValue(0)

    def toggle_games(self):
        self.games = not self.games
        self.owner.prefs.setValue("game_lighting", self.games)
        self.update()

    def select_live(self, key):
        self.read_only = None
        self.advanced = False
        self.dirty = False
        self.owner.quick_profile.setCurrentIndex(-1)
        self.live.select(key)
        self.update_state()

    def guide(self, key):
        from PyQt6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

        from artwork import sheet

        window = QDialog(self)
        window.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        layout = QVBoxLayout(window)
        layout.setContentsMargins(0, 0, 0, 0)
        pixmap = sheet("tutorial-" + str(key)).copy(382, 157, 1157, 747)
        width = min(1157, round(self.owner.width() * 0.65))
        label = QLabel()
        label.setPixmap(pixmap.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation))
        layout.addWidget(label)
        button = QPushButton(window)
        button.setStyleSheet("background:transparent;border:0;")
        button.setAccessibleName("OK")
        button.setGeometry(
            round(0.80 * width),
            round(0.85 * label.pixmap().height()),
            round(0.18 * width),
            round(0.13 * label.pixmap().height()),
        )
        button.clicked.connect(window.accept)
        button.raise_()
        window.exec()
        window.deleteLater()

    def activate_profile(self, index):
        # Only explicit combo activation starts an effect. Navigation,
        # login restore and the gallery use choose_profile() without touching LEDs.
        w = self.owner
        editor = w.creator
        if (
            not self.isVisible()
            or not editor.available
            or index != w.quick_profile.currentIndex()
            or not 0 <= index < editor.profile.count()
        ):
            return
        previous = editor.profile.currentIndex()
        if editor.profile.itemText(index) == "Baru":
            w.quick_profile.setCurrentIndex(previous if self.advanced else -1)
            return
        editor.profile.setCurrentIndex(index)
        if not editor.playing():
            w.run(lambda: editor.apply_live(replace=True))
        if editor.playing():
            self.choose_profile()
        else:
            # A failed write leaves the original profile and effect panel selected.
            editor.profile.setCurrentIndex(previous)
            w.quick_profile.setCurrentIndex(previous if self.advanced else -1)

    def choose_profile(self):
        w = self.owner
        if w.quick_profile.currentText() == "Baru":
            active = getattr(w.engine.pattern, "profile_name", "")
            w.quick_profile.setCurrentIndex(w.quick_profile.findText(active))
        self.live.select(None)
        self.advanced = True
        self.read_only = None
        self.dirty = False
        self.update_state()

    def select_panel(self, key):
        self.basic.key = None
        self.live.select(None)
        self.read_only = key
        self.advanced = False
        self.dirty = False
        self.owner.quick_profile.setCurrentIndex(-1)
        self.update_state()

    def current_effect(self):
        w = self.owner
        return (
            w.mode.currentData(),
            tuple(color.name() for color in getattr(w, "palette_rgb", ())),
            w.speed.currentData(),
            w.direction.currentData(),
        )

    def mark_dirty(self, *args):
        if not self.read_only and not self.live.key and not self.advanced and self.isVisible():
            self.dirty = True
            self.update_state()

    def resume_basic(self):
        self.select_panel(None)
        self.basic.resume()

    def update_state(self):
        w = self.owner
        k = w.mode.currentData()
        native = self.read_only is None and self.live.key is None and not self.advanced and k is not None
        self.live.refresh()
        if self.isVisible():
            w.setWindowTitle(
                f"Armoury Crate  •  G531GD Linux {VERSION}"
                + ("  •  Referensi Windows, hanya baca" if self.read_only else "")
            )
        self.notice.setVisible(bool(self.read_only))
        self.basic.setVisible(native)
        if native:
            self.basic.refresh(k)
        for b in w.tiles_aura:
            b.update()
        self.layout_controls()
        self.update()

    def paintEvent(self, event):
        p = paint(self, self.dw, self.dh)
        p.translate(-60, -210 + 35 - self.rail.value())
        w = self.owner
        # Use the reference for decorative marks and button borders only.
        p.save()
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Lighten)
        draw(p, "03-03", 126, 234, 50, 35, (126, 199))
        p.restore()
        tx(p, 190, 217, 405, "Efek Dasar", 19, w.ink, bold=True)
        draw(p, "static", 126, 645, 50, 30)
        tx(p, 190, 660, 405, "Efek lanjutan", 19, w.ink, bold=True)
        outline(p, 1657, 202, 193, 40, "#555")
        tx(p, 1666, 222, 175, "Reset ke default", 18, "#777", "m")
        draw(p, "static", 126, 724, 112, 99)
        outline(p, 1087, 702, 193, 40, "#9a9a9a")
        tx(p, 1096, 722, 175, "Aura Creator", 18, w.ink, "m")
        for i, caption in enumerate(
            (
                "Gunakan AURA Creator untuk membuat efek",
                "pencahayaan yang unik di antara perangkat yang",
                "tersinkron.",
            )
        ):
            tx(p, 268, 773 + 24 * i, 520, caption, 18, w.ink)
        draw(p, "static", 130, 923, 1721, 96)
        # Keep the Windows strip and toggle, typeset the three captions at native scale.
        fill(p, 171, 961, 294, 25, "#191919")
        tx(p, 175, 973, 1130, "Efek Pencahayaan Dalam Game", 18, INK, bold=True)
        fill(p, 1441, 962, 149, 21, button_gradient(962, 21))
        tx(p, 1444, 973, 143, "Daftar game", 15, INK, "m")
        if self.games:
            fill(p, 1654, 963, 37, 18, "#eee")
            tx(p, 1654, 972, 37, "ON", 13, "#111", "m")
        else:
            fill(p, 1650, 959, 66, 26, "#5a5a5a")
            fill(p, 1652, 961, 21, 22, "#111")
            tx(p, 1674, 972, 40, "OFF", 14, INK, "m")
        if self.read_only:
            # Only the Windows parameter pane is read-only, never a live device readout.
            if self.read_only == 16:
                from PyQt6.QtGui import QImage

                from artwork import sheet

                img = (
                    sheet("panel-16")
                    .copy(1376, 261, 477, 605)
                    .toImage()
                    .convertToFormat(QImage.Format.Format_Grayscale8)
                )
                p.setOpacity(0.50)
                p.drawImage(QPointF(1376, 252), img)
                p.setOpacity(1)
            else:
                draw(p, "panel-" + str(self.read_only), 1376, 252, 477, 605)
        elif self.advanced:
            draw(p, "03-04", 1374, 250, 480, 610)
            draw(p, "cycle", 1490, 599, 255, 33)
            if w.creator.playing():
                tx(p, 1390, 615, 447, "Menerapkan efek lanjutan...", 18, INK, "m")
        p.end()


class SyncPage(Surface):
    def __init__(self, w):
        super().__init__(w, 1860, 810)
        # Selecting an Aura Sync device is not the same as turning its LEDs off.
        self.device = self.spot(70, 249, 357, 227, "G531GD", None)
        self.device_settings = self.spot(
            70, 477, 357, 67, "Atur pencahayaan perangkat", lambda: w.system_page(3)
        )
        self.wallpaper = self.spot(442, 249, 358, 295, "Wallpaper Aura", None)
        self.all = self.spot(73, 156, 276, 66, "Pilih semua", None)
        self.faq = self.spot(711, 111, 58, 34, "FAQ Pencahayaan Dinamis Windows", None)
        self.performance = self.spot(70, 761, 1722, 100, "Mode Performa Aura", None)
        self.hue = self.spot(1577, 896, 190, 57, "Philips Hue", None)
        for b in (w.sync, w.resync, w.power_text):
            b.setParent(self)
            b.hide()
        scroll20.bind(self, 1807, 0, 810, 212, list(self.anchors), "Gulir Sinkronkan Perangkat")

    def set_scroll(self, down):
        self.rail.setValue(self.rail.maximum() if down else 0)

    def paintEvent(self, event):
        p = paint(self, self.dw, self.dh)
        p.translate(-60, -210 - self.rail.value())
        for i, label in enumerate(
            (
                "Terapkan Aura Sync ke perangkat yang dipilih, atau klik pintasan “Atur Pencahayaan Perangkat” untuk mengatur efek pencahayaan* perangkat Anda.",
                "*Apakah efek pencahayaan didukung atau tidak bergantung pada modelnya.",
            )
        ):
            tx(p, 130, 280 + i * 29, 1630, label, 17, self.owner.ink)
        p.setOpacity(0.48)
        draw(p, "sync", 130, 324, 710, 28)
        outline(p, 143, 391, 25, 25, "#ccc")
        tx(p, 180, 403, 352, "Pilih semua", 19, self.owner.ink)
        # Keep the tile translucent, without painting over the original model name.
        draw(p, "sync", 130, 460, 357, 180)
        draw(p, "sync", 130, 606, 357, 30, (130, 640))
        draw(p, "sync", 130, 670, 357, 17)
        tx(p, 130, 655, 357, "G531GD", 18, INK, "m")
        p.setOpacity(1)
        draw(p, "sync", 130, 687, 357, 69)
        # Desktop wallpaper was deferred. Leave its original tile unavailable.
        p.setOpacity(0.48)
        from PyQt6.QtGui import QImage

        from artwork import sheet

        img = (
            sheet("sync")
            .copy(504, 460, 359, 296)
            .toImage()
            .convertToFormat(QImage.Format.Format_Grayscale8)
        )
        p.drawImage(QPointF(504, 460), img)
        p.setOpacity(1)
        for x in (158, 532):
            fill(p, x - 2, 487, 30, 30, "#161616")
            outline(p, x + 2, 491, 22, 22, "#777")
        p.setOpacity(0.48)
        draw(p, "03-02", 130, 759, 1722, 106, (130, 971))
        draw(p, "03-02", 130, 875, 1722, 99, (130, 1087))
        p.setOpacity(1)
        fill(p, 1657, 1012, 67, 26, "#171717")
        outline(p, 1658, 1013, 65, 24, "#666")
        tx(p, 1658, 1025, 65, "—", 16, "#999", "m")
        p.end()
