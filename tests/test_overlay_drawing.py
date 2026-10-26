"""The guide must not tint the canvas underneath the mapped area."""
from pathlib import Path
import sys
import unittest

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tt.ui.overlay_drawing import draw_area_border, draw_minimap


class TransparentAreaGuide(unittest.TestCase):
    def test_only_the_outline_changes_pixels(self):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 100, 100)
        draw_area_border(cairo.Context(surface),
                         {"x0": .1, "y0": .1, "x1": .9, "y1": .9}, 100, 100)
        surface.flush()
        pixels = memoryview(surface.get_data()).cast("B")
        pixel = lambda x, y: bytes(pixels[y * surface.get_stride() + x * 4:
                                           y * surface.get_stride() + x * 4 + 4])
        self.assertEqual(pixel(50, 50), b"\0\0\0\0")
        self.assertEqual(pixel(0, 0), b"\0\0\0\0")
        self.assertNotEqual(pixel(11, 50), b"\0\0\0\0")

    def test_minimap_draws_each_active_contact(self):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 800, 600)
        context = cairo.Context(surface)
        draw_minimap(context,
                     {"x0": 0, "y0": 0, "x1": 1, "y1": 1},
                     [[.2, .2], [.8, .8]], 800, 600)
        surface.flush()
        pixels = memoryview(surface.get_data()).cast("B")
        stride = surface.get_stride()

        def pixel(x, y):
            return bytes(pixels[y * stride + x * 4:y * stride + x * 4 + 4])

        # The two mapped locations must both receive opaque white contact dots.
        for point in ((635, 470), (741, 550)):
            blue, green, red, alpha = pixel(*point)
            self.assertGreaterEqual(min(red, green, blue), 240)
            self.assertEqual(alpha, 255)


if __name__ == "__main__":
    unittest.main()
