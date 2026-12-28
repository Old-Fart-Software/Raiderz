#!/usr/bin/env python3
"""Make the music for losing a game (the ship destroyed, or the last starbase lost), sounds/loss-music.wav, from a MIDI
file of Thoinot Arbeau's pavane 'Belle qui tiens ma vie' (1589), written for four recorders and a drum.

It is moved from the file's G minor up a whole step to A minor, and played an octave lower than written (darker), by
synths, strings and bass guitar instead of the recorders:
  dessus (the tune)     sawtooth waves (three, slightly detuned), doubled by electronic brass
  haute-contre (alto)   violas (seven slightly detuned bowed voices with their own vibrato), doubled by electronic brass
  taille (tenor)        a picked electric bass guitar, an octave lower still
  basse                 low sawtooth waves, doubled by electronic brass
  tambour (the drum)    snare drums, the first stroke of each bar the strongest
The electronic brass is the classic analog-synth sound: two detuned sawtooth waves through a filter that opens with a
snap at the start of each note and settles back. The phrases swell and fall back (the file plays every note at full
strength), the last bars slow down, and the final chord is held over a snare roll. Everything sits in a concert hall
(a reverb).
Needs NumPy and mido (pip install mido); uses the instruments in make_win_music.py.
Run from the repo folder:  python3 tools/make_loss_music.py [path/to/pavane.mid]
"""
import os
import sys
import wave

import numpy as np
import mido

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_win_music as w  # noqa: E402  (the snare drum, filters and helpers)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIDI = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'music', 'arbeau-pavane-belle-qui-tiens-ma-vie.mid')
OUT = os.path.join(ROOT, 'sounds', 'loss-music.wav')
SR = w.SR
rng = np.random.default_rng(1589)
BEAT = 60/160  # the file's tempo: 160 quarter notes a minute
RIT = 6        # the last 6 beats slow down to 70% speed
HOLD = 3.2     # seconds the final chord is held
KEY = 2        # semitones up from the file's G minor: A minor


def read_midi(path):
    """Each part's notes as (start beat, length in beats, pitch), by track name."""
    m = mido.MidiFile(path)
    tpb = m.ticks_per_beat
    parts = {}
    for t in m.tracks[1:]:
        name, tick, on, notes = '', 0, {}, []
        for x in t:
            tick += x.time
            if x.type == 'track_name':
                name = x.name.strip()
            elif x.type == 'note_on' and x.velocity > 0:
                on[x.note] = tick
            elif x.type in ('note_off', 'note_on') and x.note in on:
                s = on.pop(x.note)
                notes.append((s/tpb, (tick-s)/tpb, x.note))
        parts[name] = sorted(notes)
    assert set(parts) >= {'tambour', 'D', 'Tr', 'T', 'B'}, 'not the expected MIDI file'
    return parts


def timing(total):
    """Beat -> seconds, with the ritardando over the last RIT beats."""
    b = np.linspace(0, total, int(total*64)+1)
    slow = np.clip((b-(total-RIT))/RIT, 0, 1)
    sec = np.concatenate([[0], np.cumsum(np.diff(b)*BEAT/(1-.3*slow[1:]))])
    return lambda x: float(np.interp(x, b, sec))


def loud(beat, total):
    """The phrases' shape: each 16 beats swells and falls back, and the piece grows a little toward the end."""
    return .5+.28*np.sin(np.pi*(beat % 16)/16)+.15*beat/total


def saw_ph(f):
    """A band-limited sawtooth (PolyBLEP) following a changing frequency f (an array, Hz)."""
    dt = f/SR
    t = (rng.random()+np.cumsum(dt)) % 1
    y = 2*t-1
    a = t < dt
    u = t[a]/dt[a]
    y[a] -= u+u-u*u-1
    b = t > 1-dt
    u = (t[b]-1)/dt[b]
    y[b] -= u*u+u+u+1
    return y


def bowed(f, k, held, v):
    """A string section's note: seven bowed voices, slightly detuned, each with its own vibrato, bowed in slowly."""
    t = np.arange(k)/SR
    env = np.minimum(1, t/.09)**1.5
    env[held:] *= np.exp(-np.arange(k-held)/(.18*SR))
    y = np.zeros(k)
    for c in (-11, -7, -3, 0, 4, 8, 12):
        vib = 1+.0032*np.sin(2*np.pi*rng.uniform(4.8, 6.0)*t+rng.random()*6.3)*np.clip(t/.3, 0, 1)
        y += saw_ph(f*2**(c/1200)*vib)
    return y/7*env*v


def saws(f, k, held, v, cents=(-8, 0, 8), attack=.015, release=.15):
    """Plain sawtooth waves, slightly detuned against each other."""
    t = np.arange(k)/SR
    env = np.minimum(1, t/attack)
    env[held:] *= np.exp(-np.arange(k-held)/(release*SR))
    return sum(w.saw(f*2**(c/1200), k, rng.random()) for c in cents)/len(cents)*env*v


