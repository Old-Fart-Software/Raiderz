"""Sparks and smoke from the instrument panel: one short each time damage passes another 20%, each running until its
sparks and smoke have died away; repairs reset the count."""
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'

import unittest

import pygame

import raiderz as r


class _Recorder(r._Quiet):  # no sound, but notes what was played
    def __init__(self):
        self.played, self.spoken = [], []

    def play(self, k, v=1, *a, **kw):
        self.played.append(k)

    def voice(self, k, text, low=False):
        self.spoken.append(k)


class CockpitFxTests(unittest.TestCase):
    def setUp(self):
        pygame.display.init()
        pygame.font.init()
        self.clock = [1000.0]
        r.now = lambda: self.clock[0]
        self.g = g = r.Game(pygame.display.set_mode((r.LW, r.LH)), _Recorder())
        g.new_game()
        g.EN, g.FL[g.ps[1]][g.ps[0]], g.th, g.st = [], None, 0, 'play'

    def run_for(self, s):
        for _ in range(int(s*60)):
            self.clock[0] += 1/60
            self.g.frame(1/60)

    def test_a_short_for_each_20_percent(self):
        g = self.g
        g.dmg = 15.0
        self.run_for(.1)
        self.assertEqual(len(g.CFX), 0)
        g.dmg = 22.0
        self.run_for(.5)
        self.assertEqual(len(g.CFX), 1)
        self.assertTrue(g.CFX[0].sp and g.CFX[0].sm)  # sparks and smoke
        self.assertIn('zap', g.audio.played)
        g.dmg = 41.0
        self.run_for(.1)
        self.assertEqual(len(g.CFX), 2)
        self.run_for(7)  # each runs until its animation is done
        self.assertEqual(len(g.CFX), 0)
        g.dmg = 0.0  # repaired: the next 20% shorts the panel again
        self.run_for(.1)
        g.dmg = 25.0
        self.run_for(.1)
        self.assertEqual(len(g.CFX), 1)


if __name__ == '__main__':
    unittest.main()
