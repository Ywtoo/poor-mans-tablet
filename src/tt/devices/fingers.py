"""Parses multitouch Protocol B events (ABS_MT_SLOT / TRACKING_ID /
POSITION_X/Y) into live finger frames, so the serve loop and the OFF watcher
share one implementation."""
import time
from dataclasses import dataclass
from typing import FrozenSet, Optional, Tuple

from evdev import ecodes


@dataclass(frozen=True)
class TouchContact:
    """One contact's identity, current position and movement in this frame."""
    contact_id: int
    slot: int
    x: int
    y: int
    start_y: Optional[int]
    started_at: Optional[float]
    dx: int
    dy: int

    @property
    def position(self):
        return self.x, self.y


@dataclass(frozen=True)
class TouchFrame:
    """Immutable contact snapshot shared by gesture recognizers."""
    contacts: Tuple[TouchContact, ...] = ()
    began: FrozenSet[int] = frozenset()
    ended: FrozenSet[int] = frozenset()

    @property
    def contact_ids(self):
        return tuple(contact.contact_id for contact in self.contacts)

    @property
    def points(self):
        """Legacy point shape used by the existing gesture calculations."""
        return tuple((contact.x, contact.y, contact.start_y, contact.started_at)
                     for contact in self.contacts)

    @property
    def movement_by_id(self):
        return {contact.contact_id: (contact.dx, contact.dy)
                for contact in self.contacts}


class FingerTracker:
    """Feed every pad event to handle(); on a completed report (handle
    returns True) call snapshot() for the current finger frames."""

    def __init__(self, x_axis, y_axis):
        self.x_axis, self.y_axis = x_axis, y_axis
        self.reset()

    def reset(self):
        self.slot_positions = {}   # slot -> [x, y]
        self.live_slots = set()
        self.contact_ids = {}     # slot -> stable ID for this touch
        self.previous_positions = {}  # contact ID -> last published position
        self.touch_times = {}      # slot -> monotonic time the finger landed
        self.touch_start_y = {}    # slot -> first reported Y (None until seen)
        self.current_slot = 0
        self.pending_began = set()
        self.pending_ended = set()
        self._next_contact_id = getattr(self, "_next_contact_id", -1)
        self._frame_ids = []
        self._frame_points = []
        self._touch_frame = TouchFrame()
        self._movement_by_id = {}
        self._began_contacts = set()
        self._ended_contacts = set()

    def _drop_slot(self, slot):
        self.slot_positions.pop(slot, None)
        self.touch_times.pop(slot, None)
        self.touch_start_y.pop(slot, None)
        contact_id = self.contact_ids.pop(slot, None)
        if contact_id is not None:
            self.pending_ended.add(contact_id)
            self.previous_positions.pop(contact_id, None)

    def _publish_frame(self):
        active_slots = [slot for slot in sorted(self.live_slots)
                        if slot in self.slot_positions and slot in self.contact_ids]
        self._frame_ids = [self.contact_ids[slot] for slot in active_slots]
        self._frame_points = []
        self._movement_by_id = {}
        contacts = []
        for slot, contact_id in zip(active_slots, self._frame_ids):
            pad_x, pad_y = self.slot_positions[slot]
            previous = self.previous_positions.get(contact_id, (pad_x, pad_y))
            delta_x, delta_y = pad_x - previous[0], pad_y - previous[1]
            self._movement_by_id[contact_id] = (delta_x, delta_y)
            self.previous_positions[contact_id] = (pad_x, pad_y)
            self._frame_points.append((pad_x, pad_y,
                                       self.touch_start_y.get(slot),
                                       self.touch_times.get(slot)))
            contacts.append(TouchContact(
                contact_id=contact_id,
                slot=slot,
                x=pad_x,
                y=pad_y,
                start_y=self.touch_start_y.get(slot),
                started_at=self.touch_times.get(slot),
                dx=delta_x,
                dy=delta_y,
            ))
        self._began_contacts = self.pending_began
        self._ended_contacts = self.pending_ended
        self.pending_began = set()
        self.pending_ended = set()
        active_ids = set(self._frame_ids)
        self.previous_positions = {
            contact_id: position
            for contact_id, position in self.previous_positions.items()
            if contact_id in active_ids
        }
        self._touch_frame = TouchFrame(
            contacts=tuple(contacts),
            began=frozenset(self._began_contacts),
            ended=frozenset(self._ended_contacts),
        )

    def _position(self, slot):
        return self.slot_positions.setdefault(
            slot, [self.x_axis.min, self.y_axis.min])

    def handle(self, event):
        """One input event; True when it is the SYN_REPORT closing a frame."""
        if event.type == ecodes.EV_ABS:
            if event.code == ecodes.ABS_MT_SLOT:
                self.current_slot = event.value
            elif event.code == ecodes.ABS_MT_TRACKING_ID:
                if event.value >= 0:
                    if self.current_slot in self.contact_ids:
                        self._drop_slot(self.current_slot)
                        self.live_slots.discard(self.current_slot)
                    self._next_contact_id += 1
                    self.contact_ids[self.current_slot] = self._next_contact_id
                    self.pending_began.add(self._next_contact_id)
                    self.live_slots.add(self.current_slot)
                    self.touch_times[self.current_slot] = time.monotonic()
                    self.touch_start_y[self.current_slot] = None
                else:
                    self.live_slots.discard(self.current_slot)
                    self._drop_slot(self.current_slot)
            elif event.code == ecodes.ABS_MT_POSITION_X:
                self._position(self.current_slot)[0] = event.value
            elif event.code == ecodes.ABS_MT_POSITION_Y:
                position = self._position(self.current_slot)
                position[1] = event.value
                if self.current_slot in self.touch_start_y:
                    if self.touch_start_y[self.current_slot] is None:
                        self.touch_start_y[self.current_slot] = event.value
        is_frame = (event.type == ecodes.EV_SYN
                    and event.code == ecodes.SYN_REPORT)
        if is_frame:
            self._publish_frame()
        return is_frame

    def snapshot(self):
        """Return stable contact IDs and (x, y, start_y, start_time) points.

        IDs identify a touch from touchdown through lift, even when the kernel
        reuses its multitouch slot for a later contact.
        """
        return list(self._frame_ids), list(self._frame_points)

    @property
    def movement_by_id(self):
        """Per-contact (dx, dy) since the previous completed input frame."""
        return dict(self._movement_by_id)

    @property
    def began_contacts(self):
        """Contact IDs that began in the most recently published frame."""
        return set(self._began_contacts)

    @property
    def ended_contacts(self):
        """Contact IDs that ended in the most recently published frame."""
        return set(self._ended_contacts)

    @property
    def touch_frame(self):
        """The complete, immutable data for the latest SYN_REPORT frame."""
        return self._touch_frame

    def last_reported_point(self):
        """Position of the slot last touched (for the overlay live marker)."""
        return tuple(self._position(self.current_slot))
