"""Draw the transparent area outline, minimap and shortcut wheel. No GTK
window state here."""
import math

# cairo's enum values, kept as numbers so this module needs no pycairo import.
FONT_SLANT_NORMAL = 0
FONT_WEIGHT_BOLD = 1

# Wheel palette; the alphas match the guide's translucent style.
WHEEL_SELECTED = (0.11, 0.44, 0.80, 0.90)
WHEEL_ACTIVE = (0.05, 0.10, 0.18, 0.78)
WHEEL_EMPTY = (0.05, 0.10, 0.18, 0.30)
WHEEL_HOLE = (0.03, 0.06, 0.11, 0.85)
WHEEL_EDGE = (1, 1, 1, 0.20)


def rounded_rect(drawing_context, position_x, position_y, width, height, corner_radius):
    drawing_context.new_sub_path()
    drawing_context.arc(
        position_x + width - corner_radius,
        position_y + corner_radius,
        corner_radius,
        -math.pi / 2,
        0,
    )
    drawing_context.arc(
        position_x + width - corner_radius,
        position_y + height - corner_radius,
        corner_radius,
        0,
        math.pi / 2,
    )
    drawing_context.arc(
        position_x + corner_radius,
        position_y + height - corner_radius,
        corner_radius,
        math.pi / 2,
        math.pi,
    )
    drawing_context.arc(
        position_x + corner_radius,
        position_y + corner_radius,
        corner_radius,
        math.pi,
        3 * math.pi / 2,
    )
    drawing_context.close_path()


def draw_area_border(drawing_context, screen_area, screen_width, screen_height):
    # discreet outline of the mapped area (a guide, not a distraction)
    area_left, area_top, area_right, area_bottom = (
        screen_area["x0"] * screen_width, screen_area["y0"] * screen_height,
        screen_area["x1"] * screen_width, screen_area["y1"] * screen_height)
    drawing_context.set_line_width(2)
    drawing_context.set_source_rgba(0, 0.9, 0.9, 0.45)
    drawing_context.rectangle(
        area_left + 1,
        area_top + 1,
        area_right - area_left - 2,
        area_bottom - area_top - 2,
    )
    drawing_context.stroke()


def draw_minimap(drawing_context, screen_area, live_positions, screen_width, screen_height):
    minimap_width = min(280.0, screen_width * 0.22)
    minimap_height = minimap_width * (screen_height / screen_width if screen_width else 0.6)
    minimap_left, minimap_top = (
        screen_width - minimap_width - 24, screen_height - minimap_height - 24)
    drawing_context.set_source_rgba(0.05, 0.05, 0.08, 0.35)
    rounded_rect(drawing_context, minimap_left, minimap_top, minimap_width, minimap_height, 12)
    drawing_context.fill()
    drawing_context.set_line_width(1.5)
    drawing_context.set_source_rgba(1, 1, 1, 0.35)
    rounded_rect(drawing_context, minimap_left, minimap_top, minimap_width, minimap_height, 12)
    drawing_context.stroke()

    area_left = minimap_left + screen_area["x0"] * minimap_width
    area_top = minimap_top + screen_area["y0"] * minimap_height
    area_width = (screen_area["x1"] - screen_area["x0"]) * minimap_width
    area_height = (screen_area["y1"] - screen_area["y0"]) * minimap_height
    drawing_context.set_source_rgba(0, 0.9, 0.9, 0.18)
    drawing_context.rectangle(area_left, area_top, area_width, area_height)
    drawing_context.fill()
    drawing_context.set_line_width(2)
    drawing_context.set_source_rgba(1, 0.8, 0, 0.9)
    drawing_context.rectangle(area_left, area_top, area_width, area_height)
    drawing_context.stroke()
    if live_positions and len(live_positions) == 2 and isinstance(live_positions[0], (int, float)):
        # Accept the single-point format written by older tablet sessions.
        live_positions = [live_positions]
    for live_position in live_positions or ():
        dot_x = minimap_left + live_position[0] * minimap_width
        dot_y = minimap_top + live_position[1] * minimap_height
        drawing_context.set_source_rgba(1, 1, 1, 0.95)
        drawing_context.arc(dot_x, dot_y, 8, 0, 2 * math.pi)
        drawing_context.set_source_rgba(0.02, 0.04, 0.08, 0.9)
        drawing_context.fill_preserve()
        drawing_context.set_source_rgba(1, 1, 1, 0.98)
        drawing_context.set_line_width(2)
        drawing_context.arc(
            dot_x,
            dot_y,
            5,
            0,
            2 * math.pi,
        )
        drawing_context.fill()


