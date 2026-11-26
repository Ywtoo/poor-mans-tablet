#!/usr/bin/env python3
"""ELAN-like fake pad for end-to-end tests (leaves the real touchpad alone).

Usage: python3 fakepad.py [seconds]
Creates "elan touchpad fake" and repeats one stroke every 10s (30 points,
light pressure for the first 10 — pressure is ignored today, the daemon only
turns the stroke on and off on touch/lift), keeping the pad alive for [seconds].
"""
import sys
import time

from evdev import UInput, ecodes

from fake_pad_device import capabilities

secs = int(sys.argv[1]) if len(sys.argv) > 1 else 30

ui = UInput(capabilities(pressure=True), name="elan touchpad fake")


def w(code, val):
    ui.write(ecodes.EV_ABS, code, val)


t0 = time.time()
next_stroke = 4.0
while time.time() - t0 < secs:
    if time.time() - t0 >= next_stroke:
        next_stroke = time.time() - t0 + 10
        w(ecodes.ABS_MT_SLOT, 0)
        w(ecodes.ABS_MT_TRACKING_ID, 2)
        ui.syn()
        for i in range(30):
            force = 5 if i < 10 else 30 + (i - 10) * 10
            w(ecodes.ABS_MT_SLOT, 0)
            w(ecodes.ABS_MT_POSITION_X, 321 + i * 80)
            w(ecodes.ABS_MT_POSITION_Y, 210 + i * 55)
            w(ecodes.ABS_MT_PRESSURE, force)
            ui.syn()
            time.sleep(0.05)
        w(ecodes.ABS_MT_SLOT, 0)
        w(ecodes.ABS_MT_TRACKING_ID, -1)
        ui.syn()
    time.sleep(0.1)
ui.close()
