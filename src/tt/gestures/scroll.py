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
import time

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

    def frame(self, pts, now):
        if len(pts) != 2:
            self.reset()
            return

        rx = (pts[0][0] + pts[1][0]) / 2.0
        ry = (pts[0][1] + pts[1][1]) / 2.0
        rs = math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])

        if self._prev_cx is None:
            # First frame of this 2-finger stroke — record start time and position
            self._prev_cx, self._prev_cy = rx, ry
            self._fx, self._fy, self._fs = rx, ry, rs
            self._pf_x, self._pf_y, self._pf_s = rx, ry, rs
            self._stroke_start = now
            self._accum_dx = self._accum_dy = 0.0
            self._axis_lock = None          # 'x', 'y', or 'free'
            self._mode = None               # 'scroll' or 'pinch'
            self._pinch_accum = 0.0
            self._spread_win = self._move_win = 0.0
            self._prev_t = now
            return

        dt = max(now - self._prev_t, 1e-4)
        self._prev_t = now

        # Raw deltas drive the scroll output, untouched.
        dcx = rx - self._prev_cx
        dcy = ry - self._prev_cy
        self._prev_cx, self._prev_cy = rx, ry

        # Sanity: a raw jump larger than 20% of the pad is a finger lift/land
        # glitch. Reseed the filter instead of smearing it across frames.
        if abs(dcx) > 0.20 * self.pad_x_range or \
           abs(dcy) > 0.20 * self.pad_y_range:
            self._fx, self._fy, self._fs = rx, ry, rs
            self._pf_x, self._pf_y, self._pf_s = rx, ry, rs
            return

        # A low-pass copy feeds only the pinch/scroll decision: per-frame pad
        # jitter at 80 Hz is big enough to drown a real 10-20px/frame spread.
        self._fx += SMOOTH_ALPHA * (rx - self._fx)
        self._fy += SMOOTH_ALPHA * (ry - self._fy)
        self._fs += SMOOTH_ALPHA * (rs - self._fs)
        fds = self._fs - self._pf_s
        move_x = self._fx - self._pf_x
        move_y = self._fy - self._pf_y
        self._pf_x, self._pf_y, self._pf_s = self._fx, self._fy, self._fs

        # ── 3-finger landing protection ──────────────────────────────────────
        # Do not emit any scroll during the first 100ms. If a 3rd finger is landing
        # to activate/deactivate the tablet, it will hit n==3 and call reset()
        # before any scroll ever happens.
        if now - self._stroke_start < SCROLL_SETTLE_DELAY:
            return

        # ── mode classification ──────────────────────────────────────────────
        centroid_move = math.hypot(move_x / self.pad_x_range,
                                   move_y / self.pad_y_range)
        # Signed, not absolute: a real pinch keeps one sign for the whole
        # gesture, while finger wobble during a scroll cancels itself out.
        ds_frac = fds / max(self.pad_x_range, self.pad_y_range)
        self._spread_win = self._spread_win * PINCH_WINDOW_DECAY + ds_frac
        self._move_win   = self._move_win * PINCH_WINDOW_DECAY + centroid_move
        spread_flux      = abs(self._spread_win)

        if (spread_flux >= PINCH_SPREAD_MIN
                and spread_flux >= PINCH_SCROLL_RATIO * self._move_win):
            self._mode = "pinch"
        elif self._move_win >= SCROLL_MOVE_MIN:
            # Failing the pinch ratio already means movement dominates, so
            # this is complementary: no dead zone where a stroke does nothing.
            self._mode = "scroll"

        # ── pinch handling ───────────────────────────────────────────────────
        self._pinch_accum += ds_frac
        if self._mode == "pinch":
            fired = 0
            while (abs(self._pinch_accum) >= PINCH_DETENT
                    and fired < PINCH_MAX_PER_FRAME):
                step = 1 if self._pinch_accum > 0 else -1
                self.wheel_keys.pinch(step)
                self._pinch_accum -= step * PINCH_DETENT
                fired += 1
            return
        if self._mode == "scroll":
            # Bleed off spread wobble so it cannot burst out as zoom later.
            self._pinch_accum *= 0.5
        if self._mode != "scroll":
            return

        vx = abs(dcx / self.pad_x_range) / dt
        vy = abs(dcy / self.pad_y_range) / dt
        v  = math.hypot(vx, vy)
        gain = self._accel(v)

        dx_frac = (dcx / self.pad_x_range) * gain
        dy_frac = (dcy / self.pad_y_range) * gain

        # ── strict axis lock ─────────────────────────────────────────────────
        elapsed = now - self._stroke_start
        adx, ady = abs(dx_frac), abs(dy_frac)

        if elapsed < (SCROLL_SETTLE_DELAY + LOCK_SETTLE):
            self._accum_dx += adx
            self._accum_dy += ady
        else:
            if self._axis_lock is None:
                # Decide which axis dominates
                if self._accum_dx == 0 and self._accum_dy == 0:
                    self._axis_lock = "y" if ady >= adx else "x"
                else:
                    self._axis_lock = "y" if self._accum_dy >= self._accum_dx else "x"

            # Check if user is deliberately moving diagonally (needs ≥50% on minority axis)
            if self._axis_lock in ("x", "y") and adx > 0 and ady > 0:
                minority = min(adx, ady)
                majority = max(adx, ady)
                if majority > 0 and (minority / majority) >= LOCK_RELEASE:
                    self._axis_lock = "free"

            if self._axis_lock == "x":
                dy_frac = 0.0
            elif self._axis_lock == "y":
                dx_frac = 0.0

        self.wheel_keys.scroll(dy_frac, dx_frac)

    # ── internals ─────────────────────────────────────────────────────────────

    def _reset_state(self):
        self._prev_cx = self._prev_cy = None
        self._stroke_start = 0.0
        self._accum_dx = self._accum_dy = 0.0
        self._axis_lock = None
        self._mode = None
        self._pinch_accum = 0.0
        self._spread_win = self._move_win = 0.0
        self._prev_t = 0.0

    @staticmethod
    def _accel(v):
        if v <= ACCEL_START:
            return 1.0
        t = min(1.0, (v - ACCEL_START) / max(ACCEL_SPEED - ACCEL_START, 1e-6))
        return 1.0 + t * (ACCEL_MAX - 1.0)
