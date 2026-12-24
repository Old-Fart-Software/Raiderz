"""Exercise real combat and map drawing without a desktop or audio device."""
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'

import unittest
from unittest.mock import Mock, patch

import pygame
import raiderz as r


class SectorCountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((r.LW, r.LH))

    # No pygame.quit() here: the game caches fonts and surfaces at module level, and the next test class reuses them.

    def setUp(self):
        self.reset_game()

    def reset_game(self):
        with patch.object(r, 'make_neb', return_value=pygame.Surface((1, 1))):
            self.g = r.Game(self.screen, Mock())
        g = self.g
        g.st, g.mode, g.th = 'play', 'keyboard', 0
        g.FL = [[None] * 8 for _ in range(8)]
        g.FL[0][0], g.FL[7][7] = [0, 1, 2], [0]
        g.SB = [[False] * 8 for _ in range(8)]
        # An adjacent base keeps this fleet stationary during the return trip.
        g.SB[1][1] = True
        g.OF = [r.Obj(x=-2, y=0, s=[1])]
        g.spawn(g.FL[0][0])
        for e, p in zip(g.EN, ((0, 0, 200), (2000, 0, 2000), (-2000, 0, 2000))):
            e.p, e.hp, e.cd = p, 1, 99

    def shoot(self, position=None, shots=1):
        p = position if position is not None else self.g.EN[0].p
        for _ in range(shots):
            self.g.LS.append(r.Obj(p=r.sub(p, (0, 0, 100)), v=(0, 0, 4000), l=1))
        self.g.update(.05)

    def assert_count(self, count):
        g = self.g
        self.assertEqual(len(g.FL[0][0] or []), count)
        self.assertEqual(len(g.EN), count)
        self.assertEqual(sum(len(f) for row in g.FL for f in row if f) + sum(len(f.s) for f in g.OF), count + 2)
        with patch.object(r, 'tx', wraps=r.tx) as text:
            g.panel()
        labels = [(str(c.args[1]), c.args[2], c.args[3]) for c in text.call_args_list]
        if count:
            self.assertIn((str(count), 1228, 68), labels, 'Visible sector label must follow the kill')
        else:
            self.assertFalse(any(x == 1228 and y == 68 for _, x, y in labels))
        self.assertIn(('ENEMIES  ' + str(count + 1) + '+', 1574, 750), labels)

    def warp_to(self, x, y):
        g = self.g
        g.mx, g.my = 1206 + x * 46 + 22, 40 + y * 46 + 22
        g.panel_click()
        self.assertEqual(g.st, 'warp')
        g.update(8)
        self.assertEqual(g.ps, [x, y])

    def test_actual_ship_health_requires_the_requested_number_of_hits(self):
        # base hits are Hawk 2, Raider 1, Striker 3, times 1 at skill 1 rising evenly to times 6 at skill 10, rounded
        for skill, kind, hits in ((1, 1, 1), (1, 0, 2), (1, 2, 3), (4, 1, 3), (4, 0, 5), (4, 2, 8), (10, 1, 6), (10, 0, 12), (10, 2, 18)):
            with self.subTest(ship=r.TY[kind].n, skill=skill, hits=hits):
                self.reset_game()
                g = self.g
                g.skill = skill
                g.EN = []
                g.FL[0][0] = [kind]
                g.spawn(g.FL[0][0])
                g.EN[0].p, g.EN[0].cd = (0, 0, 200), 99
                self.assertEqual(g.EN[0].hp, hits)
                for hit in range(1, hits + 1):
                    self.shoot()
                    if hit < hits:
                        self.assert_count(1)
                        self.assertEqual(g.EN[0].hp, hits - hit)
                        self.assertEqual(g.score, 0)
                    else:
                        self.assert_count(0)
                        self.assertEqual(g.score, r.TY[kind].pts + 250)

    def test_each_kill_updates_sector_and_total_labels(self):
        self.assert_count(3)
        for expected in (2, 1, 0):
            self.shoot()
            self.assert_count(expected)
        self.assertIsNone(self.g.FL[0][0])
        self.assertEqual(self.g.score, 100 + 200 + 300 + 250)
        self.g.update(.05)
        self.assertEqual(self.g.score, 850, 'Sector-clear bonus must be awarded once')

    def test_last_kill_updates_count_even_when_player_dies(self):
        self.g.EN = self.g.EN[:1]
        self.g.FL[0][0] = [0]
        self.g.dmg = 95
        self.g.EM = [r.Obj(p=(0, 0, -50), v=(0, 0, 1000), l=1, dm=10)]
        with patch.object(r, 'say'):
            self.shoot()
        self.assertEqual(self.g.st, 'over')
        self.assert_count(0)
        self.assertEqual(self.g.score, 100, 'Player death takes priority over a clear bonus')

    def test_nonfatal_hit_keeps_the_count(self):
        self.g.EN[0].hp = 2
        self.shoot()
        self.assertEqual(self.g.EN[0].hp, 1)
        self.assertEqual(self.g.score, 0)
        self.assert_count(3)

    def test_same_frame_shots_skip_destroyed_ships(self):
        self.g.EN[1].p = self.g.EN[0].p
        self.shoot(shots=3)
        self.assert_count(1)
        self.assertEqual(self.g.FL[0][0], [2])
        self.assertEqual(self.g.score, 300)

    def test_partial_kills_survive_leaving_and_returning(self):
        self.shoot()
        self.assert_count(2)
        self.warp_to(1, 0)
        self.warp_to(0, 0)
        self.assert_count(2)
        self.assertEqual([e.t for e in self.g.EN], [1, 2])

    def test_cleared_sector_remains_empty_after_return(self):
        for _ in range(3):
            self.shoot()
        self.warp_to(1, 0)
        self.warp_to(0, 0)
        self.assertIsNone(self.g.FL[0][0])
        self.assertEqual(self.g.EN, [])
        self.assertEqual(self.g.score, 850)


if __name__ == '__main__':
    unittest.main()
