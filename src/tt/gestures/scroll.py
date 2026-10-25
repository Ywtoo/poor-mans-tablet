"""Two-finger scroll and pinch-to-zoom.

Scroll: centroid movement → wheel events on both axes.
  • Stricter Axis Lock: Once an axis (vertical or horizontal) is locked, it stays
    strictly on that axis unless the user makes a very deliberate diagonal swipe
    (LOCK_RELEASE = 0.80, requiring the secondary axis to have ≥80% of the movement).
  • Two-finger settle delay: When 2 fingers touch the pad, we wait 100ms before
    emitting any scroll. This prevents 3-finger gestures (power toggle / undo)
    from triggering accidental scroll pulses as the fingers land sequentially.
  • Velocity-based acceleration: slow drags scroll at 1× and fast flicks ramp
    up to ACCEL_MAX× so a quick swipe still moves the page a lot.
  • Direction honors the system natural-scroll setting (read from kcminputrc).

Pinch: change in finger spread → Ctrl+REL_WHEEL (zoom). Decided per frame from
short windows, and re-decided continuously, so a slow or drifting pinch still
zooms instead of being locked out by its first frame.
"""
import math

# ── scroll tuning ──────────────────────────────────────────────────────────────
# Delay (s) before emitting the first scroll events when 2 fingers land.
# Gives fingers landing for a 3-finger gesture time to register without scrolling.
SCROLL_SETTLE_DELAY = 0.10

# Velocity (pad-fraction/s) below which acceleration is 1× and above which it
# ramps linearly up to ACCEL_MAX×.
ACCEL_START = 0.05   # below this velocity → 1× gain
ACCEL_MAX   = 3.5    # gain at full-speed flick
ACCEL_SPEED = 0.55   # velocity (pad-frac/s) that gives ACCEL_MAX gain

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
# (the old threshold) never fired and the gesture produced nothing at all.
PINCH_WINDOW_DECAY = 0.70   # 1.0 = whole stroke, lower = snappier re-decision
PINCH_SPREAD_MIN   = 0.0025 # windowed spread flux required to call it a pinch
SCROLL_MOVE_MIN    = 0.003  # windowed centroid flux required to call it a scroll
PINCH_SCROLL_RATIO = 1.4    # spread must beat centroid movement by this much
PINCH_DETENT       = 0.020  # pad-fractions of spread per zoom step
PINCH_MAX_PER_FRAME = 3     # caps a catch-up burst after a slow start


