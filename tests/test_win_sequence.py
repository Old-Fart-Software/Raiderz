"""The victory sequence: the ship coasts on out of your control while explosions finish, and the summary appears a
line at a time, 2 s apart, each with a close-range explosion sound. Runs without a desktop or audio."""
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'

import unittest

import pygame
import raiderz as r


class _Recorder(r._Quiet):
    def __init__(self):
        self.played = []

    def play(self, k, v=1, *a, **kw):
        self.played.append((k, v))


class WinSequenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((r.LW, r.LH))

    def setUp(self):
        self.clock = [1000.0]
        self._now = r.now
        r.now = lambda: self.clock[0]
        self.g = r.Game(self.screen, _Recorder())
        g = self.g
        g.new_game()
        # one enemy left in the whole game, about to be destroyed
        g.OF = []
        g.FL = [[None]*8 for _ in range(8)]
        g.FL[g.ps[1]][g.ps[0]] = [0]
        g.EN = []
        g.spawn(g.FL[g.ps[1]][g.ps[0]])
        g.th = 0

    def tearDown(self):
        r.now = self._now

    def run_for(self, seconds, dt=1/60):
        for _ in range(round(seconds/dt)):
            self.clock[0] += dt
            self.g.frame(dt)

    def test_lines_appear_every_two_seconds_with_explosions(self):
        g = self.g
        g.EN[0].hp = 0
        g.EN[0].dead = 1
        g.EN = []
        g.update(1/60)  # the sector is clear: the game is won
        self.assertEqual(g.st, 'win')
        g.audio.played.clear()
        p0, PT0 = g.cam.p, len(g.PT)
        steps = []
        self.run_for(.5)
        for _ in range(9):  # at 0.5 s, 1.5 s ... 8.5 s
            steps.append(g.winStep)
            self.run_for(1)
        self.assertEqual(steps, [0, 0, 1, 1, 2, 2, 3, 3, 4])
        self.assertEqual(g.audio.played, [('boom', 1)]*4)
        self.assertGreater(r.vlen(r.sub(g.cam.p, p0)), 1500)  # it coasted on at speed 2 (200 units a second)

    def test_no_control_and_no_early_continue(self):
        g = self.g
        g.EN = []
        g.update(1/60)
        self.assertEqual(g.st, 'win')
        f0, th0 = g.cam.f, g.th
        g.mode, g.mx, g.my = 'mouse', r.VW-10, 10  # mouse far to the right would turn the ship in play
        self.run_for(2)
        self.assertEqual(g.cam.f, f0)
        g.key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_w))
        g.key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        g.mx, g.my = 200, 200
        g.mouse_down()
        self.assertEqual((g.st, g.th, g.paused), ('win', th0, False))
        self.run_for(7.5)
        g.key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        self.assertEqual(g.st, 'title')


    def test_opening_screen_drifts_with_background_ahead(self):
        """Back on the opening screen after a game, the background picture is straight ahead and the stars stream past
        (speed 3) with no steering."""
        g = self.g
        r.turn(g.cam, 2.2, .4, 0)  # the ship ends the game facing well away from the picture
        g.mode, g.mx, g.my = 'mouse', r.VW-10, 10
        g.abort_game()
        self.assertEqual(g.st, 'title')
        f0, p0 = g.cam.f, g.cam.p
        self.run_for(1)
        self.assertEqual(g.bgD, tuple(g.cam.f))
        self.assertEqual(g.cam.f, f0)
        self.assertAlmostEqual(r.vlen(r.sub(g.cam.p, p0)), 300, delta=10)


if __name__ == '__main__':
    unittest.main()
