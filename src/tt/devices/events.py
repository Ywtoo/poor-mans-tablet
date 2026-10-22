"""Read the pending evdev events without blocking."""


def drain(device):
    while True:
        event = device.read_one()
        if event is None:
            return
        yield event
