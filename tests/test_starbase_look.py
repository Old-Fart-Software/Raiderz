"""The Python version's starbase and drone lettering and shading: every letter the name plates use has a rounded
outline, the starbase's name lands on its pods' drums for each base number, cut neatly at the drum's panels, and the
starbase has a smooth-shading normal at every corner of every face."""
import os
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'

import unittest

import numpy as np

import raiderz as r


class StarbaseLookTests(unittest.TestCase):
    def test_every_label_letter_has_a_rounded_outline(self):
        for ch in set('EARTHFEDERATIONSTARBASEREPAIRDRONE0123456789'):
            shapes = r.glyph_shapes(ch)
            self.assertTrue(shapes, ch)
            for p in shapes:
                a = np.array(p)
                self.assertGreaterEqual(len(a), 16, ch)  # round ends at the least
                self.assertTrue(np.isfinite(a).all(), ch)
                self.assertTrue((a >= -1e-9).all() and (a[:, 0] <= 4+r.RW+1e-9).all() and (a[:, 1] <= 7+r.RW+1e-9).all(), ch)

    def test_the_name_lands_on_the_drums_for_each_base(self):
        drums = [k for k in r.SBM.d0]
        for n in (1, 2, 3, 4):
            r.base_label(n)
            fills = [e for k in drums for e in r.SBM.d[k] if e[0] == 'q']
            self.assertGreater(len(fills), 200, n)
            for e in fills:  # every piece lies within its own panel
                q = np.array(e[1])
                self.assertTrue((q >= -1e-6).all() and (q <= 1+1e-6).all(), n)
        r.base_label(1)

    def test_drone_plate_is_lettered(self):
        r.drone_label(12)
        for k, _ in r.DRM.lab:
            self.assertGreater(sum(1 for e in r.DRM.d[k] if e[0] == 'q'), 20)
        r.drone_label(1)

    def test_starbase_has_smooth_corner_normals(self):
        cn = r.SBM.cn
        self.assertEqual(cn.shape, (len(r.SBM.f), 4, 3))
        L = np.linalg.norm(cn, axis=2)[r.SBM.mask]
        self.assertTrue(np.allclose(L, 1, atol=1e-6))


if __name__ == '__main__':
    unittest.main()
