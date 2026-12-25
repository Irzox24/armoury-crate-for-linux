"""Window, page and hit geometry, in Qt logical pixels."""

from dataclasses import dataclass

from PyQt6.QtCore import QRect


def bounds(x, y, width, height):
    # Adjacent controls share their rounded edge even on fractional DPI.
    return QRect(round(x), round(y), round(x + width) - round(x), round(y + height) - round(y))


@dataclass(frozen=True)
class View:
    x: float
    y: float
    scale: float

    def rect(self, x, y, w, h):
        return bounds(self.x + self.scale * x, self.y + self.scale * y, self.scale * w, self.scale * h)

    def apply(self, p):
        p.translate(self.x, self.y)
        p.scale(self.scale, self.scale)


class Layout:
    def __init__(self, width, height, folded, studio, design):
        self.width = width
        self.title = max(30, min(56, round(40 * min(width / 1920, height / 1020))))
        self.ts = self.title / 40
        self.height = height - self.title
        self.nav = min(self.height / 980, max(0.68, width / 1920))
        self.side = 0 if studio else round((60 if folded else 310) * self.nav)
        self.space = width - self.side
        self.design = design
        self.page = self.fit(design, 980)
        self.tools = self.fit(1289, 793)
        self.banner = max(0.55, min(self.space / 1050, self.height / 980, 1.45))
        self.header = View(width - 1920 * self.banner, self.title - 40 * self.banner, self.banner)
        self.home = Dashboard(self, folded)

    def fit(self, width, height):
        scale = min(self.space / width, self.height / height)
        left = self.side + (self.space - width * scale) / 2
        return View(left, self.title, scale)

    def target(self, region, rect):
        x, y, w, h = rect
        if region == "top":
            return bounds(self.width + (x - 1920) * self.ts, 0, w * self.ts, self.title)
        if region == "sidebar":
            return bounds(0, self.title + (y - 40) * self.nav, min(w * self.nav, self.side), h * self.nav)
        if region == "header":
            return self.header.rect(*rect)
        if region == "native":
            return self.page.rect(x - 60, y - 40, w, h)
        return self.tools.rect(x - 249, y - 33, w, h)


class Dashboard:
    """Use the two original column widths, or move usage below the device on tall screens."""

    def __init__(self, frame, folded):
        left, top, width, height = frame.side, frame.title, frame.space, frame.height
        self.stacked = width / height < (1.38 if folded else 1.20)
        self.source = "home" if folded else "nav"
        self.base = 859 if folded else 1010
        self.step = 520 if folded else 445
        self.original_col = self.step - 75
        self.laptop = (256, 181, 361, 303) if folded else (452, 181, 368, 303)
        self.card = (106, 649, 661, 322) if folded else (353, 649, 572, 322)
        cw = self.card[2]
        if self.stacked:
            # The header and the two device blocks have a bounded height.
            band = min(height * 0.365, width * 0.46)
            head = 82 * frame.banner
            self.cx = left + width * 0.238
            self.device_scale = min(width * 0.42 / 460, (band - head - 8) / 459)
            self.device_y = top + head + (band - head - 447 * self.device_scale) / 2
            self.card_scale = min(width * 0.508 / cw, (band - head - 8) / 322)
            self.card_x = left + width * 0.721 - cw * self.card_scale / 2
            self.card_y = top + head + (band - head - 322 * self.card_scale) / 2
            self.x = left + width * 0.058
            self.end = left + width * 0.958
            units = (self.end - self.x) / (1850 - self.base)
            self.sy = (height - band) / 895
            self.origin = top + band - 125 * self.sy
        else:
            side = 60 if folded else 310
            units = width / (1920 - side)
            self.sy = height / 980
            self.origin = top - 40 * self.sy
            self.x = left + (self.base - side) * units
            self.end = left + width - 70 * units
            self.cx = left + (self.card[0] + cw / 2 - side) * units
            self.device_scale = self.card_scale = min(units, self.sy)
            self.device_y = self.y(405) - 224 * self.device_scale
            self.card_x = self.cx - cw * self.card_scale / 2
            self.card_y = self.y(810) - 161 * self.card_scale
        self.col = self.original_col * units
        self.second = self.x + self.step * units
        self.mode_width = (self.end - self.x) / 5
        self.scale = min(units, self.sy)
        self.stripe_x = self.x - 27 * self.scale
        self.button_width = max(90, 152 * self.scale)
        self.button_height = max(17, 26 * self.scale)
        self.targets = self.regions(folded)

    def y(self, native):
        return self.origin + native * self.sy

    def regions(self, folded):
        s = self.device_scale
        cs = self.card_scale
        card = View(self.card_x, self.card_y, cs)
        hits = {
            "device": bounds(self.cx - 219 * s, self.device_y, 438 * s, 447 * s),
            "view": card.rect(self.card[2] - 171, 0, 171, 46),
            "add": card.rect(31, 115, 148, 151),
            "official": card.rect(492 if folded else 394, 191, 163, 50),
            "usage": bounds(self.stripe_x, self.y(123), self.col, 58 * self.sy),
            "edit": bounds(
                self.end - self.button_width,
                self.y(816) - self.button_height * 0.65,
                self.button_width,
                self.button_height * 1.3,
            ),
        }
        for index, key in enumerate(("cpu", "gpu", "fans", "memory")):
            hits[key] = bounds(
                self.second if index % 2 else self.x,
                self.y(187 if index < 2 else 505),
                self.col,
                274 * self.sy,
            )
        for i in range(5):
            hits[i] = bounds(self.x + i * self.mode_width, self.y(865), self.mode_width, 106 * self.sy)
        return hits
