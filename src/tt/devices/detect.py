"""Which touchpad this is: the evdev node, its axis ranges, the screen size and
the session type."""
import os

from ..desktop import refresh_display_env


# The word every pad name carries somewhere — and it wins over the exclusions
# below, because "Apple Internal Keyboard / Trackpad" is a pad.
PAD_WORD_HINTS = ("touchpad", "trackpad", "clickpad")
# Brand names, used only to rank candidates when nothing was pinned in config.
PAD_NAME_HINTS = ("elan", "synaptics", "alps", "focaltech", "cypress",
                  "nistalec", "melfas", "silead", "ite tech", "bcm5974",
                  "magicmouse", "dll0")
# Multitouch nodes you do not scroll on with two fingers.
NOT_PAD_NAME_HINTS = ("screen", "monitor", "keyboard", "stylus", "pen",
                      "remote", "wheel")


def _span(device, axis):
    """Size of an absolute axis' range: 0 when the device lacks the axis
    (kernels answer EVIOCGABS with EINVAL instead of a zeroed struct)."""
    try:
        axis_info = device.absinfo(axis)
    except (OSError, KeyError):
        return 0
    return max(0, axis_info.max - axis_info.min)


def _name_rank(device):
    name = device.name.lower()
    if any(name_hint in name for name_hint in PAD_WORD_HINTS):
        return 2
    return 1 if any(name_hint in name for name_hint in PAD_NAME_HINTS) else 0


def _looks_like_pad(device):
    """Two-dimensional multitouch that reports finger tools, and is not a
    touchscreen, a keyboard or one of our own uinput nodes."""
    from evdev import ecodes
    name = device.name.lower()
    if "virtual" in name:
        return False
    # A name that says "pad" wins over the exclusions: the Apple trackpad node
    # is "Apple Internal Keyboard / Trackpad", for instance.
    if not any(name_hint in name for name_hint in PAD_WORD_HINTS) and \
            any(name_hint in name for name_hint in NOT_PAD_NAME_HINTS):
        return False
    keys = device.capabilities().get(ecodes.EV_KEY, [])
    tools = (ecodes.BTN_TOOL_FINGER, ecodes.BTN_TOOL_DOUBLETAP,
             ecodes.BTN_TOOL_TRIPLETAP, ecodes.BTN_TOOL_QUADTAP)
    if not any(tool_code in keys for tool_code in tools):
        return False
    return (_span(device, ecodes.ABS_MT_POSITION_X) > 0
            and _span(device, ecodes.ABS_MT_POSITION_Y) > 0)


def _has_mt(device):
    """Two-dimensional multitouch, whatever it is attached to."""
    from evdev import ecodes
    return (_span(device, ecodes.ABS_MT_POSITION_X) > 0
            and _span(device, ecodes.ABS_MT_POSITION_Y) > 0)


def _open_nodes(keep):
    """Open every evdev node `keep` accepts; the rest are closed again."""
    from evdev import InputDevice, list_devices
    matching_devices = []
    for path in list_devices():
        try:
            device = InputDevice(path)
        except OSError:
            continue
        try:
            accepted = keep(device)
        except (OSError, KeyError):
            accepted = False
        if accepted:
            matching_devices.append(device)
        else:
            device.close()
    return matching_devices


def find_pad(name_hint=None):
    """The touchpad's evdev node.

    `name_hint` (config `deviceName`) pins it by a substring of the name and
    only requires multitouch, so it also reaches odd nodes — the fake pads in
    tests/ are one. With no hint, or a hint matching nothing here, the pad is
    detected from its capabilities, so a machine without an ELAN touchpad works
    without anyone editing the config.
    """
    nodes = _open_nodes(_has_mt)
    selected_device = None
    normalized_hint = (name_hint or "").lower()
    if normalized_hint:
        selected_device = next((device for device in nodes
                       if normalized_hint in device.name.lower()
                       and "virtual" not in device.name.lower()), None)
    if selected_device is None:
        touchpads = [device for device in nodes if _looks_like_pad(device)]
        if touchpads:
            selected_device = max(touchpads, key=_name_rank)
    for device in nodes:
        if device is not selected_device:
            device.close()
    return selected_device


def mt_device_names():
    """Names of every multitouch node seen, pad or not: the list to pick a
    deviceName from when detection chooses the wrong one."""
    from evdev import InputDevice, ecodes, list_devices
    device_names = []
    for path in list_devices():
        try:
            device = InputDevice(path)
        except OSError:
            continue
        try:
            name = device.name
            is_mt = _span(device, ecodes.ABS_MT_POSITION_X) > 0
        finally:
            device.close()
        if is_mt and "virtual" not in name.lower():
            device_names.append(name)
    return device_names


def pad_ranges(device):
    """(x_axis, y_axis) ABS_MT range info of the pad."""
    from evdev import ecodes
    return (device.absinfo(ecodes.ABS_MT_POSITION_X),
            device.absinfo(ecodes.ABS_MT_POSITION_Y))


def screen_size():
    """Screen size in pixels (X11/XWayland); conservative fallback."""
    try:
        import Xlib.display
        display = Xlib.display.Display()
        screen = display.screen()
        return screen.width_in_pixels, screen.height_in_pixels
    except Exception:
        return 1920, 1080


def is_wayland():
    refresh_display_env()
    session = os.environ.get("XDG_SESSION_TYPE", "").lower()
    if session == "wayland":
        return True
    if session == "x11":
        return False
    return bool(os.environ.get("WAYLAND_DISPLAY"))
