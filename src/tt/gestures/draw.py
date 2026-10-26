"""Single/two-finger touch machine: pointer hover, drawing triggers (quick
double-tap hold, configured key pressed with one finger down, CapsLock), pad buttons as plain click-drag,
momentary eraser (right button held) and the persistent eraser MODE toggled by
"one finger still + the other taps twice quickly"."""
import math
from dataclasses import dataclass, field
from typing import Optional

from ..desktop import notify
from ..devices.keyboard import caps_on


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


@dataclass
class EraserEpisode:
    first_touch: dict = field(default_factory=dict)
    movement: dict = field(default_factory=dict)
    position: dict = field(default_factory=dict)
    still_anchor: dict = field(default_factory=dict)
    still_slot: Optional[int] = None
    tap_count: int = 0
    last_tap_time: float = 0.0


class Drawing:
    """Decides, from the live fingers, whether the tablet draws, erases or
    just moves the cursor, and tracks the eraser-toggle episode."""

    def __init__(self, pointer, eraser_toggle=None):
        self.pointer = pointer
        self.eraser_toggle = eraser_toggle
        self.button_state = ButtonState()
        self.eraser_mode = False
        self.last_tap = TapState()
        self.stroke = StrokeState()
        self.episode = EraserEpisode()
        self.write_lock_contact_id = None
        self.key_write_latched = False

    def arm_key_write(self, contact_id):
        """A configured draw-key press with one contact starts one stroke."""
        self.write_lock_contact_id = contact_id
        self.key_write_latched = True

    # -- inputs -----------------------------------------------------------
    def handle_button(self, code, value, ecodes):
        if code == ecodes.BTN_LEFT:
            self.button_state.left = bool(value)
        elif code == ecodes.BTN_RIGHT:
            self.button_state.right = bool(value)

    def reset_episode(self):
        for per_finger_state in (self.episode.first_touch, self.episode.movement,
                  self.episode.position, self.episode.still_anchor):
            per_finger_state.clear()
        self.episode.still_slot = None
        self.episode.tap_count = 0

    # -- episode tracker (runs on every frame, n<=2) -----------------------
    def _track(self, finger_ids, finger_points, current_time, pad_x_range,
               movement_by_id=None):
        """Update the eraser-toggle episode; return whether it owns this frame."""
        still_epsilon = 0.05 * pad_x_range
        episode = self.episode
        touch = {slot: (finger_point[0], finger_point[1])
                 for slot, finger_point in zip(finger_ids, finger_points)}
        for slot, (pad_x, pad_y) in touch.items():
            if slot not in episode.first_touch:
                episode.first_touch[slot] = current_time
                episode.movement[slot] = 0.0
                episode.still_anchor[slot] = (pad_x, pad_y, current_time)
            else:
                if movement_by_id is not None and slot in movement_by_id:
                    delta_x, delta_y = movement_by_id[slot]
                else:
                    old_x, old_y = episode.position.get(slot, (pad_x, pad_y))
                    delta_x, delta_y = pad_x - old_x, pad_y - old_y
                episode.movement[slot] += math.hypot(delta_x, delta_y)
                still_x, still_y, still_time = episode.still_anchor[slot]
                if math.hypot(pad_x - still_x, pad_y - still_y) > still_epsilon:
                    episode.still_anchor[slot] = (pad_x, pad_y, current_time)
            episode.position[slot] = (pad_x, pad_y)
        still_slots = [slot for slot in touch
                       if current_time - episode.still_anchor[slot][2] >= 0.3]
        lifted = [slot for slot in list(episode.first_touch)
                  if slot not in touch]
        for slot in lifted:
            tap_age = current_time - episode.first_touch.get(slot, current_time)
            quick_tap = (slot != episode.still_slot
                         and episode.still_slot in touch
                         and tap_age < 0.35
                         and episode.movement.get(slot, 9e9)
                         < 0.12 * pad_x_range)
            if quick_tap:
                if (episode.tap_count
                        and current_time - episode.last_tap_time < 0.7):
                    episode.tap_count += 1
                else:
                    episode.tap_count = 1
                episode.last_tap_time = current_time
                if episode.tap_count >= 2:
                    episode.tap_count = 0
                    episode.still_slot = None
                    if self.eraser_toggle is not None:
                        self.eraser_toggle()
                        print("eraser shortcut sent (still finger + two quick taps)",
                              flush=True)
                        notify("Eraser shortcut sent to the focused app")
                    else:
                        self.eraser_mode = not self.eraser_mode
                        print(f"eraser mode: {'ON' if self.eraser_mode else 'OFF'} "
                              "(still finger + two quick taps)", flush=True)
                        notify("ERASER MODE — same gesture again to draw"
                               if self.eraser_mode else "DRAW MODE")
            for per_finger_state in (episode.first_touch, episode.movement,
                      episode.position, episode.still_anchor):
                per_finger_state.pop(slot, None)
        if not touch:
            episode.still_slot = None
            episode.tap_count = 0
        elif (episode.still_slot is not None
                and episode.still_slot not in touch):
            episode.still_slot = None
            episode.tap_count = 0
        episode_active = False
        if len(touch) == 2 and still_slots:
            still_slot = still_slots[0]
            episode.still_slot = still_slot
            tappers = [slot for slot in touch if slot != still_slot]
            if (episode.tap_count > 0
                    or (tappers
                        and current_time - episode.first_touch[tappers[0]] < 0.4)):
                episode_active = True
        elif (episode.tap_count > 0 and len(touch) == 1
                and episode.still_slot in touch):
            episode_active = True
        return episode_active

    # -- frame dispatch -----------------------------------------------------
    def frame(self, finger_ids, finger_points, current_time, pad_x_range,
              movement_by_id=None):
        """Call for frames with 0, 1 or 2 fingers. Returns True if this frame
        belongs to the eraser-toggle episode (2-finger gestures like scroll
        should be suppressed)."""
        episode_active = self._track(finger_ids, finger_points, current_time,
                                     pad_x_range, movement_by_id)
        finger_count = len(finger_points)
        if finger_count == 2:
            self.pointer.hide()
            self.stroke.active = False
            self.stroke.hold_locked = False
            self.last_tap.time = None
            return episode_active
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
            if episode_active:
                self.pointer.cursor_frame(finger_point[0], finger_point[1])
                return True
            if not self.stroke.active:
                self.stroke.active = True
                self.stroke.start_time = current_time
                self.stroke.distance = 0.0
                self.stroke.position = finger_point
                self.stroke.contact_id = contact_id
                if (self.last_tap.time is not None
                        and current_time - self.last_tap.time < 0.35
                        and math.hypot(finger_point[0] - self.last_tap.position[0],
                                       finger_point[1] - self.last_tap.position[1])
                        < 0.15 * pad_x_range):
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
            drawing_trigger = (capslock_active or self.stroke.hold_locked
                               or self.key_write_latched)
            if drawing_trigger:
                self.pointer.draw_frame(
                    finger_point[0], finger_point[1], True,
                    self.button_state.right or self.eraser_mode)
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
                         and current_time - self.stroke.start_time < 0.25
                         and self.stroke.distance < 0.08 * pad_x_range
                         and self.stroke.position is not None)
            if quick_tap:
                self.last_tap.time = current_time
                self.last_tap.position = self.stroke.position
            else:
                self.last_tap.time = None
            self.stroke.active = False
            self.stroke.hold_locked = False
        self.write_lock_contact_id = None
        self.key_write_latched = False
        self.pointer.hide()
        return episode_active

    def on_three_fingers(self):
        """3+ fingers down: hide the tool, clear the stroke bookkeeping."""
        self.pointer.hide()
        self.stroke.active = False
        self.stroke.hold_locked = False
        self.write_lock_contact_id = None
        self.key_write_latched = False
        self.last_tap.time = None
        self.reset_episode()
