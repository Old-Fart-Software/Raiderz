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
        self.run_for(1/60)  # (no explosion left to wait for: the music starts at once)
        self.assertNotEqual(g.winAt, r.math.inf)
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


    def test_victory_waits_for_the_last_explosion(self):
        """The victory music and summary wait until the last enemy's explosion has burned out, and start then."""
        g = self.g
        played = []
        g.audio.play_music = played.append
        g.boom(r.ad(g.cam.p, g.cam.f, 800), 1.3)  # the last enemy blowing up
        g.EN = []
        g.update(1/60)
        self.assertEqual(g.st, 'win')
        t = 0.0
        while g.PT:
            self.assertEqual(played, [])  # silent while the explosion lasts
            self.run_for(.1)
            t += .1
        self.assertGreater(t, 2.5)  # its debris burned for a while
        self.assertEqual(played, ['coda'])  # and the music started as it went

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


    def test_losing_plays_the_loss_music(self):
        """Losing the ship, or the last starbase, starts the loss music."""
        g = self.g
        played = []
        g.audio.play_music = played.append
        g.dmg = 100
        g.update(1/60)
        self.assertEqual((g.st, g.overMsg, played), ('over', 'SHIP DESTROYED', ['loss']))
        g.new_game()
        played.clear()
        g.SB = [[None]*8 for _ in range(8)]
        g.FL[g.ps[1]][g.ps[0]] = [0]
        g.EN = []
        g.update(1/60)
        self.assertEqual((g.st, g.overMsg, played), ('over', 'ALL STARBASES DESTROYED', ['loss']))


    def _lose_ship(self):
        g = self.g
        g.kills, g.th = 7, 5
        g.dmg = 100
        g.update(1/60)
        self.assertEqual((g.st, g.lossK), ('over', 'ship'))

    def test_ship_destroyed_sequence(self):
        """The wreck tumbles out of your control, the voice speaks, the summary appears a line at a time with far-off
        explosions, and you can continue only once it is all up."""
        g = self.g
        spoken = []
        g.audio.voice = lambda k, text, low=False: spoken.append(k)
        self._lose_ship()
        g.audio.played.clear()
        f0 = g.cam.f
        g.key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_w))
        self.assertEqual(g.th, 5)
        steps = []
        self.run_for(.5)
        for _ in range(9):  # at 0.5 s, 1.5 s ... 8.5 s
            steps.append(g.lossStep)
            self.run_for(1)
        self.assertEqual(steps, [0, 0, 1, 1, 2, 2, 3, 3, 4])
        self.assertEqual(spoken, ['vhull'])
        self.assertEqual(g.audio.played.count(('boom', .45)), 4)
        self.assertNotEqual(g.cam.f, f0)  # tumbling
        g.key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        self.assertEqual(g.st, 'title')

    def test_enemies_keep_flying_round_the_wreck(self):
        """Enemies left in the sector keep flying round the drifting wreck, but no longer fire."""
        g = self.g
        g.EN = []
        g.spawn([0, 1, 2])
        g.EM = []
        self._lose_ship()
        p0 = [e.p for e in g.EN]
        self.run_for(4)
        self.assertEqual(len(g.EN), 3)
        self.assertTrue(all(r.vlen(r.sub(e.p, q)) > 500 for e, q in zip(g.EN, p0)))
        self.assertEqual(g.EM, [])

    def test_no_early_continue_after_a_loss(self):
        g = self.g
        self._lose_ship()
        self.run_for(5)
        g.key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))
        g.mx, g.my = 200, 200
        g.mouse_down()
        self.assertEqual(g.st, 'over')

    def test_last_starbase_sequence(self):
        """The last starbase lost: no ordinary starbase alarm, the lost starbases light up on the map one by one, the
        ship powers down to a stop, and the two voices speak in turn."""
        g = self.g
        spoken = []
        g.audio.voice = lambda k, text, low=False: spoken.append((k, round(r.now()-g.lossAt, 1)))
        g.SB = [[None]*8 for _ in range(8)]
        g.SB[2][2] = True
        g.SBlost = [(5, 5), (1, 6)]
        g.FL = [[None]*8 for _ in range(8)]
        for y in (1, 2, 3):  # fleets in all 8 squares round the last starbase, and the player not next to it
            for x in (1, 2, 3):
                if (x, y) != (2, 2):
                    g.FL[y][x] = [0]
        g.ps = [7, 7]
        g.check_bases(True)
        g.FL[7][7] = [0]  # and the player's sector just cleared
        g.EN = []
        g.th = 6
        g.audio.played.clear()
        g.update(1/60)
        self.assertEqual((g.st, g.lossK, g.SBlost[-1]), ('over', 'bases', (2, 2)))
        self.assertNotIn(('sbbeep', 1), g.audio.played)
        self.run_for(9.5)
        self.assertEqual(g.lossMap, 3)
        self.assertEqual(g.audio.played.count(('dun', 1)), 3)
        self.assertEqual(g.pwr, 0)
        self.assertEqual(spoken, [('vlast', .7), ('vfallen', 4.0)])


if __name__ == '__main__':
    unittest.main()
