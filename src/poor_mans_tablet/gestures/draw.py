"""Single/two-finger touch machine: pointer hover, drawing triggers (quick
double-tap hold, configured key held with one finger down, CapsLock) and pad
buttons as plain click-drag, including the momentary eraser on the right
button.

The shortcut wheel is a two-finger gesture and lives in gestures/wheel.py, so
nothing here has to reserve the corner.
"""
import math
from dataclasses import dataclass
from typing import Optional

from ..devices.keyboard import caps_on

DOUBLE_TAP_WINDOW = 0.35   # s between the two taps
DOUBLE_TAP_RADIUS = 0.15   # pad width the second tap may land away
QUICK_TAP_TIME = 0.25      # s a tap may last and still count
QUICK_TAP_DISTANCE = 0.08  # pad width a tap may travel


@dataclass
class ButtonState:
    left: bool = False
    right: bool = False


@dataclass
class TapState:
    time: Optional[float] = None
    position: Optional[tuple] = None


@dataclass
class StrokeState:
    active: bool = False
    start_time: float = 0.0
    distance: float = 0.0
    position: Optional[tuple] = None
    contact_id: Optional[int] = None
    hold_locked: bool = False


class Drawing:
    """Decides, from the live fingers, whether the tablet draws, erases or
    just moves the cursor."""

    def __init__(self, pointer):
        self.pointer = pointer
        self.button_state = ButtonState()
        self.last_tap = TapState()
        self.stroke = StrokeState()
        self.write_lock_contact_id = None
        self.write_lock_drains_contacts = False
        self.draw_key_held = False

    def set_draw_key_held(self, held):
        """Set the momentary configured-key drawing trigger."""
        held = bool(held)
        was_held = self.draw_key_held
        self.draw_key_held = held
        if (not was_held and held and self.stroke.active
                and not self.stroke.hold_locked and not caps_on()
                and self.stroke.position is not None):
            # Keep ownership with this contact until it lifts, even though
            # the key itself remains a momentary drawing trigger.
            self.write_lock_contact_id = self.stroke.contact_id
            self.write_lock_drains_contacts = True
            # Start the precise stroke on key-down, even if the finger is still.
            x, y = self.stroke.position[:2]
            self.pointer.draw_frame(x, y, True, self.button_state.right)
        elif (was_held and not held and self.stroke.active
                and not self.stroke.hold_locked and not caps_on()
                and self.stroke.position is not None):
            # Release the synthetic pen button immediately, even when the
            # finger stays still and no more touchpad frame arrives.
            x, y = self.stroke.position[:2]
            self.pointer.cursor_frame(x, y, left=self.button_state.left,
                                      right=self.button_state.right)

    # -- inputs -----------------------------------------------------------
    def handle_button(self, code, value, ecodes):
        if code == ecodes.BTN_LEFT:
            self.button_state.left = bool(value)
        elif code == ecodes.BTN_RIGHT:
            self.button_state.right = bool(value)

    # -- frame dispatch -----------------------------------------------------
    def frame(self, finger_ids, finger_points, current_time, pad_x_range,
              movement_by_id=None):
        """Call for frames with 0, 1 or 2 fingers."""
        finger_count = len(finger_points)
        if finger_count == 2:
            self.pointer.hide()
            self.stroke.active = False
            self.stroke.hold_locked = False
            self.last_tap.time = None
            return False
        if finger_count == 1:
            finger_point = finger_points[0]
            contact_id = finger_ids[0]
            if (self.stroke.active and self.stroke.contact_id is not None
                    and self.stroke.contact_id != contact_id):
                # A new contact replaced the old one between published frames.
                # Release the old stroke instead of joining the two trajectories.
                self.pointer.hide()
                self.stroke.active = False
                self.stroke.hold_locked = False
            if not self.stroke.active:
                self.stroke.active = True
                self.stroke.start_time = current_time
                self.stroke.distance = 0.0
                self.stroke.position = finger_point
                self.stroke.contact_id = contact_id
                if (self.last_tap.time is not None
                        and current_time - self.last_tap.time < DOUBLE_TAP_WINDOW
                        and math.hypot(finger_point[0] - self.last_tap.position[0],
                                       finger_point[1] - self.last_tap.position[1])
                        < DOUBLE_TAP_RADIUS * pad_x_range):
                    self.stroke.hold_locked = True
                self.last_tap.time = None
            else:
                if movement_by_id is not None and contact_id in movement_by_id:
                    self.stroke.distance += math.hypot(*movement_by_id[contact_id])
                elif self.stroke.position is not None:
                    self.stroke.distance += math.hypot(
                        finger_point[0] - self.stroke.position[0],
                        finger_point[1] - self.stroke.position[1])
                self.stroke.position = finger_point
            # "Drawing trigger": explicit intent to paint rather than point.
            # A plain pad button press is NOT enough — that becomes a normal
            # click-drag so windows move and text selects as expected.
            capslock_active = caps_on()
            if capslock_active:
                self.write_lock_contact_id = contact_id
                self.write_lock_drains_contacts = self.draw_key_held
            elif self.draw_key_held and self.write_lock_contact_id is None:
                # If the drawing key was pressed before touchdown, bind the
                # one-finger stroke to this contact and ignore later palms.
                self.write_lock_contact_id = contact_id
                self.write_lock_drains_contacts = True
            elif self.stroke.hold_locked and self.write_lock_contact_id is None:
                # A double-tap-and-hold stroke also ignores palm contacts, but
                # contacts are reconsidered as soon as its drawing finger lifts.
                self.write_lock_contact_id = contact_id
                self.write_lock_drains_contacts = False
            drawing_trigger = (capslock_active or self.stroke.hold_locked
                               or self.draw_key_held)
            if drawing_trigger:
                self.pointer.draw_frame(
                    finger_point[0], finger_point[1], True,
                    self.button_state.right)
            else:
                # Pointer mode: the device is always in proximity, so the
                # system cursor stays visible; pad buttons become BTN_LEFT/RIGHT.
                self.pointer.cursor_frame(
                    finger_point[0], finger_point[1],
                    left=self.button_state.left,
                    right=self.button_state.right)
            return False
        # no fingers left
        if self.stroke.active:
            quick_tap = (not self.stroke.hold_locked
                         and current_time - self.stroke.start_time < QUICK_TAP_TIME
                         and self.stroke.distance < QUICK_TAP_DISTANCE * pad_x_range
                         and self.stroke.position is not None)
            if quick_tap:
                self.last_tap.time = current_time
                self.last_tap.position = self.stroke.position
            else:
                self.last_tap.time = None
            self.stroke.active = False
            self.stroke.hold_locked = False
        self._clear_ownership()
        self.pointer.hide()
        return False

    def _clear_ownership(self):
        self.write_lock_contact_id = None
        self.write_lock_drains_contacts = False

    def cancel(self):
        """Another gesture owns the touch: hide the tool, forget the stroke."""
        self.pointer.hide()
        self.stroke.active = False
        self.stroke.hold_locked = False
        self._clear_ownership()
        self.last_tap.time = None

    def on_three_fingers(self):
        """3+ fingers down: hide the tool, clear the stroke bookkeeping."""
        self.cancel()
