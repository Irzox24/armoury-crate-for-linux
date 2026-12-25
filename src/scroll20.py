"""High-resolution, draggable Aura scrollbars with a wider hit area than their visible grip."""

from PyQt6.QtCore import QEvent, QPointF, QRect, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF, QRegion
from PyQt6.QtWidgets import QComboBox, QScrollBar, QSlider, QStyle, QStyleOptionSlider


class SeekSlider(QSlider):
    """Use the entire slider row as a drag target, including the ends of the track."""

    def seek(self, event):
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        thumb = self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, option, QStyle.SubControl.SC_SliderHandle, self
        )
        span = max(1, self.width() - thumb.width())
        position = max(0, min(span, round(event.position().x() - thumb.width() / 2)))
        self.setSliderPosition(
            QStyle.sliderValueFromPosition(
                self.minimum(), self.maximum(), position, span, option.upsideDown
            )
        )

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        self.setSliderDown(True)
        self.seek(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self.seek(event)

    def mouseReleaseEvent(self, event):
        if self.isSliderDown() and event.button() == Qt.MouseButton.LeftButton:
            self.seek(event)
            self.setSliderDown(False)

    def wheelEvent(self, event):
        event.ignore()


class Scroll(QScrollBar):
    def __init__(self, parent, extent, viewport, name, step=78):
        super().__init__(Qt.Orientation.Vertical, parent)
        self.setRange(0, extent)
        self.setPageStep(viewport)
        self.setSingleStep(step)
        self.setAccessibleName(name)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self.drag = None
        self.residual = 0.0
        self.setStyleSheet("QScrollBar:vertical{width:18px;background:transparent;margin:0}")

    def geometry_for_value(self):
        h = self.height()
        length = max(16, h * self.pageStep() / (self.maximum() + self.pageStep()))
        return (h - length) * self.value() / max(1, self.maximum()), length

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x = self.width() * 0.55
        w = min(6, self.width() * 0.36)
        y, h = self.geometry_for_value()
        p.setPen(QPen(QColor("#575757"), 1))
        p.drawLine(QPointF(x, 0), QPointF(x, self.height()))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#fff" if self.underMouse() or self.drag is not None else "#d0d0d0"))
        p.drawPolygon(
            QPolygonF(
                [
                    QPointF(x - w, y),
                    QPointF(x + w, y + w * 1.6),
                    QPointF(x + w, y + h),
                    QPointF(x - w, y + h - w * 1.6),
                ]
            )
        )
        p.end()

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        y = event.position().y()
        top, h = self.geometry_for_value()
        self.drag = y - top if top <= y <= top + h else h / 2
        self.setSliderDown(True)
        self.mouseMoveEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag is None:
            return
        _, h = self.geometry_for_value()
        self.setValue(
            round((event.position().y() - self.drag) * self.maximum() / max(1, self.height() - h))
        )

    def mouseReleaseEvent(self, event):
        if self.drag is not None:
            self.mouseMoveEvent(event)
        self.drag = None
        self.setSliderDown(False)
        self.update()

    def wheelEvent(self, event):
        delta = event.pixelDelta().y() or event.angleDelta().y() * self.singleStep() / 120
        self.residual -= delta
        move = int(self.residual)
        self.residual -= move
        before = self.value()
        self.setValue(before + move)
        event.setAccepted(self.value() != before or move == 0)


def bind(surface, x, y, h, extent, items, name, base=0, step=78):
    surface.scroll_items = set(items)
    surface.scroll_base = base
    surface.scroll_spec = surface.dh, h, extent
    bar = Scroll(surface, extent, h, name, step)
    surface.rail = surface.put(bar, x - 10, y, 20, h, "custom")

    def moved():
        surface.layout_controls()
        surface.update()

    bar.valueChanged.connect(moved)
    for item in surface.scroll_items:
        if isinstance(item, (QSlider, QComboBox)):
            item.installEventFilter(surface)
    bar.setValue(base)
    return bar


def extend(surface, spare, enabled=True):
    """Use extra height for scrollable content without stretching the artwork."""
    height, viewport, extent = surface.scroll_spec
    extra = max(0, min(int(spare), extent))
    surface.dh = height + extra
    bar = surface.rail
    x, y, w, _, kind, size = surface.anchors[bar]
    surface.anchors[bar] = (x, y, w, viewport + extra, kind, size)
    bar.setPageStep(viewport + extra)
    bar.setMaximum(extent - extra)
    bar.setVisible(enabled and extra < extent)
    return extra


def place(surface, b, x, y, w, h, sx, sy):
    bar = getattr(surface, "rail", None)
    scrolling = bar is not None and b in surface.scroll_items
    if scrolling:
        y += surface.scroll_base - bar.value()
    # Round both edges once, so neighbouring controls share the same boundary.
    left, start = round(x * sx), round(y * sy)
    right, end = round((x + w) * sx), round((y + h) * sy)
    b.setGeometry(left, start, max(1, right - left), max(1, end - start))
    if scrolling:
        _, top, _, height, *_ = surface.anchors[bar]
        clip = QRect(0, round(top * sy) - b.y(), b.width(), round((top + height) * sy) - round(top * sy))
        if clip.contains(b.rect()):
            b.clearMask()
        elif clip.intersects(b.rect()):
            b.setMask(QRegion(clip))
        else:
            b.setMask(QRegion(-2, -2, 1, 1))


def wheel_filter(surface, child, event):
    if event.type() != QEvent.Type.Wheel:
        return False
    if not hasattr(surface, "rail"):
        return False
    if isinstance(child, QComboBox) and child.view().isVisible():
        return False
    # A touchpad gesture must not change a live setting when the last
    # bit of overflow disappears during a resize.
    if surface.rail.isHidden():
        event.ignore()
        return True
    surface.rail.wheelEvent(event)
    return True
