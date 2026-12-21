#!/usr/bin/env python3
"""Make the two enemy engine sounds in sounds/ (numpy only; the same files every run).

enemy-whoosh.wav  a 4 s seamless loop: the airy rush of an enemy's engines, played louder as enemies come close
afterburner.wav   2.6 s: the whoosh of an enemy lighting its afterburners, over a low bass rumble

Both are 24 kHz, 16-bit mono. Run from the repo folder:  python3 tools/make_enemy_sounds.py
"""
import os
import wave

import numpy as np

SR = 24000
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sounds')


def band(n, rng, lo, hi, tilt=0.0):
    """n samples of noise holding only lo..hi Hz (soft edges), made in the frequency domain, so it loops seamlessly."""
    X = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1/SR)
    lf = np.log2(np.maximum(f, 1))
    w = np.clip((lf-np.log2(lo))*2+1, 0, 1)*np.clip((np.log2(hi)-lf)*2+1, 0, 1)
    w = w*np.maximum(f, 1)**tilt
    y = np.fft.irfft(X*w, n)
    return y/np.sqrt(np.mean(y*y))


def lfo(n, cycles, phase=0.0):
    """A sine with a whole number of cycles over n samples (so it loops), from 0 to 1."""
    return .5+.5*np.sin(2*np.pi*cycles*np.arange(n)/n+phase)


def save(name, y, peak=.9):
    y = y/np.abs(y).max()*peak
    with wave.open(os.path.join(OUT, name), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((y*32767).astype('<i2').tobytes())


def whoosh(rng):
    """The engine rush: a low roar and a higher hiss, swirling against each other at whole-loop rates."""
    n = 4*SR
    lo, mid, hi = band(n, rng, 120, 520, -.3), band(n, rng, 380, 1500, -.5), band(n, rng, 1300, 4200, -.8)
    sw = lfo(n, 3)*.6+lfo(n, 5, 1.3)*.4  # the swirl
    y = lo*(.55+.25*lfo(n, 2, .7))+mid*(.25+.55*sw)+hi*(.08+.3*sw*sw)
    return y*(.8+.2*lfo(n, 7, 2.1))


def afterburner(rng):
    """Ignition: noise bands that light one after another from low to high and die away, a sustained roar while the
    burner is lit, and a deep rumble (lowpassed noise and two detuned bass tones, beating) under it all."""
    d = 2.6
    n = int(d*SR)
    t = np.arange(n)/SR

    def env(a, h, r):  # attack to 1 by a s, hold until h s, then die away over r s
        return np.clip(t/a, 0, 1)*np.where(t < h, 1, np.exp(-(t-h)/r))
    y = np.zeros(n)
    for i, (lo, hi) in enumerate(((200, 500), (420, 1000), (850, 2000), (1700, 3800), (3000, 7000))):
        c = .05+.07*i  # each band peaks a little later: a rising whoosh
        y += band(n, rng, lo, hi, -.4)*np.exp(-((t-c)/(.09+.05*i))**2)*(.9-.12*i)*np.where(t < c, 1, np.exp(-(t-c)/.55))
    roar = band(n, rng, 250, 1200, -.6)*env(.12, 1.7, .45)*(.85+.15*np.sin(2*np.pi*7.3*t))
    rumble_n = band(n, rng, 25, 110, -.2)*env(.1, 1.8, .5)
    ph = np.cumsum(2*np.pi*(36+6*np.exp(-t*3))/SR)
    bass = (np.sin(ph)+.7*np.sin(ph*1.47+.4))*env(.08, 1.85, .45)*(.75+.25*np.sin(2*np.pi*3.1*t))
    y = .8*y+.5*roar+.45*rumble_n+.42*bass
    y = np.tanh(y*1.4)
    y[:int(.01*SR)] *= np.linspace(0, 1, int(.01*SR))  # no click at the start
    y[-int(.05*SR):] *= np.linspace(1, 0, int(.05*SR))
    return y


if __name__ == '__main__':
    rng = np.random.default_rng(20261220)
    save('enemy-whoosh.wav', whoosh(rng), .8)
    save('afterburner.wav', afterburner(rng), .9)
    print('wrote', os.path.join(OUT, 'enemy-whoosh.wav'), 'and', os.path.join(OUT, 'afterburner.wav'))
