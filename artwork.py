"""Read original assets locally. Only requested regions are drawn at runtime."""

from functools import lru_cache
from pathlib import Path

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QPainter, QPixmap, QPixmapCache

ROOT = Path(__file__).resolve().parent / "assets/windows"
# Folder id, capture number. Use descriptive aliases for shared artwork.
SOURCES = {
    "home": "home",
    "devices": "device",
    "sync": "sync",
    "editor": "studio",
    "nav": "01-02",
    "static": "03-05",
    "cycle": "03-08",
    "settings": "09-01",
    "config": "02-02",
    "deviceLight": "02-03",
    "zone": "02-04",
    "monitor": "02-06",
    "scenario": "07-02",
    "games": "08-01",
    "manual": "06-01",
}


@lru_cache(maxsize=7)
def sheet(key):
    name = SOURCES.get(key, key)
    img = QPixmap(str(ROOT / (name + ".png")))
    if img.isNull():
        raise RuntimeError("Aset tampilan tidak tersedia " + name)
    return img


def blit(p, img, dest, src):
    """Sample a static image once, with adjacent crops meeting on real pixel edges."""
    t = p.deviceTransform()
    if t.m11() <= 0 or t.m22() <= 0 or t.m12() or t.m21() or src != QRectF(src.toRect()):
        p.drawPixmap(dest, img, src)
        return
    physical = t.mapRect(dest)
    x, y = round(physical.x()), round(physical.y())
    width = max(1, round(physical.right()) - x)
    height = max(1, round(physical.bottom()) - y)
    # At nearly 1:1 small symbols remain crisper at their original resolution.
    if (
        src.width() <= 100
        and src.height() <= 100
        and abs(width - src.width()) <= 1
        and abs(height - src.height()) <= 1
    ):
        width, height = round(src.width()), round(src.height())
    snapped = t.inverted()[0].mapRect(QRectF(x, y, width, height))
    if width != src.width() or height != src.height():
        tag = f"rog/{img.cacheKey()}/{src.getRect()}/{width},{height}"
        scaled = QPixmapCache.find(tag)
        if scaled is None:
            scaled = img.copy(src.toRect()).scaled(
                width,
                height,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            QPixmapCache.insert(tag, scaled)
        img = scaled
        src = QRectF(img.rect())
    p.save()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
    p.drawPixmap(snapped, img, src)
    p.restore()


def draw(p, key, x, y, w, h, at=None):
    target = at or (x, y)
    blit(p, sheet(key), QRectF(*target, w, h), QRectF(x, y, w, h))
