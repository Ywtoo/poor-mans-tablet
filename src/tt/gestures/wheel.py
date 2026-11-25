"""Radial shortcut wheel: one finger parked in a pad corner, the other in the
middle of the pad.

One finger alone belongs to drawing and two fingers moving together belong to
scroll/zoom, so the wheel needs the two-finger shape with a very specific
meaning: a contact that stays still inside a corner (the anchor) and a second
contact resting near the pad centre (the selector). The anchor is re-checked on
every frame — if it drifts, leaves the corner or is replaced by another
contact, the episode is dropped and the frame goes back to scroll/zoom.

The gesture is decided at the start and never changes mid-episode: while the
pair is only being watched the wheel owns no frame, but scroll/zoom are told to
stay quiet, because a selector wandering near the centre would otherwise read
as a pinch and zoom the app. A pair that fails the check (moving anchor,
selector far from the centre) is refused until every finger lifts.

Once the anchor has held still long enough the wheel opens and the selector
chooses a sector; lifting the selector sends that sector's shortcut — keys
only, the wheel never scrolls and never moves the pointer. Lifting the anchor
first cancels without sending anything.
"""
import math

# Same corner zones as the area gestures: a pad corner is a corner.
CORNER_X_ZONE = 0.22
CORNER_Y_ZONE = 0.28
HOLD_TIME = 0.2        # seconds the anchor must wait still before it opens
STILL_EPSILON = 0.06   # pad fraction the anchor may drift and stay an anchor
OPEN_RADIUS = 0.32     # pad fraction from the centre a selector may open from
DEAD_ZONE = 0.12       # pad fraction: no sector is selected inside this
SCREEN_RADIUS = 0.18   # wheel radius on screen, fraction of the short side
TOP_ANGLE = -math.pi / 2
# The guide's central hole is where lifting cancels: the dead zone measured
# against the radius the wheel opens from, so drawing and gesture agree.
HOLE_FRACTION = DEAD_ZONE / OPEN_RADIUS

# WATCHING is the identification window (it owns nothing), OPEN owns the frame
# until the fingers lift, and REJECTED means this pair is scroll/zoom until all
# fingers go.
IDLE, WATCHING, OPEN, DRAINING, REJECTED = (
    "idle", "watching", "open", "draining", "rejected")


