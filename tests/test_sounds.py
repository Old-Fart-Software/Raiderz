"""The Python version's sounds: every synthesized sound renders, and the sound system prepares all of them plus the
recordings and music from the sounds folder (with SDL's dummy audio driver, so no sound card is needed). A mistake in
any one sound stops the rest from being prepared, which leaves the whole game silent, so this catches it."""
import os
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'

import time
import unittest

import numpy as np
import pygame

import raiderz as r


class SoundTests(unittest.TestCase):
    def test_every_synthesized_sound_renders(self):
        S = r.render_sfx()
        for k in ('laser', 'dock', 'door', 'clunk', 'bell', 'rwhir', 'rcrack'):
            self.assertIn(k, S)
        for k, a in S.items():
            self.assertTrue(len(a) > 0 and np.isfinite(a).all(), k)

    def test_sound_system_prepares_everything(self):
        pygame.mixer.init(r.SR, -16, 2, 1024)
        try:
            a = r.Audio()
            self.assertTrue(a.ok)
            want = ('laser', 'door', 'clunk', 'bell', 'vfuel', 'vdamage', 'vhull', 'vrep', 'vdock', 'vdepart', 'vlast', 'vfallen',
                    'ddrill', 'dhammer', 'dsander')
            t = time.time()
            while time.time()-t < 240 and not (all(k in a.snd for k in want) and a.music):
                time.sleep(.5)
            for k in want:
                self.assertIn(k, a.snd)
            self.assertTrue(a.music)
        finally:
            pygame.mixer.quit()


if __name__ == '__main__':
    unittest.main()
