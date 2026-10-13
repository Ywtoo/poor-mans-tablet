#!/usr/bin/env python3
"""Pad falso estilo ELAN para testes E2E (sem tocar no touchpad real).

Uso: python3 fakepad.py [segundos]
Cria "elan touchpad fake" e injeta um stroke 12s após o início,
mantendo o dispositivo vivo até [segundos].
"""
import sys
import time

from evdev import AbsInfo, UInput, ecodes

secs = int(sys.argv[1]) if len(sys.argv) > 1 else 30

ui = UInput({ecodes.EV_ABS: [
    (ecodes.ABS_MT_SLOT, AbsInfo(0, 0, 4, 0, 0, 0)),
    (ecodes.ABS_MT_TRACKING_ID, AbsInfo(0, 0, 255, 0, 0, 0)),
    (ecodes.ABS_MT_POSITION_X, AbsInfo(0, 0, 3209, 0, 0, 31)),
    (ecodes.ABS_MT_POSITION_Y, AbsInfo(0, 0, 2097, 0, 0, 31)),
    (ecodes.ABS_PRESSURE, AbsInfo(0, 0, 255, 0, 0, 0)),
]}, name="elan touchpad fake")


def w(code, val):
    ui.write(ecodes.EV_ABS, code, val)


t0 = time.time()
done_stroke = False
while time.time() - t0 < secs:
    if not done_stroke and time.time() - t0 >= 12:
        done_stroke = True
        for i in range(30):
            w(ecodes.ABS_MT_SLOT, 0)
            w(ecodes.ABS_MT_TRACKING_ID, 2)
            w(ecodes.ABS_MT_POSITION_X, 321 + i * 80)
            w(ecodes.ABS_MT_POSITION_Y, 210 + i * 55)
            w(ecodes.ABS_PRESSURE, 128)
            ui.syn()
            time.sleep(0.05)
        w(ecodes.ABS_MT_SLOT, 0)
        w(ecodes.ABS_MT_TRACKING_ID, -1)
        ui.syn()
    time.sleep(0.1)
ui.close()
