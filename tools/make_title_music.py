#!/usr/bin/env python3
"""Make the opening-screen music, sounds/title-music.wav, from a MIDI file of Beethoven's 'Moonlight' Sonata, 3rd movement.

It takes the opening section, from the first rising arpeggio to the held G-sharp, and plays it once as rock, cut to its
first 21 seconds (ending as the held G-sharp fades):
  lead     the right hand's racing arpeggios and repeated notes: an overdriven electric lead guitar, played one note at a
           time as a guitarist picks them (each note stops the last; of notes struck together, the top one), double-tracked
           (two takes a few cents and milliseconds apart), each note a bright plucked string with a little vibrato as it
           holds, through hard overdrive and a guitar-cabinet tone (no low end, a mid-range bump, rolled off above 6 kHz)
  bass     the left hand's low notes: a picked electric bass
  rhythm   palm-muted power chords on each beat, on the bass note of the moment
  accents  the piano's loud chords hit as ringing power chords with a crash, bass drum and snare
  drums    a rock kit locked to the left hand's beat: bass drum on 1 and 3, snare on 2 and 4, eighth-note hi-hats
The MIDI file is a live performance that speeds up and slows down (the middle part is about 10% slower), so every note
is moved onto a strict 168 BPM beat: the performance's own beats are found (the left hand's low notes in the opening,
the eighth-note chords in the middle), each note keeps its place between them, and then snaps to the nearest sixteenth
note. The drums use the same strict beat.
Needs NumPy and mido (pip install mido); uses the instruments in make_win_music.py.
Run from the repo folder:  python3 tools/make_title_music.py [path/to/moonlight-3rd.mid]
"""
import os
import sys
import wave

import numpy as np
import mido

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_win_music as w  # noqa: E402  (the instruments, filters and drums)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIDI = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'music', 'moonlight-sonata-3rd.mid')
OUT = os.path.join(ROOT, 'sounds', 'title-music.wav')
SR = w.SR
START, END = 2.00, 24.03  # the opening section, in seconds of the MIDI file: the loop runs from START up to END
BPM = 168
P = 60/BPM                # one beat (a quarter note), in seconds
HOLD, LOOP = 53, 60       # the held G-sharp falls on beat 53 (bar 14, beat 2); the section is 60 beats (15 bars)
LENGTH = 21.0             # seconds kept: the first 21, the last half second fading out


def read_notes(path):
    m = mido.MidiFile(path)
    notes, on = [], {}
    t = 0.0
    for x in m:  # mido turns ticks into seconds through the tempo changes
        t += x.time
        if x.type == 'note_on' and x.velocity > 0:
            on[(x.channel, x.note)] = (t, x.velocity)
        elif x.type in ('note_off', 'note_on') and (x.channel, x.note) in on:
            s, v = on.pop((x.channel, x.note))
            notes.append((s, t-s, x.note, v/127))
    notes.sort()
    return [n for n in notes if START-1e-3 <= n[0] < END-1e-3]


def merged(times, tol=.05):
    """Onset times with the spread notes of each chord counted once."""
    out = []
    for x in sorted(times):
        if not out or x-out[-1] > tol:
            out.append(x)
    return out


def anchors(notes):
    """(time in the performance, beat number) pairs: where the performer actually played each beat.
    Beats 0-30: the left hand's low notes in bars 1-8; 31: the chord on beat 4 of bar 8; 32: the G-sharp seventh chord
    that opens bar 9; from beat 33 the eighth-note chords of bars 9-13 (two to a beat) and the repeated low G-sharp in
    bar 13; 53: the held G-sharp; and the loop's end at beat 60, where the performance starts the arpeggios again."""
    low = merged(s for s, d, p, v in notes if p <= 40 and s < 13.0)
    eighths = merged(s for s, d, p, v in notes if 13.9 < s < 19.9 and 55 <= p <= 76)
    end8 = merged(s for s, d, p, v in notes if 19.9 < s < 21.6 and p == 56)
    hold = merged(s for s, d, p, v in notes if s > 21.6 and p in (32, 44, 56))[0]
    chord8 = [s for s in merged(s for s, d, p, v in notes if 13.0 < s < 13.9 and v > 95/127)]
    assert len(low) == 31 and len(eighths) == 31 and len(end8) == 9 and len(chord8) >= 2, 'not the expected MIDI file'
    a = [(t, i) for i, t in enumerate(low)]+[(chord8[0], 31), (chord8[-1], 32)]
    a += [(t, 33+i/2) for i, t in enumerate(eighths)]+[(t, 48.5+i/2) for i, t in enumerate(end8)]
    a += [(hold, HOLD), (END, LOOP)]
    return sorted(a)


