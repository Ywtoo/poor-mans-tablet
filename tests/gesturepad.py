#!/usr/bin/env python3
"""Fake pad with a full scenario: aiming (1 finger, no button), drawing (1
finger + BTN_LEFT), double-tap-and-hold draws, pinch grows the area (2
fingers), pan moves the area, and last the exit gesture: 2 fingers parked on
the right side + a 3rd sweeping vertically, which must turn the tablet OFF.
Usage: python3 gesturepad.py [seconds]; the scenario starts 8s after launch."""
import math
import sys
import time

from evdev import AbsInfo, UInput, ecodes

secs = int(sys.argv[1]) if len(sys.argv) > 1 else 60
ui = UInput({
    ecodes.EV_KEY: [ecodes.BTN_LEFT, ecodes.BTN_RIGHT,
                    ecodes.BTN_TOOL_FINGER, ecodes.BTN_TOOL_DOUBLETAP,
                    ecodes.BTN_TOOL_TRIPLETAP],
    ecodes.EV_ABS: [
        (ecodes.ABS_MT_SLOT, AbsInfo(0, 0, 4, 0, 0, 0)),
        (ecodes.ABS_MT_TRACKING_ID, AbsInfo(0, 0, 255, 0, 0, 0)),
        (ecodes.ABS_MT_POSITION_X, AbsInfo(0, 0, 3209, 0, 0, 31)),
        (ecodes.ABS_MT_POSITION_Y, AbsInfo(0, 0, 2097, 0, 0, 31)),
    ],
}, name="elan touchpad fake")


def frame(slot, tid=None, x=None, y=None):
    ui.write(ecodes.EV_ABS, ecodes.ABS_MT_SLOT, slot)
    if tid is not None:
        ui.write(ecodes.EV_ABS, ecodes.ABS_MT_TRACKING_ID, tid)
    if x is not None:
        ui.write(ecodes.EV_ABS, ecodes.ABS_MT_POSITION_X, x)
    if y is not None:
        ui.write(ecodes.EV_ABS, ecodes.ABS_MT_POSITION_Y, y)
    ui.syn()


def btn(code, down):
    ui.write(ecodes.EV_KEY, code, 1 if down else 0)
    ui.syn()


t0 = time.time()
started = False
while time.time() - t0 < secs:
    if started or time.time() - t0 < 8:
        time.sleep(0.1)
        continue
    started = True
    # 1) aim: 1 finger, no button -> no stroke
    frame(0, tid=10, x=400, y=300)
    for i in range(1, 15):
        frame(0, x=400 + i * 60, y=300 + i * 30)
        time.sleep(0.05)
    # 2) button held + finger -> draws
    btn(ecodes.BTN_LEFT, True)
    for i in range(15, 25):
        frame(0, x=400 + i * 60, y=300 + i * 30)
        time.sleep(0.05)
    btn(ecodes.BTN_LEFT, False)
    for i in range(25, 30):
        frame(0, x=400 + i * 60, y=300 + i * 30)
        time.sleep(0.05)
    frame(0, tid=-1)
    time.sleep(0.4)
    # 3) pinch: 2 fingers spreading -> area grows
    frame(0, tid=11, x=1250, y=900)
    frame(1, tid=12, x=1350, y=960)
    for i in range(1, 21):
        frame(0, x=1300 - 40 * i, y=930 - 30 * i)
        frame(1, x=1300 + 40 * i, y=930 + 30 * i)
        time.sleep(0.05)
    frame(0, tid=-1)
    frame(1, tid=-1)
    time.sleep(0.4)
    # 4) pan: 2 fingers sliding together -> area moves
    frame(0, tid=21, x=1200, y=800)
    frame(1, tid=22, x=1400, y=900)
    for i in range(1, 15):
        frame(0, x=1200 - 60 * i, y=800 - 40 * i)
        frame(1, x=1400 - 60 * i, y=900 - 40 * i)
        time.sleep(0.05)
    frame(0, tid=-1)
    frame(1, tid=-1)
    time.sleep(0.4)
    # 5) double-tap: two quick taps, hold the 2nd -> draws until lifted
    frame(0, tid=30, x=300, y=400)
    time.sleep(0.08)
    frame(0, tid=-1)
    time.sleep(0.10)
    frame(0, tid=31, x=310, y=405)
    for i in range(1, 11):
        frame(0, x=310 + i * 80, y=405 + i * 40)
        time.sleep(0.05)
    frame(0, tid=-1)
    time.sleep(0.4)
    # 6) exit: 2 fingers parked on the right side + 3rd sweeping vertically
    frame(0, tid=40, x=2950, y=900)
    frame(1, tid=41, x=3050, y=1300)
    time.sleep(0.1)
    frame(2, tid=42, x=400, y=250)
    for i in range(1, 13):
        frame(2, y=250 + 140 * i)
        time.sleep(0.06)
    frame(0, tid=-1)
    frame(1, tid=-1)
    frame(2, tid=-1)
    time.sleep(0.4)
    print("full scenario done", flush=True)
ui.close()