def synth_brass(f, k, held, v):
    """Electronic brass: two detuned sawtooth waves through a resonant low-pass filter that sweeps open with a snap at
    the start of the note (to about 9 times the note's pitch) and settles back (to about 4 times), worked out harmonic by
    harmonic so the filter can move."""
    t = np.arange(k)/SR
    amp = np.minimum(1, t/.03)
    amp[held:] *= np.exp(-np.arange(k-held)/(.12*SR))
    sweep = np.minimum(1, t/.07)
    fc = f*(1.5+(7.5*sweep-3.5*np.clip((t-.07)/.25, 0, 1)*sweep)*(.6+.4*v))
    y = np.zeros(k)
    for c in (-7, 7):
        ph = rng.random()+np.cumsum(np.full(k, f*2**(c/1200)))/SR
        for n in range(1, 1+min(32, int(SR*.45/f))):
            r = n*f/fc
            y += np.sin(2*np.pi*n*ph)/n/np.sqrt((1-r*r)**2+(r/1.4)**2+1e-9)
    return y/2*amp*v


def bass_guitar(f, k, held, v):
    """A picked electric bass guitar: a plucked string, a little overdriven, its top end rolled off."""
    y = w.string(f, k, .55)
    env = np.ones(k)
    env[held:] = np.exp(-np.arange(k-held)/(.05*SR))
    return np.tanh(1.8*y)*env*v


def hall(x, wet=.28):
    """A concert hall: four feedback echoes (combs) smeared by two allpass filters, darkened."""
    n = len(x)
    out = np.zeros(n)
    for ms, g in ((35.3, .86), (36.7, .85), (33.8, .87), (32.2, .88)):
        d = int(ms/1000*SR)
        y = np.copy(x)
        for st in range(d, n, d):  # each block depends only on the one before it
            e = min(d, n-st)
            y[st:st+e] += g*y[st-d:st-d+e]
        out += y
    for ms in (5.1, 12.6):
        d = int(ms/1000*SR)
        xi, y = out, np.zeros(n)
        y[:d] = -.5*xi[:d]
        for st in range(d, n, d):
            e = min(d, n-st)
            y[st:st+e] = -.5*xi[st:st+e]+xi[st-d:st-d+e]+.5*y[st-d:st-d+e]
        out = y
    out = w.lowpass(out/4, 6000)
    return x+wet*out


def render(path):
    parts = read_midi(path)
    total = max(s+d for p in parts.values() for s, d, _ in p)
    last = max(s for s, d, _ in parts['B'])
    sec = timing(total)
    n = int((sec(total)+HOLD+4)*SR)
    Lead, Vla, EB, Low, Brs, Tim = (np.zeros(n) for _ in range(6))
    for name in ('D', 'Tr', 'T', 'B'):
        for s, d, p in parts[name]:
            t0, t1 = sec(s), sec(s+d)
            if s >= last-1e-3:
                t1 = t0+HOLD  # the final chord, held
            m = p+KEY-12  # in A minor, an octave lower than written
            v = loud(s, total)
            held = int(max(t1-t0-.03, .08)*SR)
            k = held+int(.6*SR)
            if name == 'D':
                w.put(Lead, t0, saws(w.hz(m), k, held, v))
            elif name == 'Tr':
                w.put(Vla, t0, bowed(w.hz(m), k, held, v))
            elif name == 'T':
                w.put(EB, t0, bass_guitar(w.hz(m-12), k, held, v))
            else:
                w.put(Low, t0, saws(w.hz(max(m, 28)), k, held, v, (-5, 5), .02, .2))
            if name != 'T':
                w.put(Brs, t0, synth_brass(w.hz(m), held+int(.4*SR), held, .45+.35*v)*(.8 if name == 'B' else 1))
    # the snare drums, on the file's drum part
    for s, d, p in parts['tambour']:
        if s >= last-1e-3:
            break
        accent = 1.0 if s % 2 < 1e-3 else .65  # the pavane's long-short-short: the first stroke of each bar the strongest
        w.snare(Tim, sec(s), accent*loud(s, total))
    # a snare roll under the final chord, swelling and then dying away, and a last stroke as the chord is cut off
    t0 = sec(last)
    for i in range(int(HOLD*18)):
        x = i/(HOLD*18)
        w.snare(Tim, t0+i/18+rng.uniform(-.004, .004), .12+.45*np.sin(np.pi*min(1, x*1.4))*(1-x))
    w.snare(Tim, t0+HOLD, 1.0)
    nm = lambda x: x/np.abs(x).max()
    Lead = w.lowpass(Lead, 6000, .8)
    Vla = w.lowpass(Vla, 5000, .8)
    EB = w.lowpass(EB, 1400, .8)
    Low = w.lowpass(Low, 1500, .8)
    mix = .42*nm(Lead)+.22*nm(Vla)+.34*nm(EB)+.32*nm(Low)+.3*nm(Brs)+.36*nm(Tim)
    out = np.tanh(1.1*hall(mix))
    end = int((sec(last)+HOLD+2.0)*SR)  # the final chord and the hall's echo of it, then nothing
    out = out[:end]
    tail = int(1.0*SR)
    out[-tail:] *= np.linspace(1, 0, tail)**2
    return out/np.abs(out).max()*.9


if __name__ == '__main__':
    y = render(MIDI)
    with wave.open(OUT, 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((y*32767).astype('<i2').tobytes())
    print(f'wrote {OUT} ({len(y)/SR:.1f} s)')
