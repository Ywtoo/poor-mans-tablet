"""The guide must not tint the canvas underneath the mapped area."""
from pathlib import Path
import sys
import unittest

import cairo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tt.ui.overlay_drawing import (draw_area_border, draw_minimap,
                                  draw_shortcut_wheel)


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



class ShortcutWheelGuide(unittest.TestCase):
    wheel = {"x": 400.0, "y": 300.0, "radius": 150.0, "hole": 0.375,
             "selected": 0,
             "slots": [{"label": "Desfazer", "shortcut": "Ctrl+Z"},
                       {"label": "", "shortcut": ""}]}

    def pixels(self, width=800, height=600):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        context = cairo.Context(surface)
        drawn = draw_shortcut_wheel(context, self.wheel, width, height)
        surface.flush()
        data = memoryview(surface.get_data()).cast("B")
        stride = surface.get_stride()

        def alpha(x, y):
            return data[y * stride + x * 4 + 3]

        return drawn, alpha

    def test_no_wheel_state_draws_nothing(self):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 800, 600)
        self.assertFalse(draw_shortcut_wheel(cairo.Context(surface), None, 800, 600))

    def test_the_hole_size_comes_from_the_state(self):
        """The hole is where lifting cancels, so the gesture owns its size."""
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 800, 600)
        context = cairo.Context(surface)
        wheel = dict(self.wheel, hole=1.0)
        self.assertTrue(draw_shortcut_wheel(context, wheel, 800, 600))
        surface.flush()
        data = memoryview(surface.get_data()).cast("B")
        stride = surface.get_stride()

        def color(x, y):
            return tuple(data[y * stride + x * 4:y * stride + x * 4 + 3])

        # A full-radius hole covers the sectors right up to the ring edge.
        self.assertEqual(color(400, 300), color(400, 158))

    def test_the_selected_sector_stands_out_from_an_empty_one(self):
        drawn, alpha = self.pixels()
        self.assertTrue(drawn)
        self.assertGreater(alpha(400, 200), alpha(300, 300))
        self.assertGreater(alpha(300, 300), 0)

    def test_the_ring_leaves_the_rest_of_the_screen_untouched(self):
        _drawn, alpha = self.pixels()
        self.assertEqual(alpha(40, 40), 0)
        self.assertEqual(alpha(760, 560), 0)


if __name__ == "__main__":
    unittest.main()
