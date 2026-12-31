#!/usr/bin/env python3
"""Make the docking bell, sounds/dock-bell.wav: a two-note "dong-ding" chime.

Each strike is a struck-metal bell: a set of inharmonic partials (hum, prime, minor third, fifth, nominal and two upper
partials) at bell-like frequency ratios, each with its own decay (the higher partials die away first), a short bright
"clank" of noise at the strike, and a slight beating between paired partials so the tone shimmers as it rings.
The "dong" is A4 and the "ding" the E5 above it, half a second later. Needs NumPy.
Run from the repo folder:  python3 tools/make_dock_bell.py
"""
import os
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'sounds', 'dock-bell.wav')
SR = 22050
rng = np.random.default_rng(1977)

# (frequency ratio to the strike note, level, decay time in seconds)
PARTIALS = [(.5, .30, 2.6), (1.0, 1.0, 1.9), (1.19, .45, 1.3), (1.5, .25, 1.0), (2.0, .55, .9),
            (2.52, .22, .55), (3.01, .14, .35), (4.17, .08, .2)]


def strike(f, n, lvl):
    t = np.arange(n)/SR
    s = np.zeros(n)
    for r, a, d in PARTIALS:
        for det in (-.6, .6):  # two slightly detuned copies of each partial beat slowly against each other
            s += a*.5*np.sin(2*np.pi*(f*r+det*r)*t + rng.uniform(0, 6.283))*np.exp(-t/d)
    clank = rng.standard_normal(n)*np.exp(-t/.012)
    clank = np.diff(clank, prepend=0)  # brighten it: the strike of the clapper
    s += clank*.12
    s *= np.minimum(1, t/.002)  # a 2 ms attack, so the strike does not click
    return s*lvl


def main():
    n = int(SR*2.8)
    out = np.zeros(n)
    dong = strike(440.0, n, 1.0)
    out += dong
    k = int(SR*.5)
    out[k:] += strike(659.26, n-k, .9)
    # a short room, so the chime sounds like it rings through the ship's hull
    for dl, g in ((.031, .28), (.047, .2), (.071, .14), (.113, .09)):
        m = int(SR*dl)
        out[m:] += out[:-m]*g
    out *= np.minimum(1, (n-np.arange(n))/(SR*.3))  # fade the tail out
    out = out/np.max(np.abs(out))*.85
    with wave.open(OUT, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((out*32767).astype('<i2').tobytes())
    print(f'wrote {os.path.basename(OUT)} ({n/SR:.2f} s)')


if __name__ == '__main__':
    main()