def _fit_text(drawing_context, text, max_width):
    """Shorten a label with an ellipsis so it stays inside its sector."""
    if drawing_context.text_extents(text).width <= max_width:
        return text
    for length in range(len(text) - 1, 0, -1):
        candidate = text[:length].rstrip() + "…"
        if drawing_context.text_extents(candidate).width <= max_width:
            return candidate
    return ""


def _draw_sector(drawing_context, center_x, center_y, radius,
                 start, sector_size, color):
    drawing_context.new_path()
    drawing_context.move_to(center_x, center_y)
    drawing_context.arc(center_x, center_y, radius, start, start + sector_size)
    drawing_context.close_path()
    drawing_context.set_source_rgba(*color)
    drawing_context.fill_preserve()
    drawing_context.set_source_rgba(*WHEEL_EDGE)
    drawing_context.set_line_width(1.5)
    drawing_context.stroke()


def _draw_slot_label(drawing_context, slot, index, selected, center_x, center_y,
                     radius, center_hole, sector_size, base_font):
    label = slot.get("label") or slot.get("shortcut") or ""
    if not label:
        return
    middle = -math.pi / 2 + (index + 0.5) * sector_size
    text_radius = radius * (1 + center_hole) / 2
    label_x = center_x + math.cos(middle) * text_radius
    label_y = center_y + math.sin(middle) * text_radius
    # A single slot is a full circle: cap the angle so the chord is the
    # diameter instead of zero.
    max_width = 2 * radius * math.sin(min(sector_size, math.pi) / 2) * 0.66
    drawing_context.set_source_rgba(1, 1, 1, 1 if index == selected else 0.85)
    drawing_context.select_font_face("Sans", FONT_SLANT_NORMAL, FONT_WEIGHT_BOLD)
    drawing_context.set_font_size(base_font)
    label = _fit_text(drawing_context, label, max_width)
    extents = drawing_context.text_extents(label)
    drawing_context.move_to(label_x - extents.width / 2,
                            label_y - extents.height / 2)
    drawing_context.show_text(label)
    shortcut = slot.get("shortcut") or ""
    if not slot.get("label") or not shortcut:
        return
    drawing_context.set_font_size(base_font * 0.68)
    drawing_context.set_source_rgba(0.75, 0.86, 1.0, 0.9)
    shortcut = _fit_text(drawing_context, shortcut, max_width)
    shortcut_extents = drawing_context.text_extents(shortcut)
    drawing_context.move_to(label_x - shortcut_extents.width / 2,
                            label_y + extents.height)
    drawing_context.show_text(shortcut)


def draw_shortcut_wheel(drawing_context, wheel, screen_width, screen_height):
    """Draw the radial shortcut menu the tablet session publishes.

    A slot keeps its sector, so the index the gesture picked is the index
    highlighted here; an empty slot is a gap in the ring rather than a shift.
    """
    slots = wheel.get("slots") if wheel else None
    if not slots:
        return False
    center_x, center_y = wheel["x"], wheel["y"]
    radius = max(24.0, wheel["radius"])
    # The tablet sends the hole as a fraction of the radius, so the ring matches
    # the gesture's dead zone instead of a pixel constant kept here.
    center_hole = wheel.get("hole", 0.0)
    sector_size = 2 * math.pi / len(slots)
    selected = wheel.get("selected")
    # No fixed item count: the labels shrink as the sectors get narrower, and
    # the radius comes from the screen, never from a pixel constant here.
    base_font = max(8.0, min(screen_width, screen_height) * 0.014
                    * min(1.0, 8.0 / len(slots)))
    drawing_context.save()
    for index, slot in enumerate(slots):
        color = (WHEEL_SELECTED if index == selected
                 else WHEEL_ACTIVE if slot.get("shortcut") else WHEEL_EMPTY)
        _draw_sector(drawing_context, center_x, center_y, radius,
                     -math.pi / 2 + index * sector_size, sector_size, color)
    drawing_context.set_source_rgba(*WHEEL_HOLE)
    drawing_context.arc(center_x, center_y, radius * center_hole, 0, 2 * math.pi)
    drawing_context.fill()
    for index, slot in enumerate(slots):
        _draw_slot_label(drawing_context, slot, index, selected, center_x,
                         center_y, radius, center_hole, sector_size, base_font)
    drawing_context.restore()
    return True
