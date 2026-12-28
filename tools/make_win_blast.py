"""Write sounds/win-blast.wav: the loud, crunchy explosion of the victory summary, rendered by raiderz.win_blast from the
same enemy-explosion recipe the game uses. The desktop game renders it itself at start-up; the browser version embeds
this file (as MP3). Run from the repo folder: python3 tools/make_win_blast.py"""
import os
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import raiderz as r  # noqa: E402

a = r.render_sfx()['bigboom']
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sounds', 'win-blast.wav')
with wave.open(out, 'wb') as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(r.SR)
    w.writeframes((np.clip(a, -1, 1)*32767).astype('<i2').tobytes())
print('wrote', os.path.normpath(out), round(len(a)/r.SR, 2), 's')
