#!/usr/bin/env python3
"""Record the game's spoken lines into sounds/ with the open-source eSpeak NG speech engine.

voice-fuel.wav      "Fuel status critical!" in a female voice
voice-damage.wav    "Damage status critical!" in the same voice, lower
voice-starbase.wav  "A Starbase has been destroyed." in a male voice
voice-hull.wav      "Hull integrity lost. Ship destroyed." in the lower female voice (your ship is destroyed)
voice-lastbase.wav  "The last Starbase has been destroyed." in the male voice (the last starbase is lost)
voice-fallen.wav    "The Federation has fallen." in the male voice, a little lower (straight after it)
voice-repaired.wav  "Fuel status full. Damage repaired." in the female voice (when the repair drone is done)
voice-dockready.wav "Docking sequence initiated." then, a second later, "Prepare to accept repair drone." in the female
                    voice (docking starts)
voice-depart.wav    "It is now safe to depart." in the female voice (docking ends)

The games play these recordings, so the warnings speak on every computer, whether or not it has a speech system
switched on. Needs NumPy and the espeakng_loader package (pip install espeakng_loader), which carries eSpeak NG itself.
Run from the repo folder:  python3 tools/make_voice_lines.py [file names, to record only those]
(eSpeak's female voices come out slightly differently on each run, so record only the lines you are changing.)
"""
import ctypes
import os
import wave

import numpy as np
import espeakng_loader

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sounds')
# file, words (a | marks a one-second pause), voice (eSpeak's US English with its third female or third male voice),
# pitch (0-99)
LINES = (('voice-fuel.wav', 'Fuel status critical!', 'en-us+f3', 62),
         ('voice-damage.wav', 'Damage status critical!', 'en-us+f3', 30),
         ('voice-starbase.wav', 'A Starbase has been destroyed.', 'en-us+m3', 38),
         ('voice-hull.wav', 'Hull integrity lost. Ship destroyed.', 'en-us+f3', 30),
         ('voice-lastbase.wav', 'The last Starbase has been destroyed.', 'en-us+m3', 38),
         ('voice-fallen.wav', 'The Federation has fallen.', 'en-us+m3', 30),
         ('voice-repaired.wav', 'Fuel status full. Damage repaired.', 'en-us+f3', 62),
         ('voice-dockready.wav', 'Docking sequence initiated. | Prepare to accept repair drone.', 'en-us+f3', 62),
         ('voice-depart.wav', 'It is now safe to depart.', 'en-us+f3', 62))
RATE_WPM = 150

lib = ctypes.cdll.LoadLibrary(espeakng_loader.get_library_path())
SR = lib.espeak_Initialize(2, 0, espeakng_loader.get_data_path().encode(), 0)  # 2 = synchronous, samples come to us
samples = []
CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)


@CB
def collect(wav, n, events):
    if n > 0:
        samples.append(np.ctypeslib.as_array(wav, (n,)).copy())
    return 0


lib.espeak_SetSynthCallback(collect)


def speak(text, voice, pitch):
    samples.clear()
    lib.espeak_SetVoiceByName(voice.encode())
    lib.espeak_SetParameter(1, RATE_WPM, 0)  # rate, words a minute
    lib.espeak_SetParameter(3, pitch, 0)     # pitch
    lib.espeak_SetParameter(4, 40, 0)        # pitch range: a little flatter, like a ship's computer
    b = text.encode()
    lib.espeak_Synth(b, len(b)+1, 0, 0, 0, 0, None, None)
    lib.espeak_Synchronize()
    return np.concatenate(samples).astype(np.float64)/32768


def finish(y):
    """Trim the silence round the words, soften the start and end, add a short room echo, and level it to 0.85 peak."""
    k = np.nonzero(np.abs(y) > .01)[0]
    y = y[max(0, k[0]-int(.005*SR)):k[-1]+int(.05*SR)]
    for d, g in ((.045, .18), (.09, .08)):  # two faint echoes: the voice sounds as if it is in the cockpit
        n = int(d*SR)
        y = np.concatenate([y, np.zeros(n)])
        y[n:] += g*y[:-n].copy()
    f = int(.01*SR)
    y[:f] *= np.linspace(0, 1, f)
    y[-f:] *= np.linspace(1, 0, f)
    return y/np.abs(y).max()*.85


if __name__ == '__main__':
    import sys
    only = set(sys.argv[1:])
    for name, text, voice, pitch in LINES:
        if only and name not in only:
            continue
        parts = []
        for k, part in enumerate(text.split('|')):  # each part spoken on its own, with a second's pause between
            p = speak(part.strip(), voice, pitch)
            i = np.nonzero(np.abs(p) > .01)[0]
            if k:
                parts.append(np.zeros(SR))
            parts.append(p[max(0, i[0]-int(.005*SR)):i[-1]+int(.05*SR)])
        y = finish(np.concatenate(parts))
        with wave.open(os.path.join(OUT, name), 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((y*32767).astype('<i2').tobytes())
        print('wrote', name, f'({len(y)/SR:.2f} s)')
