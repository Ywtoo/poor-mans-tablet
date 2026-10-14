#!/usr/bin/env python3
"""Pad falso com cenário completo: mira (1 dedo sem botão), desenha (1 dedo +
BTN_LEFT), double-tap+segurar desenha, pinça amplia a área (2 dedos), pan move
a área e por último a linha horizontal na base (2 dedos) que DESLIGA a mesa.
Uso: python3 gesturepad.py [segundos]; cenário começa 8s após o início."""
import math
import sys
import time

from evdev import AbsInfo, UInput, ecodes

secs = int(sys.argv[1]) if len(sys.argv) > 1 else 60
ui = UInput({
    ecodes.EV_KEY: [ecodes.BTN_LEFT, ecodes.BTN_RIGHT],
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
    # 1) mira: 1 dedo sem botão -> sem traço
    frame(0, tid=10, x=400, y=300)
    for i in range(1, 15):
        frame(0, x=400 + i * 60, y=300 + i * 30)
        time.sleep(0.05)
    # 2) botão pressionado + dedo -> desenha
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
    # 3) pinça: 2 dedos afastando -> área aumenta
    frame(0, tid=11, x=1250, y=900)
    frame(1, tid=12, x=1350, y=960)
    for i in range(1, 21):
        frame(0, x=1300 - 40 * i, y=930 - 30 * i)
        frame(1, x=1300 + 40 * i, y=930 + 30 * i)
        time.sleep(0.05)
    frame(0, tid=-1)
    frame(1, tid=-1)
    time.sleep(0.4)
    # 4) pan: 2 dedos juntos deslizando -> área move
    frame(0, tid=21, x=1200, y=800)
    frame(1, tid=22, x=1400, y=900)
    for i in range(1, 15):
        frame(0, x=1200 - 60 * i, y=800 - 40 * i)
        frame(1, x=1400 - 60 * i, y=900 - 40 * i)
        time.sleep(0.05)
    frame(0, tid=-1)
    frame(1, tid=-1)
    time.sleep(0.4)
    # 5) double-tap: 2 toques rápidos e segurar o 2º -> desenha até levantar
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
    # 6) swipe na faixa de baixo: 2 dedos (y>0.72*range) em linha horizontal
    #    percorrendo >55% da largura em <1.2s -> a mesa deve DESLIGAR
    frame(0, tid=40, x=500, y=1700)
    frame(1, tid=41, x=900, y=1800)
    for i in range(1, 14):
        frame(0, x=500 + 150 * i, y=1700 + 10 * i)
        frame(1, x=900 + 150 * i, y=1800 + 10 * i)
        time.sleep(0.05)
    frame(0, tid=-1)
    frame(1, tid=-1)
    time.sleep(0.4)
    print("cenário completo", flush=True)
ui.close()
