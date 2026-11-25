"""Two-finger scroll and pinch-to-zoom.

Scroll: the centroid moves → wheel events on both axes.
  • Axis lock: once the stroke picks an axis it stays on it, unless the user
    makes a deliberate diagonal swipe (the secondary axis needs 80% of the
    dominant movement to break the lock).
  • Settle delay: no scroll during the first 100 ms, so fingers landing one
    after another for a 3-finger gesture do not emit scroll pulses.
  • Velocity acceleration: slow drags scroll at 1×, fast flicks up to ACCEL_MAX×.
  • Direction follows the system natural-scroll setting.

Pinch: change in finger spread → modifier + wheel (zoom). The decision is
re-made every frame from short decaying windows, so a slow or drifting pinch
keeps zooming instead of being locked out by its first frame.

Only the decision is filtered: what reaches the wheel is the raw finger motion,
so the tuned scroll travel never changes by accident.
"""
import math

# ── scroll tuning ──────────────────────────────────────────────────────────────
# Delay (s) before emitting the first scroll events when 2 fingers land.
# Gives fingers landing for a 3-finger gesture time to register without scrolling.
SCROLL_SETTLE_DELAY = 0.10

# Velocity (pad-fraction/s) below which acceleration is 1× and above which it
# ramps linearly up to ACCEL_MAX×.
ACCEL_START = 0.05   # below this velocity → 1× gain
ACCEL_MAX   = 1.6    # cap fast flick gain to avoid sudden scroll jumps
ACCEL_SPEED = 0.75   # velocity (pad-frac/s) that gives ACCEL_MAX gain

# How long (s) to observe the initial movement before committing to an axis lock.
LOCK_SETTLE  = 0.12   # seconds before committing to axis lock
# Ratio required to break out of single-axis mode into diagonal scroll.
# 0.80 means the secondary movement must be at least 80% of the dominant one,
# so diagonal scroll only appears on a genuinely deliberate 45° swipe.
LOCK_RELEASE = 0.80

# ── pinch tuning ───────────────────────────────────────────────────────────────
# Low-pass copy of the centroid/spread feeding ONLY the pinch/scroll decision
# (the scroll output keeps the raw deltas). 1.0 = raw samples; per-frame pad
# jitter is big enough to swamp a real 10-20px/frame motion.
SMOOTH_ALPHA = 0.45
# The pinch/scroll decision uses short decaying windows over the last few
# frames instead of a single-frame threshold: a normal pinch only changes the
# finger spread by ~0.3-0.5% of the pad per frame, so a 2%-per-frame gate
# never fired and the gesture produced nothing at all.
PINCH_WINDOW_DECAY = 0.70   # 1.0 = whole stroke, lower = snappier re-decision
PINCH_SPREAD_MIN   = 0.0025 # windowed spread flux required to call it a pinch
SCROLL_MOVE_MIN    = 0.003  # windowed centroid flux required to call it a scroll
PINCH_SCROLL_RATIO = 1.4    # spread must beat centroid movement by this much
PINCH_DETENT       = 0.020  # pad-fractions of spread per zoom step
PINCH_MAX_PER_FRAME = 3     # caps a catch-up burst after a slow start


def _centroid(finger_points):
    return ((finger_points[0][0] + finger_points[1][0]) / 2.0,
            (finger_points[0][1] + finger_points[1][1]) / 2.0)


def _spread(finger_points):
    return math.hypot(finger_points[1][0] - finger_points[0][0],
                      finger_points[1][1] - finger_points[0][1])


