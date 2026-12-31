#!/usr/bin/env python3
"""Make the repair drone's tool sounds, mixed in with its buzzes, whirs and crackles while it works on your ship:

drone-drill.wav   a power drill: the motor spinning up, biting (it bogs down and the bit grinds), and running down
drone-hammer.wav  a hammer driving a nail: four ringing taps, then a duller last blow as the nail goes home
drone-sander.wav  an orbital power sander: a motor hum under rasping grit noise that pulses with the pad's orbit

All synthesized (no recordings), mono, 22050 Hz, with a short room echo as if heard through the hull. Needs NumPy.
Run from the repo folder:  python3 tools/make_drone_sounds.py
"""
import os
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 22050
rng = np.random.default_rng(2077)


def save(name, y):
    for d, g in ((.023, .22), (.041, .14), (.067, .08)):  # the hull's ring
        n = int(d*SR)
        y = np.concatenate([y, np.zeros(n)])
        y[n:] += g*y[:-n].copy()
    f = int(.01*SR)
    y[:f] *= np.linspace(0, 1, f)
    y[-f:] *= np.linspace(1, 0, f)
    y = y/np.abs(y).max()*.85
    with wave.open(os.path.join(ROOT, 'sounds', name), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((y*32767).astype('<i2').tobytes())
    print(f'wrote {name} ({len(y)/SR:.2f} s)')


def band(x, lo, hi):
    """Band-pass x between lo and hi Hz (in the frequency domain)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1/SR)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, len(x))


def smooth(x, n):
    return np.convolve(x, np.ones(n)/n, 'same')


def drill():
    T = 1.7
    t = np.arange(int(T*SR))/SR
    # motor speed: spin up (.15 s), a bog as the bit bites (.5-1.1 s), run down (.25 s)
    sp = np.minimum(1, t/.15)**.6
    sp *= 1-.18*np.exp(-((t-.8)/.22)**2)
    sp *= np.clip((T-t)/.25, 0, 1)**.8
    f = 165*sp*(1+.01*np.sin(2*np.pi*7*t))
    ph = 2*np.pi*np.cumsum(f)/SR
    motor = sum(a*np.sin(k*ph) for k, a in ((1, 1), (2, .6), (3, .45), (4, .3), (6, .2), (8, .12)))
    whine = .35*np.sin(4.5*ph+.3*np.sin(.5*ph))  # the gearbox
    brush = band(rng.standard_normal(len(t)), 2500, 6500)*(.5+.5*np.sin(2*ph)**2)*.9  # the brushes' fizz
    grind = band(rng.standard_normal(len(t)), 700, 2600)*np.exp(-((t-.8)/.25)**2)*2.2  # the bit biting
    return (motor*.5+whine+brush+grind)*np.minimum(1, sp*1.3)


def hammer():
    T = 1.5
    y = np.zeros(int(T*SR))
    hits = [(.05, 1.0, 1.0), (.36, 1.0, .97), (.64, .95, .94), (.9, .95, .9), (1.17, 1.15, .6)]
    for at, amp, ring in hits:
        n0 = int(at*SR)
        t = np.arange(int(.3*SR))/SR
        # the nail's head and the hammer face ring at a few inharmonic partials; the last blow is duller
        tink = sum(a*np.sin(2*np.pi*f*t+rng.uniform(0, 6.28))*np.exp(-t/d)
                   for f, a, d in ((2150*ring+300, 1, .05), (3420*ring+400, .6, .035), (5230*ring, .35, .02), (7800, .15, .01)))
        thud = np.sin(2*np.pi*(140+40*np.exp(-t/.02))*t)*np.exp(-t/.05)*1.2  # what it's nailed into
        click = band(rng.standard_normal(len(t)), 1500, 9000)*np.exp(-t/.004)*1.5
        s = (tink*ring+thud*(1.6-ring)+click)*amp
        y[n0:n0+len(s)] += s[:len(y)-n0]
    return y


def sander():
    T = 1.8
    t = np.arange(int(T*SR))/SR
    env = np.minimum(1, t/.12)*np.clip((T-t)/.22, 0, 1)
    f = 118*(1+.04*np.minimum(1, t/.12))
    ph = 2*np.pi*np.cumsum(f*np.ones_like(t))/SR
    hum = sum(a*np.sin(k*ph) for k, a in ((1, 1), (2, .5), (3, .3), (5, .15)))
    orbit = 1+.45*np.sin(2*np.pi*28*t)  # the pad going round
    rasp = band(rng.standard_normal(len(t)), 600, 7000)*orbit*1.6
    grit = (rng.random(len(t)) < .004)*rng.uniform(-1, 1, len(t))*6  # grains of grit catching
    grit = band(smooth(grit, 3), 1500, 9000)
    return (hum*.35+rasp+grit)*env


if __name__ == '__main__':
    save('drone-drill.wav', drill())
    save('drone-hammer.wav', hammer())
    save('drone-sander.wav', sander())