def to_beat(t, a):
    """A time in the performance, as a (fractional) beat number."""
    ts, bs = zip(*a)
    return float(np.interp(t, ts, bs))


def strict(notes):
    """The notes moved onto the strict beat: (start s, length s, pitch, velocity), from the start of the loop."""
    a = anchors(notes)
    out = []
    for s, d, p, v in notes:
        b0, b1 = to_beat(s, a), to_beat(min(s+d, END), a)
        q = round(b0*4)/4  # and snapped to the nearest sixteenth note, for a tight rock feel
        out.append((q*P, max(.03, (b1-b0)*P), p, v))
    return out


def lead_line(notes):
    """The right hand as a guitarist would pick it: (start, length, pitch, velocity), one note at a time."""
    rh = sorted((s, d, p, v) for s, d, p, v in notes if p >= 47)
    line = []
    for s, d, p, v in rh:
        if line and abs(line[-1][0]-s) < .01:  # struck together: keep the top note
            if p > line[-1][2]:
                line[-1] = (s, d, p, v)
            continue
        line.append((s, d, p, v))
    out = []
    for i, (s, d, p, v) in enumerate(line):
        nxt = line[i+1][0] if i+1 < len(line) else s+d
        while p > 88:  # above a guitar's top fret, an octave down
            p -= 12
        out.append((s, max(.04, min(d, nxt-s)+.012), p, v))
    return out


def guitar_note(f, k, held, cents=0.0):
    """One picked lead-guitar note, k samples long, held for held samples before it is let go."""
    f = f*2**(cents/1200)
    t = np.arange(k)/SR
    y = w.string(f, k, .92)
    # the string kept ringing as an overdriven guitar sustains: a fainter, steadier tone at the same pitch, with vibrato
    # coming in after a fifth of a second
    vib = 1+.004*np.sin(2*np.pi*5.5*t)*np.clip((t-.2)/.15, 0, 1)
    ph = np.cumsum(f*vib/SR)
    body = (np.sin(2*np.pi*ph)+.5*np.sin(4*np.pi*ph)+.25*np.sin(6*np.pi*ph))*.35*(1-np.exp(-t/.03))
    env = np.ones(k)
    env[held:] = np.exp(-np.arange(k-held)/(.03*SR))
    return (y+body)*env


def cabinet(x):
    """A guitar amp's overdrive and speaker cabinet."""
    x = w.highpass(x, 140)
    x = np.tanh(9.0*x)
    x = w.highpass(x, 110)
    mid = w.lowpass(w.highpass(x, 800), 3200)  # the mid-range bump that makes a lead cut through
    x = x+.8*mid
    return w.lowpass(w.lowpass(x, 6000, .7), 7500, .7)


