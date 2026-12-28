#!/usr/bin/env python3
"""Make the victory music, sounds/win-music.wav, from a MIDI file of Charpentier's Te Deum prelude.

The piano arrangement in the MIDI file is played twice as fast, as industrial rock:
  lead     the tune (the highest note of each chord): a brass section, three trumpets on the tune (an octave below the
           MIDI file's) and two trombones an octave below them, doubled an octave higher by sawtooth waves (detuned in
           threes and twos, swelling like the brass); in the brass, each player is slightly out of tune and time with
           the others, every note swells in with a small scoop up to pitch, gets brighter the louder it is played, and
           long notes get vibrato
  rhythm   palm-muted power chords (root, fifth and octave) chugging in eighth notes on the bass note of the moment, on a
           second distorted guitar; the inner chord notes ring as gritty pulse-wave stabs
  bass     a picked electric bass driving eighth notes on the same root
  drums    a rock kit: bass drum on beats 1 and 3 and the 'and' of 3, a snare backbeat on 2 and 4 with a touch of
           metallic clank, eighth-note hi-hats, a crash every four bars, a snare fill into the last chord
Everything goes through a short room echo and a saturating master. Needs NumPy and mido (pip install mido).
Run from the repo folder:  python3 tools/make_win_music.py [path/to/prelude.mid]
"""
import os
import sys
import wave

import numpy as np
import mido

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIDI = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'music', 'te-deum-prelude.mid')
OUT = os.path.join(ROOT, 'sounds', 'win-music.wav')
SR = 32000
SPEED = 2.0  # twice the MIDI file's tempo
rng = np.random.default_rng(1690)


def read_midi(path):
    """Notes as (start s, length s, pitch, velocity 0-1), and the time in seconds of every beat, at SPEED."""
    m = mido.MidiFile(path)
    tpb = m.ticks_per_beat
    tempo_at = [(0, 500000)]
    t = 0
    for x in m.tracks[0]:
        t += x.time
        if x.type == 'set_tempo':
            tempo_at.append((t, x.tempo))
    tempo_at.sort()

    def sec(tick):  # ticks to seconds through the tempo changes
        s, last_t, last_tempo = 0.0, 0, tempo_at[0][1]
        for tt, tempo in tempo_at:
            if tt >= tick:
                break
            s += (tt-last_t)*last_tempo/tpb/1e6
            last_t, last_tempo = tt, tempo
        return (s+(tick-last_t)*last_tempo/tpb/1e6)/SPEED
    notes, on = [], {}
    for tr in m.tracks:
        t = 0
        for x in tr:
            t += x.time
            if x.type == 'note_on' and x.velocity > 0:
                on[(x.channel, x.note)] = (t, x.velocity)
            elif x.type in ('note_off', 'note_on') and (x.channel, x.note) in on:
                s, v = on.pop((x.channel, x.note))
                notes.append((sec(s), sec(t)-sec(s), x.note, v/127))
    notes.sort()
    last = max(s+d for s, d, _, _ in notes)
    beats = []
    b = 0
    while sec(b*tpb) <= last+1e-6:
        beats.append(sec(b*tpb))
        b += 1
    return notes, beats


def roles(notes):
    """Split the notes into lead (top of each chord), bass (bottom, below middle C) and stabs (the rest)."""
    by_onset = {}
    for n in notes:
        by_onset.setdefault(round(n[0], 4), []).append(n)
    lead, bass, stabs = [], [], []
    for group in by_onset.values():
        group.sort(key=lambda n: n[2])
        if len(group) == 1:
            (lead if group[0][2] >= 64 else bass).append(group[0])
            continue
        lead.append(group[-1])
        if group[0][2] < 60:
            bass.append(group[0])
            stabs.extend(group[1:-1])
        else:
            stabs.extend(group[:-1])
    return lead, bass, stabs


def hz(m):
    return 440*2**((m-69)/12)


def saw(f, n, ph=0.0):
    """A band-limited sawtooth (PolyBLEP), from -1 to 1."""
    dt = f/SR
    t = (ph+np.arange(n)*dt) % 1
    y = 2*t-1
    a = t < dt  # PolyBLEP correction either side of each wrap
    u = t[a]/dt
    y[a] -= u+u-u*u-1
    b = t > 1-dt
    u = (t[b]-1)/dt
    y[b] -= u*u+u+u+1
    return y