class ShortcutWheel:
    """The radial menu itself: the anchor/selector pair, the sector it selects
    and the key press on lift."""

    def __init__(self, slots, press, x_axis, y_axis):
        self.slots = [{"label": str(slot.get("label") or ""),
                       "shortcut": str(slot.get("shortcut") or "")}
                      for slot in slots]
        self.press = press  # callback(shortcut); never scrolls
        self.x_min, self.x_max = x_axis.min, x_axis.max
        self.y_min, self.y_max = y_axis.min, y_axis.max
        self.pad_x_range = max(1, x_axis.max - x_axis.min)
        self.pad_y_range = max(1, y_axis.max - y_axis.min)
        self.center_x = (self.x_min + self.x_max) / 2.0
        self.center_y = (self.y_min + self.y_max) / 2.0
        self.state = IDLE
        self.anchor_id = None
        self.selector_id = None
        self.anchor_position = None
        self.anchor_since = 0.0
        self.selected = None

    @property
    def enabled(self):
        return any(slot["shortcut"] for slot in self.slots)

    @property
    def is_open(self):
        return self.state == OPEN

    @property
    def identifying(self):
        """The pair is still being checked: it is neither scroll nor zoom yet."""
        return self.state == WATCHING

    def reset(self):
        self.state = IDLE
        self._forget_pair()

    def _forget_pair(self, keep_anchor=False):
        """Drop the anchor/selector bookkeeping for the current episode."""
        if not keep_anchor:
            self.anchor_id = None
        self.selector_id = None
        self.anchor_position = None
        self.anchor_since = 0.0
        self.selected = None

    # -- geometry -----------------------------------------------------------
    def _in_corner(self, pad_x, pad_y):
        corner_x = min(abs(pad_x - self.x_min), abs(pad_x - self.x_max))
        corner_y = min(abs(pad_y - self.y_min), abs(pad_y - self.y_max))
        return (corner_x <= CORNER_X_ZONE * self.pad_x_range
                and corner_y <= CORNER_Y_ZONE * self.pad_y_range)

    def _fraction(self, delta_x, delta_y):
        """A distance as a fraction of the pad, normalised per axis, so every
        threshold works the same on pads of any size and aspect ratio."""
        return math.hypot(delta_x / self.pad_x_range,
                          delta_y / self.pad_y_range)

    def _radius(self, pad_x, pad_y):
        return self._fraction(pad_x - self.center_x, pad_y - self.center_y)

    def _sector(self, pad_x, pad_y):
        sector_size = 2 * math.pi / len(self.slots)
        angle = math.atan2((pad_y - self.center_y) / self.pad_y_range,
                           (pad_x - self.center_x) / self.pad_x_range)
        return int(((angle - TOP_ANGLE) % (2 * math.pi)) // sector_size) % len(self.slots)

    # -- frame --------------------------------------------------------------
    def frame(self, finger_ids, finger_points, current_time):
        """Feed one touch frame; True while the wheel owns it (drawing/scroll
        must stay out). Fires the selected shortcut when the selector lifts."""
        if not self.enabled:
            return False
        contacts = {contact_id: (finger_point[0], finger_point[1])
                    for contact_id, finger_point in zip(finger_ids, finger_points)}
        if self.state == DRAINING:
            if contacts:
                return True
            self.reset()
            return False
        if self.state == REJECTED:
            # A refused wheel attempt locks this episode: the fingers already
            # belong to another gesture until every one of them lifts.
            if not contacts:
                self.reset()
            return False
        if self.state == IDLE:
            # Watching is only identification: scroll and drawing keep the frame
            # until the hold completes and the wheel actually opens.
            self._watch(contacts, current_time)
            return False
        # The selector is the commit, so it is checked first: lifting both
        # fingers in the same frame must still send the chosen slot.
        if self.selector_id not in contacts:
            if self.state == OPEN and self.selected is not None:
                self._fire()
            return self._release(contacts)
        if self.anchor_id not in contacts:
            return self._release(contacts)
        return self._track(contacts, current_time)

    def _watch(self, contacts, current_time):
        """Look for the pair: a corner contact and a second finger elsewhere."""
        if len(contacts) != 2:
            return
        anchor_id = next((contact_id for contact_id, (pad_x, pad_y)
                          in contacts.items() if self._in_corner(pad_x, pad_y)),
                         None)
        if anchor_id is None:
            return
        selector_id = next(contact_id for contact_id in contacts
                           if contact_id != anchor_id)
        selector_x, selector_y = contacts[selector_id]
        if self._in_corner(selector_x, selector_y):
            # Two corner fingers are the area/scroll gestures, not the wheel.
            return
        if self._radius(selector_x, selector_y) > OPEN_RADIUS:
            # A finger far from the centre is a scroll, not a selector: leave
            # the frame alone instead of holding it for the identification time.
            return
        self.anchor_id = anchor_id
        self.selector_id = selector_id
        self.anchor_position = contacts[anchor_id]
        self.anchor_since = current_time
        self.state = WATCHING

    def _track(self, contacts, current_time):
        """Verify the anchor, then open on the hold and follow the selector."""
        anchor_x, anchor_y = contacts[self.anchor_id]
        anchor_drift = self._fraction(anchor_x - self.anchor_position[0],
                                      anchor_y - self.anchor_position[1])
        if (not self._in_corner(anchor_x, anchor_y)
                or anchor_drift > STILL_EPSILON):
            # The "anchor" is moving: this pair is a scroll or a pinch, and it
            # stays that way until the fingers lift.
            self._reject()
            return False
        selector_x, selector_y = contacts[self.selector_id]
        radius = self._radius(selector_x, selector_y)
        if self.state == WATCHING:
            if current_time - self.anchor_since < HOLD_TIME:
                return False
            if radius > OPEN_RADIUS:
                self._reject()
                return False
            self.state = OPEN
            print("wheel: open (corner anchor + centre finger)", flush=True)
        self.selected = (self._sector(selector_x, selector_y)
                         if radius >= DEAD_ZONE else None)
        return True

    def _reject(self):
        """Somebody else's gesture: stay out until every finger lifts."""
        self.state = REJECTED
        self._forget_pair()

    def _release(self, contacts):
        """End the episode. While any finger of it is still down the wheel keeps
        the frame, so a leftover contact cannot start a stroke or a scroll."""
        was_open = self.state == OPEN
        self.state = DRAINING if (was_open and contacts) else IDLE
        self._forget_pair(keep_anchor=self.state == DRAINING)
        return self.state == DRAINING

    def _fire(self):
        slot = self.slots[self.selected]
        if not slot["shortcut"]:
            return
        print(f"wheel: {slot['label'] or slot['shortcut']} -> {slot['shortcut']}",
              flush=True)
        self.press(slot["shortcut"])
