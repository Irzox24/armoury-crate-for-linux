"""Verify the Creator preview without opening an ASUS controller."""

import os
from pathlib import Path
from unittest import TestCase

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication

from board20 import KEYBOARD, draw_keyboard


class KeyboardPreview(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.ref = QPixmap(str(Path(__file__).resolve().parents[1] / "src/assets/windows/studio.png"))

    def render(self, rgb):
        image = self.ref.copy(KEYBOARD).toImage()
        painter = QPainter(image)
        painter.translate(-KEYBOARD.topLeft())
        try:
            draw_keyboard(painter, self.ref, QColor(rgb))
        finally:
            painter.end()
        return image

    def test_one_zone_exact_glyphs_and_tinted_keycaps(self):
        for rgb in ("#ff00ff", "#004bfe", "#00e769"):
            image = self.render(rgb)
            self.assertEqual(image.pixelColor(85, 6).name(), rgb)
            self.assertEqual(image.pixelColor(52, 119).name(), rgb)
        image = self.render("#ff00ff")
        self.assertEqual(image.pixelColor(1, 124).name(), "#730f73")
        self.assertEqual(image.pixelColor(39, 6).name(), "#791579")

    def test_unlit_uses_original_art(self):
        self.assertEqual(self.render("#000000"), self.ref.copy(KEYBOARD).toImage())