def string(f, n, bright=.5):
    """A plucked string (Karplus-Strong): a burst of noise fed back through a one-sample average, n samples long, tuned
    exactly by resampling. bright (0-1) sets how much of the burst's top end is kept."""
    N = max(2, int(round(SR/f)))
    L = int(n*f/(SR/(N+.5)))+2
    y = np.zeros(L+1)
    burst = rng.uniform(-1, 1, N)
    burst = bright*burst+(1-bright)*np.convolve(burst, np.ones(4)/4, 'same')
    y[1:N+1] = burst
    for st in range(N+1, L+1, N):  # each block depends only on the one before it
        k = min(N, L+1-st)
        y[st:st+k] = .997*.5*(y[st-N:st-N+k]+y[st-N-1:st-N-1+k])
    y = y[1:]
    r = f/(SR/(N+.5))
    return np.interp(np.arange(n)*r, np.arange(len(y)), y)


def pulse(f, n, duty, ph=0.0):
    """A band-limited pulse wave: the difference of two sawtooths."""
    return .5*(saw(f, n, ph)-saw(f, n, (ph+duty) % 1))


def adsr(n, a, d, s, r_from):
    """Attack a s, decay d s to level s, held to sample r_from, then a 0.08 s release."""
    t = np.arange(n)/SR
    env = np.where(t < a, t/a, s+(1-s)*np.exp(-(t-a)/max(d, 1e-3)))
    rel = np.arange(n) >= r_from
    env[rel] *= np.exp(-(np.arange(n)[rel]-r_from)/(.08*SR))
    return env


def lowpass(x, fc, q=.9):
    n = len(x)
    m = 1 << int(np.ceil(np.log2(n+SR)))
    f = np.fft.rfftfreq(m, 1/SR)
    w = f/fc
    h = 1/np.sqrt((1-w*w)**2+(w/q)**2+1e-12)
    return np.fft.irfft(np.fft.rfft(x, m)*h, m)[:n]


def highpass(x, fc):
    n = len(x)
    m = 1 << int(np.ceil(np.log2(n+SR)))
    f = np.fft.rfftfreq(m, 1/SR)
    w = f/fc
    h = w*w/np.sqrt((1-w*w)**2+(w/.8)**2+1e-12)
    return np.fft.irfft(np.fft.rfft(x, m)*h, m)[:n]


def put(bus, t, a):
    i = int(t*SR)
    a = a[:max(0, len(bus)-i)]
    bus[i:i+len(a)] += a


def brass(f, k, held, v, dark=1.0, cents=0.0):
    """One brass player's note, k samples long, held for held samples: additive harmonics whose upper partials grow
    with loudness (the brassy 'blat' of a hard attack), a scoop up to pitch, and vibrato on long notes."""
    f = f*2**(cents/1200)
    t = np.arange(k)/SR
    # loudness: a quick swell with a little overshoot, settling to the held level, then the release
    env = np.minimum(1, t/.035)*(.82+.25*np.exp(-np.maximum(t-.035, 0)/.08))
    env[held:] *= np.exp(-np.arange(k-held)/(.07*SR))
    vib = 1+.005*np.sin(2*np.pi*5.2*t)*np.clip((t-.28)/.2, 0, 1)
    ph = np.cumsum(f*(1-.018*np.exp(-t/.035))*vib)/SR  # the scoop: up to pitch in the first few hundredths of a second
    b = np.clip((.52+.4*v)*env*dark, 0, .93)  # brightness
    y = np.zeros(k)
    for n in range(1, 1+min(18, int(SR*.45/f))):
        y += n**-.5*b**(n-1)*np.sin(2*np.pi*n*ph)
    y += highpass(rng.uniform(-1, 1, k), 2500)*np.exp(-t/.02)*.06  # breath at the start
    return y*env*(.55+.45*v)


