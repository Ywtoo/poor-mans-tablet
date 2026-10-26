"""Draw the transparent area outline and minimap. No GTK window state here."""
import math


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
        drawing_context.set_source_rgba(1, 1, 1, 0.95)
        drawing_context.arc(
            minimap_left + live_position[0] * minimap_width,
            minimap_top + live_position[1] * minimap_height,
            8,
            0,
            2 * math.pi,
        )
        drawing_context.set_source_rgba(0.02, 0.04, 0.08, 0.9)
        drawing_context.fill_preserve()
        drawing_context.set_source_rgba(1, 1, 1, 0.98)
        drawing_context.set_line_width(2)
        drawing_context.arc(
            minimap_left + live_position[0] * minimap_width,
            minimap_top + live_position[1] * minimap_height,
            5,
            0,
            2 * math.pi,
        )
        drawing_context.fill()
