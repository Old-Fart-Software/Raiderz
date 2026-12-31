"""Fleet movement, starbase destruction and docking in the Python version (no desktop or audio needed):
fleets move by size (4 or more ships every warp, 3 every 2nd, 2 every 3rd), gang up on a starbase and park next to it;
a starbase falls only when every square round it holds a fleet; at most 10 fleets are on the map; and docking needs a
full stop within 200 units, after which a chime and an announcement, the hangar door opening, the repair drone flying
out of it and back in, fuel and damage restored with an announcement, and a last chime and announcement all come in
order, with the controls locked from the first chime to the last word."""
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'

import math
import unittest

import pygame
import raiderz as r


class _Recorder(r._Quiet):
    def __init__(self):
        self.played, self.spoken = [], []

    def play(self, k, v=1, *a, **kw):
        self.played.append(k)

    def voice(self, k, text, low=False):
        self.spoken.append(k)


def grid(v=None):
    return [[v]*8 for _ in range(8)]


class FleetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((r.LW, r.LH))

    def setUp(self):
        self.g = r.Game(self.screen, _Recorder())
        self.g.new_game()

    def where(self, n):
        return next((x, y) for y in range(8) for x in range(8) if self.g.FL[y][x] and len(self.g.FL[y][x]) == n)

    def test_fleets_move_by_size(self):
        g = self.g
        g.SB, g.FL, g.OF = grid(False), grid(), []
        g.SB[4][4] = True
        g.FL[0][0], g.FL[0][7], g.FL[7][0] = [0]*4, [1]*3, [2]*2
        moved = {4: [], 3: [], 2: []}
        for g.wpN in range(1, 7):
            before = {n: self.where(n) for n in (4, 3, 2)}
            g.move_fleets(False)
            for n in (4, 3, 2):
                if self.where(n) != before[n]:
                    moved[n].append(g.wpN)
        self.assertEqual(moved[3], [2, 4, 6])
        self.assertEqual(moved[2], [3, 6])
        self.assertEqual(moved[4], [1, 2, 3])  # every warp until it parks next to the starbase
        x, y = self.where(4)
        self.assertEqual(max(abs(x-4), abs(y-4)), 1)

    def test_starbase_falls_only_when_surrounded(self):
        g = self.g
        g.SB, g.FL, g.OF, g.ps = grid(False), grid(), [], [7, 0]
        g.SB[3][3] = g.SB[6][6] = True
        around = [(3+dx, 3+dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy]
        for x, y in around[:7]:
            g.FL[y][x] = [0, 0]
        g.check_bases(True)
        self.assertTrue(g.SB[3][3])
        x, y = around[7]
        g.FL[y][x] = [0, 0]
        g.check_bases(True)
        self.assertFalse(g.SB[3][3])

    def test_at_most_ten_fleets_on_the_map_and_they_surround_a_starbase(self):
        g = self.g
        g.SB, g.FL, g.ps = grid(False), grid(), [7, 7]
        g.SB[3][3] = True
        g.OF = [r.Obj(x=-1-(i % 4), y=i % 8, s=[0]*4) for i in range(16)]
        most = 0
        for g.wpN in range(1, 61):
            g.move_fleets(True)
            most = max(most, sum(1 for row in g.FL for c in row if c))
            if not g.SB[3][3]:
                break
        self.assertLessEqual(most, 10)
        self.assertFalse(g.SB[3][3])

    def test_blocked_fleet_gets_room_instead_of_going_round(self):
        """Three fleets parked on the west side of a starbase and a fourth arriving from the west: the parked ones slide
        along the ring to open a square for it, and it never walks round the far side."""
        g = self.g
        g.SB, g.FL, g.OF, g.ps = grid(False), grid(), [], [7, 7]
        g.SB[3][4] = True
        A = [0]*4
        g.FL[2][3], g.FL[3][3], g.FL[4][3], g.FL[3][1] = [1]*2, [1]*3, [2]*2, A
        seen = []
        for g.wpN in range(1, 4):
            g.move_fleets(False)
            seen.append(next((x, y) for y in range(8) for x in range(8) if g.FL[y][x] is A))
        x, y = seen[-1]
        self.assertEqual(max(abs(x-4), abs(y-3)), 1)  # next to the starbase
        self.assertTrue(all(px <= 4 for px, _ in seen))  # and never on its far (east) side
        self.assertEqual(sum(1 for r in g.FL for c in r if c), 4)  # nobody lost or doubled

    def test_four_ship_fleets_by_skill(self):
        """A third of the fleets have 4 ships at skill 1-3, half at 4, three quarters at 8 and above; the rest are split
        evenly between 2 and 3 ships."""
        g = self.g
        for skill, want4 in ((1, 4), (3, 4), (4, 6), (6, 8), (7, 10), (8, 11), (10, 15)):
            g.skill = skill
            g.new_game()
            sizes = [len(c) for r_ in g.FL for c in r_ if c]+[len(o.s) for o in g.OF]
            self.assertEqual(sizes.count(4), want4, skill)
            self.assertLessEqual(abs(sizes.count(3)-sizes.count(2)), 1)

    def test_starbases_start_apart(self):
        for _ in range(30):
            self.g.new_game()
            bs = [(x, y) for y in range(8) for x in range(8) if self.g.SB[y][x]]
            for i, a in enumerate(bs):
                for b in bs[i+1:]:
                    self.assertGreaterEqual(max(abs(a[0]-b[0]), abs(a[1]-b[1])), 2)


class DockingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((r.LW, r.LH))

    def setUp(self):
        self.clock = [1000.0]
        self._now = r.now
        r.now = lambda: self.clock[0]
        g = self.g = r.Game(self.screen, _Recorder())
        g.new_game()
        g.EN, g.FL[g.ps[1]][g.ps[0]] = [], None
        g.BASE = r.Obj(b=True, p=r.ad(g.cam.p, g.cam.f, 190), r=(1, 0, 0), u=(0, 1, 0), f=(0, 0, -1), ang=0.0, inn=False, dn=7)
        r.turn(g.BASE, .6, .2, 0)
        g.fuel, g.dmg = 30.0, 60.0

    def tearDown(self):
        r.now = self._now

    def run_for(self, seconds, dt=1/60):
        for _ in range(round(seconds/dt)):
            self.clock[0] += dt
            self.g.frame(dt)

    def test_no_docking_while_moving(self):
        g = self.g
        g.th = 1
        g.BASE.p = r.ad(g.cam.p, g.cam.f, 60)
        self.run_for(.2)
        self.assertIsNone(g.DK)
        self.assertEqual(g.fuel < 31, True)

    def test_drone_work_spots_by_damage(self):
        for d, n in ((0, 1), (24, 1), (25, 4), (49, 4), (50, 6), (74, 6), (75, 9), (100, 9)):
            L = r.dk_spots(d)
            self.assertEqual(len(L), n, d)
            self.assertEqual(L[0], r.DKMID)
            for a, b in zip(L, L[1:]):
                self.assertNotEqual(a, b)
            low = [p for p in L[1::2]]  # every other spot is low, with the drone's lower arms below the window
            self.assertTrue(all(p[1] < -10 for p in low))

    def test_no_docking_out_of_range(self):
        g = self.g
        g.th = 0
        g.BASE.p = r.ad(g.cam.p, g.cam.f, 230)
        self.run_for(.2)
        self.assertIsNone(g.DK)

    def test_docking_with_the_repair_drone(self):
        g = self.g
        g.th = 0
        self.run_for(.1)
        D = g.DK
        self.assertEqual((D.ph, g.audio.played.count('bell')), ('bell', 1))
        f0 = g.cam.f
        self.run_for(1.3)
        self.assertEqual(g.audio.spoken, ['vdock'])
        seen, door, lock, facing, fd, spots = [], {}, [], [], [], set()
        g.key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_w))  # no speeding off
        g.mode, g.mx, g.my = 'mouse', r.VW-10, 10                       # nor steering
        for _ in range(60*90):
            self.clock[0] += 1/60
            g.frame(1/60)
            if not g.DK:
                break
            D = g.DK
            if not seen or seen[-1] != D.ph:
                seen.append(D.ph)
                door[D.ph] = D.dO
            lock.append(g.dk_lock())
            if D.ph == 'turn':
                facing.append(D.e.f)
            if D.ph == 'work':
                fd.append((g.fuel, g.dmg))
                spots.add(D.si)
        self.assertIsNone(g.DK)
        self.assertEqual(seen, ['bell', 'open', 'emerge', 'out', 'work', 'wait', 'turn', 'back', 'enter', 'close', 'bell2'])
        # 60% damage: it works in the middle and then 5 more places, and fuel and damage come back as it goes
        self.assertEqual(spots, set(range(6)))
        self.assertEqual(fd[0], (30, 60))
        self.assertTrue(all(b[0] >= a[0] and b[1] <= a[1] for a, b in zip(fd, fd[1:])))
        self.assertTrue(30 < fd[len(fd)//2][0] < 100 and 0 < fd[len(fd)//2][1] < 60)
        self.assertEqual(door['emerge'], 1.0)   # the door opens before the drone comes out
        self.assertEqual(door['work'], 0.0)     # and is shut while it works
        self.assertEqual(door['enter'], 1.0)    # and open again for it to go home
        self.assertTrue(all(lock))
        self.assertEqual((g.th, g.cam.f), (0, f0))
        self.assertEqual((g.fuel, g.dmg), (100, 0))
        self.assertEqual(g.audio.spoken, ['vdock', 'vrep', 'vdepart'])
        self.assertEqual(g.audio.played.count('bell'), 2)
        self.assertTrue(any(k.startswith('rbuzz') or k in ('rwhir', 'rcrack') for k in g.audio.played))
        self.assertTrue(any(k in ('ddrill', 'dhammer', 'dsander') for k in g.audio.played))  # its tools
        # it turns round slowly: no big jump from one frame to the next, but a big turn overall
        steps = [math.acos(max(-1, min(1, r.dot(a, b)))) for a, b in zip(facing, facing[1:])]
        self.assertLess(max(steps), .05)
        self.assertGreater(math.acos(max(-1, min(1, r.dot(facing[0], facing[-1])))), 1.5)
        g.key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_w))  # free to fly again
        self.assertEqual(g.th, 1)

if __name__ == '__main__':
    unittest.main()