def render(path):
    notes, beats = read_midi(path)
    lead, bass, stabs = roles(notes)
    end = max(s+d for s, d, _, _ in notes)
    n = int((end+2.5)*SR)
    T, Tb, Sw, R, S, B, D, H = (np.zeros(n) for _ in range(8))  # trumpets, trombones, saws, rhythm, stabs, bass, drums, cymbals
    for s, d, m, v in lead:
        held = int(max(d-.02, .05)*SR)
        k = held+int(.25*SR)
        for c, dl in ((-7, 0), (0, .008), (8, .014)):  # three trumpets, an octave below the tune as written
            put(T, s+dl, brass(hz(m-12), k, held, v, 1.0, c))
        for c, dl in ((-5, .004), (6, .011)):  # two trombones, an octave below them and a little darker
            put(Tb, s+dl, brass(hz(m-24), k, held, v, .85, c))
        # the same parts an octave higher (the tune as written, and an octave below it), as sawtooth waves: three
        # slightly detuned on the tune and two on the lower line, swelling in and out like the brass
        env = np.minimum(1, np.arange(k)/(.02*SR))*(.85+.15*np.exp(-np.arange(k)/(.1*SR)))
        env[held:] *= np.exp(-np.arange(k-held)/(.07*SR))
        env *= .55+.45*v
        for c in (-6, 0, 6):
            put(Sw, s, saw(hz(m)*2**(c/1200), k, rng.random())*env)
        for c in (-4, 4):
            put(Sw, s, .8*saw(hz(m-12)*2**(c/1200), k, rng.random())*env)
    for s, d, m, v in stabs:
        k = int((d+.25)*SR)
        f = hz(m)
        y = .5*(pulse(f*2**(-7/1200), k, .3, rng.random())+pulse(f*2**(7/1200), k, .3, rng.random()))
        put(S, s, y*adsr(k, .003, .12, .35, int(min(d, .5)*SR))*(.55+.45*v))
    # the bass note of the moment: the last bass note to start, at or before a time
    roots = sorted((s, m) for s, d, m, v in bass)

    def root(t):
        r = roots[0][1]
        for s, m in roots:
            if s > t+1e-4:
                break
            r = m
        while r >= 52:  # keep the power chords and the bass in a low guitar register
            r -= 12
        return r
    last_on = notes[-1][0]
    for i, bt in enumerate(beats[1:], 1):
        nxt = beats[i+1] if i+1 < len(beats) else bt+(bt-beats[i-1])
        for t in (bt, (bt+nxt)/2):
            if t >= last_on-1e-4:
                continue
            r = root(t)
            gap = (nxt-bt)/2
            k = int((gap+.05)*SR)
            for iv in (0, 7, 12):  # power chord: root, fifth, octave, palm-muted (cut short)
                put(R, t, string(hz(r+12+iv), k, .6)*np.exp(-np.arange(k)/(.07*SR))*(.9 if iv == 0 else .7))
            kb = int(gap*.9*SR)
            put(B, t, (saw(hz(r), kb, rng.random())+.6*np.sin(2*np.pi*hz(r)/2*np.arange(kb)/SR))*adsr(kb, .002, .12, .6, int(gap*.75*SR)))
    # the last chord rings out on full power chords, bass and a crash
    r = root(last_on)
    k = int(2.4*SR)
    for iv in (0, 7, 12):
        put(R, last_on, string(hz(r+12+iv), k, .7)*np.exp(-np.arange(k)/(.9*SR)))
    put(B, last_on, (saw(hz(r), k, 0)+.6*np.sin(2*np.pi*hz(r)/2*np.arange(k)/SR))*np.exp(-np.arange(k)/(.8*SR)))
    # drums on the original beats (the MIDI file has a one-beat pickup, so bars start on beat 1)
    for i, bt in enumerate(beats[1:], 1):
        if bt >= last_on-1e-4:
            break
        pos, bar = (i-1) % 4, (i-1)//4
        nxt = beats[i+1] if i+1 < len(beats) else bt+(bt-beats[i-1])
        if pos in (0, 2):
            kick(D, bt, 1.0 if pos == 0 else .85)
        if pos == 2:
            kick(D, (bt+nxt)/2, .6)
        if pos in (1, 3):
            snare(D, bt, .9)
            clank(D, bt, .25)
        if pos == 0 and bar % 4 == 0:
            crash(H, bt, .55)
        for h in (bt, (bt+nxt)/2):
            hat(H, h, .3 if h == bt else .22)
    # the pickup beat, and a fill into the last chord: snare sixteenths, getting louder
    pb = beats[1]-beats[0]
    for q in range(4):
        snare(D, beats[0]+q*pb/4, .35+.15*q)
    fb = [b for b in beats if b < last_on-1e-4][-1]
    step = (last_on-fb)/4
    for q in range(4):
        snare(D, fb+q*step, .45+.15*q)
    crash(H, beats[1], .7)
    crash(H, last_on, 1.0)
    kick(D, last_on, 1.1)
    snare(D, last_on, .8)
    # the buses: shaped, driven and mixed
    Br = T/3+.8*Tb/2
    Br = lowpass(np.tanh(1.6*Br/np.abs(Br).max()), 7500, .8)  # the section, pushed a little, as a big band is miked
    Sw = lowpass(np.tanh(1.4*Sw/np.abs(Sw).max()), 6000, .8)
    Br = .62*Br+.38*Sw
    R = lowpass(np.tanh(5.0*lowpass(R, 5000)), 3600, .8)
    S = np.tanh(1.6*lowpass(S, 3000))
    B = np.tanh(1.8*lowpass(B, 1200, .7))
    D = np.tanh(1.5*D)
    H = highpass(H, 5000)
    mix = .7*Br+.3*R+.16*S+.28*B+.38*D+.35*H
    room = np.zeros(n)  # a short room: three feedback echoes
    for ms, g in ((29, .3), (37, .26), (43, .22)):
        k = int(ms/1000*SR)
        y = np.copy(mix)
        for st in range(k, n, k):
            e = min(k, n-st)
            y[st:st+e] += g*y[st-k:st-k+e]
        room += y-mix
    out = np.tanh(1.2*(mix+.12*room))
    tail = int(1.2*SR)
    out[-tail:] *= np.linspace(1, 0, tail)**2
    return out/np.abs(out).max()*.9


