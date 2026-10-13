#!/usr/bin/env python3
"""Pad falso estilo ELAN para testes E2E (sem tocar no touchpad real).

Uso: python3 fakepad.py [segundos]
Cria "elan touchpad fake" e repete um stroke a cada 10s (30 pontos,
força fraca nos 10 primeiros — hoje a força é ignorada, o daemon só
liga/desliga o traço em encostar/levantar), mantendo o pad vivo até [segundos].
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
    (ecodes.ABS_MT_PRESSURE, AbsInfo(0, 0, 255, 0, 0, 0)),
]}, name="elan touchpad fake")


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
