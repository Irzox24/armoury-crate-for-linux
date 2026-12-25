"""Paint one G531GD keyboard zone over the unlit Creator artwork."""

from functools import lru_cache

from PyQt6.QtCore import QPointF, QRect
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap

KEYBOARD = QRect(455, 345, 315, 134)

# In yt-warna.png the magenta layer lifts #191919 to #730f73 on
# the keycaps. That is opacity 100/255. Keep the printed legends
# distinct and show the actual, unblended LED colour at their cores.
_ALPHA = bytes(min(255, 100 + max(0, v - 44) * 3) for v in range(256))


@lru_cache(maxsize=1)
def _mask(ref, cache_key):
    gray = ref.copy(KEYBOARD).toImage().convertToFormat(QImage.Format.Format_Grayscale8)
    mask = QImage(gray.size(), QImage.Format.Format_Alpha8)
    # Both formats are 8 bits per pixel with the same scanline padding.
    data = mask.bits()
    data.setsize(mask.sizeInBytes())
    data[:] = gray.constBits().asstring(gray.sizeInBytes()).translate(_ALPHA)
    return mask


def draw_keyboard(p: QPainter, ref: QPixmap, color: QColor):
    """Use the caller's transform, preserving the keyboard's key outlines and gaps."""
    if ref.isNull() or color.rgb() == 0xFF000000:
        return
    mask = _mask(ref, ref.cacheKey())
    layer = QImage(mask.size(), QImage.Format.Format_ARGB32_Premultiplied)
    layer.fill(color.rgb())
    layer.setAlphaChannel(mask)
    p.drawImage(QPointF(KEYBOARD.topLeft()), layer)