def snare(bus, t, v):
    """A rock snare: a burst of bright noise (the wires) over a short 185 Hz drum-head tone."""
    k = int(.25*SR)
    tt = np.arange(k)/SR
    y = highpass(rng.uniform(-1, 1, k), 1500)*np.exp(-tt/.07)*1.1+np.sin(2*np.pi*185*tt*(1-.25*tt))*np.exp(-tt/.05)*.9
    put(bus, t, np.tanh(1.5*y)*v)


def kick(bus, t, v):
    k = int(.4*SR)
    tt = np.arange(k)/SR
    f = 42+120*np.exp(-tt/.03)
    y = np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-tt/.16)
    y[:int(.003*SR)] += rng.uniform(-1, 1, int(.003*SR))*.8  # the beater's click
    put(bus, t, np.tanh(3*y)*v)


def clank(bus, t, v):
    """A metallic hit: inharmonic ringing partials (like struck sheet metal) over a short burst of noise."""
    k = int(.35*SR)
    tt = np.arange(k)/SR
    y = sum(np.sin(2*np.pi*p*tt+rng.random()*6)*np.exp(-tt/dk) for p, dk in
            ((223, .12), (367, .1), (512, .09), (787, .07), (1123, .05), (1637, .04), (2411, .03)))/3
    y += highpass(rng.uniform(-1, 1, k), 1200)*np.exp(-tt/.05)*1.2
    put(bus, t, np.tanh(2.5*y)*v)


def hat(bus, t, v):
    k = int(.05*SR)
    put(bus, t, rng.uniform(-1, 1, k)*np.exp(-np.arange(k)/(.012*SR))*v)


def crash(bus, t, v):
    k = int(1.6*SR)
    put(bus, t, rng.uniform(-1, 1, k)*np.exp(-np.arange(k)/(.5*SR))*v)


if __name__ == '__main__':
    y = render(MIDI)
    with wave.open(OUT, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((y*32767).astype('<i2').tobytes())
    print(f'wrote {OUT} ({len(y)/SR:.1f} s)')