def render(path):
    notes = strict(read_notes(path))
    beats = [b*P for b in range(HOLD)]
    length = LOOP*P
    n = int(length*SR)
    pad = int(3*SR)  # room for tails, folded back onto the start so the loop is seamless
    G, R, B, D, H = (np.zeros(n+pad) for _ in range(5))
    # loud chords: three or more notes struck together, hard
    groups = {}
    for nt in notes:
        groups.setdefault(round(nt[0], 1), []).append(nt)
    accents = sorted(min(s for s, *_ in g) for g in groups.values() if len(g) >= 3 and max(v for *_, v in g) > .67)
    root_notes = sorted((s, p) for s, d, p, v in notes if p < 47)

    def root(t):
        r = root_notes[0][1]
        for s, p in root_notes:
            if s > t+1e-3:
                break
            r = p
        while r >= 47:
            r -= 12
        while r < 35:
            r += 12
        return r
    for s, d, p, v in notes:
        k = int((min(d, .6)+.2)*SR)
        if p < 47:  # left hand: bass guitar
            k = int((min(d, .35)+.1)*SR)
            f = w.hz(p if p >= 31 else p+12)
            y = (w.saw(f, k, w.rng.random())+.6*np.sin(2*np.pi*f/2*np.arange(k)/SR))*w.adsr(k, .002, .1, .6, int(min(d, .3)*SR))
            w.put(B, s, y*(.6+.4*v))
    G2 = np.zeros_like(G)  # the lead guitar's second take
    for s, d, p, v in lead_line(notes):
        f, held = w.hz(p), int(d*SR)
        k = held+int(.12*SR)
        a = .55+.45*v
        w.put(G, s, guitar_note(f, k, held, -6)*a)
        w.put(G2, s+.009, guitar_note(f, k, held, 6)*a)
    for i, b in enumerate(beats):  # rhythm guitar: a palm-muted power chord on each beat
        nxt = beats[i+1] if i+1 < len(beats) else b+.35
        if any(abs(b-a) < .05 for a in accents):
            continue
        r = root(b)
        k = int((min(nxt-b, .4)+.05)*SR)
        for iv in (0, 7, 12):
            w.put(R, b, w.string(w.hz(r+12+iv), k, .6)*np.exp(-np.arange(k)/(.06*SR))*(.9 if iv == 0 else .7))
    for a in accents:  # the piano's loud chords: ringing power chords with a crash
        r = root(a)
        k = int(1.0*SR)
        for iv in (0, 7, 12):
            w.put(R, a, w.string(w.hz(r+12+iv), k, .7)*np.exp(-np.arange(k)/(.35*SR)))
        w.kick(D, a, .9)
        w.snare(D, a, .7)
        w.crash(H, a, .35)
    # the drums, on the strict beat: bass drum on 1 and 3, snare on 2 and 4, eighth-note hi-hats
    for i, b in enumerate(beats):
        if not any(abs(b-a) < .05 for a in accents):
            if i % 2 == 0:
                w.kick(D, b, 1.0 if i % 4 == 0 else .85)
            else:
                w.snare(D, b, .85)
        w.hat(H, b, .3)
        w.hat(H, b+P/2, .22)
    w.crash(H, 0, .6)
    w.crash(H, 32*P, .6)  # bar 9
    # the held G-sharp at the end: a big ringing chord, and the kit stops until the loop comes round
    hold = HOLD*P
    k = int(2.2*SR)
    for iv in (0, 7, 12):
        w.put(R, hold, w.string(w.hz(44+iv), k, .7)*np.exp(-np.arange(k)/(.9*SR)))
    w.put(B, hold, (w.saw(w.hz(32), k, 0)+.6*np.sin(2*np.pi*w.hz(32)/2*np.arange(k)/SR))*np.exp(-np.arange(k)/(.7*SR)))
    w.kick(D, hold, 1.1)
    w.snare(D, hold, .8)
    w.crash(H, hold, 1.0)
    # the buses, as in the victory music
    G = cabinet(G)+cabinet(G2)
    G /= np.abs(G).max()
    R = w.lowpass(np.tanh(5.0*w.lowpass(R, 5000)), 3600, .8)
    B = np.tanh(1.8*w.lowpass(B, 1200, .7))
    D = np.tanh(1.5*D)
    H = w.highpass(H, 5000)
    mix = .5*G+.26*R+.32*B+.38*D+.35*H
    keep = int(LENGTH*SR)
    loop = mix[:keep].copy()
    room = np.zeros(keep)  # a short room: three feedback echoes
    for ms, g in ((29, .3), (37, .26), (43, .22)):
        k = int(ms/1000*SR)
        y = np.copy(loop)
        for st in range(k, keep, k):
            e = min(k, keep-st)
            y[st:st+e] += g*y[st-k:st-k+e]
        room += y-loop
    out = np.tanh(1.2*(loop+.12*room))
    fade = int(.5*SR)
    out[-fade:] *= np.linspace(1, 0, fade)**2
    return out/np.abs(out).max()*.9


if __name__ == '__main__':
    y = render(MIDI)
    with wave.open(OUT, 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((y*32767).astype('<i2').tobytes())
    print(f'wrote {OUT} ({len(y)/SR:.2f} s)')
