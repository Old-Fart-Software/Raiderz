#!/usr/bin/env python3
"""Make the opening screen's title, art/title-logo.png: "Raiderz!" spray-painted by hand like graffiti, in reds.

Each letter is drawn as hand-made strokes (an original lettering, slanted and a little wobbly), and each stroke is
sprayed: a dense core along the stroke with soft edges, overspray speckle round it, the paint's colour drifting
between brick red, scarlet and orange-red, a darker rim where the paint is thin, and drips running down from some of
the lower edges, each ending in a bead. Transparent background, 2x the size it's shown at. Needs NumPy and Pillow.
Run from the repo folder:  python3 tools/make_title_logo.py
"""
import math
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'art', 'title-logo.png')
W, H = 1700, 520          # 2x of 780 x 260
BASE, CAP, XH = 380, 150, 240   # baseline, cap height line, x-height line (pixels, y down)
SW = 40                   # stroke width
rng = np.random.default_rng(1979)


def bez(p0, p1, p2, n=24):
    t = np.linspace(0, 1, n)[:, None]
    return (1-t)**2*np.array(p0)+2*(1-t)*t*np.array(p1)+t*t*np.array(p2)


def arc(cx, cy, rx, ry, a0, a1, n=40):
    a = np.radians(np.linspace(a0, a1, n))
    return np.column_stack([cx+rx*np.cos(a), cy-ry*np.sin(a)])


def line(p, q, n=20):
    return np.linspace(p, q, n)


def letters():
    """The strokes of each letter, as point lists, with each letter's advance."""
    L = []
    # R
    x = 0
    L.append(([line((x, BASE), (x+4, CAP)),
               np.vstack([line((x+4, CAP), (x+70, CAP-4), 8), arc(x+70, CAP+48, 52, 50, 90, -90), line((x+70, CAP+100), (x+8, CAP+102), 8)]),
               bez((x+40, CAP+100), (x+80, CAP+150), (x+128, BASE+6))], 140))
    # a
    L.append(([np.vstack([arc(48, (XH+BASE)/2, 50, 72, 70, 380)]), line((102, XH-6), (98, BASE+4))], 128))
    # i
    L.append(([line((10, XH+2), (6, BASE+2)), line((14, XH-66), (12, XH-58), 4)], 52))
    # d
    L.append(([arc(48, (XH+BASE)/2, 50, 72, 70, 380), line((106, CAP-24), (100, BASE+4))], 132))
    # e
    L.append(([np.vstack([line((0, (XH+BASE)/2+4), (100, (XH+BASE)/2-2), 10), arc(50, (XH+BASE)/2, 50, 72, 0, 300)])], 124))
    # r
    L.append(([line((10, XH-4), (4, BASE+4)), bez((8, XH+46), (28, XH-6), (84, XH+6))], 98))
    # z
    L.append(([np.vstack([line((0, XH+4), (98, XH-2), 12), line((98, XH-2), (6, BASE), 14), line((6, BASE), (112, BASE-6), 12)])], 128))
    # !
    L.append(([line((22, CAP-30), (12, BASE-56)), line((8, BASE-6), (8, BASE+2), 4)], 60))
    return L


def main():
    dens = np.zeros((H, W), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    xo, slant = 110, .2   # left margin, forward slant
    lows = []
    for strokes, adv in letters():
        for s in strokes:
            s = np.array(s, float)
            # resample evenly and add a hand's wobble
            seg = np.hypot(*np.diff(s, axis=0).T)
            u = np.concatenate([[0], np.cumsum(seg)])
            n = max(8, int(u[-1]/3))
            t = np.linspace(0, u[-1], n)
            P = np.column_stack([np.interp(t, u, s[:, 0]), np.interp(t, u, s[:, 1])])
            P += np.cumsum(rng.normal(0, .6, P.shape), axis=0)*.35
            P[:, 0] += xo+(BASE-P[:, 1])*slant
            w = SW*(.85+.3*rng.random())
            for k, (x, y) in enumerate(P):
                wk = w*(.92+.16*math.sin(k*.3))
                x0, x1, y0, y1 = int(x-wk*2), int(x+wk*2), int(y-wk*2), int(y+wk*2)
                X, Y = xx[y0:y1, x0:x1], yy[y0:y1, x0:x1]
                r2 = ((X-x)**2+(Y-y)**2)/(wk*.46)**2
                dens[y0:y1, x0:x1] += np.exp(-r2)*.55
                if y > BASE-30:
                    lows.append((x, y, wk))
        xo += adv+26
    # overspray: fine speckle scattered round the paint
    near = np.clip(dens, 0, 3)
    sp = rng.random((H, W)) < (near > .02)*(.06+.05*np.minimum(near, 1))
    blur = np.zeros_like(dens)
    for dy in range(-30, 31, 6):
        for dx in range(-30, 31, 6):
            blur += np.roll(np.roll(dens, dy, 0), dx, 1)
    halo = (blur > .3) & (rng.random((H, W)) < .035)
    dens += (sp | halo)*rng.uniform(.4, 1.2, (H, W))
    # drips: from a few spots on the lower edges, running down, each ending in a bead
    pick = rng.choice(len(lows), size=min(9, len(lows)), replace=False)
    for i in pick:
        x, y, wk = lows[i]
        ln, dw = rng.uniform(25, 95), rng.uniform(4, 7)
        y_end = y+wk*.35+ln
        m = (np.abs(xx-x) < dw*(1-.4*(yy-y)/max(1, ln))) & (yy > y) & (yy < y_end)
        dens += m*1.6
        dens += np.exp(-((xx-x)**2+(yy-y_end)**2)/(dw*.95)**2)*2.2
    a = 1-np.exp(-dens*3.0)
    # colour: drifting between brick red, scarlet and orange-red; thin paint at the rims darker
    nz = np.zeros((H, W), np.float32)
    for sc, amp in ((90, 1), (35, .5)):
        g = rng.random((H//sc+2, W//sc+2))
        gy, gx = np.mgrid[0:H, 0:W]/sc
        i0, j0 = gy.astype(int), gx.astype(int)
        fy, fx = gy-i0, gx-j0
        nz += amp*(g[i0, j0]*(1-fx)*(1-fy)+g[i0, j0+1]*fx*(1-fy)+g[i0+1, j0]*(1-fx)*fy+g[i0+1, j0+1]*fx*fy)
    nz = (nz-nz.min())/(nz.max()-nz.min())
    c1, c2, c3 = np.array([170, 24, 22]), np.array([226, 34, 30]), np.array([240, 78, 40])
    col = np.where(nz[..., None] < .5, c1+(c2-c1)*(nz[..., None]/.5), c2+(c3-c2)*((nz[..., None]-.5)/.5))
    rim = np.clip(1-a, 0, 1)**.7
    col = col*(1-.45*rim[..., None])
    hi = np.clip(dens-2.5, 0, 1)[..., None]*.18  # a little sheen where it's thickest
    col = col+(255-col)*hi
    img = np.dstack([np.clip(col, 0, 255), np.clip(a*255, 0, 255)]).astype(np.uint8)
    # crop to the paint, with a margin
    ys, xs = np.nonzero(a > .03)
    y0, y1, x0, x1 = max(0, ys.min()-8), min(H, ys.max()+8), max(0, xs.min()-8), min(W, xs.max()+8)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    Image.fromarray(img[y0:y1, x0:x1], 'RGBA').save(OUT, optimize=True)
    print(f'wrote {os.path.relpath(OUT, ROOT)} ({x1-x0} x {y1-y0}); baseline at {BASE-y0} px from its top')


if __name__ == '__main__':
    main()