class Scroll:
    def __init__(self, wheel_keys, pad_x_range, pad_y_range):
        self.wheel_keys   = wheel_keys
        self.pad_x_range  = pad_x_range
        self.pad_y_range  = pad_y_range
        self._reset_state()

    # ── public ────────────────────────────────────────────────────────────────

    def reset(self):
        self._reset_state()
        self.wheel_keys.reset()

    def frame(self, finger_points, current_time, movement_by_id=None, finger_ids=None):
        if len(finger_points) != 2:
            self.reset()
            return

        centroid_x = (finger_points[0][0] + finger_points[1][0]) / 2.0
        centroid_y = (finger_points[0][1] + finger_points[1][1]) / 2.0
        finger_spread = math.hypot(
            finger_points[1][0] - finger_points[0][0],
            finger_points[1][1] - finger_points[0][1],
        )

        if self._previous_centroid_x is None:
            # First frame of this 2-finger stroke — record start time and position
            self._previous_centroid_x, self._previous_centroid_y = centroid_x, centroid_y
            (self._filtered_centroid_x, self._filtered_centroid_y,
             self._filtered_spread) = centroid_x, centroid_y, finger_spread
            (self._previous_filtered_x, self._previous_filtered_y,
             self._previous_filtered_spread) = centroid_x, centroid_y, finger_spread
            self._stroke_start = current_time
            self._accumulated_horizontal_movement = self._accumulated_vertical_movement = 0.0
            self._axis_lock = None          # 'x', 'y', or 'free'
            self._mode = None               # 'scroll' or 'pinch'
            self._accumulated_pinch = 0.0
            self._spread_window = self._movement_window = 0.0
            self._previous_frame_time = current_time
            return

        frame_duration = max(current_time - self._previous_frame_time, 1e-4)
        self._previous_frame_time = current_time

        # Raw deltas drive the scroll output, untouched.
        if movement_by_id is not None and finger_ids is not None:
            per_finger_delta = [movement_by_id.get(contact_id, (0.0, 0.0))
                                for contact_id in finger_ids]
            centroid_delta_x = sum(delta[0] for delta in per_finger_delta) / 2.0
            centroid_delta_y = sum(delta[1] for delta in per_finger_delta) / 2.0
        else:
            centroid_delta_x = centroid_x - self._previous_centroid_x
            centroid_delta_y = centroid_y - self._previous_centroid_y
        self._previous_centroid_x, self._previous_centroid_y = centroid_x, centroid_y

        # Sanity: a raw jump larger than 20% of the pad is a finger lift/land
        # glitch. Reseed the filter instead of smearing it across frames.
        if abs(centroid_delta_x) > 0.20 * self.pad_x_range or \
           abs(centroid_delta_y) > 0.20 * self.pad_y_range:
            (self._filtered_centroid_x, self._filtered_centroid_y,
             self._filtered_spread) = centroid_x, centroid_y, finger_spread
            (self._previous_filtered_x, self._previous_filtered_y,
             self._previous_filtered_spread) = centroid_x, centroid_y, finger_spread
            return

        # A low-pass copy feeds only the pinch/scroll decision: per-frame pad
        # jitter at 80 Hz is big enough to drown a real 10-20px/frame spread.
        self._filtered_centroid_x += SMOOTH_ALPHA * (centroid_x - self._filtered_centroid_x)
        self._filtered_centroid_y += SMOOTH_ALPHA * (centroid_y - self._filtered_centroid_y)
        self._filtered_spread += SMOOTH_ALPHA * (finger_spread - self._filtered_spread)
        filtered_spread_delta = self._filtered_spread - self._previous_filtered_spread
        filtered_delta_x = self._filtered_centroid_x - self._previous_filtered_x
        filtered_delta_y = self._filtered_centroid_y - self._previous_filtered_y
        (self._previous_filtered_x, self._previous_filtered_y,
         self._previous_filtered_spread) = (
            self._filtered_centroid_x, self._filtered_centroid_y, self._filtered_spread)

        # ── 3-finger landing protection ──────────────────────────────────────
        # Do not emit any scroll during the first 100ms. If a 3rd finger is landing
        # to activate/deactivate the tablet, three fingers will call reset()
        # before any scroll ever happens.
        if current_time - self._stroke_start < SCROLL_SETTLE_DELAY:
            return

        # ── mode classification ──────────────────────────────────────────────
        centroid_move = math.hypot(filtered_delta_x / self.pad_x_range,
                                   filtered_delta_y / self.pad_y_range)
        # Signed, not absolute: a real pinch keeps one sign for the whole
        # gesture, while finger wobble during a scroll cancels itself out.
        spread_delta_fraction = filtered_spread_delta / max(self.pad_x_range, self.pad_y_range)
        self._spread_window = self._spread_window * PINCH_WINDOW_DECAY + spread_delta_fraction
        self._movement_window   = self._movement_window * PINCH_WINDOW_DECAY + centroid_move
        spread_flux      = abs(self._spread_window)

        if (spread_flux >= PINCH_SPREAD_MIN
                and spread_flux >= PINCH_SCROLL_RATIO * self._movement_window):
            self._mode = "pinch"
        elif self._movement_window >= SCROLL_MOVE_MIN:
            # Failing the pinch ratio already means movement dominates, so
            # this is complementary: no dead zone where a stroke does nothing.
            self._mode = "scroll"

        # ── pinch handling ───────────────────────────────────────────────────
        self._accumulated_pinch += spread_delta_fraction
        if self._mode == "pinch":
            emitted_steps = 0
            while (abs(self._accumulated_pinch) >= PINCH_DETENT
                    and emitted_steps < PINCH_MAX_PER_FRAME):
                pinch_direction = 1 if self._accumulated_pinch > 0 else -1
                self.wheel_keys.pinch(pinch_direction)
                self._accumulated_pinch -= pinch_direction * PINCH_DETENT
                emitted_steps += 1
            return
        if self._mode == "scroll":
            # Bleed off spread wobble so it cannot burst out as zoom later.
            self._accumulated_pinch *= 0.5
        if self._mode != "scroll":
            return

        horizontal_speed = abs(centroid_delta_x / self.pad_x_range) / frame_duration
        vertical_speed = abs(centroid_delta_y / self.pad_y_range) / frame_duration
        speed  = math.hypot(horizontal_speed, vertical_speed)
        acceleration_gain = self._accel(speed)

        horizontal_scroll_fraction = (centroid_delta_x / self.pad_x_range) * acceleration_gain
        vertical_scroll_fraction = (centroid_delta_y / self.pad_y_range) * acceleration_gain

        # ── strict axis lock ─────────────────────────────────────────────────
        elapsed = current_time - self._stroke_start
        horizontal_magnitude, vertical_magnitude = (
            abs(horizontal_scroll_fraction), abs(vertical_scroll_fraction))

        if elapsed < (SCROLL_SETTLE_DELAY + LOCK_SETTLE):
            self._accumulated_horizontal_movement += horizontal_magnitude
            self._accumulated_vertical_movement += vertical_magnitude
        else:
            if self._axis_lock is None:
                # Decide which axis dominates
                if (self._accumulated_horizontal_movement == 0
                        and self._accumulated_vertical_movement == 0):
                    self._axis_lock = "y" if vertical_magnitude >= horizontal_magnitude else "x"
                else:
                    self._axis_lock = (
                        "y" if self._accumulated_vertical_movement
                        >= self._accumulated_horizontal_movement else "x")

            # Check whether the secondary axis reaches LOCK_RELEASE of the dominant one.
            if (self._axis_lock in ("x", "y")
                    and horizontal_magnitude > 0 and vertical_magnitude > 0):
                secondary_movement = min(horizontal_magnitude, vertical_magnitude)
                dominant_movement = max(horizontal_magnitude, vertical_magnitude)
                if (dominant_movement > 0
                        and (secondary_movement / dominant_movement) >= LOCK_RELEASE):
                    self._axis_lock = "free"

            if self._axis_lock == "x":
                vertical_scroll_fraction = 0.0
            elif self._axis_lock == "y":
                horizontal_scroll_fraction = 0.0

        self.wheel_keys.scroll(vertical_scroll_fraction, horizontal_scroll_fraction)

    # ── internals ─────────────────────────────────────────────────────────────

    def _reset_state(self):
        self._previous_centroid_x = self._previous_centroid_y = None
        self._stroke_start = 0.0
        self._accumulated_horizontal_movement = self._accumulated_vertical_movement = 0.0
        self._axis_lock = None
        self._mode = None
        self._accumulated_pinch = 0.0
        self._spread_window = self._movement_window = 0.0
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