class Scroll:
    def __init__(self, wheel_keys, pad_x_range, pad_y_range):
        self.wheel_keys = wheel_keys
        self.pad_x_range = pad_x_range
        self.pad_y_range = pad_y_range
        self._reset_state()

    # ── public ────────────────────────────────────────────────────────────────

    def reset(self):
        self._reset_state()
        self.wheel_keys.reset()

    def frame(self, finger_points, current_time, movement_by_id=None,
              finger_ids=None, allow_zoom=True):
        """Feed a 2-finger frame. ``allow_zoom`` is False while the pair is only
        being identified as the shortcut wheel: the selector drifting near the
        centre is not a pinch and must not zoom the app."""
        if len(finger_points) != 2:
            self.reset()
            return

        centroid_x, centroid_y = _centroid(finger_points)
        finger_spread = _spread(finger_points)

        if self._previous_centroid_x is None:
            self._start_stroke(centroid_x, centroid_y, finger_spread, current_time)
            return

        frame_duration = max(current_time - self._previous_frame_time, 1e-4)
        self._previous_frame_time = current_time
        delta_x, delta_y = self._raw_delta(centroid_x, centroid_y,
                                           movement_by_id, finger_ids)
        self._previous_centroid_x, self._previous_centroid_y = centroid_x, centroid_y

        # Sanity: a jump larger than 20% of the pad is a finger lift/land
        # glitch. Reseed the filter instead of smearing it across frames.
        if (abs(delta_x) > 0.20 * self.pad_x_range
                or abs(delta_y) > 0.20 * self.pad_y_range):
            self._seed_filter(centroid_x, centroid_y, finger_spread)
            return

        filtered_delta_x, filtered_delta_y, spread_delta = self._update_filter(
            centroid_x, centroid_y, finger_spread)

        # ── 3-finger landing protection ──────────────────────────────────────
        if current_time - self._stroke_start < SCROLL_SETTLE_DELAY:
            return

        if not allow_zoom:
            # Undecided pair: keep the filters warm but emit nothing, so the
            # wheel does not scroll or zoom before it opens.
            self._accumulated_pinch = 0.0
            return

        spread_delta_fraction = spread_delta / max(self.pad_x_range,
                                                   self.pad_y_range)
        self._classify(filtered_delta_x, filtered_delta_y, spread_delta_fraction)

        # ── pinch handling ───────────────────────────────────────────────────
        self._accumulated_pinch += spread_delta_fraction
        if self._mode == "pinch":
            self._emit_pinch()
            return
        if self._mode != "scroll":
            return
        # Bleed off spread wobble so it cannot burst out as zoom later.
        self._accumulated_pinch *= 0.5
        self._emit_scroll(delta_x, delta_y, frame_duration, current_time)

    # ── internals ─────────────────────────────────────────────────────────────

    def _start_stroke(self, centroid_x, centroid_y, finger_spread, current_time):
        """First frame of a 2-finger stroke: remember where it began."""
        self._previous_centroid_x, self._previous_centroid_y = centroid_x, centroid_y
        self._seed_filter(centroid_x, centroid_y, finger_spread)
        self._stroke_start = current_time
        self._previous_frame_time = current_time
        self._accumulated_horizontal_movement = 0.0
        self._accumulated_vertical_movement = 0.0
        self._axis_lock = None
        self._mode = None
        self._accumulated_pinch = 0.0
        self._spread_window = 0.0
        self._movement_window = 0.0

    def _seed_filter(self, centroid_x, centroid_y, finger_spread):
        self._filtered_centroid_x = self._previous_filtered_x = centroid_x
        self._filtered_centroid_y = self._previous_filtered_y = centroid_y
        self._filtered_spread = self._previous_filtered_spread = finger_spread

    def _update_filter(self, centroid_x, centroid_y, finger_spread):
        """Low-pass the signals that decide pinch vs scroll; return their deltas."""
        self._filtered_centroid_x += SMOOTH_ALPHA * (centroid_x - self._filtered_centroid_x)
        self._filtered_centroid_y += SMOOTH_ALPHA * (centroid_y - self._filtered_centroid_y)
        self._filtered_spread += SMOOTH_ALPHA * (finger_spread - self._filtered_spread)
        delta_x = self._filtered_centroid_x - self._previous_filtered_x
        delta_y = self._filtered_centroid_y - self._previous_filtered_y
        spread_delta = self._filtered_spread - self._previous_filtered_spread
        self._previous_filtered_x = self._filtered_centroid_x
        self._previous_filtered_y = self._filtered_centroid_y
        self._previous_filtered_spread = self._filtered_spread
        return delta_x, delta_y, spread_delta

    def _raw_delta(self, centroid_x, centroid_y, movement_by_id, finger_ids):
        """Movement since the previous frame, untouched: this is what scrolls."""
        if movement_by_id is None or finger_ids is None:
            return (centroid_x - self._previous_centroid_x,
                    centroid_y - self._previous_centroid_y)
        per_finger = [movement_by_id.get(contact_id, (0.0, 0.0))
                      for contact_id in finger_ids]
        return (sum(delta_x for delta_x, _delta_y in per_finger) / 2.0,
                sum(delta_y for _delta_x, delta_y in per_finger) / 2.0)

    def _classify(self, delta_x, delta_y, spread_delta_fraction):
        centroid_move = math.hypot(delta_x / self.pad_x_range,
                                   delta_y / self.pad_y_range)
        # Signed, not absolute: a real pinch keeps one sign for the whole
        # gesture, while finger wobble during a scroll cancels itself out.
        self._spread_window = (self._spread_window * PINCH_WINDOW_DECAY
                               + spread_delta_fraction)
        self._movement_window = (self._movement_window * PINCH_WINDOW_DECAY
                                 + centroid_move)
        spread_flux = abs(self._spread_window)
        if (spread_flux >= PINCH_SPREAD_MIN
                and spread_flux >= PINCH_SCROLL_RATIO * self._movement_window):
            self._mode = "pinch"
        elif self._movement_window >= SCROLL_MOVE_MIN:
            # Failing the pinch ratio already means movement dominates, so
            # this is complementary: no dead zone where a stroke does nothing.
            self._mode = "scroll"

    def _emit_pinch(self):
        emitted_steps = 0
        while (abs(self._accumulated_pinch) >= PINCH_DETENT
                and emitted_steps < PINCH_MAX_PER_FRAME):
            direction = 1 if self._accumulated_pinch > 0 else -1
            self.wheel_keys.pinch(direction)
            self._accumulated_pinch -= direction * PINCH_DETENT
            emitted_steps += 1

    def _emit_scroll(self, delta_x, delta_y, frame_duration, current_time):
        horizontal_speed = abs(delta_x / self.pad_x_range) / frame_duration
        vertical_speed = abs(delta_y / self.pad_y_range) / frame_duration
        gain = self._accel(math.hypot(horizontal_speed, vertical_speed))

        horizontal_fraction = (delta_x / self.pad_x_range) * gain
        vertical_fraction = (delta_y / self.pad_y_range) * gain
        horizontal_magnitude = abs(horizontal_fraction)
        vertical_magnitude = abs(vertical_fraction)

        if current_time - self._stroke_start < SCROLL_SETTLE_DELAY + LOCK_SETTLE:
            self._accumulated_horizontal_movement += horizontal_magnitude
            self._accumulated_vertical_movement += vertical_magnitude
        else:
            self._lock_axis(horizontal_magnitude, vertical_magnitude)
            if self._axis_lock == "x":
                vertical_fraction = 0.0
            elif self._axis_lock == "y":
                horizontal_fraction = 0.0

        self.wheel_keys.scroll(vertical_fraction, horizontal_fraction)

    def _lock_axis(self, horizontal_magnitude, vertical_magnitude):
        if self._axis_lock is None:
            if (self._accumulated_horizontal_movement == 0
                    and self._accumulated_vertical_movement == 0):
                self._axis_lock = ("y" if vertical_magnitude >= horizontal_magnitude
                                   else "x")
            else:
                self._axis_lock = ("y" if self._accumulated_vertical_movement
                                   >= self._accumulated_horizontal_movement else "x")

        if (self._axis_lock in ("x", "y")
                and horizontal_magnitude > 0 and vertical_magnitude > 0):
            secondary = min(horizontal_magnitude, vertical_magnitude)
            dominant = max(horizontal_magnitude, vertical_magnitude)
            if secondary / dominant >= LOCK_RELEASE:
                self._axis_lock = "free"

    def _reset_state(self):
        self._previous_centroid_x = self._previous_centroid_y = None
        self._stroke_start = 0.0
        self._accumulated_horizontal_movement = 0.0
        self._accumulated_vertical_movement = 0.0
        self._axis_lock = None
        self._mode = None
        self._accumulated_pinch = 0.0
        self._spread_window = 0.0
        self._movement_window = 0.0
        self._previous_frame_time = 0.0

    @staticmethod
    def _accel(speed):
        if speed <= ACCEL_START:
            return 1.0
        acceleration_fraction = min(
            1.0,
            (speed - ACCEL_START) / max(ACCEL_SPEED - ACCEL_START, 1e-6),
        )
        return 1.0 + acceleration_fraction * (ACCEL_MAX - 1.0)
