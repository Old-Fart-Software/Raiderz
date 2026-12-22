"""Enemy speed by skill level, and the How To Play screen (whose pictures draw enemy ships), without a desktop or audio."""
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'

import unittest

import pygame
import raiderz as r


class EnemyMotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((r.LW, r.LH))

    # No pygame.quit() here: the game caches fonts and surfaces at module level, and the next test class reuses them.

    def setUp(self):
        self.g = r.Game(self.screen, r._Quiet())
        self.g.new_game()

    def test_speed_is_base_plus_skill_level(self):
        """Hawk 4 to 9, Raider 5 to 10, Striker 7 to 12 from skill 1 to 10, in even steps, at 100 units a second per step."""
        g = self.g
        for skill in (1, 5, 10):
            g.skill = skill
            for t, base in enumerate((3, 4, 6)):
                want = (base+1+5*(skill-1)/9)*100
                self.assertAlmostEqual(g.e_spd(t), want)
                g.EN = []
                g.spawn([t])
                e = g.EN[0]
                # far away, flying away from the player: no dodging, no afterburner, steady speed
                g.cam.p = (0, 0, 0)
                e.p, e.f, e.r, e.u = (0, 0, 20000), (0, 0, 1), (1, 0, 0), (0, 1, 0)
                e.sm, e.js, e.abc, e.mode, e.bd, e.mt, e.cd = 1.0, 1.0, 99.0, 'brk', (0, 0, 1), 99.0, 99.0
                z0 = e.p[2]
                g.upd_enemy(e, .01)
                self.assertAlmostEqual(r.vlen(r.sub(e.p, (0, 0, z0)))/.01, want, delta=1)

    def test_fleet_count_by_skill_level(self):
        """6 fleets at skill 1-3, 12 at 4-6, 15 at 7-9 and 20 at 10, counting those still off the map."""
        g = self.g
        for skill, want in ((1, 6), (3, 6), (4, 12), (6, 12), (7, 15), (9, 15), (10, 20)):
            g.skill = skill
            for _ in range(5):
                g.new_game()
                on_map = sum(1 for row in g.FL for c in row if c)
                self.assertEqual(on_map+len(g.OF), want, f'skill {skill}')

    def test_how_to_play_opens(self):
        g = self.g
        g.ht_show()
        g.ht_draw(1/60)
        self.assertTrue(g.ht)


if __name__ == '__main__':
    unittest.main()
