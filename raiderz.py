#!/usr/bin/env python3
"""Raiderz - standalone desktop edition (Python + pygame).

A port of Raiderz.html, the browser game by David W. Irish, using Claude AI.

Desktop setup: CPython 3.13; python -m pip install -r requirements.txt.
Optional on Linux: speech-dispatcher (spd-say) or espeak-ng for spoken alerts.

Run with the virtual environment's Python; see README.md for OS commands.
Starts fullscreen; add --windowed to start in a window.
Keys: F11 toggles fullscreen, Esc leaves fullscreen (or closes How To Play), P pauses.
"""
import math
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time

import numpy as np

os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
import pygame  # noqa: E402

LW, LH, VW, CX, CY, F = 1600, 900, 1180, 590, 450, 720
SR = 44100
_T0 = time.perf_counter()


def now():
    return time.perf_counter() - _T0


# ---------------------------------------------------------------- vectors
def dot(a, b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def cr(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def vlen(a): return math.sqrt(a[0]*a[0]+a[1]*a[1]+a[2]*a[2])
def ad(a, b, s=1.0): return (a[0]+b[0]*s, a[1]+b[1]*s, a[2]+b[2]*s)
def sub(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def mul(a, s): return (a[0]*s, a[1]*s, a[2]*s)
def rnd(a, b): return a+random.random()*(b-a)
def cl(v, a, b): return max(a, min(b, v))


def nm(a):
    ln = vlen(a) or 1
    return (a[0]/ln, a[1]/ln, a[2]/ln)


def rv(s): return mul(nm((rnd(-1, 1), rnd(-1, 1), rnd(-1, 1))), s)


def rotV(v, ax, t):
    c, s = math.cos(t), math.sin(t)
    k = cr(ax, v)
    d = dot(ax, v)*(1-c)
    return (v[0]*c+k[0]*s+ax[0]*d, v[1]*c+k[1]*s+ax[1]*d, v[2]*c+k[2]*s+ax[2]*d)


def turn(o, yw, pt, rl):
    r, u, f = o.r, o.u, o.f
    if yw:
        f = rotV(f, u, yw); r = rotV(r, u, yw)
    if pt:
        f = rotV(f, r, -pt); u = rotV(u, r, -pt)
    if rl:
        u = rotV(u, f, rl); r = rotV(r, f, rl)
    f = nm(f)
    u = nm(ad(u, f, -dot(u, f)))
    o.f, o.u, o.r = f, u, cr(u, f)


def fade_edges(a):
    """Fade the outer 18% of a picture (h x w x 3 array) to black, and dim it a little, so it melts into space."""
    h, w = a.shape[:2]
    def ramp(n):
        t = np.clip(np.minimum(np.arange(n), np.arange(n)[::-1])/(n*.18), 0, 1)
        return (t*t*(3-2*t)).astype(np.float32)
    m = ramp(h)[:, None]*ramp(w)[None, :]*.92
    return (a.astype(np.float32)*m[:, :, None]).astype(np.uint8)


def make_fixed_sky():
    """The fixed stars: a sphere of distant stars all round, of random colours (blue-white through white and yellow to
    orange and red) and brightnesses (many faint, a few bright with a glow), with small faint nebulae among them. They're
    directions, not places, so like the sector's picture (part of the same sky, laid over them) they turn as you turn
    but never come closer or pass you, however you fly, fight or dock. The same sky every game, from the same seeded
    random sequence (mulberry32) as Raiderz.html, so both versions show the same stars."""
    st = [0x52414944]

    def R():
        a = st[0] = (st[0]+0x6D2B79F5) & 0xFFFFFFFF
        t = ((a ^ (a >> 15))*(1 | a)) & 0xFFFFFFFF
        t = (((t+(((t ^ (t >> 7))*(61 | t)) & 0xFFFFFFFF)) & 0xFFFFFFFF) ^ t) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF)/4294967296

    def dirv():
        z = 2*R()-1
        p = 6.2832*R()
        q = math.sqrt(1-z*z)
        return (q*math.cos(p), q*math.sin(p), z)
    PAL = [(.2, (170, 190, 255)), (.35, (235, 240, 255)), (.2, (255, 245, 215)), (.12, (255, 225, 160)),
           (.09, (255, 190, 130)), (.04, (255, 150, 120))]

    def col():
        u = R()
        for w, c in PAL:
            u -= w
            if u < 0:
                return c
        return PAL[1][1]
    D, B, C = [], [], []
    for _ in range(5000):
        d = dirv()
        b = .28+.72*R()**4
        D.append(d)
        B.append(b)
        C.append(col())
    NC = [(255, 90, 140), (120, 150, 255), (90, 220, 200), (190, 110, 255), (255, 150, 90)]
    nb = []
    # each nebula: 3 to 6 overlapping soft clouds of one colour, 2 to 5 degrees across, within about 3 degrees
    for _ in range(20):
        c = dirv()
        cc = NC[math.floor(R()*len(NC))]
        n = 3+math.floor(R()*4)
        A = nm(cr(c, (0, 0, 1) if abs(c[2]) < .9 else (1, 0, 0)))
        Bv = cr(c, A)
        for _ in range(n):
            ox, oy = (R()-.5)*.09, (R()-.5)*.09
            nb.append((nm(ad(ad(c, A, ox), Bv, oy)), .03+.05*R(), cc, .08+.12*R()))
    return np.array(D), np.array(B), np.array(C, float), nb


FIXED_SKY = None  # made at start-up (make_fixed_sky)


def sky_zoom(e):
    """How far the view of the fixed stars has spread out from the middle, e seconds into a warp."""
    if e < 4:
        return 1+14*(e/4)**2.5
    t = cl((e-4)/4, 0, 1)
    return .03+.97*(1-(1-t)*(1-t))


class Obj:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def hexc(c):
    if len(c) == 4:
        c = '#'+''.join(ch*2 for ch in c[1:])
    return tuple(int(c[i:i+2], 16) for i in (1, 3, 5))


# ---------------------------------------------------------------- 3D ship models
GLOWC = {(255, 160, 74), (255, 106, 26), (255, 122, 42)}  # engine glow colours: Hawk, Raider, Striker


def glow_prep(M):
    """Engine glows: faces in a glow colour are self-lit at a flickering brightness (M.gl marks them), and each engine (glow
    faces that share corners) gets a soft additive halo: M.gp = [(x, y, z, radius, colour)] in model units."""
    M.gl = np.array([tuple(c) in GLOWC for _, c in M.f])
    cs = []
    for k, (ii, c) in enumerate(M.f):
        if not M.gl[k]:
            continue
        hit = [q for q in cs if any(i in q['ix'] for i in ii)]
        q = hit[0] if hit else {'ix': set(), 'col': tuple(c)}
        if not hit:
            cs.append(q)
        for o in hit[1:]:
            q['ix'] |= o['ix']
            cs.remove(o)
        q['ix'] |= set(ii)
    M.gp = []
    for q in cs:
        vs = np.array([M.v[i] for i in q['ix']], float)
        m = vs.mean(0)
        M.gp.append((float(m[0]), float(m[1]), float(m[2]), float(np.linalg.norm(vs-m, axis=1).max()), q['col']))


_HALO = []


def ab_start(e):
    """Start an afterburner burn in a random hard-turn direction."""
    a = rnd(0, 6.283)
    e.ab, e.ax, e.ay = rnd(1.4, 2), math.cos(a)*1.6, math.sin(a)*1.6


def halo_tex():
    """A 128 x 128 radial glow, 1 at the centre, .45 at 35% out, 0 at the edge (as the browser's gradient)."""
    if not _HALO:
        n = 128
        yy, xx = np.mgrid[0:n, 0:n]
        r = np.hypot(xx-n/2+.5, yy-n/2+.5)/(n/2)
        a = np.where(r < .35, 1-r/.35*.55, np.clip(.45*(1-(r-.35)/.65), 0, 1))
        v = (np.clip(a, 0, 1)*255).astype(np.uint8)
        _HALO.append(pygame.surfarray.make_surface(np.dstack([v, v, v]).swapaxes(0, 1)))
    return _HALO[0]


class Model:
    def __init__(self, s, r):
        self.v, self.f, self.s, self.r = [], [], s, r
        # per face index: g = (ring, segment) on round hulls, p = part tag, d = detail lines (see hawk_detail)
        self.g, self.p, self.d = {}, {}, {}

    def finish(self):
        self.V = np.array(self.v, float)*self.s
        n = len(self.f)
        idx = np.zeros((n, 4), int)
        mask = np.zeros((n, 4), bool)
        for k, (ii, _) in enumerate(self.f):
            idx[k, :len(ii)] = ii
            mask[k, :len(ii)] = True
        self.idx, self.mask = idx, mask
        self.cnt = mask.sum(1)
        self.cols = np.array([c for _, c in self.f], float)
        self.faces = [ii for ii, _ in self.f]


def smooth_normals(M, cos_t=.6):
    """Corner normals for smooth shading (M.cn: faces x 4 x 3, in model space). Each corner's normal is the average of
    the normals of the faces round that vertex that meet this face at less than about 53 degrees, so curved surfaces
    (the globe, the pods' drums, the rings' and spokes' tubes) shade smoothly across their panels while creases (a pod's
    flat end, a flange's rim) stay sharp."""
    V = np.array(M.v, float)
    a, b, c = V[M.idx[:, 0]], V[M.idx[:, 1]], V[M.idx[:, 2]]
    n = np.cross(b-a, c-a)
    n /= np.linalg.norm(n, axis=1)[:, None]+1e-12
    vf = {}
    for k, ii in enumerate(M.faces):
        for i in ii:
            vf.setdefault(i, []).append(k)
    cn = np.repeat(n[:, None, :], 4, 1)
    for k, ii in enumerate(M.faces):
        for m, i in enumerate(ii):
            g = n[vf[i]]
            s = g[g@n[k] > cos_t].sum(0)
            cn[k, m] = s/(np.linalg.norm(s)+1e-12)
    M.cn = cn


def bands(pts, ts, cuts):
    """A convex polygon (pts, with ts = each corner's distance along a direction) cut across that direction at each
    distance in cuts (rising): the pieces, in order, with any that are empty left as []."""
    out = []
    for t0 in cuts:
        lo, hi, tl, th = [], [], [], []
        n = len(pts)
        for m in range(n):
            p, tp, tn = pts[m], ts[m], ts[(m+1) % n]
            if tp < t0:
                lo.append(p); tl.append(tp)
            else:
                hi.append(p); th.append(tp)
            if (tp < t0) != (tn < t0):
                q = pts[(m+1) % n]
                f = (t0-tp)/(tn-tp)
                x = (p[0]+(q[0]-p[0])*f, p[1]+(q[1]-p[1])*f)
                lo.append(x); hi.append(x); tl.append(t0); th.append(t0)
        out.append(lo if len(lo) >= 3 else [])
        pts, ts = hi, th
        if len(pts) < 3:
            break
    out.append(pts if len(pts) >= 3 else [])
    return out


def poly(M, p, c):
    b = len(M.v)
    M.v.extend([list(q) for q in p])
    M.f.append(([b+k for k in range(len(p))], hexc(c)))


def box(M, x, y, z, w, h, l, c):
    b = len(M.v)
    for a in (-1, 1):
        for d in (-1, 1):
            for e in (-1, 1):
                M.v.append([x+a*w, y+d*h, z+e*l])
    for q in ([0, 1, 3, 2], [4, 5, 7, 6], [0, 1, 5, 4], [2, 3, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5]):
        M.f.append(([b+k for k in q], hexc(c)))


def mir(M, p, c):
    poly(M, p, c)
    poly(M, [[-v[0], v[1], v[2]] for v in p], c)


def ell(M, cx, cy, cz, rx, ry, L, seg, rg, pw, cf):
    """A stretched sphere along z: rx, ry half width/height, L half length; pw < 1 gives a pointed football, .5 round ends."""
    b = len(M.v)
    M.v.append([cx, cy, cz-L])
    for i in range(1, rg):
        t = i/rg
        r = math.sin(math.pi*t)**pw
        z = cz-L+2*L*t
        for j in range(seg):
            a = j/seg*6.2832
            M.v.append([cx+math.cos(a)*rx*r, cy+math.sin(a)*ry*r, z])
    M.v.append([cx, cy, cz+L])
    V = lambda i, j: b+1+(i-1)*seg+(j % seg)
    T = b+1+(rg-1)*seg
    for j in range(seg):
        M.g[len(M.f)] = (0, j)
        M.f.append(([b, V(1, j+1), V(1, j)], hexc(cf(0, j))))
        M.g[len(M.f)] = (rg-1, j)
        M.f.append(([T, V(rg-1, j), V(rg-1, j+1)], hexc(cf(rg-1, j))))
        for i in range(1, rg-1):
            M.g[len(M.f)] = (i, j)
            M.f.append(([V(i, j), V(i, j+1), V(i+1, j+1), V(i+1, j)], hexc(cf(i, j))))


def lathe(M, cx, cy, cz, rx, ry, pr, seg, cf):
    """A lathe-turned shape along z: pr = [(z offset, radius factor), ...] from tail tip to nose tip."""
    b, n = len(M.v), len(pr)
    M.v.append([cx, cy, cz+pr[0][0]])
    for i in range(1, n-1):
        for j in range(seg):
            a = j/seg*6.2832
            M.v.append([cx+math.cos(a)*rx*pr[i][1], cy+math.sin(a)*ry*pr[i][1], cz+pr[i][0]])
    M.v.append([cx, cy, cz+pr[n-1][0]])
    V = lambda i, j: b+1+(i-1)*seg+(j % seg)
    T = b+1+(n-2)*seg
    for j in range(seg):
        M.g[len(M.f)] = (0, j)
        M.f.append(([b, V(1, j+1), V(1, j)], hexc(cf(0, j))))
        M.g[len(M.f)] = (n-2, j)
        M.f.append(([T, V(n-2, j), V(n-2, j+1)], hexc(cf(n-2, j))))
        for i in range(1, n-2):
            M.g[len(M.f)] = (i, j)
            M.f.append(([V(i, j), V(i, j+1), V(i+1, j+1), V(i+1, j)], hexc(cf(i, j))))


# original pod length, a tube with pointed ends
POD = [(-2.4, 0), (-2, .55), (-1.6, .85), (-1.2, 1), (.8, 1), (1.1, 1), (1.6, .85), (2, .55), (2.4, 0)]


def hs(a, b):
    """Repeatable pseudo-random 0..1 from two numbers."""
    n = math.sin(a*127.1+b*311.7)*43758.5453
    return n-math.floor(n)


def mixc(a, b, t):
    return tuple(round(a[i]+(b[i]-a[i])*t) for i in range(3))


# Panel detail drawn over a model's faces. M.d[face] lists lines drawn across it: (u0, v0, u1, v1, rgb, width), where u runs
# around a hull ring and v along it toward the nose or the rim (0..1 over the face), or (a, b, rgb, width) between two of the
# model's extra, face-less vertices a and b, for markings that must keep their shape; widths are model units.
DPG, DPB = (124, 130, 140), (20, 22, 26)


# a small line font for painted signs: each glyph is a list of polylines [x0, y0, x1, y1, ...] on a grid with the
# baseline at y 0, x-height 4, capitals 6 and descenders to -2
FONT = {"a":[[4,4,4,0],[4,3,3,4,1,4,0,3,0,1,1,0,3,0,4,1]],"c":[[4,3,3,4,1,4,0,3,0,1,1,0,3,0,4,1]],
        "d":[[4,6,4,0],[4,3,3,4,1,4,0,3,0,1,1,0,3,0,4,1]],"e":[[0,2,4,2,4,3,3,4,1,4,0,3,0,1,1,0,3,0,4,1]],"f":[[3,6,2,6,1,5,1,0],[0,4,3,4]],
        "g":[[4,4,4,-1,3,-2,1,-2,0,-1],[4,3,3,4,1,4,0,3,0,1,1,0,3,0,4,1]],"h":[[0,6,0,0],[0,3,1,4,3,4,4,3,4,0]],"i":[[.5,4,.5,0],[.5,5.5,.5,6]],
        "l":[[.5,6,.5,0]],"n":[[0,4,0,0],[0,3,1,4,3,4,4,3,4,0]],"o":[[1,0,0,1,0,3,1,4,3,4,4,3,4,1,3,0,1,0]],
        "p":[[0,4,0,-2],[0,3,1,4,3,4,4,3,4,1,3,0,1,0,0,1]],"r":[[0,4,0,0],[0,3,1,4,3,4]],"s":[[4,3,3,4,1,4,0,3,1,2,3,2,4,1,3,0,1,0,0,1]],
        "t":[[1,6,1,1,2,0,3,0],[0,4,3,4]],"u":[[0,4,0,1,1,0,3,0,4,1],[4,4,4,0]],"w":[[0,4,1,0,2,3,3,0,4,4]],"y":[[0,4,2,0],[4,4,1,-2,0,-2]],
        "E":[[4,6,0,6,0,0,4,0],[0,3,3,3]],"F":[[4,6,0,6,0,0],[0,3,3,3]],"W":[[0,6,1,0,2.5,4,4,0,5,6]],":":[[.5,4,.5,3.5],[.5,0,.5,.5]],
        "'":[[.5,6,.5,4.5]],"!":[[.5,6,.5,2],[.5,.5,.5,0]],"-":[[0,2.5,3,2.5]]}


def d_line(M, k, u0, v0, u1, v1, c, w):
    M.d.setdefault(k, []).append((u0, v0, u1, v1, c, w))


def d_pipe(M, k, u0, v0, u1, v1):
    """A gray pipe in a black casing."""
    d_line(M, k, u0, v0, u1, v1, DPB, .1)
    d_line(M, k, u0, v0, u1, v1, DPG, .055)


def d_seam(M, k, u0, v0, u1, v1, c=DPB):
    d_line(M, k, u0, v0, u1, v1, c, .03)


def d_hatch(M, k, u0, v0, u1, v1, c=DPB):
    d_seam(M, k, u0, v0, u1, v0, c); d_seam(M, k, u1, v0, u1, v1, c)
    d_seam(M, k, u1, v1, u0, v1, c); d_seam(M, k, u0, v1, u0, v0, c)


def d_mark(M, k, p, q, c, w, sd=0):
    """A model-space line from p to q on face k; its ends become extra vertices of M. sd = 1 or -1 draws it only when the face
    is seen from that side of its normal (for single-sheet wings), 0 from both."""
    i = len(M.v)
    M.v.extend([list(p), list(q)])
    M.d.setdefault(k, []).append((i, i+1, c, w, sd) if sd else (i, i+1, c, w))


def f_norm(M, k):
    a, b, e = (M.v[i] for i in M.f[k][0][:3])
    u = [b[n]-a[n] for n in range(3)]
    v = [e[n]-a[n] for n in range(3)]
    return [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]


def on_plane(M, k, x, z):
    a, n = M.v[M.f[k][0][0]], f_norm(M, k)
    return [x, a[1]-(n[0]*(x-a[0])+n[2]*(z-a[2]))/n[1], z]


def f_size(M, k):
    """A face's size in model units along u and along v, so round things stay round on stretched faces."""
    ii = M.f[k][0]
    a, b, d = M.v[ii[0]], M.v[ii[1]], M.v[ii[3]]
    return math.dist(a, b), math.dist(a, d)


def d_round(M, k, u, v, r, c=DPB):
    """A round hatch, radius r."""
    lu, lv = f_size(M, k)
    for n in range(12):
        a0, a1 = n/12*6.2832, (n+1)/12*6.2832
        d_line(M, k, u+r*math.cos(a0)/lu, v+r*math.sin(a0)/lv, u+r*math.cos(a1)/lu, v+r*math.sin(a1)/lv, c, .03)


def d_square(M, k, u, v, h, c=DPB):
    """A square hatch, half-side h."""
    lu, lv = f_size(M, k)
    d_hatch(M, k, u-h/lu, v-h/lv, u+h/lu, v+h/lv, c)


# A rounded 1970s-computer-style alphabet, an original design: each glyph is strokes along centre lines in a 4 x 7 box
# (y up), RW wide, with round ends and rounded corners. A stroke is a flat list x, y, r, x, y, r, ...: r is how round
# that corner is (0 sharp); a stroke that ends where it starts is a closed loop. RADV: the advance from one letter to
# the next, in the same units, where a glyph's outer edge runs 0 to 4+RW across and 0 to 7+RW up.
RW, RADV, _Q = 1.5, 6.7, 1.6
RND = {'O': [[0, 0, _Q, 4, 0, _Q, 4, 7, _Q, 0, 7, _Q, 0, 0, _Q]],
       '0': [[0, 0, _Q, 4, 0, _Q, 4, 7, _Q, 0, 7, _Q, 0, 0, _Q], [1.3, 2.2, 0, 2.7, 4.8, 0]],
       'D': [[0, 0, 0, 0, 7, 0, 4, 7, 2.2, 4, 0, 2.2, 0, 0, 0]],
       'P': [[0, 0, 0, 0, 7, 0, 4, 7, _Q, 4, 3.3, _Q, 0, 3.3, 0]],
       'R': [[0, 0, 0, 0, 7, 0, 4, 7, _Q, 4, 3.3, _Q, 0, 3.3, 0], [2, 3.3, 0, 4, 0, 0]],
       'B': [[0, 0, 0, 0, 7, 0, 3.4, 7, 1.5, 3.4, 3.6, 1.5, 0, 3.6, 0], [0, 3.6, 0, 4, 3.6, _Q, 4, 0, _Q, 0, 0, 0]],
       'E': [[4, 7, 0, 0, 7, _Q, 0, 0, _Q, 4, 0, 0], [0, 3.5, 0, 3, 3.5, 0]],
       'F': [[4, 7, 0, 0, 7, _Q, 0, 0, 0], [0, 3.5, 0, 3, 3.5, 0]],
       'A': [[0, 0, 0, 0, 7, _Q, 4, 7, _Q, 4, 0, 0], [0, 3, 0, 4, 3, 0]],
       'N': [[0, 0, 0, 0, 7, 0, 4, 0, 0, 4, 7, 0]],
       'T': [[0, 7, 0, 4, 7, 0], [2, 7, 0, 2, 0, 0]],
       'H': [[0, 0, 0, 0, 7, 0], [4, 0, 0, 4, 7, 0], [0, 3.5, 0, 4, 3.5, 0]],
       'I': [[2, 0, 0, 2, 7, 0], [1, 7, 0, 3, 7, 0], [1, 0, 0, 3, 0, 0]],
       'S': [[4, 7, 0, 0, 7, _Q, 0, 3.5, _Q, 4, 3.5, _Q, 4, 0, _Q, 0, 0, 0]],
       '1': [[.9, 5.6, 0, 2.4, 7, 0, 2.4, 0, 0], [.9, 0, 0, 3.9, 0, 0]],
       '2': [[0, 7, 0, 4, 7, _Q, 4, 3.5, _Q, 0, 3.5, _Q, 0, 0, _Q, 4, 0, 0]],
       '3': [[0, 7, 0, 4, 7, _Q, 4, 0, _Q, 0, 0, 0], [1.3, 3.5, 0, 4, 3.5, 0]],
       '4': [[0, 7, 0, 0, 3, _Q, 4, 3, 0], [3, 7, 0, 3, 0, 0]],
       '5': [[4, 7, 0, 0, 7, 0, 0, 3.8, 0, 4, 3.8, _Q, 4, 0, _Q, 0, 0, 0]],
       '6': [[4, 7, 0, 0, 7, _Q, 0, 0, _Q, 4, 0, _Q, 4, 3.6, _Q, 2, 3.6, 0], [2, 3.6, 0, 0, 3.6, 0]],
       '7': [[0, 7, 0, 4, 7, 0, 1.6, 0, 0]],
       '8': [[.3, 3.6, 1.4, 3.7, 3.6, 1.4, 3.7, 7, 1.4, .3, 7, 1.4, .3, 3.6, 1.4], [0, 0, _Q, 4, 0, _Q, 4, 3.6, _Q, 0, 3.6, _Q, 0, 0, _Q]],
       '9': [[2, 3.5, 0, 0, 3.5, _Q, 0, 7, _Q, 4, 7, _Q, 4, 0, _Q, 0, 0, 0], [4, 3.5, 0, 2, 3.5, 0]]}
_RG = {}


def _pieces(st):
    """A stroke as open runs of (x, y, r), split at its sharp corners; a closed loop with none is cut in two."""
    p = [tuple(st[n:n+3]) for n in range(0, len(st), 3)]
    if len(p) > 2 and p[0][:2] == p[-1][:2]:
        p = p[:-1]
        s = next((i for i, q in enumerate(p) if q[2] == 0), None)
        if s is None:
            n, h = len(p), len(p)//2
            m1 = ((p[0][0]+p[1][0])/2, (p[0][1]+p[1][1])/2, 0)
            m2 = ((p[h][0]+p[(h+1) % n][0])/2, (p[h][1]+p[(h+1) % n][1])/2, 0)
            runs = [[m1]+p[1:h+1]+[m2], [m2]+p[h+1:]+[p[0], m1]]
        else:
            q = p[s:]+p[:s]
            runs = [q+[q[0]]]
    else:
        runs = [p]
    out = []
    for q in runs:
        cur = [q[0]]
        for i in range(1, len(q)):
            cur.append(q[i])
            if 0 < i < len(q)-1 and q[i][2] == 0:
                out.append(cur)
                cur = [q[i]]
        out.append(cur)
    return out


def _fillet(q):
    """The run's centre line with each rounded corner turned into an arc."""
    n = len(q)
    if n < 3:
        return [c[:2] for c in q]
    L = [math.hypot(q[i+1][0]-q[i][0], q[i+1][1]-q[i][1]) for i in range(n-1)]
    t = [0.0]*n
    for i in range(1, n-1):
        if q[i][2] > 0:
            ax, ay = (q[i][0]-q[i-1][0])/L[i-1], (q[i][1]-q[i-1][1])/L[i-1]
            bx, by = (q[i+1][0]-q[i][0])/L[i], (q[i+1][1]-q[i][1])/L[i]
            th = math.acos(max(-1, min(1, ax*bx+ay*by)))
            t[i] = q[i][2]*math.tan(th/2)
    for i in range(1, n-1):
        if t[i]:
            t[i] = min(t[i], L[i-1]*(.5 if t[i-1] else 1), L[i]*(.5 if t[i+1] else 1))
    out = [q[0][:2]]
    for i in range(1, n-1):
        x, y = q[i][:2]
        if not t[i]:
            out.append((x, y))
            continue
        ax, ay = x-(x-q[i-1][0])/L[i-1]*t[i], y-(y-q[i-1][1])/L[i-1]*t[i]
        bx, by = x+(q[i+1][0]-x)/L[i]*t[i], y+(q[i+1][1]-y)/L[i]*t[i]
        for m in range(7):
            s = m/6
            out.append(((1-s)**2*ax+2*(1-s)*s*x+s*s*bx, (1-s)**2*ay+2*(1-s)*s*y+s*s*by))
    out.append(q[-1][:2])
    return out


def _outline(p, hw):
    """The outline of a stroke hw either side of centre line p, with round ends."""
    n = len(p)
    d = [(p[i+1][0]-p[i][0], p[i+1][1]-p[i][1]) for i in range(n-1)]
    d = [(x/math.hypot(x, y), y/math.hypot(x, y)) for x, y in d]
    nr = [(-y, x) for x, y in d]
    lf, rt = [], []
    for i in range(n):
        a, b = nr[max(0, i-1)], nr[min(n-2, i)]
        mx, my = a[0]+b[0], a[1]+b[1]
        m = math.hypot(mx, my)
        k = hw/max(.35, m/2)/m
        lf.append((p[i][0]+mx*k, p[i][1]+my*k)); rt.append((p[i][0]-mx*k, p[i][1]-my*k))

    def cap(c, a0):
        return [(c[0]+hw*math.cos(a0-math.pi*m/8), c[1]+hw*math.sin(a0-math.pi*m/8)) for m in range(1, 8)]
    e, s = nr[-1], nr[0]
    return lf+cap(p[-1], math.atan2(e[1], e[0]))+rt[::-1]+cap(p[0], math.atan2(-s[1], -s[0]))


def glyph_shapes(ch):
    """Glyph ch's filled outlines, each a list of (x, y): the glyph's outer edge runs 0 to 4+RW across, 0 to 7+RW up."""
    if ch not in _RG:
        hw = RW/2
        _RG[ch] = [[(x+hw, y+hw) for x, y in _outline(_fillet(q), hw)] for st in RND.get(ch, ()) for q in _pieces(st)]
    return _RG[ch]


def d_fill(M, k, q, c):
    """A filled shape on face k, corners in face coordinates [(u, v), ...]."""
    M.d.setdefault(k, []).append(('q', q, c))


def d_text(M, k, L, s, x, y, h, c):
    """s painted on face k in the rounded letters (RND), h high, from (x, y) in a frame laid on the face: L maps (x, y)
    in model units to face coordinates."""
    kk = h/(7+RW)
    for ch in s:
        for p in glyph_shapes(ch):
            d_fill(M, k, [L(x+px*kk, y+py*kk) for px, py in p], c)
        x += RADV*kk


def txt_w(s, h):
    return h/(7+RW)*(RADV*len(s)-(RADV-4-RW))


def round_rect(x0, y0, x1, y1, rr):
    """A rectangle with corners rounded rr, as a list of (x, y)."""
    out = []
    for cx, cy, a0 in ((x1-rr, y0+rr, -math.pi/2), (x1-rr, y1-rr, 0), (x0+rr, y1-rr, math.pi/2), (x0+rr, y0+rr, math.pi)):
        out += [(cx+rr*math.cos(a0+math.pi/2*m/5), cy+rr*math.sin(a0+math.pi/2*m/5)) for m in range(6)]
    return out


def d_rrect(M, k, L, x0, y0, x1, y1, rr, c):
    """A rectangle with rounded corners in a frame laid on the face (L, as d_text)."""
    d_fill(M, k, [L(x, y) for x, y in round_rect(x0, y0, x1, y1, rr)], c)


def d_burn(M, k, u, v, w):
    """A laser burn: a scorched halo, a black core and a few splash streaks (very short wide lines draw as dots)."""
    lu, lv = f_size(M, k)
    d_line(M, k, u, v, u+.004, v, mixc(w, (48, 38, 30), .45), .26)
    d_line(M, k, u, v, u+.004, v, (22, 18, 16), .11)
    for n in range(5):
        a, ln = hs(k, 80+n)*6.283, .12+.12*hs(k, 90+n)
        d_line(M, k, u, v, u+math.cos(a)*ln/lu, v+math.sin(a)*ln/lv, mixc(w, (22, 18, 16), .6), .025)


def d_smudge(M, k, u, v, w):
    """A soft dark smudge: a few short, wide, faint strokes."""
    lu, lv = f_size(M, k)
    c = mixc(w, (40, 40, 44), .22)
    for n in range(3):
        a, ln = hs(k, 100+n)*6.283, .08+.1*hs(k, 110+n)
        d_line(M, k, u, v, u+math.cos(a)*ln/lu, v+math.sin(a)*ln/lv, c, .18+.1*hs(k, 120+n))


def z_mark(M, k, C, A, B, R, sd):
    """A red Z in a yellow ring on face k: centre C, letter rightward A and upward B (unit, in the face's plane), radius R;
    sd as for d_mark."""
    def P(a, b):
        return [C[n]+A[n]*a+B[n]*b for n in range(3)]
    for c, w in ((DPB, .12), ((236, 190, 40), .07)):
        for n in range(16):
            a0, a1 = n/16*6.2832, (n+1)/16*6.2832
            d_mark(M, k, P(R*math.cos(a0), R*math.sin(a0)), P(R*math.cos(a1), R*math.sin(a1)), c, w, sd)
    h = R*.48
    Z = [(-h, h), (h, h), (-h, -h), (h, -h)]
    for n in range(3):
        d_mark(M, k, P(*Z[n]), P(*Z[n+1]), (200, 40, 36), .09, sd)


def hawk_detail(M):
    """Gray and black piping on the Hawk's white hull, and weathered paint."""
    GR = (88, 80, 66)
    for k, (ii, c) in enumerate(M.f):
        lt = sum(c)/3
        if c[0] == 255 and c[1] == 160:  # engine glow stays clean
            continue
        # grime: patchy, heavier toward the engines; now and then a newer, cleaner panel
        zc = sum(M.v[i][2] for i in ii)/len(ii)
        aft = cl((1.5-zc)/7, 0, 1)
        if hs(k, 2) < .12:
            w = mixc(c, (255, 255, 255), .05)
        else:
            w = mixc(c, GR, (.04+.12*hs(k, 1)+.1*aft)*(1 if lt > 170 else .5))
        M.f[k] = (ii, w)
        if k not in M.g or len(ii) < 4:
            continue
        i, j = M.g[k]
        part = M.p.get(k)
        if part == 'n':  # nose
            if lt < 170:
                if c[2] > c[0]:  # canopy frame
                    if j > 2:
                        d_line(M, k, 0, 0, 0, 1, DPG, .04)
                    if i == 5:
                        d_line(M, k, 0, 0, 1, 0, DPG, .04)
            else:
                if i == 3:
                    d_pipe(M, k, 0, .5, 1, .5)  # a pipe belt around the hull
                if j in (0, 5, 8, 9) and i >= 2:
                    d_pipe(M, k, .5, 0, .5, 1)  # conduits along the sides and the belly
                if j in (1, 4) and i == 2:
                    d_hatch(M, k, .22, .25, .78, .7)  # access hatches
                if j in (7, 10) and i == 4:  # belly vent grilles
                    for v in (.3, .45, .6):
                        d_seam(M, k, .25, v, .75, v)
        elif part:  # pods: jo faces outboard, jh away from the spine
            x, y = part
            jo = (0 if y > 0 else 7) if x > 0 else (3 if y > 0 else 4)
            jh = (1 if y > 0 else 6) if x > 0 else (2 if y > 0 else 5)
            if i == 3:
                d_pipe(M, k, 0, .12, 1, .12); d_pipe(M, k, 0, .88, 1, .88)
            if j == jo and 2 <= i <= 5:
                d_pipe(M, k, .5, 0, .5, 1)
            if j == jh and i == 3:
                d_hatch(M, k, .2, .25, .8, .4); d_hatch(M, k, .2, .6, .8, .72)
        if lt < 170:
            continue
        # wear: a soot streak trailing aft, and chipped paint showing the metal under it
        if hs(k, 3) < .45:
            u, v0 = .15+.7*hs(k, 4), .5+.5*hs(k, 5)
            d_line(M, k, u, v0, u+.06*(hs(k, 6)-.5), max(0, v0-.35-.5*hs(k, 7)), mixc(w, GR, .35), .045)
        for n in range(3):
            if hs(k, 10+n) < .3:
                u, v, a, ln = .15+.7*hs(k, 20+n), .15+.7*hs(k, 30+n), hs(k, 40+n)*6.283, .05+.05*hs(k, 50+n)
                d_line(M, k, u-math.cos(a)*ln, v-math.sin(a)*ln, u+math.cos(a)*ln, v+math.sin(a)*ln, mixc(w, (96, 100, 108), .6), .03)


def raider_detail(M, w0):
    """No panel lines; light gray hatches and vents (black barely shows on the Raider's dark hull), pipes,
    and a red Z in a yellow ring on each wing, above and below; w0 = first wing face."""
    LG = (112, 120, 134)
    for k, (ii, _) in enumerate(M.f):
        if k not in M.g or len(ii) < 4:
            continue
        i, j = M.g[k]
        part = M.p.get(k)
        if part == 'top':
            if i == 3 and j % 4 == 2:
                d_hatch(M, k, .2, .25, .8, .75, LG)  # access hatches
            if i == 2 and j in (11, 12):  # vents on the rear deck
                for v in (.25, .45, .65):
                    d_line(M, k, .2, v, .8, v, LG, .03)
        elif part == 'rim':
            d_pipe(M, k, 0, .5, 1, .5)  # a pipe around the hull's edge
        elif isinstance(part, float) and i == 2:  # engines: a pipe along each
            if j == (0 if part > 0 else 3):
                d_pipe(M, k, .5, 0, .5, 1)
    for s_ in (0, 1):
        t, x = w0+s_, -2.33 if s_ else 2.33
        z_mark(M, t, on_plane(M, t, x, -.25), [1, 0, 0], [0, 0, 1], .38, 0)
        z_mark(M, w0+4+s_, on_plane(M, w0+4+s_, x, -.25), [-1, 0, 0], [0, 0, 1], .38, 0)


def striker_detail(M):
    """Jet-fighter wing panels (slats, flaps, ailerons, access panels), round and square hatches and seams on the body, the red
    Z in a yellow ring on the white wing stripes (on top of the upper wings, under the lower ones), and battle wear: patchy
    grime, streaks, soft smudges and laser burns. Wing faces are tagged ('w', segment 0..2 from the root, angle): u runs out
    along the span, v back from the leading edge."""
    GR = (70, 66, 60)
    for k, (ii, c) in enumerate(M.f):
        lt = sum(c)/3
        if c[0] == 255:  # exhaust glow stays clean
            continue
        zc = sum(M.v[i][2] for i in ii)/len(ii)
        aft = cl(-zc/5, 0, 1)
        w = mixc(c, (255, 255, 255), .05) if hs(k, 2) < .1 else mixc(c, GR, (.05+.12*hs(k, 1)+.1*aft)*(1 if lt > 170 else .6))
        M.f[k] = (ii, w)
        part = M.p.get(k)
        if not (part == 'body' or part and part[0] == 'w') or len(ii) < 4:
            continue
        if hs(k, 3) < .3:
            d_smudge(M, k, .3+.4*hs(k, 5), .3+.4*hs(k, 6), w)
        if part == 'body':
            i, j = M.g[k]
            if i == 2:
                if j == 2:  # hatches on top
                    d_round(M, k, .5, .28, .14); d_square(M, k, .5, .55, .13); d_round(M, k, .5, .7, .1)
                if j in (0, 4):  # sides
                    u, q = (.55, .2) if j else (.45, .8)
                    d_square(M, k, u, .3, .1); d_square(M, k, u, .6, .12); d_round(M, k, u, .72, .08); d_pipe(M, k, q, 0, q, 1)
                if j == 7:  # belly
                    d_square(M, k, .5, .3, .15); d_round(M, k, .5, .6, .15)
        else:
            d_seam(M, k, 0, .1, 1, .1)  # leading-edge slat
            if part[1] == 0:  # flap, access panels
                d_seam(M, k, .15, .78, 1, .78); d_seam(M, k, .15, .78, .15, 1)
                d_hatch(M, k, .3, .35, .6, .55); d_hatch(M, k, .7, .3, .88, .42); d_round(M, k, .45, .66, .06)
            if part[1] == 1:  # flap and aileron
                d_seam(M, k, 0, .78, 1, .78); d_seam(M, k, .45, .78, .45, 1)
                a = part[2]*math.pi/180
                dx, dy, km = math.cos(a), math.sin(a), 2.75
                lz, tz = -.2+(km-.6)/3.8*1.4, -3.7+(km-.6)/3.8*3.9
                n = f_norm(M, k)
                D = [-dy, dx, 0]
                if D[1]*dy < 0:  # the wing's upper side on top wings, its lower side on bottom wings
                    D = [-t for t in D]
                z_mark(M, k, [dx*km, dy*km, (lz+tz)/2], [D[1], -D[0], 0], [0, 0, 1], .42, 1 if n[0]*D[0]+n[1]*D[1] > 0 else -1)
            if hs(k, 9) < .6:  # streak back
                u, v0 = .2+.6*hs(k, 11), .15+.3*hs(k, 12)
                d_line(M, k, u, v0, u, min(.95, v0+.3+.3*hs(k, 13)), mixc(w, GR, .3), .04)
            if lt > 170:  # chipped paint
                for m in range(3):
                    if hs(k, 20+m) < .35:
                        u, v, a, ln = .15+.7*hs(k, 30+m), .15+.7*hs(k, 40+m), hs(k, 50+m)*6.283, .04+.04*hs(k, 60+m)
                        d_line(M, k, u-math.cos(a)*ln, v-math.sin(a)*ln, u+math.cos(a)*ln, v+math.sin(a)*ln, mixc(w, (96, 100, 108), .6), .03)
        if hs(k, 4) < .16:
            d_burn(M, k, .3+.4*hs(k, 7), .3+.4*hs(k, 8), w)


def draw_deco(surf, dk, ii, X, Y, sh, k, fc, vs):
    """Draw a face's detail lines over it, shaded like the face: ii = its vertices, X, Y = the model's projected vertices,
    k = pixels per model unit, vs = the side of the face's normal it is seen from. Thin or distant lines fade into the face colour."""
    al = min(1.0, (k-7)/7)
    if al <= 0:
        return
    a, b, c, d = ii

    def at(u, v):
        return (X[a]*(1-u)*(1-v)+X[b]*u*(1-v)+X[c]*u*v+X[d]*(1-u)*v, Y[a]*(1-u)*(1-v)+Y[b]*u*(1-v)+Y[c]*u*v+Y[d]*(1-u)*v)
    for e in dk:
        if e[0] == 'q':  # a filled shape
            col = tuple(int(fc[n]+(min(255, e[2][n]*sh)-fc[n])*al) for n in range(3))
            pygame.draw.polygon(surf, col, [at(u, v) for u, v in e[1]])
            continue
        if len(e) < 6:
            if len(e) == 5 and e[4] != vs:
                continue
            p, q, cc, lw = (X[e[0]], Y[e[0]]), (X[e[1]], Y[e[1]]), e[2], e[3]*k*.5  # panel lines at half width
        else:
            p, q, cc, lw = at(e[0], e[1]), at(e[2], e[3]), e[4], e[5]*k*.5
        t = al*min(1.0, lw)
        col = tuple(int(fc[n]+(min(255, cc[n]*sh)-fc[n])*t) for n in range(3))
        wd = max(1, round(lw))
        if wd >= 3:  # round ends, as in the browser; a very short wide line is a dot
            pygame.draw.circle(surf, col, p, wd/2); pygame.draw.circle(surf, col, q, wd/2)
        pygame.draw.line(surf, col, p, q, wd)


def oval(M, cz, rx, rz, h, lo, seg, rr, cf, tp=0.0):
    """Flat-bottomed oval with a rounded top: plan rx by rz around z=cz, dome height h, bottom at y=lo."""
    b = len(M.v)
    M.v.append([0, h, cz])
    for pp in rr:
        for j in range(seg):
            a = j/seg*6.2832
            M.v.append([math.cos(a)*rx*pp*(1-tp*math.sin(a)), h*(1-pp*pp)**.55, cz+math.sin(a)*rz*pp])
    B = len(M.v)
    for j in range(seg):
        a = j/seg*6.2832
        M.v.append([math.cos(a)*rx*(1-tp*math.sin(a)), lo, cz+math.sin(a)*rz])
    M.v.append([0, lo, cz])
    V = lambda i, j: b+1+i*seg+(j % seg)
    n = len(rr)
    def add(ii, kind, i, j):  # each face carries its kind and grid position
        M.p[len(M.f)], M.g[len(M.f)] = kind, (i, j)
        M.f.append((ii, hexc(cf(kind, i, j))))
    for j in range(seg):
        add([b, V(0, j), V(0, j+1)], 'top', 0, j)
        for i in range(n-1):
            add([V(i, j), V(i, j+1), V(i+1, j+1), V(i+1, j)], 'top', i+1, j)
        add([V(n-1, j), V(n-1, j+1), B+(j+1) % seg, B+j], 'rim', 0, j)
        add([B+seg, B+(j+1) % seg, B+j], 'bot', 0, j)


DOOR_R, DOOR_Z = .95, 4.3  # the hangar doors: radius, and distance out along the axle (starbase model units)


def build_models():
    HK = Model(14, 85)  # modular spine freighter-fighter: football nose, round pods
    ell(HK, 0, .2, 3.9, 1.05, .62, 2.5, 12, 7, .8,
        lambda i, j: '#e07a1a' if i == 1 else '#2f6aa8' if 4 <= i <= 5 and 2 <= j <= 4 else '#c4c8d0' if 7 <= j <= 11 else '#e9eaee')
    HK.p.update((k, 'n') for k in range(len(HK.f)))
    lathe(HK, 0, 0, -1.2, .35, .35, [(-3.4, 0), (-3.4, 1), (-1.1, 1), (1.1, 1), (3.4, 1), (3.4, 0)], 12, lambda i, j: '#8f96a2')  # round tubular spine
    box(HK, 0, 0, .6, 1.3, .12, .12, '#6f7682')
    box(HK, 0, 0, -2.6, 1.3, .12, .12, '#6f7682')
    for x in (-1.2, 1.2):
        for z in (.6, -2.6):
            box(HK, x, 0, z, .09, .55, .09, '#6f7682')
        for y in (-.75, .75):
            a = len(HK.f)
            lathe(HK, x, y, -1, .5, .5, POD, 8, lambda i, j: '#e07a1a' if i == 4 else '#d8dade')
            HK.p.update((k, (x, y)) for k in range(a, len(HK.f)))
    # two bell-shaped rocket engines on a thrust frame, glowing inside the bells:
    # profile from the bell's inner glow, out to its rim, in to the throat and up the chamber
    bell = [(-.55, 0), (-1.05, 1), (-.85, .86), (-.6, .66), (-.4, .5), (-.22, .4), (-.1, .46), (.35, .56), (.55, .4), (.65, 0)]
    for x in (-.62, .62):
        lathe(HK, x, 0, -5, .55, .55, bell, 10, lambda i, j: '#ffa04a' if i == 0 else ('#555b66' if j % 2 else '#5d636e') if i <= 4
              else '#8f96a2' if i == 5 else '#6f7682')
    box(HK, 0, 0, -4.6, .62, .1, .1, '#6f7682')
    hawk_detail(HK)
    HK.ne = True  # no panel lines: no seams, and no dark face outlines

    RD = Model(16, 75)  # oval raider: flat bottom, rounded top, canopy near the nose
    oval(RD, 1, 1.8, 4.4, .95, -.35, 16, [.3, .55, .75, .9, 1],
         lambda k, i, j: '#2c313c' if k == 'bot' else '#59606f' if k == 'rim'
         else '#b8352c' if i >= 4 and j in (0, 8) else '#4a5262' if j % 2 else '#3b424f', .3)
    ell(RD, 0, .62, 4.0, .55, .4, 1.0, 10, 5, .6, lambda i, j: '#6fb4e8' if i >= 3 else '#2f6aa8')
    # two raised, level engine sections: from behind the canopy to just past the back edge, glowing at the rear
    nac = [(-3.3, 0), (-3.3, .85), (-3.1, 1), (2.7, 1), (3.1, .65), (3.3, 0)]
    for x in (-.85, .85):
        b, a = len(RD.v), len(RD.f)
        lathe(RD, x, 0, -.65, .42, .4, nac, 8, lambda i, j: '#ff6a1a' if i == 0 else '#454b57' if j % 2 else '#3a3f4a')
        RD.p.update((k, x) for k in range(a, len(RD.f)))
        for k in range(b, len(RD.v)):
            RD.v[k][1] += .85
        box(RD, x, .32, -2.5, .1, .24, .6, '#3a3f4a')
    # four thin missile pods slung under the flat bottom, two each side of the cockpit line
    msl = [(-1.3, 0), (-1.3, .8), (-1.2, 1), (.9, 1), (1.15, .6), (1.3, 0)]
    for x in (-.75, -.42, .42, .75):
        lathe(RD, x, -.47, 3.0, .13, .13, msl, 6, lambda i, j: '#b8352c' if i >= 4 else '#7a818c' if j % 2 else '#8a919c')
    # short, stubby forward-swept wings: root from the rear to near mid-ship, tips swept forward, red wingtips
    W = [(.25, -3.25, .11), (1.5, .8, .11), (3.3, 1, .06), (3.3, -.4, .06)]
    up = [[x, -.17+t, z] for x, z, t in W]
    dn = [[x, -.17-t, z] for x, z, t in W]
    L = lambda a, b: [a[k]+(b[k]-a[k])*.82 for k in range(3)]
    m1, m0 = L(up[1], up[2]), L(up[0], up[3])
    w0 = len(RD.f)
    mir(RD, [up[0], up[1], m1, m0], '#454c5b'); mir(RD, [m1, up[2], up[3], m0], '#b8352c'); mir(RD, dn, '#2c313c')
    mir(RD, [up[1], up[2], dn[2], dn[1]], '#59606f'); mir(RD, [up[0], up[3], dn[3], dn[0]], '#59606f')
    mir(RD, [up[2], up[3], dn[3], dn[2]], '#b8352c')
    raider_detail(RD, w0)
    RD.ne = True  # no panel lines: no seams, and no dark face outlines

    XW = Model(15, 70)  # forward-swept X-wing fighter
    # tubular fuselage with a pointed nose and a red band, plus a raised bubble canopy
    lathe(XW, 0, 0, 0, .72, .6, [(-4, 0), (-4, .85), (-3.8, 1), (1.85, 1), (2.15, 1), (3.2, .82), (4.4, .45), (5.4, 0)], 10,
          lambda i, j: '#c0322b' if i == 4 else ('#8c9aa9' if j % 2 else '#6d7b8a') if i >= 5 else ('#7b8a99' if j % 2 else '#717f8e'))
    XW.p.update((k, 'body') for k in range(len(XW.f)))
    XW.nef = set(range(len(XW.f)))  # the round fuselage has no panel lines (no seams, no dark face outlines)
    ell(XW, 0, .46, 2.68, .38, .44, 1.15, 10, 6, .6, lambda i, j: '#6fb4e8' if i >= 4 else '#2f6fa5')
    xms = [(-1.1, 0), (-1.1, .8), (-1, 1), (.6, 1), (.85, .6), (1.1, 0)]  # wingtip missile
    lathe(XW, 0, 0, 0, .58, .5, [(-4.75, 0), (-4.75, .72), (-4.82, 1), (-3.95, 1), (-3.95, 0)], 12,
          lambda i, j: '#ff7a2a' if i == 0 else '#444b54')  # round exhaust nozzle with a round glow
    for i, a in enumerate((45, 135, 225, 315)):
        dx, dy = math.cos(a*math.pi/180), math.sin(a*math.pi/180)
        w = lambda k, z: [dx*k, dy*k, z]
        lz = lambda k: -.2+(k-.6)/3.8*1.4
        tz = lambda k: -3.7+(k-.6)/3.8*3.9

        def sg(k0, k1, c, n):
            XW.p[len(XW.f)] = ('w', n, a)
            poly(XW, [w(k0, lz(k0)), w(k1, lz(k1)), w(k1, tz(k1)), w(k0, tz(k0))], c)
        sg(.6, 2, '#6b7886' if i % 2 else '#8794a3', 0); sg(2, 3.5, '#e8e8ee', 1); sg(3.5, 4.4, '#e3b418', 2)
        box(XW, dx*4.5, dy*4.5, 1.35, .07, .07, 1.15, '#5d636e')
        lathe(XW, dx*4.68, dy*4.68, 2.0, .14, .14, xms, 6, lambda i, j: '#c0322b' if i >= 4 else '#d8dade')
    striker_detail(XW)

    # The space station: a globe hub on a tubular axle, tubular inner and outer rings joined by tubular struts, all panelled,
    # and signs painted round the outside of the outer ring
    SBM = Model(11, 0)
    WIN = (255, 211, 74)

    def torus(M, R, rr, rz, N, cf):
        """A ring of tube round the z axis: radius R, tube half-thickness rr across and rz along z, N sections round, 8 facets
        round the tube with facet 0 centred on the outside; returns F[i][j] = face index. On a face u runs round the ring,
        v round the tube."""
        b = len(M.v)
        for i in range(N):
            t = i/N*6.2832
            for j in range(8):
                p = (j-.5)/8*6.2832
                r = R+rr*math.cos(p)
                M.v.append([r*math.cos(t), r*math.sin(t), rz*math.sin(p)])
        V = lambda i, j: b+(i % N)*8+(j % 8)
        F = []
        for i in range(N):
            F.append([])
            for j in range(8):
                F[i].append(len(M.f))
                M.g[len(M.f)] = (i, j)
                M.f.append(([V(i, j), V(i+1, j), V(i+1, j+1), V(i, j+1)], hexc(cf(i, j))))
        return F

    def ring_detail(M, F, N, sec):
        """Section joints, lit windows, seams, hatches and docking ports, with trim lines along the outside band;
        sec = facets per section."""
        for i in range(N):
            for j in range(8):
                k, q = F[i][j], i % sec
                if j == 0:
                    d_seam(M, k, 0, .12, 1, .12); d_seam(M, k, 0, .88, 1, .88)
                elif q == 0:
                    d_pipe(M, k, .5, 0, .5, 1)
                else:
                    if j in (1, 7):
                        d_line(M, k, .25, .5, .4, .5, WIN, .12); d_line(M, k, .6, .5, .75, .5, WIN, .12)
                    if j in (2, 6):
                        if q == 2:
                            d_square(M, k, .5, .5, .18)
                        else:
                            d_seam(M, k, 0, .5, 1, .5)
                    if j == 4:
                        if q == sec >> 1:
                            d_round(M, k, .5, .5, .18)
                        else:
                            d_seam(M, k, 0, .5, 1, .5)

    def ring_text(M, F, N, R, rr, text, tc, col):
        """text painted along the outside band of a torus (F, N sections, radius R, tube rr), centred at angle tc, upright
        along z and reading left to right from outside; strokes are split where they cross from one facet to the next."""
        sc, Rf, dt = .09, R+rr*math.cos(.3927), 6.2832/N

        def adv(ch):
            return 3 if ch == ' ' else max(pl[n] for pl in FONT.get(ch, [[0]]) for n in range(0, len(pl), 2))+1.5
        W = sum(adv(ch) for ch in text)

        def th(s):
            return tc+(W/2-s)*sc/Rf

        def at(s, y, i):
            t0 = i*dt
            t1, fr = t0+dt, (th(s)-t0)/dt
            return [Rf*(math.cos(t0)*(1-fr)+math.cos(t1)*fr), Rf*(math.sin(t0)*(1-fr)+math.sin(t1)*fr), (y-2)*sc]

        def seg(s0, y0, s1, y1):
            a, b = th(s0)/dt, th(s1)/dt
            cuts = [0, 1]+[(k-a)/(b-a) for k in range(math.ceil(min(a, b)), math.ceil(max(a, b))) if k < max(a, b)]
            cuts.sort()
            for c0, c1 in zip(cuts, cuts[1:]):
                if c1-c0 < 1e-6:
                    continue
                i = math.floor(th(s0+(s1-s0)*(c0+c1)/2)/dt)
                k = F[i % N][0]
                nn, tm = f_norm(M, k), (i+.5)*dt
                P = lambda c: at(s0+(s1-s0)*c, y0+(y1-y0)*c, i)
                d_mark(M, k, P(c0), P(c1), col, .07, 1 if nn[0]*math.cos(tm)+nn[1]*math.sin(tm) > 0 else -1)
        x = 0
        for ch in text:
            for pl in FONT.get(ch, []):
                for n in range(0, len(pl)-3, 2):
                    seg(x+pl[n], pl[n+1], x+pl[n+2], pl[n+3])
            x += adv(ch)

    def strut(M, ax, pr, r, cf):
        """A lathe-turned tube along z, turned to lie along x (ax 0) or y (ax 1); returns its first face."""
        b, a = len(M.v), len(M.f)
        lathe(M, 0, 0, 0, r, r, pr, 8, cf)
        for k in range(b, len(M.v)):
            x, y, z = M.v[k]
            M.v[k] = [x, z, -y] if ax else [z, y, -x]
        return a

    Fo = torus(SBM, 8, .55, 1.1, 40, lambda i, j: '#7e8591' if j == 4 else '#d9dce2' if (i//5) % 2 else '#c3c7cf')
    Fi = torus(SBM, 5, .45, .75, 32, lambda i, j: '#7e8591' if j == 4 else '#c5c9d1' if (i//4) % 2 else '#aeb3bd')
    ring_detail(SBM, Fo, 40, 5); ring_detail(SBM, Fi, 32, 4)
    ring_text(SBM, Fo, 40, 8, .55, "Earth Federation: We're the good guys!", math.pi/2, (28, 44, 104))
    ring_text(SBM, Fo, 40, 8, .55, "Free coffee with a fill-up", math.pi*1.5, (150, 36, 30))
    # The spine: one surface of revolution (32 panels round, so its seams run on unbroken and it looks round) from one
    # hangar pod through the globe hub to the other. Each axle tube flares into a flanged collar seated on the globe, in place of the
    # globe's poles, so it's built into the hub rather than pushed through it. Along z: the pods (hangar doors in their
    # flat ends, door_model), a short fillet into each axle tube, the flare and the flange's rim, then the globe,
    # panelled with latitude seams, hatches and a belt of lit windows round its equator. The globe is in bands of 9
    # degrees of latitude from 36 to 144 (globe band n, spine band n+8, starts at 36+9(n-2) degrees for n 2 to 13).
    sph = [(-1.8*math.cos(math.radians(d)), 1.8*math.sin(math.radians(d))) for d in range(36, 145, 9)]
    half = [(DOOR_Z, 0), (DOOR_Z, 1.17), (4.1, 1.25), (3.4, 1.25), (2.9, .42), (2.78, .35), (2.1, .35), (1.95, .42),
            (1.82, .62), (1.74, .76)]
    pf = [(-z, r) for z, r in half]+sph+half[::-1]

    def role(i):  # what band i (between profile points i and i+1) is: p pod, t tube, f flange, s globe (band i-8)
        return 'p' if i <= 3 or i >= 28 else 't' if i <= 5 or i >= 26 else 'f' if i <= 8 or i >= 23 else 's'

    def spine_col(i, j):
        if i in (0, 31):
            return '#5d636d'
        if i in (2, 29):
            return '#8f96a2'
        # the globe's panels in a checker of 2 x 2 faces, as big as before
        return {'p': '#7c838f', 't': '#8a909c', 'f': '#9aa0aa'}.get(role(i)) or ('#b9bec8' if ((i-9)//2+j//2) % 2 else '#aab0bb')
    a = len(SBM.f)
    lathe(SBM, 0, 0, 0, 1, 1, pf, 32, spine_col)
    spn = {SBM.g[k]: k for k in range(a, len(SBM.f))}  # the spine's faces by (band, panel)
    globe = [k for k in range(a, len(SBM.f)) if 9 <= SBM.g[k][0] <= 22]
    SBM.spn = spn
    for k in range(a, len(SBM.f)):
        if len(SBM.f[k][0]) < 4:
            continue
        i, j = SBM.g[k]
        r, n = role(i), i-8
        if r == 'p':
            if i in (2, 29):  # the drums carry the name (base_label)
                d_seam(SBM, k, 0, .04, 1, .04); d_seam(SBM, k, 0, .96, 1, .96)
            elif j % 2:
                d_seam(SBM, k, 0, 0, 0, 1)
        elif r == 't':
            if i in (5, 26):
                d_seam(SBM, k, 0, .5, 1, .5)
        elif r == 'f':
            if i in (8, 23):  # the flange's rim
                d_seam(SBM, k, 0, .5, 1, .5)
        else:
            if n in (2, 13):
                d_seam(SBM, k, 0, .5, 1, .5)
            if n in (7, 8) and j % 2 == 0:  # the windows, either side of the equator
                d_line(SBM, k, .2, .5, .8, .5, WIN, .1)
            if n in (4, 11):
                if j % 8 == (2 if n == 4 else 6):
                    d_square(SBM, k, .5, .5, .1)
                if j % 8 == (6 if n == 4 else 2):
                    d_round(SBM, k, .5, .5, .095)
    # The spokes, in four directions: from the hub out to the inner ring, and from it on to the outer. Each piece is
    # seated at both ends, with a flanged collar on the globe and sockets on the rings' tubes, so the spokes are mounted
    # on the station rather than run straight through it. Profiles go outward: (distance from the centre, radius). The
    # ends sit on the surface they meet, not in it: each socket's face is no wider than the flat facet of the ring it
    # sits on, and the collar's rim just reaches the globe's panels; the long tubes are cut in three for the depth sort.
    SPA = [(1.725, 0), (1.725, .5), (1.84, .5), (1.9, .38), (2.02, .27), (2.15, .22), (2.85, .22), (3.55, .22), (4.25, .22),
           (4.36, .26), (4.42, .28), (4.57, .28), (4.57, 0)]
    SPB = [(5.40, 0), (5.40, .28), (5.58, .28), (5.64, .26), (5.75, .22), (6.18, .22), (6.62, .22), (7.05, .22), (7.16, .27),
           (7.24, .34), (7.48, .34), (7.48, 0)]
    # each face of a collar or socket and the globe panels or ring facets it sits on, and the end caps (spoke_sort)
    att, near, caps = {}, {}, []
    for ax in (0, 1):
        for s in (1, -1):
            for P in (SPA, SPB):
                n = len(P)

                def tube(k, P=P):  # band k, between points k and k+1 counting outward, is plain tube
                    return P[k][1] < .23 and P[k+1][1] < .23

                def o(i, s=s, n=n):
                    return i if s > 0 else n-2-i
                pr = [(s*d, r) for d, r in P]
                a = strut(SBM, ax, pr if s > 0 else pr[::-1], 1,
                          lambda i, j, tube=tube, o=o: '#868d99' if tube(o(i)) else '#9aa0aa')
                dx, dy = (0, s) if ax else (s, 0)
                t = math.atan2(dy, dx) % 6.2832
                for k in range(a, len(SBM.f)):
                    b = o(SBM.g[k][0])
                    if b in (0, n-2):  # the end caps, hidden in what the piece meets
                        caps.append(k)
                    ii = SBM.f[k][0]
                    dd = sum(abs(SBM.v[i][0]*dx+SBM.v[i][1]*dy) for i in ii)/len(ii)
                    if dd < 2.3:  # the collar, on the globe's sixteen faces round the joint
                        j0 = round(t/6.2832*32)
                        att[k] = [spn[(band, (j0+dj) % 32)] for band in (14, 15, 16, 17) for dj in (-2, -1, 0, 1)]
                        near[k] = globe
                    elif abs(dd-5) < 1.35:  # a socket on the inner ring: its inner or outer facets
                        i0 = round(t/6.2832*32)
                        att[k] = [Fi[(i0+di) % 32][4 if dd < 5 else 0] for di in (-1, 0)]
                        near[k] = [q for di in (-2, -1, 0, 1) for q in Fi[(i0+di) % 32]]
                    elif abs(dd-8) < 1.45:  # a socket on the outer ring's inner facets
                        i0 = round(t/6.2832*40)
                        att[k] = [Fo[(i0+di) % 40][4] for di in (-1, 0)]
                        near[k] = [q for di in (-2, -1, 0, 1) for q in Fo[(i0+di) % 40]]
                    if len(ii) < 4:
                        continue
                    if tube(b) and P[b+1][0]-P[b][0] > .3:  # the long tube: a seam halfway and a pipe
                        if b == (6 if P is SPA else 5):
                            d_seam(SBM, k, 0, .5, 1, .5)
                        if SBM.g[k][1] == 0:
                            d_pipe(SBM, k, .5, 0, .5, 1)
                    elif P[b][1] == P[b+1][1] and P[b][1] > .23:  # the collar's and the sockets' sleeves
                        d_seam(SBM, k, 0, .5, 1, .5)
    SBM.caps = np.array(caps, int)
    SBM.att_f = np.array(sorted(att), int)
    SBM.att_l = np.full((len(att), max(len(v) for v in att.values())), -1, int)
    SBM.near_l = np.full((len(att), max(len(v) for v in near.values())), -1, int)
    for n, k in enumerate(sorted(att)):
        SBM.att_l[n, :len(att[k])] = att[k]
        SBM.near_l[n, :len(near[k])] = near[k]
    SBM.cull = True  # a closed shell, every face turned outward: faces turned away from you aren't drawn
    # The starbase's repair drone, an original design: a stubby six-sided utility pod with a hazard-striped band at the
    # back, a panelled grey barrel (hatches on top and bottom, vents low on the sides, and a REPAIR DRONE plate with the
    # drone's number high on each side), a blue sensor lens in front with red and green running lights beside it, a
    # small thruster behind and an antenna with a red tip on top; its six working arms are built each frame so they can
    # move (drone_arms). Front is +z.
    DRM = Model(4, 1.6)
    lathe(DRM, 0, 0, 0, 1, 1, [(-.9, 0), (-.9, .55), (-.6, .85), (.5, .85), (.8, .6), (.8, 0)], 6,
          lambda i, j: '#80858f' if i == 0 else '#d9b43c' if i == 1 else (('#7d838d' if j % 2 else '#747a84') if i == 2 else
                                                                         '#646a73' if i == 3 else '#55595f'))
    BK = (22, 22, 24)
    # the body's six-sided hull as planes (outward normal, offset; a hair inside it), for hiding the arms behind it
    # (draw_drone)
    hn, hd = [], []
    for ii, _ in DRM.f:
        a, b, c = (DRM.v[i] for i in ii[:3])
        n = nm(cr(sub(b, a), sub(c, a)))
        if dot(n, a) < 0:
            n = mul(n, -1)
        hn.append(n)
        hd.append(dot(n, a)-.015)
    DRM.hull = (np.array(hn), np.array(hd))
    DRM.lab = []
    for k in range(len(DRM.f)):
        if len(DRM.f[k][0]) < 4:
            continue
        i, j = DRM.g[k]
        if i == 1:  # hazard stripes
            for u in (-.1, .25, .6):
                d_line(DRM, k, max(0, u), .3 if u < 0 else 0, min(1, u+.3), .7 if u+.3 > 1 else 1, BK, .09)
        if i == 2:
            d_seam(DRM, k, 0, .015, 1, .015); d_seam(DRM, k, 0, .985, 1, .985)
            if j == 1:  # top: an access hatch round the antenna
                d_hatch(DRM, k, .18, .12, .82, .56); d_seam(DRM, k, .5, .62, .5, .95)
                d_square(DRM, k, .3, .8, .06); d_square(DRM, k, .7, .8, .06)
            elif j == 4:  # bottom
                d_hatch(DRM, k, .15, .1, .85, .48); d_pipe(DRM, k, .5, .58, .5, .92)
                d_round(DRM, k, .25, .75, .05); d_round(DRM, k, .75, .75, .05)
            elif j in (3, 5):  # low sides: vents
                for n in range(5):
                    d_line(DRM, k, .22, .12+n*.075, .78, .12+n*.075, (34, 36, 40), .035)
                d_seam(DRM, k, 0, .6, 1, .6)
            else:  # high sides: the name plates (drone_label)
                DRM.lab.append((k, 1 if j == 0 else -1))
        if i == 3 and j % 2 == 0:
            d_round(DRM, k, .5, .45, .05)
    DRM.d0 = {k: list(v) for k, v in DRM.d.items()}
    lathe(DRM, 0, 0, 0, 1, 1, [(.78, 0), (.78, .42), (.93, .34), (.99, 0)], 10, lambda i, j: '#5fb8e8' if i == 2 else '#2c6f8f')
    lathe(DRM, 0, 0, 0, 1, 1, [(-1.24, 0), (-1.24, .32), (-1.02, .36), (-.92, 0)], 8, lambda i, j: '#ffa04a' if i == 0 else '#5a5f68')
    box(DRM, 0, .98, -.2, .03, .22, .03, '#9aa0aa')
    box(DRM, 0, 1.22, -.2, .06, .04, .06, '#ff4a4a')
    box(DRM, -.77, 0, .6, .035, .035, .035, '#ff4a4a')  # running lights: red to port, green to starboard
    box(DRM, .77, 0, .6, .035, .035, .035, '#4aff7a')
    for M in (HK, RD, XW, SBM, DRM):
        M.finish()
    smooth_normals(SBM)
    for M in (HK, RD, XW, DRM):
        glow_prep(M)
    return HK, RD, XW, SBM, DRM


HK, RD, XW, SBM, DRM = build_models()


# Where the drone works round your window: the middle first, then, as many times again as the damage calls for (3
# from 25% damage, 5 from 50%, 8 from 75%), low spots along the bottom edge, taking turns with spots out at the very
# left and right edges, the top corners and the top. At each it leans its arms out toward the nearest edge (bx, by:
# -1 left or down, 1 right or up), so they reach beyond the window, as if it's working on several things at once.
# Each spot is (x, y, bx, by) in view pixels; dk_ofs makes it (across, up) in world units at the drone's distance (32)
# and the arms' lean in the drone's own units (its x points to your left, as it faces you).
DKLOW = ((590, 712, 0, -1), (190, 700, -1, -1), (990, 700, 1, -1))
DKHI = ((130, 140, -1, 1), (1050, 140, 1, 1), (110, 420, -1, 0), (1070, 420, 1, 0), (590, 80, 0, 1))


def dk_ofs(q):
    return ((q[0]-CX)/F*32, -(q[1]-CY)/F*32, -q[2]*1.3, q[3]*1.3)


DKMID = dk_ofs((590, 495, 0, 0))


def dk_spots(d):
    n = 8 if d >= 75 else 5 if d >= 50 else 3 if d >= 25 else 0
    L, last = [DKMID], [-1, -1]
    for i in range(n):
        w = i % 2
        P = DKHI if w else DKLOW
        k = random.randrange(len(P))
        while k == last[w]:
            k = random.randrange(len(P))
        last[w] = k
        L.append(dk_ofs(P[k]))
    return L


def spoke_sort(zm, front):
    """The depth sort's keys for the starbase, adjusted at the spokes' joints, whatever the faces' middles' depths say
    (each piece keeping its own faces' order). Where a collar or socket sits on a globe panel or ring facet that faces
    you, it's all on that face's near side, so it goes just after it; where those face away, it's on the far side of
    them, so it goes before the globe or that stretch of ring. The end caps, hidden in what they meet, go first."""
    zm0 = zm
    zm = zm.copy()
    af, al, nl = SBM.att_f, SBM.att_l, SBM.near_l
    kz = np.where((al >= 0) & front[np.maximum(al, 0)], zm0[np.maximum(al, 0)], np.inf).min(1)
    sel = np.isfinite(kz)
    zm[af[sel]] = np.minimum(zm0[af[sel]], kz[sel]-1e-3+zm0[af[sel]]*1e-6)
    kf = np.where((nl >= 0) & front[np.maximum(nl, 0)], zm0[np.maximum(nl, 0)], -np.inf).max(1)
    sel2 = ~sel & np.isfinite(kf)
    zm[af[sel2]] = np.maximum(zm0[af[sel2]], kf[sel2]+1e-3+zm0[af[sel2]]*1e-6)
    zm[SBM.caps] = 1e9
    return zm


def drone_label(n):
    """The name plate on each high side of the drone: REPAIR over DRONE in black on a cream plate, and the drone's number
    (1 to 12, its starbase's) in white on a black box, reading back to front on the right side and front to back on the
    left, so it reads the right way round from either side."""
    for k, sd in DRM.lab:
        DRM.d[k] = list(DRM.d0.get(k, []))
        lu, lv = f_size(DRM, k)
        if sd > 0:
            L = lambda x, y, lu=lu, lv=lv: ((.47+y)/lu, (.06+x)/lv)
        else:
            L = lambda x, y, lu=lu, lv=lv: ((.38-y)/lu, (1.04-x)/lv)
        N = str(n)
        d_rrect(DRM, k, L, -.015, -.015, .995, .375, .055, (38, 40, 44))
        d_rrect(DRM, k, L, 0, 0, .98, .36, .045, (217, 211, 191))
        d_text(DRM, k, L, 'REPAIR', .06, .2, .1, (20, 20, 22))
        d_text(DRM, k, L, 'DRONE', .06, .05, .1, (20, 20, 22))
        d_rrect(DRM, k, L, .6, .035, .95, .325, .05, (10, 10, 12))
        d_text(DRM, k, L, N, .775-txt_w(N, .18)/2, .09, .18, (244, 244, 244))


drone_label(1)
SBM.d0 = {k: list(SBM.d.get(k, [])) for k in SBM.spn.values() if SBM.g[k][0] in (2, 29)}


def base_label(n):
    """The name on each hangar pod's drum: EARTH, FEDERATION and STARBASE stacked in black rounded letters (RND), with
    the base's number (01 to 04) in white on a black box with rounded corners to the right of them, twice round the
    drum so it reads from either side. The letters stand up along the axle (+z) and read clockwise seen from +z, so
    they're the right way round from outside; each shape is cut where it crosses from one of the drum's panels to the
    next. Drum: radius 1.25, 32 panels, .7 long (z from 3.4, or from -4.1 on the other pod)."""
    r, D, N, K, h, hn = 1.25, 6.2832/32, '%02d' % n, (20, 20, 22), .17, .4
    for k, v in SBM.d0.items():
        SBM.d[k] = list(v)

    def clip(P, x0, keep_above):  # the part of shape P on one side of the line x = x0
        out = []
        for m in range(len(P)):
            p, q = P[m], P[(m+1) % len(P)]
            ip, iq = (p[0] >= x0) == keep_above, (q[0] >= x0) == keep_above
            if ip:
                out.append(p)
            if ip != iq:
                out.append((x0, p[1]+(q[1]-p[1])*(x0-p[0])/(q[0]-p[0])))
        return out
    for band in (29, 2):
        for tc in (math.pi/2, math.pi*1.5):
            def shape(t0, P, c, band=band):
                """A shape on the drum, corners (x along the reading from the line's start at angle t0, y up from the
                drum's end)."""
                xs = [p[0] for p in P]
                j = math.floor((t0-max(xs)/r)/D)
                while j*D < t0-min(xs)/r:
                    Q = clip(clip(P, (t0-(j+1)*D)*r, True), (t0-j*D)*r, False)
                    if len(Q) >= 3:
                        d_fill(SBM, SBM.spn[(band, j % 32)], [((t0-x/r-j*D)/D, y/.7) for x, y in Q], c)
                    j += 1

            def text(t0, s, x, y, h, c):
                kk = h/(7+RW)
                for ch in s:
                    for p in glyph_shapes(ch):
                        shape(t0, [(x+px*kk, y+py*kk) for px, py in p], c)
                    x += RADV*kk
            wt, bw = txt_w('FEDERATION', h), txt_w(N, hn)+.16
            t0 = tc+(wt+.12+bw)/2/r  # the whole name centred on angle tc
            text(t0, 'EARTH', 0, .485, h, K)
            text(t0, 'FEDERATION', 0, .265, h, K)
            text(t0, 'STARBASE', 0, .045, h, K)
            shape(t0, round_rect(wt+.12, .045, wt+.12+bw, .655, .07), (10, 10, 12))
            text(t0, N, wt+.2, .15, hn, (244, 244, 244))


base_label(1)


def door_model(o, sg):
    """The hangar door in the flat end of each hangar pod (sg = 1 or -1 for the pod at +z or -z): an iris of 8 grey
    blades in a hazard-striped frame, o = how far open (0 shut, 1 open); through it you see the bay (BAYM). Built each
    frame, drawn just after the starbase (with its turn) and in order, not depth-sorted, since
    its parts lie flat on one another."""
    M = Model(11, 0)
    M.ns = True
    R_, Z = DOOR_R, DOOR_Z

    def P(r, a, dz):
        return [r*math.cos(a), r*math.sin(a), sg*(Z+dz)]

    def q(pts, c):
        b = len(M.v)
        M.v.extend(pts)
        ii = [b+k for k in range(len(pts))]
        M.f.append((ii if sg > 0 else ii[::-1], hexc(c)))
    ri, tw = o*R_*1.08, o*.5
    if ri < R_*.98:
        for j in range(8):
            a0, a1 = j/8*6.2832, (j+1)/8*6.2832
            q([P(R_, a0, .005), P(R_, a1, .005), P(ri, a1+tw, .005), P(ri, a0+tw, .005)], '#9aa0aa' if j % 2 else '#80868f')
    for j in range(16):
        a0, a1 = j/16*6.2832, (j+1)/16*6.2832
        q([P(R_, a0, .007), P(R_+.12, a0, .007), P(R_+.12, a1, .007), P(R_, a1, .007)], '#d9b43c' if j % 2 else '#2a2c30')
    M.finish()
    return M


def bay_model(sg):
    """The drone bay behind a hangar door (sg = 1 or -1 for the pod at +z or -z), seen only through the door's opening:
    a panelled drum like the pod outside, lit from within (two belts of light panels), with a hazard-striped ring round
    a plain back wall. Bands from the back: the back wall's ring, rear wall, light belt, main wall, light belt, front
    wall; open at the door end."""
    M, Z = Model(11, 0), DOOR_Z
    role = ['', 'hz', 'wall', 'light', 'wall', 'light', 'wall']
    pf = [(sg*z, r) for z, r in [(Z-2.2, 0), (Z-2.2, .45), (Z-2.2, .92), (Z-1.9, .92), (Z-1.65, .92), (Z-.9, .92), (Z-.65, .92),
                                  (Z, .92), (Z, 0)]]
    n = len(pf)

    def o(i):
        return i if sg > 0 else n-2-i

    def col(i, j):
        b = o(i)
        r = role[b] if b < len(role) else ''
        if b == 0:
            return '#5d636d'
        if r == 'hz':
            return '#d9b43c' if j % 2 else '#2a2c30'
        if r == 'light':
            return '#ffd34a' if j % 2 else '#b9bec8'
        return '#8f96a2' if j % 2 else '#858c98'
    lathe(M, 0, 0, 0, 1, 1, pf if sg > 0 else pf[::-1], 16, col)
    keep = [k for k in range(len(M.f)) if o(M.g[k][0]) != n-2]  # no cap on the door end
    M.f, M.g = [M.f[k] for k in keep], {n: M.g[k] for n, k in enumerate(keep)}
    for k in range(len(M.f)):
        if len(M.f[k][0]) == 4 and role[o(M.g[k][0])] == 'wall':
            d_seam(M, k, 0, .5, 1, .5)
            if M.g[k][1] % 4 == 0:
                d_pipe(M, k, .5, 0, .5, 1)
    M.lit = .95
    M.finish()
    return M


BAYM = (bay_model(1), bay_model(-1))
# sp: speed in the units of your own speed dial (100 units/s per step), plus the skill level
TY = [Obj(n='HAWK', m=HK, pts=100, sp=3, tr=.9, fi=.35, hp=2),
      Obj(n='RAIDER', m=RD, pts=200, sp=4, tr=1.8, fi=1.2, hp=1),
      Obj(n='STRIKER', m=XW, pts=300, sp=6, tr=1.4, fi=1.5, hp=3)]
LT0 = np.array(nm((.5, .8, -.3)))  # light direction with no background picture, and for the How To Play models


def shade_np(n, vv, L):
    """Lighting. Each face is lit on the side facing the viewer: a dark side with fill light (.34, plus up to .2 more
    toward the viewer), the main light (.62 x the cosine to it) and a shiny highlight (Blinn-Phong, power 12, .5).
    n: unit face normals (k x 3), vv: vectors from the faces to the viewer, L: unit direction to the light.
    Returns (brightness, highlight) arrays."""
    V = vv/(np.linalg.norm(vv, axis=1)[:, None]+1e-12)
    nn = np.where(((n*V).sum(1) < 0)[:, None], -n, n)
    df = np.maximum(0, nn@L)
    sh = .34+.2*(nn*V).sum(1)+.62*df
    hv = L[None, :]+V
    hv /= (np.linalg.norm(hv, axis=1)[:, None]+1e-12)
    return sh, np.where(df > 0, .5*np.maximum(0, (nn*hv).sum(1))**12, 0)


def bright_spot(A):
    """(u, v) of the brightest region of a picture (h x w x 3, edges already faded), 0..1 across and down."""
    h, w = A.shape[:2]
    L = A[..., 0]*.3+A[..., 1]*.59+A[..., 2]*.11
    gy, gx = 18, 32
    L = L[:h//gy*gy, :w//gx*gx].reshape(gy, h//gy, gx, w//gx).mean(axis=(1, 3))
    P = np.pad(L, 1, mode='edge')
    B = sum(P[dy:dy+gy, dx:dx+gx] for dy in range(3) for dx in range(3))
    j, i = np.unravel_index(int(np.argmax(B)), B.shape)
    return (i+.5)/gx, (j+.5)/gy


# ---------------------------------------------------------------- audio synthesis
def expseg(v0, v1, n):
    if n <= 0:
        return np.zeros(0)
    return v0*(v1/v0)**(np.arange(n)/n)


def ramp3(a, b, c, t1, t2, t3, total):
    """a -exp-> b over [0,t1], hold b to t2, b -exp-> c to t3, hold c to total."""
    n1, n2, n3, nt = int(t1*SR), int(t2*SR), int(t3*SR), int(total*SR)
    return np.concatenate([expseg(a, b, n1), np.full(n2-n1, b), expseg(b, c, n3-n2), np.full(max(0, nt-n3), c)])[:nt]


def osc(ty, f):
    ph = np.cumsum(f)/SR
    if ty == 'sine':
        return np.sin(2*np.pi*ph)
    if ty == 'square':
        return np.where((ph % 1) < .5, 1.0, -1.0)
    if ty == 'sawtooth':
        return 2*((ph+.5) % 1)-1
    return 1-4*np.abs(((ph+.25) % 1)-.5)  # triangle


def _resp(fr, fc, ty, Q):
    w = fr/max(fc, 1.0)
    q = 10**(Q/20) if ty in ('lowpass', 'highpass') else Q  # Web Audio semantics
    den = np.sqrt((1-w*w)**2+(w/q)**2)+1e-12
    if ty == 'lowpass':
        return 1/den
    if ty == 'highpass':
        return w*w/den
    return (w/q)/den


def filt(x, ty, fc, Q=1.0, N=None, circular=False):
    """Biquad-shaped (zero-phase) filter. Scalar fc: one FFT. Array fc: STFT sweep."""
    n = len(x)
    if np.isscalar(fc):
        if circular:
            return np.fft.irfft(np.fft.rfft(x)*_resp(np.fft.rfftfreq(n, 1/SR), fc, ty, Q), n)
        m = 1 << int(math.ceil(math.log2(n+SR//2)))
        y = np.fft.irfft(np.fft.rfft(x, m)*_resp(np.fft.rfftfreq(m, 1/SR), fc, ty, Q), m)
        return y[:n]
    fc = np.asarray(fc, float)
    if N is None:
        N = 4096 if fc.min() < 300 else 1024
    hop, M = N//4, 2*N
    win = np.hanning(N)
    xp = np.concatenate([np.zeros(N), x, np.zeros(N)])
    fp = np.concatenate([np.full(N, fc[0]), fc, np.full(N, fc[-1])])
    out = np.zeros(len(xp)+2*N)
    fr = np.fft.rfftfreq(M, 1/SR)
    for s in range(0, len(xp)-N+1, hop):
        blk = xp[s:s+N]*win
        y = np.roll(np.fft.irfft(np.fft.rfft(blk, M)*_resp(fr, fp[s+N//2], ty, Q), M), N//2)
        o = s-N//2+N
        out[o:o+M] += y
    return out[2*N:2*N+n]/(win.sum()/hop)


def noise(n): return np.random.uniform(-1, 1, n)


def tn(ty, f0, f1, d, vol):
    n = int(d*SR)
    return osc(ty, expseg(f0, f1, n))*expseg(vol, .001, n)


def nz(ty, f0, f1, d, vol, q=1.0, N=None):
    n = int(d*SR)
    return filt(noise(n), ty, expseg(f0, f1, n), q, N)*expseg(vol, .001, n)


def mix(parts, extra=0.0):
    total = max(int(o*SR)+len(a) for o, a in parts)+int(extra*SR)
    out = np.zeros(total)
    for o, a in parts:
        i = int(o*SR)
        out[i:i+len(a)] += a
    return out


def render_music(kind):
    hp_noise = {}

    def nbuf(hp):
        if hp not in hp_noise:
            hp_noise[hp] = filt(noise(SR*5), 'highpass', float(hp))
        return hp_noise[hp]
    if kind == 'valk':
        e, start, mgv, dly, fbv = .11, .05, .55, .16, .25
        length = start+12*9*e+2
    else:
        e, start, mgv, dly, fbv = .13, .05, .6, .14, .22
        length = start+16*8*e+.05+2.6+5.6+2
    n = int(length*SR)
    saw, oth, dry, gtr = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)

    def put(buf, t, a):
        i = int(t*SR)
        a = a[:max(0, n-i)]
        buf[i:i+len(a)] += a

    def nt(t, d, m, ty, v):
        ln = int((d+.03)*SR)
        n1, n2, n3 = int(.01*SR), int(max(.012, d*.65)*SR), int(d*SR)
        env = np.concatenate([expseg(.0001, v, n1), np.full(n2-n1, v), expseg(v, .0001, n3-n2), np.full(ln-n3, .0001)])
        put(saw if ty == 'sawtooth' else oth, t, osc(ty, np.full(ln, 440*2**((m-69)/12)))*env)

    def nh(t, d, v, hp):
        ln = int(d*SR)
        b = nbuf(hp)
        o = random.randrange(0, len(b)-ln)
        put(dry, t, b[o:o+ln]*expseg(v, .0001, ln))

    def tp(t, v):
        ln = int(.25*SR)
        f = np.concatenate([expseg(120, 55, int(.16*SR)), np.full(ln-int(.16*SR), 55.0)])
        g = np.concatenate([expseg(v, .0001, int(.22*SR)), np.full(ln-int(.22*SR), .0001)])
        put(dry, t, osc('sine', f)*g)
        nh(t, .06, v*.4, 300)

    # electric guitar: a plucked string (Karplus-Strong: a burst of noise fed back through a one-sample average), driven
    # into tanh distortion, through a 3800 Hz speaker-cabinet low-pass; each pitch is made once and resampled to tune it
    gcache = {}

    def gbuf(m):
        if m not in gcache:
            f = 440*2**((m-69)/12)
            N, L = int(round(SR/f)), int(SR*1.6)
            y = np.zeros(L+1)  # one silent sample in front, so the first pass of the average has a sample before the burst
            s = 1+m*7919
            for i in range(1, N+1):
                s = (s*16807) % 2147483647
                y[i] = s/1073741823.5-1
            for st in range(N+1, L+1, N):  # each block depends only on the one before it
                k = min(N, L+1-st)
                y[st:st+k] = .996*.5*(y[st-N:st-N+k]+y[st-N-1:st-N-1+k])
            y = y[1:]
            y = np.tanh(3*y/np.abs(y).max())
            r = f/(SR/(N+.5))  # the averaging adds half a sample of delay: resample to the exact pitch
            gcache[m] = np.interp(np.arange(int((L-1)/r))*r, np.arange(L), y)
        return gcache[m]

    def ng(t, d, m, v):
        ln = int((d+.03)*SR)
        n1, n2, n3 = int(.01*SR), int(max(.012, d*.65)*SR), int(d*SR)
        env = np.concatenate([expseg(.0001, v, n1), np.full(n2-n1, v), expseg(v, .0001, n3-n2), np.full(ln-n3, .0001)])
        put(gtr, t, gbuf(m)[:ln]*env[:len(gbuf(m)[:ln])])

    # drums: a bass drum (a sine dropping 150 -> 42 Hz over 0.12 s, with a click) and a snare (a noise burst over a
    # falling 200 -> 150 Hz triangle tone)
    def kd(t, v):
        ln = int(.35*SR)
        f = np.concatenate([expseg(150, 42, int(.12*SR)), np.full(ln-int(.12*SR), 42.0)])
        g = np.concatenate([expseg(v, .0001, int(.32*SR)), np.full(ln-int(.32*SR), .0001)])
        put(dry, t, osc('sine', f)*g)
        nh(t, .012, v*.5, 2500)

    def sn(t, v):
        nh(t, .18, v, 1800)
        ln = int(.14*SR)
        f = np.concatenate([expseg(200, 150, int(.08*SR)), np.full(ln-int(.08*SR), 150.0)])
        g = np.concatenate([expseg(v*.8, .0001, int(.12*SR)), np.full(ln-int(.12*SR), .0001)])
        put(dry, t, osc('triangle', f)*g)

    if kind == 'valk':
        t0 = start
        G = [[71, 74, 78], [83, 81, 78], [76, 79, 83], [86, 83, 79], [78, 81, 86], [85, 81, 78], [83, 86, 90], [90, 86, 83], [81, 83, 86]]
        R = [47, 47, 47, 47, 40, 40, 38, 42, 47, 40, 42, 47]
        bar = lambda b: t0+b*9*e
        for k in range(36):
            nt(t0+k*e*.5, e*.45, 85 if k % 2 else 83, 'square', .04)
        nt(t0, 18*e, 47, 'triangle', .22); nt(t0, 18*e, 59, 'triangle', .08)
        for k in range(18):
            tp(t0+k*e, .03+k*.012)
        for b in range(2, 11):
            B, r, g, th_ = bar(b), R[b], G[b-2], (4 if b == 6 else 3)
            for q in range(3):
                T, p = B+q*3*e, g[q]
                # the theme, on electric guitar an octave down from the old square-wave lead
                ng(T, 1.5*e, p-12, .12); ng(T+1.5*e, .5*e, p-12, .12); ng(T+2*e, e, p-12, .12)
                # the theme's notes again, three octaves down, as a sawtooth bass line with the same staccato rhythm
                nt(T, 1.5*e, p-36, 'sawtooth', .07); nt(T+1.5*e, .5*e, p-36, 'sawtooth', .07); nt(T+2*e, e, p-36, 'sawtooth', .07)
                # a beat in the theme's rhythm: bass drum on its long first note, a light snare on the short one, a full
                # snare on the last
                kd(T, .45); sn(T+1.5*e, .1); sn(T+2*e, .28)
                nt(T, 1.4*e, r+(7 if q == 1 else 0), 'triangle', .22)
                for o in (0, 2):
                    for i in (0, th_, 7):
                        nt(T+o*e, e*.7, r+24+i, 'sawtooth', .02)
                tp(T, .08 if q else .22)
        B = bar(11)
        ng(B, 9*e, 83-12, .13)
        nt(B, 9*e, 83-36, 'sawtooth', .07)
        kd(B, .2); sn(B, .15)
        for m in (47, 59):
            nt(B, 9*e, m, 'triangle', .22)
        for m in (59, 62, 66, 71):
            nt(B, 9*e, m, 'sawtooth', .03)
        tp(B, .35); nh(B, 1.2, .12, 4000)
    else:
        t0, s = start, e
        L = [[62, 66, 69, 74, 78, 74, 69, 66], [64, 67, 71, 76, 79, 76, 71, 67], [66, 69, 73, 78, 81, 78, 73, 69], [69, 73, 76, 81, 76, 73, 69, 64],
             [67, 71, 74, 79, 83, 79, 74, 71], [69, 73, 76, 81, 85, 81, 76, 73], [74, 78, 81, 86, 81, 78, 74, 78], [73, 76, 79, 85, 79, 76, 73, 69]]
        CH = [[62, 66, 69], [64, 67, 71], [66, 69, 73], [69, 73, 76], [67, 71, 74], [69, 73, 76], [74, 78, 81], [73, 76, 79]]
        Bs = [[38, 38], [40, 40], [42, 42], [45, 45], [43, 43], [45, 45], [38, 50], [45, 45]]
        for p in range(2):
            for b in range(8):
                T0 = t0+(p*8+b)*8*s
                for i in range(8):
                    t = T0+i*s
                    nt(t, s*.95, L[b][i]+12*p, 'square', .05)
                    if i % 2 == 0:
                        for m in CH[b]:
                            nt(t, s*1.7, m, 'sawtooth', .025)
                        nh(t, .03, .05, 7000)
                    if i == 4:
                        nh(t, .09, .12, 1800)
                    if p and i == 0:
                        tp(t, .25)
                for h in range(2):
                    nt(T0+h*4*s, s*3.6, Bs[b][h], 'triangle', .2); nt(T0+h*4*s, s*3.6, Bs[b][h]+12, 'triangle', .07)
        tf = t0+16*8*s+.05

        def ch(t, notes, bs, d):
            for m in notes:
                nt(t, d, m, 'square', .045)
            for m in notes:
                nt(t, d, m-12, 'sawtooth', .035)
            for m in bs:
                nt(t, d, m, 'triangle', .22)
            tp(t, .35)
        An, Dn = [69, 73, 76, 81], [74, 78, 81, 86]
        for k in (0, .34, .68):
            ch(tf+k, An, [33, 45], .3)
        for k in (1.2, 1.54, 1.88):
            ch(tf+k, Dn, [26, 38], .3)
        ch(tf+2.6, Dn, [26, 38, 50], 5.6); nh(tf+2.6, 3.2, .15, 4000)
        for i in range(24):
            tp(tf+2.6+i*.14, .05+i*.012)
    mg = (filt(saw, 'lowpass', 2200.0)+filt(oth, 'lowpass', 6000.0)+filt(gtr, 'lowpass', 3800.0)+dry)*mgv
    D = int(dly*SR)
    dl = np.zeros(n)
    for st in range(D, n, D):
        k = min(D, n-st)
        dl[st:st+k] = mg[st-D:st-D+k]+fbv*dl[st-D:st-D+k]
    out = mg+dl
    out = np.tanh(out*1.6/max(1e-6, np.abs(out).max()))*.6
    return out


SOUND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sounds')
_recordings = {}


def recording(name):
    """A 16-bit WAV from the sounds folder as (mono float samples, rate), or None if it is missing or unreadable."""
    if name not in _recordings:
        rec = None
        try:
            import wave
            with wave.open(os.path.join(SOUND_DIR, name), 'rb') as w:
                if w.getsampwidth() == 2:
                    a = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float64)/32768
                    rec = (a.reshape(-1, w.getnchannels()).mean(axis=1), w.getframerate())
        except (OSError, EOFError, ValueError):
            rec = None
        _recordings[name] = rec
    return _recordings[name]


def engine_recording():
    """The cockpit engine recording (a seamless loop), or None."""
    return recording('cockpit-engine.wav')


def amb_loop(f, L=4.0):
    """The cockpit engine sound at throttle f (0..1), as a seamless loop of L seconds. With the recording, it plays
    faster and higher as f rises (0.8x to 1.25x) and brightens (low-pass 900 to 6900 Hz), at 0.065 to 0.1 RMS;
    without it, the original synthesized hum, engine and rush."""
    rec = engine_recording()
    if rec is not None:
        src, rate = rec
        n, X = int(L*SR), int(.25*SR)
        pos = (np.arange(n+X)*((.8+.45*f)*rate/SR)) % len(src)
        i0 = pos.astype(int)
        fr = pos-i0
        y = src[i0]*(1-fr)+src[(i0+1) % len(src)]*fr
        t = np.linspace(0, 1, X)
        y[:X] = y[:X]*np.sqrt(t)+y[n:n+X]*np.sqrt(1-t)  # the tail flows into the head, so the loop has no seam
        y = filt(y[:n], 'lowpass', 900+f*6000, circular=True)
        return y*((.065+.035*f)/max(1e-9, float(np.sqrt(np.mean(y*y)))))
    n = int(L*SR)
    q = lambda hz: round(hz*L)/L
    t = np.arange(n)
    h = np.sin(2*np.pi*q(55)*t/SR)+osc('triangle', np.full(n, q(110.7)))
    h = filt(h, 'lowpass', 300.0, circular=True)*.14
    e = filt(osc('sawtooth', np.full(n, q(38+f*95))), 'lowpass', 300+f*700, circular=True)*(.015+f*.04)
    ns = filt(noise(n), 'lowpass', 500+f*2200, circular=True)*(.08+f*.35)
    n2 = filt(noise(n), 'highpass', 1500+f*2500, circular=True)*(.01+f*.12)
    return (h+e+ns+n2)*.45


def siren_loop():
    L = 5/1.4
    n = int(L*SR)
    fc = round(800*L)/L
    t = np.arange(n)/SR
    s = osc('sawtooth', fc+300*np.sin(2*np.pi*1.4*t))
    return filt(s, 'lowpass', 2200.0, circular=True)*.07


def blip():
    k = random.random()
    if k < .45:
        return tn('square', rnd(700, 1800), rnd(700, 1800), .07, .025)
    if k < .7:
        return mix([(0, tn('square', 1200, 1200, .05, .025)), (.11, tn('square', 1500, 1500, .05, .025))])
    if k < .9:
        return nz('bandpass', rnd(300, 900), rnd(300, 900), .35, .12, 3, N=1024)
    return tn('sawtooth', rnd(90, 140), rnd(60, 90), .5, .04)


def crack():
    parts = [(0, tn('sine', rnd(60, 100), rnd(24, 38), rnd(.2, .34), 1)),
             (0, tn('triangle', rnd(90, 150), rnd(35, 60), rnd(.12, .2), .5)),
             (0, nz('lowpass', rnd(500, 900), 60, rnd(.1, .2), .8, 1))]
    t = 0.0
    for _ in range(2+random.randrange(4)):
        f = rnd(60, 550)
        parts += [(t, nz('highpass', rnd(1250, 3250), rnd(600, 1500), rnd(.012, .035), .7, 1, N=256)),
                  (t, tn('sawtooth', f, f*rnd(.4, 1.6), rnd(.022, .055), .3)),
                  (t, tn('square', f*rnd(1.4, 2.6), f*rnd(.5, 1), rnd(.015, .035), .18))]
        t += rnd(.01, .04)
    return np.tanh(mix(parts))


# The drone's six working arms, rebuilt every frame (in the drone's model units) so they can move. Each reaches out
# from the left and right sides of the body in jointed segments, sideways and forward, with a tool on the end: two
# long three-jointed arms with a spinning power drill and a spinning circular saw, two medium two-jointed arms with
# hands whose fingers curl, and two short ones with a welding torch and a gripping claw. k: 0 folded back along the
# body (in flight), 1 working, when each arm sways toward the ship on its own rhythm.
DARM = (Obj(b=(-.86, .3, .3), L=(.95, .85, .6), w=.075, tool='drill', ph=0.0),
        Obj(b=(.86, .3, .3), L=(.95, .85, .6), w=.075, tool='saw', ph=1.7),
        Obj(b=(-.87, -.23, .25), L=(.62, .5), w=.06, tool='hand', ph=3.1),
        Obj(b=(.87, -.23, .25), L=(.62, .5), w=.06, tool='hand', ph=4.4),
        Obj(b=(-.62, -.62, .5), L=(.45, .38), w=.05, tool='torch', ph=2.3),
        Obj(b=(.62, -.62, .5), L=(.45, .38), w=.05, tool='claw', ph=5.2))


def drone_arms(t, k, rb=(0.0, 0.0)):
    """The arms' model (finished) and the tool tips, for time t and unfold k."""
    M, tips = Model(DRM.s, 1), {}
    S, C = math.sin, math.cos

    def tube(a, b, r0, r1, n, cf, sp=0.0, kf=None):
        """A tube of n sides from a (radius r0) to b (radius r1; 0 for a point), turned by sp round its axis; ends
        capped (in segments coloured by kf, if given)."""
        ax = nm(sub(b, a))
        p0 = nm(cr(ax, (0, 1, 0)) if abs(ax[1]) < .9 else cr(ax, (1, 0, 0)))
        p1 = cr(ax, p0)
        bi = len(M.v)

        def ring(c, r):
            for j in range(n):
                q = j/n*6.2832+sp
                M.v.append(list(ad(ad(c, p0, C(q)*r), p1, S(q)*r)))
        ring(a, r0)
        if r1 > 0:
            ring(b, r1)
        else:
            M.v.append(list(b))
        ca = len(M.v)
        M.v.append(list(a))
        cb = -1
        if r1 > 0:
            cb = len(M.v)
            M.v.append(list(b))
        for j in range(n):
            j1, c = (j+1) % n, hexc(cf(j))
            kc = hexc(kf(j) if kf else '#4a4f58')
            if r1 > 0:
                M.f.append(([bi+j, bi+j1, bi+n+j1, bi+n+j], c))
                M.f.append(([cb, bi+n+j1, bi+n+j], kc if kf else c))
            else:
                M.f.append(([bi+j, bi+j1, bi+n], c))
            M.f.append(([ca, bi+j, bi+j1], kc))

    def blk(c, r, col):
        box(M, c[0], c[1], c[2], r, r, r, col)
    for A in DARM:
        sx, sy = (1 if A.b[0] > 0 else -1), (1 if A.b[1] > 0 else -1 if A.b[1] < 0 else 0)
        n, w = len(A.L), t+A.ph
        tg = (sx*(1.7+.25*S(w*1.7))+rb[0], A.b[1]*.9-.45+.25*S(w*1.3+1)+rb[1], 1.5+.3*S(w*.9+2))  # rb: lean toward an edge
        d0 = nm(sub(tg, A.b))
        pp = mul(nm(cr(d0, (0, 0, 1))), sx*(sy or 1))
        bw = ((.55+.15*S(w*2.1), -.25+.2*S(w*1.6+.5), -.45+.2*S(w*2.6+1)) if n == 3 else (.5+.2*S(w*2.2), -.5+.25*S(w*1.8+.7)))
        bf = (.5, -1.1, 1.1) if n == 3 else (.6, -1.2)
        fold = nm((sx*.3, sy*.1, -1))
        p, d = A.b, None
        blk(p, A.w*1.4, '#3a3f48')
        for i in range(n):
            dw, df = nm(ad(d0, pp, bw[i])), nm(ad(fold, pp, bf[i]*.6))
            d = nm(ad(mul(df, 1-k), dw, k))
            q = ad(p, d, A.L[i])
            tube(p, q, A.w, A.w*.85, 4, lambda j: '#9aa0aa' if j % 2 else '#b8bcc6')
            blk(q, A.w*1.25, '#3a3f48')
            p = q
        rt = nm(cr((0, 1, 0), d) if abs(d[1]) < .9 else cr((1, 0, 0), d))
        up = cr(d, rt)
        at = lambda a, b, c: ad(ad(ad(p, d, a), up, b), rt, c)
        if A.tool == 'drill':
            tube(p, at(.12, 0, 0), .08, .08, 6, lambda j: '#555a63')
            tube(at(.12, 0, 0), at(.65, 0, 0), .07, 0, 6, lambda j: '#c8ccd4' if j % 2 else '#6a707a', t*25*k)
            tips['drill'] = at(.65, 0, 0)
        elif A.tool == 'saw':
            c = at(.36, 0, 0)
            tube(p, at(.1, 0, 0), .06, .06, 4, lambda j: '#555a63')
            tube(ad(c, rt, -.03), ad(c, rt, .03), .4, .4, 16, lambda j: '#e8eaee' if j % 2 else '#8a9099', t*18*k,
                 lambda j: '#c4c9d2' if j % 4 < 2 else '#8d939d')
            tips['saw'] = at(.76, 0, 0)
        elif A.tool == 'hand':
            cu = k*(.55+.5*S(t*2.6+A.ph))
            tube(p, at(.16, 0, 0), .08, .08, 4, lambda j: '#c9a27a')
            for o in (-.055, 0, .055):
                a = at(.16, 0, o)
                b = ad(a, rotV(d, rt, -cu*.6), .09)
                tube(a, b, .022, .02, 4, lambda j: '#c9a27a')
                tube(b, ad(b, rotV(d, rt, -cu*1.4), .08), .02, .016, 4, lambda j: '#b88f68')
            side = 1 if A.b[0] < 0 else -1
            a = at(.05, 0, .085*side)
            dd = nm(ad(rotV(d, up, .9*side), up, -cu*.5))
            tube(a, ad(a, dd, .1), .022, .018, 4, lambda j: '#c9a27a')
        elif A.tool == 'torch':
            tube(p, at(.22, 0, 0), .05, .025, 6, lambda j: '#8a5a2a')
            tips['torch'] = at(.24, 0, 0)
        else:
            o = k*(.35+.3*S(t*3.1+A.ph))
            tube(p, at(.06, 0, 0), .06, .06, 4, lambda j: '#555a63')
            for sg in (-1, 1):
                a = at(.06, sg*.04, 0)
                b = ad(a, nm(ad(d, up, sg*o)), .16)
                tube(a, b, .025, .02, 4, lambda j: '#d0d4dc')
                tube(b, ad(b, nm(ad(d, up, -sg*.6)), .1), .02, .012, 4, lambda j: '#d0d4dc')
    M.finish()
    return M, tips


def render_sfx():
    S = {}
    n = int(.34*SR)
    # player's laser: a laser shot recording (0.43 s, below). If the file is missing, the synthesized laser: a falling
    # zap (700 -> 105 Hz) with a sawtooth buzz, a thump, a low thud, deep bass, a sawtooth growl and a burst of white
    # noise, through gentle saturation (.95 tanh(1.5 x)) so the bass can be loud without clipping
    f = np.concatenate([expseg(700, 280, int(.05*SR)), expseg(280, 105, int(.27*SR))])
    f = np.concatenate([f, np.full(n-len(f), 105.0)])
    env = np.concatenate([np.linspace(.001, .34, int(.008*SR)), expseg(.34, .001, int(.322*SR))])
    env = np.concatenate([env, np.full(n-len(env), .001)])
    S['laser'] = .95*np.tanh(1.5*mix([(0, (osc('sine', f)+osc('triangle', 2*f)*(.07/.34)+osc('sawtooth', f)*(.12/.34))*env),
                                       (0, tn('sine', 75, 21, .28, .45)), (0, tn('triangle', 150, 35, .2, .12)),
                                       (0, nz('lowpass', 250, 30, .2, .3, 1)), (0, tn('sine', 70, 32, .5, .8)),
                                       (0, tn('triangle', 140, 64, .3, .06)), (0, tn('sawtooth', 90, 38, .4, .22)),
                                       (0, nz('highpass', 40, 40, .25, .15, .7))]))
    pl = recording('player-laser.wav')
    if pl is not None:
        a, rate = pl
        S['laser'] = np.interp(np.arange(int(len(a)*SR/rate))*rate/SR, np.arange(len(a)), a)
    # enemy fire: a rocket-launcher recording (1.3 s), or two beeps if the file is missing
    rl = recording('enemy-fire.wav')
    if rl is not None:
        a, rate = rl
        S['pew'] = np.interp(np.arange(int(len(a)*SR/rate))*rate/SR, np.arange(len(a)), a)
    else:
        pw = tn('square', 1600, 380, .09, .05)
        S['pew'] = mix([(0, pw), (.13, pw)])
    # a Hawk's twin lasers: two quick high zaps 50 ms apart, the second a little lower and softer (2100 -> 840 Hz in
    # 50 ms, -> 315 Hz by 0.2 s: a high zap), sine with a sawtooth buzz and a triangle overtone
    def zap(pm, vm):
        f = np.concatenate([expseg(2100*pm, 840*pm, int(.05*SR)), expseg(840*pm, 315*pm, int(.16*SR))])
        env = np.concatenate([np.linspace(.001, .22, int(.005*SR)), expseg(.22, .001, len(f)-int(.005*SR))])
        return (osc('sine', f)+.35*osc('sawtooth', f)+.2*osc('triangle', 2*f))*env*vm
    S['hzap'] = mix([(0, zap(1, 1)), (.05, zap(.94, .8))])
    S['boom'] = np.tanh(mix([(0, nz('lowpass', 2500, 50, 1.6, .7, .7)), (0, nz('lowpass', 260, 22, 3.4, 1, 1.2)),
                             (0, tn('sine', 60, 14, 3.2, 1)), (0, tn('sine', 40, 12, 3.6, .8)),
                             (0, nz('highpass', 4000, 1200, .5, .14, N=1024)),
                             (.42, nz('lowpass', 200, 25, 2, .7, 1)), (.42, tn('sine', 48, 13, 1.8, .6))]))
    # warp: a jet fly-by recording (6 s; the pass is at about 2.4 s, as the red shift reaches full), or the
    # synthesized rush if the file is missing
    fly = recording('warp-flyby.wav')
    if fly is not None:
        a, rate = fly
        S['warp'] = np.interp(np.arange(int(len(a)*SR/rate))*rate/SR, np.arange(len(a)), a)
    else:
        d = 8.1
        w1 = filt(noise(int(d*SR)), 'lowpass', ramp3(120, 1000, 150, 2.5, 5.5, 8, d))*ramp3(.05, 1.2, .01, 2.5, 5.5, 8, d)
        w2 = osc('sawtooth', ramp3(28, 75, 30, 2.5, 5.5, 8, d))*ramp3(.02, .18, .01, 2.5, 5.5, 8, d)
        S['warp'] = np.tanh(w1+w2)
    # an enemy lighting its afterburners: a whoosh over a low bass rumble (2.6 s, made by tools/make_enemy_sounds.py)
    ab = recording('afterburner.wav')
    if ab is not None:
        a, rate = ab
        S['burn'] = np.interp(np.arange(int(len(a)*SR/rate))*rate/SR, np.arange(len(a)), a)
    # a Hawk's laser hitting you: a laser impact recording (1.4 s)
    lh = recording('laser-hit.wav')
    if lh is not None:
        a, rate = lh
        S['buzz'] = np.interp(np.arange(int(len(a)*SR/rate))*rate/SR, np.arange(len(a)), a)
    # a starbase destroyed: three long alarm tones (6 s) with a male voice saying "A Starbase has been destroyed." from the
    # first gap (made by tools/make_voice_lines.py); without the recordings, four low beeps (and the system's speech)
    sb, vs = recording('starbase-destroyed.wav'), recording('voice-starbase.wav')
    rs = lambda r: np.interp(np.arange(int(len(r[0])*SR/r[1]))*r[1]/SR, np.arange(len(r[0])), r[0])
    if sb is not None:
        S['sbbeep'] = mix([(0, rs(sb))]+([(.95, .75*rs(vs))] if vs is not None else []))
    else:
        S['sbbeep'] = mix([(o, tn('sawtooth', f, f, dd, .585)) for o, f, dd in ((0, 98, .1), (.24, 98, .1), (.48, 98, .1), (.72, 77.8, .9))])
    S['dock'] = tn('sine', 250, 1800, 1.3, .1)+tn('triangle', 500, 3600, 1.3, .05)
    # the hangar door's motor, and its clunk as it stops; the docking chime if its recording is missing (two sine tones)
    S['door'] = mix([(0, tn('sawtooth', 62, 50, 1.3, .03)), (0, nz('lowpass', 800, 300, 1.3, .05))])
    S['dmove'] = tn('triangle', 180, 320, .6, .03)  # the drone gliding to its next spot
    S['zap'] = mix([(0, nz('highpass', 2500, 6000, .06, .09)), (0, tn('square', 240, 70, .07, .03))])  # a short in the panel
    S['clunk'] = mix([(0, tn('sine', 95, 40, .25, .22)), (0, nz('lowpass', 500, 90, .2, .12))])
    S['bell'] = mix([(0, tn('sine', 440, 440, 1.6, .12)), (.5, tn('sine', 659, 659, 1.6, .1))])
    S['dun'] = tn('sine', 110, 70, .4, .22)  # a lost starbase lighting up on the map as the Federation falls
    # the repair drone at work: electric buzzes, servo whirs and crackles
    for i, f in enumerate((80, 105, 130, 155)):
        S['rbuzz'+str(i)] = tn('sawtooth', f, f*(.9 if i % 2 else 1.1), .14+.06*i, .08)
    S['rwhir'] = tn('square', 450, 1300, .18, .029)
    S['rcrack'] = nz('highpass', 3000, 5000, .07, .11)
    n = int(.47*SR)
    g = np.interp(np.arange(n)/SR, [0, .04, .38, .45, .47], [.001, .25, .25, .001, .001])
    note = lambda fr: (osc('sawtooth', np.full(n, fr))+osc('square', np.full(n, fr)))*g
    # the low-fuel warning, every 2 s: a recording of two falling 480 Hz beeps (1 s), or the old two-note tone if the file
    # is missing
    lf = recording('low-fuel.wav')
    if lf is not None:
        a, rate = lf
        S['fuel'] = .6*np.interp(np.arange(int(len(a)*SR/rate))*rate/SR, np.arange(len(a)), a)
    else:
        S['fuel'] = filt(mix([(0, note(130.81)), (.55, note(196.0))]), 'lowpass', 1200.0)
    return S


class Audio:
    """Pre-renders every sound on a background thread; plays them through pygame.mixer."""
    MUSIC, AMB_A, AMB_B, SIREN, WH_A, WH_B = 0, 1, 2, 3, 4, 5
    WHR = (.75, .87, 1.0, 1.15, 1.3)  # playback rates of the enemy engine loop, for the Doppler pitch

    def __init__(self):
        self.ok = pygame.mixer.get_init() is not None
        self.snd, self.amb, self.blips, self.cracks = {}, {}, [], []
        self.music = {}
        self.cur_music = None  # what the music channel is playing: 'title', 'coda' or None
        self.amb_level, self.amb_ch = None, 0
        self.siren_on = False
        self.nFT = 0.0
        self.nBp = 0.0
        self.pending_music = None
        self.wh, self.wh_k, self.wh_ch = {}, None, 0
        if not self.ok:
            return
        self.stereo = pygame.mixer.get_init()[2] >= 2
        pygame.mixer.set_num_channels(32)
        pygame.mixer.set_reserved(6)
        self.ch = [pygame.mixer.Channel(i) for i in range(6)]
        threading.Thread(target=self._render, daemon=True).start()

    def _mk(self, a):
        a = np.clip(a, -1, 1)
        i = (a*32767).astype(np.int16)
        if self.stereo:
            i = np.ascontiguousarray(np.column_stack([i, i]))
        return pygame.sndarray.make_sound(i)

    def _render(self):
        try:
            for k, v in render_sfx().items():
                self.snd[k] = self._mk(v)
            for lv in range(11):
                self.amb[lv] = self._mk(amb_loop(lv/10, L=8.0))
            # the damage-critical alarm, looped while damage is above 50%: a recording of two harsh warning buzzes
            # (1.2 s), or the old wailing siren if the file is missing
            da = recording('damage-alarm.wav')
            if da is not None:
                a, rate = da
                self.snd['siren'] = self._mk(np.interp(np.arange(int(len(a)*SR/rate))*rate/SR, np.arange(len(a)), a))
            else:
                self.snd['siren'] = self._mk(siren_loop())
            # the spoken warnings (and the docking chime, tools/make_dock_bell.py), recorded so they play whether or not
            # the computer has a speech system (made by tools/make_voice_lines.py)
            for k, f in (('vfuel', 'voice-fuel.wav'), ('vdamage', 'voice-damage.wav'), ('vhull', 'voice-hull.wav'), ('vrep', 'voice-repaired.wav'),
                         ('vdock', 'voice-dockready.wav'), ('vdepart', 'voice-depart.wav'), ('bell', 'dock-bell.wav'),
                         ('vlast', 'voice-lastbase.wav'), ('vfallen', 'voice-fallen.wav'),
                         # the repair drone's tools (tools/make_drone_sounds.py)
                         ('ddrill', 'drone-drill.wav'), ('dhammer', 'drone-hammer.wav'), ('dsander', 'drone-sander.wav')):
                vr = recording(f)
                if vr is not None:
                    a, rate = vr
                    self.snd[k] = self._mk(.75*np.interp(np.arange(int(len(a)*SR/rate))*rate/SR, np.arange(len(a)), a))
            wr = recording('enemy-whoosh.wav')  # the rush of enemy engines: a 4 s seamless loop, at each Doppler rate
            if wr is not None:
                a, rate = wr
                a2 = np.append(a, a[0])
                for k, r in enumerate(self.WHR):
                    m = int(round(len(a)*SR/rate/r))
                    self.wh[k] = self._mk(np.interp(np.arange(m)*(len(a)/m), np.arange(len(a2)), a2))
            self.blips = [self._mk(blip()) for _ in range(20)]
            self.cracks = [self._mk(crack()) for _ in range(12)]
            for k in ('coda',):  # (the old launch music, 'valk', is no longer played)
                win = recording('win-music.wav') if k == 'coda' else None
                if win is not None:
                    # the victory music: Charpentier's Te Deum prelude at double tempo as industrial rock
                    # (made from music/te-deum-prelude.mid by tools/make_win_music.py)
                    a, rate = win
                    self.music[k] = self._mk(.8*np.interp(np.arange(int(len(a)*SR/rate))*rate/SR, np.arange(len(a)), a))
                else:
                    self.music[k] = self._mk(render_music(k))
            ttl = recording('title-music.wav')  # the opening-screen music, 21 s (tools/make_title_music.py)
            if ttl is not None:
                a, rate = ttl
                self.music['title'] = self._mk(.7*np.interp(np.arange(int(len(a)*SR/rate))*rate/SR, np.arange(len(a)), a))
            lss = recording('loss-music.wav')  # losing a game: Arbeau's pavane for synths, violas, bass and snares
            if lss is not None:                 # (tools/make_loss_music.py)
                a, rate = lss
                self.music['loss'] = self._mk(.8*np.interp(np.arange(int(len(a)*SR/rate))*rate/SR, np.arange(len(a)), a))
                if self.pending_music == k:
                    self.play_music(k)
        except Exception as ex:  # audio is optional; never take the game down
            self.failed = True  # (so the opening screen stops saying it's preparing sound)
            print('raiderz: audio rendering failed:', ex, file=sys.stderr)

    def play(self, name, vol=1.0):
        if not self.ok or name not in self.snd:
            return
        c = self.snd[name].play()
        if c:
            c.set_volume(cl(vol, 0, 1))

    def stop_effects(self):
        """Stop every one-shot sound still playing (the warp, explosions...): all but the reserved channels."""
        if self.ok:
            for i in range(6, pygame.mixer.get_num_channels()):
                pygame.mixer.Channel(i).stop()

    def play_pan(self, name, vol, pan):
        """Play a sound at volume vol, panned from -1 (left) to 1 (right)."""
        if not self.ok or name not in self.snd:
            return
        c = self.snd[name].play()
        if c:
            v = cl(vol, 0, 1)
            if self.stereo:
                c.set_volume(v*min(1, 1-pan), v*min(1, 1+pan))
            else:
                c.set_volume(v)

    def whoosh(self, on, vol, pan, rate):
        """The rush of nearby enemy engines: loops at volume vol and pan, at the nearest prepared Doppler rate."""
        if not self.ok or not self.wh:
            return
        if not on:
            if self.wh_k is not None:
                self.ch[self.WH_A+self.wh_ch].fadeout(300)
                self.wh_k = None
            return
        k = min(range(len(self.WHR)), key=lambda i: abs(self.WHR[i]-rate))
        if k != self.wh_k:  # change pitch: start the new rate's loop and fade the old one out
            self.ch[self.WH_A+self.wh_ch].fadeout(120)
            self.wh_ch ^= 1
            self.ch[self.WH_A+self.wh_ch].play(self.wh[k], loops=-1)
            self.wh_k = k
        v = cl(vol, 0, 1)
        c = self.ch[self.WH_A+self.wh_ch]
        if self.stereo:
            c.set_volume(v*min(1, 1-pan), v*min(1, 1+pan))
        else:
            c.set_volume(v)

    def voice(self, key, text, low=False):
        """A spoken warning: its recording, or the system's speech if the recording is missing."""
        if self.ok and key in self.snd:
            self.play(key)
            self.voice_end = now()+self.snd[key].get_length()
        else:
            say(text, low)
            self.voice_end = now()+1.8

    def voice_free(self):
        """True when no spoken warning is still playing (with a short gap after the last one)."""
        return now() >= getattr(self, 'voice_end', 0)+.15

    def play_crack(self):
        if self.ok and self.cracks:
            random.choice(self.cracks).play()

    def play_music(self, k):
        if not self.ok:
            return
        if k in self.music:
            self.pending_music = None
            self.ch[self.MUSIC].play(self.music[k])
            self.cur_music = k
        else:
            self.pending_music = k

    def stop_music(self):
        if self.ok:
            self.pending_music = None
            self.ch[self.MUSIC].fadeout(40)
            self.cur_music = None

    def title(self, on):
        """The opening-screen music: the 'Moonlight' Sonata as rock, played once each time the opening screen comes up."""
        if not self.ok or 'title' not in self.music:
            return
        if on and self.cur_music != 'title':  # (cuts off the victory music when you go back to the opening screen)
            self.ch[self.MUSIC].play(self.music['title'])
            self.cur_music = 'title'
        elif not on and self.cur_music == 'title':
            self.ch[self.MUSIC].fadeout(300)
            self.cur_music = None

    def ambient(self, on, level):
        if not self.ok:
            return
        lv = level if on else None
        if lv == self.amb_level or (lv is not None and lv not in self.amb):
            return
        old = self.ch[self.AMB_A+self.amb_ch]
        old.fadeout(300 if lv is None else 200)
        self.amb_level = lv
        if lv is not None:
            self.amb_ch ^= 1
            self.ch[self.AMB_A+self.amb_ch].play(self.amb[lv], loops=-1, fade_ms=200)
        if on and self.blips and now() > self.nBp:
            self.nBp = now()+rnd(2.5, 7)
            c = random.choice(self.blips).play()
            if c:
                c.set_volume(1)

    def siren(self, on):
        if not self.ok or 'siren' not in self.snd or on == self.siren_on:
            return
        self.siren_on = on
        if on:
            self.ch[self.SIREN].play(self.snd['siren'], loops=-1, fade_ms=100)
        else:
            self.ch[self.SIREN].fadeout(150)

    def fuel_tone(self, on):
        if not on:
            self.nFT = 0.0
            return
        if now() >= self.nFT:
            self.nFT = now()+2
            self.play('fuel')

    def pause_all(self, on):
        if self.ok:
            (pygame.mixer.pause if on else pygame.mixer.unpause)()


SPD = shutil.which('spd-say')
ESPEAK = shutil.which('espeak-ng') or shutil.which('espeak')


def say(t, low=False):
    """Speak t in a female voice; low=True speaks lower (the damage warning)."""
    try:
        if SPD:
            subprocess.Popen([SPD, '-t', 'female1', '-p', '-30' if low else '30', t], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        elif ESPEAK:
            subprocess.Popen([ESPEAK, '-v', 'en+f3', '-p', '35' if low else '70', t], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
    except OSError:
        pass


def speech_cancel():
    try:
        if SPD:
            subprocess.Popen([SPD, '-C'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


# ---------------------------------------------------------------- nebula textures
def _vn(x, y, s):
    xi, yi = np.floor(x), np.floor(y)
    xf, yf = x-xi, y-yi

    def h(a, b):
        n = np.sin(a*127.1+b*311.7+s*74.7)*43758.5453
        return n-np.floor(n)
    u, v = xf*xf*(3-2*xf), yf*yf*(3-2*yf)
    return h(xi, yi)*(1-u)*(1-v)+h(xi+1, yi)*u*(1-v)+h(xi, yi+1)*(1-u)*v+h(xi+1, yi+1)*u*v


def _fbm(x, y, s):
    a, t = .5, 0
    for i in range(5):
        t = t+a*_vn(x, y, s+i)
        x, y, a = x*2.03, y*2.03, a*.5
    return t


def make_neb(seed, c1, c2, c3, N=192):
    i, j = np.meshgrid(np.arange(N), np.arange(N), indexing='ij')  # (x, y)
    u, v = i/N*4, j/N*4
    w = _fbm(u+_fbm(u, v, seed)*1.6, v+_fbm(u+5, v, seed+9)*1.6, seed)
    fall = np.maximum(0, 1-np.hypot(i/N-.5, j/N-.5)*2)
    dust = _fbm(u*1.7+9, v*1.7, seed+30)
    a = np.clip(w**1.6*2.4*fall*fall*(1-np.maximum(0, dust-.48)*1.8), 0, 1)
    t = np.clip(w*1.8-.3, 0, 1)
    c1, c2, c3 = (np.array(c, float) for c in (c1, c2, c3))
    rgb = np.clip(c1*(1-t[..., None])+c2*t[..., None]+c3*(t**3)[..., None], 0, 255)
    pm = rgb*a[..., None]
    for _ in range(70):
        px, py = random.randrange(N), random.randrange(N)
        r = 2 if random.random() < .1 else 1
        pm[px:px+r, py:py+r] += 255*(.5+random.random()*.5)
    pm = np.clip(pm*.9, 0, 255).astype(np.uint8)
    return pygame.surfarray.make_surface(pm)


# ---------------------------------------------------------------- drawing helpers
_fonts, _tcache = {}, {}
FONT_PATH = None


def font(z):
    f = _fonts.get(z)
    if f is None:
        f = pygame.font.Font(FONT_PATH, z)
        _fonts[z] = f
    return f


def tx(surf, s, x, y, c='#7fe8ff', z=20, a='left'):
    s = str(s)
    key = (s, c, z)
    img = _tcache.get(key)
    if img is None:
        if len(_tcache) > 600:
            _tcache.clear()
        img = font(z).render(s, True, hexc(c) if isinstance(c, str) else c)
        _tcache[key] = img
    w = img.get_width()
    x = x-w/2 if a == 'center' else (x-w if a == 'right' else x)
    surf.blit(img, (round(x), round(y-font(z).get_ascent())))


def shade(surf, rect, rgb, a):
    """Composite a translucent colour over rect (canvas 'source-over' fill)."""
    r = pygame.Rect(rect).clip(surf.get_rect())
    if r.w <= 0 or r.h <= 0:
        return
    k = int(255*(1-a))
    surf.fill((k, k, k), r, special_flags=pygame.BLEND_RGB_MULT)
    if any(rgb):
        surf.fill(tuple(int(c*a) for c in rgb), r, special_flags=pygame.BLEND_RGB_ADD)


def grad_shape(dest, bbox, p0, p1, stops, draw_mask):
    x0, y0, w, h = bbox
    X, Y = np.meshgrid(np.arange(x0, x0+w)+.5, np.arange(y0, y0+h)+.5, indexing='ij')
    dx, dy = p1[0]-p0[0], p1[1]-p0[1]
    t = np.clip(((X-p0[0])*dx+(Y-p0[1])*dy)/(dx*dx+dy*dy), 0, 1)
    pos = [s[0] for s in stops]
    cols = np.array([hexc(s[1]) for s in stops], float)
    rgb = np.stack([np.interp(t, pos, cols[:, k]) for k in range(3)], -1).astype(np.uint8)
    gs = pygame.surfarray.make_surface(rgb)
    m = pygame.Surface((w, h), pygame.SRCALPHA)
    m.fill((0, 0, 0, 0))
    draw_mask(m, -x0, -y0)
    m.blit(gs, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    dest.blit(m, (x0, y0))


def ipt(p):
    return (int(cl(p[0], -30000, 30000)), int(cl(p[1], -30000, 30000)))


def circle(surf, c, p, r, w=0):
    r = int(round(min(r, 20000)))
    if r >= 1:
        pygame.draw.circle(surf, c, ipt(p), r, w)


_glow = {}


def glow(dst, x, y, r, c, q):
    """Additive two-tone glow ball (canvas 'lighter' arcs)."""
    r = min(r, 700)
    ri = int(r) if r < 48 else int(48*1.08**round(math.log(r/48, 1.08)))
    qi = int(round(cl(q, 0, 1)*10))
    if qi == 0 or ri < 1:
        return
    key = (c, qi, ri)
    s = _glow.get(key)
    if s is None:
        if len(_glow) > 3000:
            _glow.clear()
        qq = qi/10
        s = pygame.Surface((2*ri+2, 2*ri+2))
        s.fill((0, 0, 0))
        oc = tuple(int(k*qq*.3) for k in c)
        pygame.draw.circle(s, oc, (ri+1, ri+1), ri)
        ic = tuple(min(255, oc[k]+int((255, 235, 170)[k]*qq*.5)) for k in range(3))
        pygame.draw.circle(s, ic, (ri+1, ri+1), max(1, int(ri*.45)))
        _glow[key] = s
    dst.blit(s, (int(x)-ri-1, int(y)-ri-1), special_flags=pygame.BLEND_RGB_ADD)


# ---------------------------------------------------------------- game
BTN = [Obj(x=1206, w=66, k='joystick', l='JOYSTICK'), Obj(x=1276, w=100, k='rev', l='REVERSE Y-AXIS'),
       Obj(x=1380, w=54, k='mouse', l='MOUSE'), Obj(x=1438, w=68, k='keyboard', l='KEYBOARD'),
       Obj(x=1510, w=56, k='touch', l='TOUCH')]
SSZ = 6000
BGC = (2, 3, 10)


class _Quiet:
    """Silent stand-in for Audio, used when rendering the How To Play pictures offscreen."""
    ok, music = False, ''

    def __getattr__(self, name):
        return lambda *a, **k: None


class Game:
    def __init__(self, screen, audio):
        self.screen, self.audio = screen, audio
        self.view = pygame.Surface((VW, LH)).convert()
        self.addl = pygame.Surface((VW, LH)).convert()
        self.cam = Obj(p=(0, 0, 0), r=(1, 0, 0), u=(0, 1, 0), f=(0, 0, 1))
        self.buzzT = 0.0  # when the next laser-hit buzz may play
        self.st, self.paused, self.th, self.energy, self.fuel, self.dmg, self.score = 'title', False, 3, 100.0, 100.0, 0.0, 0
        self.ps = [0, 0]
        self.FL, self.SB, self.OF = [], [], []
        self.EN, self.LS, self.EM, self.PT = [], [], [], []
        self.cool, self.BASE, self.msgT, self.msg, self.sbT, self.wpN, self.mvN = 0.0, None, 0.0, '', 0.0, 0, 0
        self.sbBonus = self.sbLeft = 0
        self.winAt, self.winStep = 0.0, 0
        self.mode, self.rsh, self.revY, self.dmgAl, self.fuelAl, self.nD, self.nF = 'mouse', 0.0, False, False, False, 0.0, 0.0
        self.CFX, self.dmg_step, self.cfx_last = [], 0, -1
        self.skill = 1  # skill level, 1 to 10: makes the enemies tougher in even steps (see sk_f)
        self.overMsg, self.wt, self.wd, self.tgt, self.flash, self.shake, self.shotN = 'SHIP DESTROYED', 0.0, [0, 0], None, 0.0, 0.0, 0
        self.mx, self.my, self.mdown = float(CX), float(CY), False
        self.KD = {}
        self.TN, self.tid, self.tst = [0.0, 0.0], None, [0.0, 0.0]
        self.jU = self.jD = False
        self.joys = {}
        self.ht, self.ht_wasP, self.ht_bg, self.ht_views = False, False, None, []
        self.stars = np.random.uniform(0, SSZ, (800, 3))
        neb = [((.5, .2, .8), .6, 1, [200, 50, 120], [60, 110, 255], [255, 230, 200]),
               ((-.7, -.1, .6), .75, 7, [255, 120, 30], [30, 170, 170], [255, 240, 200]),
               ((.1, -.5, -.8), .65, 13, [220, 40, 50], [70, 60, 200], [255, 200, 180]),
               ((-.3, .3, .9), .45, 21, [40, 160, 200], [160, 60, 200], [220, 255, 255]),
               ((.75, -.25, .55), .35, 33, [230, 90, 40], [200, 40, 120], [255, 230, 160]),
               ((.3, .2, -.9), .5, 45, [70, 200, 120], [40, 90, 200], [230, 255, 230])]
        # Background pictures from the backgrounds folder: one per sector, moving on to the next after each warp.
        # Each is a big billboard in the sky, placed straight ahead as you arrive; it fades in over 1.5 seconds.
        # Without the folder the game falls back to its generated nebulae.
        bgdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backgrounds')
        # Files play in number order (Background2 before Background10), ignoring letter case. Each is shrunk to at most
        # 1600 pixels wide and its edges faded to black as it loads, so any picture can be dropped into the folder.
        self.PIX = []
        if os.path.isdir(bgdir):
            def order(fn):
                n = re.findall(r'\d+', fn)
                return (int(n[-1]) if n else 1 << 30, fn.lower())
            for fn in sorted(os.listdir(bgdir), key=order):
                if fn.lower().endswith(('.jpg', '.jpeg', '.png')):
                    try:
                        s = pygame.image.load(os.path.join(bgdir, fn)).convert()
                    except pygame.error:
                        continue
                    if s.get_width() > 1600:
                        s = pygame.transform.smoothscale(s, (1600, max(1, round(s.get_height()*1600/s.get_width()))))
                    self.PIX.append(fade_edges(pygame.surfarray.array3d(s).swapaxes(0, 1)))
        self.PIXA = self.PIX
        self.BGL = [bright_spot(a) for a in self.PIX]  # where the light comes from in each picture
        self.LT = LT0
        self.bgI, self.bgD, self.bgR, self.bgU, self.bgT = 0, (0, 0, 1), (1, 0, 0), (0, 1, 0), 9.0
        # view rays for the sky picture, one per 2 x 2 block of view pixels, in camera coordinates (x right, y up, F ahead)
        self.skyX = ((np.arange(VW//2)+.5)*2-CX)[None, :].astype(np.float32)
        self.skyY = (CY-(np.arange(LH//2)+.5)*2)[:, None].astype(np.float32)
        # during a warp the picture changes every frame and is red-shifted, so one ray per 4 x 4 pixels is enough
        self.skyX4 = ((np.arange(VW//4)+.5)*VW/(VW//4)-CX)[None, :].astype(np.float32)
        self.skyY4 = (CY-(np.arange(LH//4)+.5)*LH/(LH//4))[:, None].astype(np.float32)
        self.skyK, self.skyS = None, None
        self.bgSw = True  # True once this warp's picture change has happened
        self.BG = [] if self.PIX else [Obj(d=nm(d), r=r, t=make_neb(sd, a, b, c).convert()) for d, r, sd, a, b, c in neb]
        self.build_static()

    # ------------------------------------------------ input helpers
    def pad(self):
        for j in self.joys.values():
            return j
        return None

    @staticmethod
    def dz(v): return 0 if abs(v) < .15 else v

    def pad_state(self, j):
        ax = [j.get_axis(i) if j.get_numaxes() > i else 0.0 for i in (0, 1)]
        fire = j.get_numbuttons() > 0 and j.get_button(0)
        hy = j.get_hat(0)[1] if j.get_numhats() > 0 else 0
        up = hy > 0 or (j.get_numbuttons() > 12 and j.get_button(11))
        dn = hy < 0 or (j.get_numbuttons() > 12 and j.get_button(12))
        return ax, fire, up, dn

    def wc(self, x, y): return round(3+math.hypot(x-self.ps[0], y-self.ps[1])*3)

    # ------------------------------------------------ world setup
    def new_game(self):
        FL = [[None]*8 for _ in range(8)]
        SB = [[False]*8 for _ in range(8)]
        bs = []
        k, tot = 0, math.floor(rnd(2, 5))
        while k < tot:
            x, y = math.floor(rnd(2, 6)), math.floor(rnd(2, 6))
            if any(max(abs(b[0]-x), abs(b[1]-y)) < 2 for b in bs):  # apart, so each has 8 open squares round it
                continue
            SB[y][x] = k+1  # (its number, 1 to 4)
            bs.append((x, y))
            k += 1
        dm = lambda x, y: min(max(abs(b[0]-x), abs(b[1]-y)) for b in bs)
        ed = [(x, y) for y in range(8) for x in range(8) if x == 0 or y == 0 or x == 7 or y == 7]
        cd = [c for c in ed if dm(*c) >= 3]
        if len(cd) < 6:
            cd = [c for c in ed if dm(*c) >= 2]
        random.shuffle(cd)
        OF = []
        N = self.fleet_n()
        sz = self.fleet_sizes(N)
        mk = lambda: [random.choice((0, 0, 1, 1, 2)) for _ in range(sz.pop())]
        inM = lambda x, y: 0 <= x < 8 and 0 <= y < 8
        ci = 0
        for _ in range(N):
            if random.random() >= .4 and ci < len(cd) and ci < self.MAXF:
                c = cd[ci]; ci += 1
                FL[c[1]][c[0]] = mk()
            else:
                tries = 0
                while True:
                    x, y = math.floor(rnd(-3, 11)), math.floor(rnd(-3, 11))
                    tries += 1
                    if not ((inM(x, y) or any(o.x == x and o.y == y for o in OF)) and tries < 200):
                        break
                if not inM(x, y):
                    OF.append(Obj(x=x, y=y, s=mk()))
        self.FL, self.SB, self.OF = FL, SB, OF
        fr = [[x, y] for y in range(8) for x in range(8) if not FL[y][x] and not SB[y][x]]
        self.ps = random.choice(fr)
        self.BASE, self.msgT, self.sbT, self.wpN, self.mvN, self.DK = None, 0.0, 0.0, 0, 0, None
        self.dmgAl = self.fuelAl = False
        self.CFX, self.dmg_step = [], 0
        self.overMsg = 'SHIP DESTROYED'
        self.kills, self.SBlost, self.lossK, self.pwr, self.wflash = 0, [], '', 1.0, 0.0
        self.sbBonus = self.sbLeft = 0
        speech_cancel()
        self.energy, self.fuel, self.dmg, self.score, self.th = 100.0, 100.0, 0.0, 0, 3
        self.EN, self.LS, self.EM, self.PT = [], [], [], []
        self.paused = False
        self.cam.r, self.cam.u, self.cam.f = (1, 0, 0), (0, 1, 0), (0, 0, 1)
        self.bgI, self.bgD, self.bgR, self.bgU, self.bgT = 0, (0, 0, 1), (1, 0, 0), (0, 1, 0), 9.0
        self.skyK = None
        self.bg_light()
        self.st, self.rsh = 'play', 0.0
        self.audio.stop_music()
        self.audio.stop_music()  # a game launches without music (the opening-screen music stops)

    def spawn(self, fl):
        c = self.cam
        for t in fl:
            dist = rnd(2500, 3800)
            d = nm(ad(ad(mul(c.r, rnd(-1, 1)), c.u, rnd(-.4, .4)), c.f, rnd(.4, 1)))
            p = ad(c.p, d, dist)
            e = Obj(t=t, p=p, r=(1, 0, 0), u=(0, 1, 0), f=nm(sub(c.p, p)), hp=self.e_hits(t), mhp=self.e_hits(t), cd=rnd(1, 3),
                    mode='atk', mt=0.0, bd=(0, 0, 1), dead=False, jt=0.0, jx=0.0, jy=0.0, js=1.0, sm=1.0,
                    gI=1.0, gk=1.0, gt=0.0, gb=0.0, ab=0.0, abc=rnd(2, 6), abk=0.0, ax=0.0, ay=0.0)
            turn(e, 0, 0, 0)
            self.EN.append(e)

    # Fleet movement, run after every warp. As in the original game, how often a fleet moves depends on its size: 4 or
    # more ships move on every warp, 3 on every 2nd, 2 or fewer on every 3rd. The fleets gang up on one starbase at a
    # time, the one with the fewest empty squares round it (the first in the list, if equal): each fleet that moves heads
    # for the nearest of its empty squares that no other fleet is heading for, and parks once it is next to that
    # starbase. They work together rather than going round each other: when the way is blocked, the fleets parked round
    # the starbase slide along the ring to open the square in front of it, or a fleet in the way steps aside; if none
    # can, it waits. A starbase falls once fleets fill every square around it (check_bases). Fleets waiting off the map come
    # on only while fewer than MAXF are on it.
    MAXF = 10
    RING = ((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0))

    def make_room(self, c, fr, b, tg):
        """Make room in square c for a fleet arriving from square fr. If c is next to the starbase b under attack, the
        fleets parked round it slide one square along the ring, the shorter way to an empty square; otherwise the fleet
        in c steps aside into a free neighbouring square, the one nearest the arriving fleet's goal tg (but not back into
        fr). Returns whether c is now empty."""
        FL, SB, RING = self.FL, self.SB, self.RING
        inM = lambda x, y: 0 <= x < 8 and 0 <= y < 8
        dist = lambda a, q: max(abs(a[0]-q[0]), abs(a[1]-q[1]))+math.hypot(a[0]-q[0], a[1]-q[1])*.01
        i0 = next((i for i, d in enumerate(RING) if (b[0]+d[0], b[1]+d[1]) == tuple(c)), -1)
        if i0 >= 0:
            pick = None
            for dr in (1, -1):
                for k in range(1, 8):
                    d = RING[(i0+dr*k) % 8]
                    x, y = b[0]+d[0], b[1]+d[1]
                    if not inM(x, y) or SB[y][x]:
                        break
                    if not FL[y][x]:
                        if not pick or k < pick[1]:
                            pick = (dr, k)
                        break
            if not pick:
                return False
            dr, k = pick
            for j in range(k, 0, -1):
                a, z = RING[(i0+dr*j) % 8], RING[(i0+dr*(j-1)) % 8]
                FL[b[1]+a[1]][b[0]+a[0]] = FL[b[1]+z[1]][b[0]+z[0]]
            FL[c[1]][c[0]] = None
            return True
        best, bd = None, 1e9
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                x, y = c[0]+dx, c[1]+dy
                if (not dx and not dy) or not inM(x, y) or FL[y][x] or SB[y][x] or (x, y) == tuple(fr):
                    continue
                d = dist((x, y), tg)
                if d < bd:
                    bd, best = d, (x, y)
        if not best:
            return False
        FL[best[1]][best[0]] = FL[c[1]][c[0]]
        FL[c[1]][c[0]] = None
        return True

    def move_fleets(self, kill):
        FL, SB, OF, wp = self.FL, self.SB, self.OF, self.wpN
        bs = [(x, y) for y in range(8) for x in range(8) if SB[y][x]]
        if not bs:
            return
        inM = lambda x, y: 0 <= x < 8 and 0 <= y < 8

        def occ(x, y):
            if inM(x, y):
                return bool(FL[y][x] or SB[y][x])
            return any(o.x == x and o.y == y for o in OF)

        def empty(b):
            return [(b[0]+dx, b[1]+dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dx or dy) and inM(b[0]+dx, b[1]+dy)
                    and not SB[b[1]+dy][b[0]+dx] and not FL[b[1]+dy][b[0]+dx]]
        due = lambda n: n >= 4 or (n == 3 and wp % 2 == 0) or (n <= 2 and wp % 3 == 0)
        dist = lambda a, b: max(abs(a[0]-b[0]), abs(a[1]-b[1]))+math.hypot(a[0]-b[0], a[1]-b[1])*.01
        lst = [Obj(x=x, y=y, s=FL[y][x], o=None) for y in range(8) for x in range(8) if FL[y][x]]
        lst += [Obj(x=o.x, y=o.y, s=o.s, o=o) for o in OF]
        random.shuffle(lst)
        onC = sum(1 for r in FL for c in r if c)
        claimed = set()
        for f in lst:
            if not f.o:  # (a fleet may have been moved to make room for another: find where it is now)
                at = next(((x, y) for y in range(8) for x in range(8) if FL[y][x] is f.s), None)
                if not at:
                    continue
                f.x, f.y = at
            order = [b for _, b in sorted(((len(empty(b))*100+i, b) for i, b in enumerate(bs)), key=lambda a: a[0])]
            focus = order[0]
            if not f.o and max(abs(focus[0]-f.x), abs(focus[1]-f.y)) == 1:
                continue  # parked next to the starbase under attack
            if not due(len(f.s)) or (f.o and onC >= self.MAXF):
                continue
            tg = None
            for b in order:
                free = [q for q in empty(b) if q not in claimed]
                if free:
                    tg = min(free, key=lambda q: dist(q, (f.x, f.y)))
                    break
            if not tg:
                continue
            claimed.add(tg)
            # the step that brings it closest to its square, through other fleets but never a starbase
            best, bd = None, dist((f.x, f.y), tg)
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if not dx and not dy:
                        continue
                    nx, ny = f.x+dx, f.y+dy
                    if (not inM(nx, ny) and occ(nx, ny)) if f.o else not inM(nx, ny):
                        continue
                    if inM(nx, ny) and SB[ny][nx]:
                        continue
                    d = dist((nx, ny), tg)
                    if d < bd-1e-9:
                        bd, best = d, (nx, ny)
            if not best:
                continue
            # a fleet in that square makes room, or this one waits
            if inM(*best) and FL[best[1]][best[0]] and not self.make_room(best, (f.x, f.y), focus, tg):
                continue
            if f.o:
                if inM(*best):
                    FL[best[1]][best[0]] = f.o.s
                    OF.remove(f.o)
                    onC += 1
                else:
                    f.o.x, f.o.y = best
            else:
                FL[f.y][f.x] = None
                FL[best[1]][best[0]] = f.s
        self.check_bases(kill)

    def check_bases(self, kill):
        FL, SB, ps = self.FL, self.SB, self.ps
        for by in range(8):
            for bx in range(8):
                if not SB[by][bx]:
                    continue
                # a starbase is destroyed when fleets fill every square around it (unless you are fighting one now)
                open_ = 0
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if not dx and not dy:
                            continue
                        x, y = bx+dx, by+dy
                        if 0 <= x < 8 and 0 <= y < 8 and not SB[y][x] and not FL[y][x]:
                            open_ += 1
                adjP = max(abs(ps[0]-bx), abs(ps[1]-by)) == 1 and FL[ps[1]][ps[0]]
                if not open_ and kill and not adjP:
                    SB[by][bx] = False
                    self.SBlost.append((bx, by))
                    self.sbT = 5
                    self.score = max(0, self.score-1000)  # a lost starbase costs 1000 points
                    if any(any(r) for r in SB):  # (the last one is announced by the loss sequence instead)
                        self.audio.play('sbbeep')
                        if recording('voice-starbase.wav') is None:
                            say('A Starbase has been destroyed.')

    def mk_base(self):
        c = self.cam
        d = nm(ad(ad(mul(c.r, rnd(-.6, .6)), c.u, rnd(-.3, .3)), c.f, 1))
        p = ad(c.p, d, rnd(2000, 3000))
        b = Obj(b=True, p=p, r=(1, 0, 0), u=(0, 1, 0), f=nm(sub(c.p, p)), ang=0.0, inn=False, dn=random.randint(1, 12),
                no=int(self.SB[self.ps[1]][self.ps[0]] or 1))  # dn: its drone's number; no: the base's own
        base_label(b.no)
        turn(b, rnd(.5, .9), rnd(-.5, .5), 0)
        self.BASE = b

    def boom(self, p, k, cols=None):
        PT = self.PT
        for i in range(5):
            PT.append(Obj(k='g', p=p, v=rv(120*k), l=rnd(.6, 1.2), L=1.2, s=rnd(60, 130)*k, c=(255, 160, 40) if i % 2 else (255, 90, 20)))
        for _ in range(70):
            PT.append(Obj(k='s', p=p, v=rv(rnd(200, 1000)*k), l=rnd(.5, 1.4), L=1.4))
        cols = cols or [(120, 126, 136), (200, 200, 205), (230, 120, 40)]
        for i in range(24):
            PT.append(Obj(k='c', p=p, v=rv(rnd(80, 520)*k), l=rnd(1.6, 3), L=3, rot=rnd(0, 6), sz=rnd(5, 16)*k, c=tuple(cols[i % 3])))

    def hit_fx(self, p):
        for _ in range(10):
            self.PT.append(Obj(k='s', p=p, v=rv(rnd(100, 500)), l=rnd(.2, .5), L=.5))
        self.PT.append(Obj(k='g', p=p, v=(0, 0, 0), l=.3, L=.3, s=30, c=(120, 255, 140)))

    def shoot(self):
        c = self.cam
        side = 1 if self.shotN % 2 else -1
        self.shotN += 1
        o = ad(ad(c.p, c.r, side*55), c.u, -30)
        d = nm(sub(ad(c.p, c.f, 3000), o))
        self.LS.append(Obj(p=ad(o, c.f, 30), v=mul(d, 5200), l=1.6))
        self.energy -= .9
        self.cool = .11
        self.audio.play('laser')

    def e_smoke(self, e, dt):
        """Damaged ships shed debris, embers and sparks."""
        T = TY[e.t]
        df = 1-e.hp/e.mhp
        if df > 0:
            rt = (3+12*df)*dt
            if random.random() < rt*.6:
                fc = tuple(int(k) for k in T.m.cols[random.randrange(len(T.m.cols))])
                self.PT.append(Obj(k='c', p=ad(e.p, rv(T.m.s*1.2)), v=ad(rv(30+40*df), e.f, -40), l=rnd(.5, .9), L=.9,
                                   rot=rnd(0, 6), sz=rnd(3, 6), c=fc))
            if random.random() < rt*.6:
                self.PT.append(Obj(k='g', p=ad(e.p, rv(T.m.s)), v=ad(rv(15), e.f, -30), l=rnd(.2, .4), L=.4,
                                   s=rnd(8, 16)*(.6+df), c=(255, 150, 40) if random.random() < .5 else (255, 90, 30)))
            if df > .5 and random.random() < rt*.3:
                self.PT.append(Obj(k='s', p=ad(e.p, rv(T.m.s*.6)), v=rv(200), l=rnd(.1, .25), L=.25))

    def upd_enemy(self, e, dt):
        T = TY[e.t]
        d = sub(self.cam.p, e.p)
        dist = vlen(d)
        e.mt -= dt
        if e.mode == 'atk':
            w = nm(d)
            if dist < 750:
                e.mode, e.mt, e.bd = 'brk', rnd(1.8, 3), nm(ad(rv(1), e.f, 1.5))
        else:
            w = e.bd
            if e.mt <= 0:
                e.mode = 'atk'
        # Evasion: while the player has this ship ahead in range, it jinks, swerving and changing speed at random
        # moments. Higher skill levels jink more often: about every 3.2 s at skill 1, 1.9 s at 5 and 1.3 s at 10.
        tp = sub(e.p, self.cam.p)
        tl = vlen(tp)
        chased = tl < 3500 and dot(tp, self.cam.f)/tl > .94
        if chased:
            e.jt -= dt
            if e.jt <= 0:
                e.jt = rnd(.7, 1.3)*3.2/(1+1.5*self.sk_f())
                e.jx, e.jy, e.js = rnd(-.8, .8), rnd(-.8, .8), rnd(.6, 1.5)
        else:
            e.jt = min(e.jt, .3)
            e.jx = e.jy = 0.0
            e.js = 1.0
        # Afterburner: now and then while chased (more often at higher skill, and half the time when hit) a ship burns
        # for 1.4-2 s: it speeds up to 1.9x, turns 1.7x tighter in one hard direction and trails a longer plume. Then it
        # must wait 5 s.
        e.abc -= dt
        if e.ab > 0:
            e.ab -= dt
            if e.ab <= 0:
                e.ab, e.abc = 0.0, 5.0
        elif chased and e.abc <= 0 and random.random() < dt*.12*(1+1.5*self.sk_f()):
            self.burn_start(e)
        burn = e.ab > 0
        e.abk += ((1 if burn else 0)-e.abk)*min(1, dt*(8 if burn else 4))
        s0 = e.sm
        e.sm += ((1.9 if burn else e.js)-e.sm)*min(1, dt*(4 if burn else 2.5))
        # engine glow: a random flicker (a new target brightness every 0.02-0.07 s), flaring up to 1.9x while the ship
        # speeds up or burns
        e.gt -= dt
        if e.gt <= 0:
            e.gt, e.gk = rnd(.02, .07), rnd(.6, 1)
        e.gI += (e.gk*(1+.9*max(e.gb, e.abk))-e.gI)*min(1, dt*35)
        e.gb = max(e.gb*math.exp(-dt*3), cl((e.sm-s0)/max(dt, 1e-4)*2, 0, 1))
        lx, ly, lz = dot(w, e.r), dot(w, e.u), dot(w, e.f)
        if lz < 0 and abs(lx) < .3:
            lx = -1 if lx < 0 else 1
        if burn:
            yc, pc, tr = cl(e.ax, -1, 1), cl(e.ay, -1, 1), T.tr*1.7
        else:
            yc, pc, tr = cl(lx*3+e.jx, -1, 1), cl(ly*3+e.jy, -1, 1), T.tr
        turn(e, yc*tr*dt, pc*tr*dt, (-yc*.7-e.r[1])*3*dt)
        e.p = ad(e.p, e.f, self.e_spd(e.t)*e.sm*dt)
        e.cd -= dt
        if e.cd <= 0 and e.mode == 'atk' and dist < 2600 and dot(e.f, nm(d)) > .97:
            e.cd = T.fi*rnd(.8, 1.3)/self.fire_x()
            vol = min(1, (750/dist)**1.5)  # fired from 750-2600 units: full at 750, .35 at 1500, .16 at 2600
            if e.t == 0:
                # Hawks fire twin red lasers, one from each pod, straight at you (2200 units/s), rapidly (every 0.35 s
                # at skill 1-3) but only 1% damage a bolt, with a high zap
                for sx in (-1, 1):
                    mz = ad(ad(e.p, e.r, sx*.62*T.m.s), e.f, 40)
                    self.EM.append(Obj(k='L', p=mz, v=mul(nm(sub(self.cam.p, mz)), 2200), l=2, dm=1))
                self.audio.play('hzap', vol)
            else:  # Raiders and Strikers fire missiles (1100 units/s, 20% and 30%) with the rocket-launcher sound
                self.EM.append(Obj(k='M', p=ad(e.p, e.f, 60), v=mul(nm(ad(e.f, nm(d))), 1100), l=4, dm=(10, 20, 30)[e.t]))
                self.audio.play('pew', vol)

    def fleet_n(self):
        """Enemy fleets at the start of a game, by skill level: 12 at 1-6 (enough to surround a starbase), 15 at 7-9, 20 at 10."""
        return 12 if self.skill <= 6 else 15 if self.skill <= 9 else 20

    def share4(self):
        """The share of the fleets that have 4 ships, by skill level: a third at 1-3, half at 4, rising evenly to three
        quarters at 8 and above."""
        s = self.skill
        return 1/3 if s <= 3 else .75 if s >= 8 else .5+(s-4)*.0625

    def fleet_sizes(self, n):
        """How many ships each of n fleets has, shuffled: the 4-ship share above, the rest split evenly between 2 and 3."""
        n4 = round(n*self.share4())
        s = [4 if i < n4 else 3 if (i-n4) % 2 else 2 for i in range(n)]
        random.shuffle(s)
        return s

    def sk_f(self):
        """The skill level makes enemies tougher in small, even steps: 0 at skill 1, 1 at skill 10. Hits to destroy go
        from base hits (Hawk 2, Raider 1, Striker 3) x 1 to x 6, speed from base + 1 to base + 6, rate of fire from 1x to
        2x, and dodging and lighting afterburners from 1x to 2.5x as often."""
        return (self.skill-1)/9

    def e_hits(self, t):
        """Laser hits to destroy a ship: Hawk 2 to 12, Raider 1 to 6, Striker 3 to 18, rounded."""
        return int(math.floor(TY[t].hp*(1+5*self.sk_f())+.5))

    def e_spd(self, t):
        """Enemy speed in units/s, at 100 per step of your speed dial: Hawk 4 to 9, Raider 5 to 10, Striker 7 to 12."""
        return (TY[t].sp+1+5*self.sk_f())*100

    def enemy_whoosh(self):
        """The rush of nearby enemy engines: (volume, pan, playback rate). Each ship within 1300 units adds
        ((1300-d)/1100)^2, up to 1.8x while its afterburner burns; the loudest sets the pan (left/right of the view) and
        a Doppler pitch, higher while it closes on you and lower as it pulls away."""
        if self.st != 'play':
            return 0.0, 0.0, 1.0
        c = self.cam
        vp = mul(c.f, self.th*100 if self.fuel > 0 else 0)
        tot, best, pan, rate = 0.0, 0.0, 0.0, 1.0
        for e in self.EN:
            d = sub(e.p, c.p)
            dist = max(1.0, vlen(d))
            k = cl((1300-dist)/1100, 0, 1)
            if k <= 0:
                continue
            w = k*k*(1+.8*getattr(e, 'abk', 0.0))
            tot += w*w
            if w > best:
                best = w
                u = mul(d, 1/dist)
                pan = cl(dot(u, c.r)*.85, -.85, .85)
                rate = cl(1-dot(sub(mul(e.f, self.e_spd(e.t)*e.sm), vp), u)/1600, .75, 1.3)
        return min(1.0, math.sqrt(tot))*.65, pan, rate

    def burn_start(self, e):
        """Light an enemy's afterburners and play their whoosh and rumble: at 0.4 within 1000 units, falling to
        0.16 at 2000 and 0.1 at 3000; panned to its side."""
        ab_start(e)
        d = sub(e.p, self.cam.p)
        dist = max(1.0, vlen(d))
        if self.st == 'play':
            self.audio.play_pan('burn', .4*min(1, (1000/dist)**1.3), cl(dot(d, self.cam.r)/dist*.7, -.7, .7))

    def fire_x(self):
        """Enemy rate of fire by skill level: 1x at skill 1, rising evenly to 2x at skill 10."""
        return 1+self.sk_f()

    def auto_aim(self):
        c = self.cam
        for e in self.EN:
            d = sub(e.p, c.p)
            z = dot(d, c.f)
            if 0 < z < 4500 and z/vlen(d) > .985:
                return True
        return False

    def update(self, dt):
        cam = self.cam
        self.sbT -= dt
        self.bgT += dt
        if self.st != 'warp':
            self.rsh = max(0, self.rsh-dt/.7)
        nx = ny = 0
        gp = self.pad() if self.mode == 'joystick' else None
        gs = self.pad_state(gp) if gp else None
        if self.mode == 'mouse':
            nx, ny = (self.mx-CX)/(VW/2), (self.my-CY)/450
            if self.mx > VW:
                nx = ny = 0
            nx = 0 if abs(nx) < .06 else nx
            ny = 0 if abs(ny) < .06 else ny
        elif self.mode == 'keyboard':
            nx = (1 if self.KD.get('right') else 0)-(1 if self.KD.get('left') else 0)
            ny = (1 if self.KD.get('down') else 0)-(1 if self.KD.get('up') else 0)
        elif self.mode == 'touch':
            nx, ny = self.TN
        elif gs:
            nx, ny = self.dz(gs[0][0]), self.dz(gs[0][1])*(-1 if self.revY else 1)
        if self.st == 'warp':
            self.wt -= dt
            e_ = 8-self.wt
            if self.PIX and not self.bgSw and self.wt <= 4:
                self.bg_next()
            self.rsh = e_/2.5 if e_ < 2.5 else (1 if e_ < 5.5 else max(0, (8-e_)/2.5))
            cam.p = ad(cam.p, cam.f, 14000*max(.1, self.rsh)*dt)
            if self.wt <= 0:
                self.ps = self.wd
                if self.PIX and not self.bgSw:
                    self.bg_next()
                self.bgSw, self.bgT = False, 9.0
                self.st = 'play'
                self.EN, self.LS, self.EM, self.PT = [], [], [], []
                self.wpN += 1
                self.move_fleets(self.wpN >= 6)
                if not any(any(r) for r in self.SB):
                    self.lose('ALL STARBASES DESTROYED')
                    return
                fl = self.FL[self.ps[1]][self.ps[0]]
                if fl:
                    self.spawn(fl)
                self.BASE = None
                if self.SB[self.ps[1]][self.ps[0]]:
                    self.mk_base()
            return
        if self.dk_lock():
            nx = ny = 0
        turn(cam, nx*1.5*dt, -ny*1.3*dt, 0)
        sp = self.th*100 if self.fuel > 0 else 0
        cam.p = ad(cam.p, cam.f, sp*dt)
        self.fuel = max(0, self.fuel-self.th*.01*dt)
        self.energy = min(100, self.energy+7*dt)
        self.cool -= dt
        if gs:
            u, d = gs[2], gs[3]
            if u and not self.jU and not self.dk_lock():
                self.th = min(10, self.th+1)
            if d and not self.jD and not self.dk_lock():
                self.th = max(0, self.th-1)
            self.jU, self.jD = u, d
        firing = ((self.mode == 'mouse' and self.mdown and self.mx < VW) or self.KD.get('space')
                  or (self.mode == 'touch' and self.auto_aim()) or (gs and gs[1]))
        if firing and self.cool <= 0 and self.energy >= 1 and not self.BASE:
            self.shoot()
        for l in self.LS:
            a = l.p
            b = ad(a, l.v, dt)
            ab = sub(b, a)
            l.l -= dt
            for e in self.EN:
                if e.dead:
                    continue
                t = cl(dot(sub(e.p, a), ab)/dot(ab, ab), 0, 1)
                c = ad(a, ab, t)
                if vlen(sub(c, e.p)) < TY[e.t].m.r:
                    l.l = 0
                    e.hp -= 1
                    if e.ab <= 0 and e.abc <= 0 and random.random() < .5:
                        self.burn_start(e)
                    self.hit_fx(c)
                    self.audio.play_crack()
                    M = TY[e.t].m
                    self.PT.append(Obj(k='c', p=c, v=ad(rv(rnd(60, 180)), e.f, -80), l=rnd(.6, 1), L=1, rot=rnd(0, 6),
                                       sz=rnd(3, 7), c=tuple(int(k) for k in M.cols[random.randrange(len(M.cols))])))
                    if e.hp <= 0:
                        e.dead = True
                        self.kills += 1
                        self.score += TY[e.t].pts
                        M = TY[e.t].m
                        self.boom(e.p, 1.3, [tuple(int(k) for k in M.cols[i]) for i in range(3)]+[(230, 120, 40)])
                        self.audio.play('boom', min(1, 2500/vlen(sub(e.p, cam.p))+.15))
                    break
            l.p = b
        self.LS = [l for l in self.LS if l.l > 0]
        self.EN = [e for e in self.EN if not e.dead]
        # Refresh the chart even if the player dies in this frame. Remember a
        # clear separately so death still takes priority over the clear bonus.
        sector_cleared = bool(self.FL[self.ps[1]][self.ps[0]]) and not self.EN
        if self.FL[self.ps[1]][self.ps[0]]:
            self.FL[self.ps[1]][self.ps[0]] = [e.t for e in self.EN] if self.EN else None
        for e in self.EN:
            self.upd_enemy(e, dt)
            self.e_smoke(e, dt)
        # every 20% of damage taken, something in the instrument panel shorts out (cockpit_fx); repairs reset the count
        s_ = int(self.dmg//20)
        for _ in range(self.dmg_step, min(s_, self.dmg_step+2)):
            self.cfx_start()
        self.dmg_step = s_
        for m in self.EM:
            m.p = ad(m.p, m.v, dt)
            m.l -= dt
            if vlen(sub(m.p, cam.p)) < 55:
                m.l = 0
                self.dmg += m.dm
                if getattr(m, 'k', 'M') == 'L':
                    # a laser bolt plays its impact sound (at most once per 0.2 s, so a pair hitting together sounds once and rapid
                    # hits don't pile up too loud) and
                    # jolts the view less than a missile, which explodes
                    self.flash, self.shake = max(self.flash, .45), max(self.shake, .35)
                    if now() > self.buzzT:
                        self.buzzT = now()+.2
                        self.audio.play('buzz', .6)
                else:
                    self.flash = self.shake = 1
                    self.audio.play('boom', .5)
                for _ in range(14):
                    self.PT.append(Obj(k='s', p=ad(cam.p, cam.f, 60), v=rv(400), l=.5, L=.5))
        self.EM = [m for m in self.EM if m.l > 0]
        self.step_particles(dt, True)
        self.flash = max(0, self.flash-dt*1.6)
        B = self.BASE
        if B:
            B.ang += .5*dt
            bd = vlen(sub(B.p, cam.p))
            if not self.DK and bd <= 200 and self.th == 0 and not B.inn:
                B.inn = True
                self.dk_start()
            elif bd > 260 and not self.DK:
                B.inn = False
        if self.DK:
            self.dk_update(dt)
        self.msgT -= dt
        t = now()
        # Spoken warnings, on every 5th repeat of their alarm sound, in the quiet just after it: the damage alarm loops
        # every 1.23 s, so "Damage status critical!" (in a lower voice) comes 0.65 s into repeats 1, 6, 11... (every
        # 6.1 s); the fuel warning beeps every 2 s, so "Fuel status critical!" comes 1.05 s into beeps 1, 6, 11...
        # (every 10 s)
        if self.dmg > 50:
            if not self.dmgAl:
                self.nD = t+.65
            if t >= self.nD and self.audio.voice_free():  # one voice at a time: wait while the other is speaking
                self.audio.voice('vdamage', 'Damage status critical!', low=True)
                self.nD += 5*1.23
                if self.nD < t:
                    self.nD = t+5*1.23
            self.dmgAl = True
        else:
            self.dmgAl = False
        if self.fuel <= 25:
            if not self.fuelAl:
                self.nF = t+1.05
            if t >= self.nF and self.audio.voice_free():
                self.audio.voice('vfuel', 'Fuel status critical!')
                self.nF += 5*2
                if self.nF < t:
                    self.nF = t+5*2
            self.fuelAl = True
        else:
            self.fuelAl = False
        self.shake = max(0, self.shake-dt*1.8)
        best, self.tgt = -1, None
        for e in self.EN:
            d = sub(e.p, cam.p)
            z = dot(d, cam.f)
            if z > 0:
                c = z/vlen(d)
                if c > best:
                    best, self.tgt = c, e
        if self.dmg >= 100:
            self.lose()
            self.boom(cam.p, 2)
        elif sector_cleared:
            self.FL[self.ps[1]][self.ps[0]] = None
            self.score += 250
            self.check_bases(self.wpN >= 6)
            if not any(any(r) for r in self.SB):
                self.lose('ALL STARBASES DESTROYED')
                return
            if all(not c for r in self.FL for c in r) and not self.OF:
                self.sbLeft = sum(1 for r in self.SB for b in r if b)
                self.sbBonus = self.sbLeft*1000  # 1000 points for each starbase still standing
                self.score += self.sbBonus
                self.st = 'win'
                self.mdown = False
                self.winAt, self.winStep = math.inf, 0  # the music waits for the last explosion

    # After the last fleet falls: no more control of the ship, but it coasts on (at least at speed 2, so the stars keep
    # drifting past). The last explosion plays out in silence; as soon as its last debris and embers have burned out the
    # victory music starts (winAt, until then infinity), and every 2 s of it a new line of the summary appears with a
    # close-range enemy explosion sound: at 2 s, 4 s, 6 s and 8 s. Clicking to continue works from 9 s, when the prompt shows.
    WIN_CUE = (2, 4, 6, 8)

    # The opening screen: whenever it comes up, the current background picture is placed straight ahead (after a game the
    # ship may be facing away from it), and while it shows the ship drifts forward at speed 3 so the stars stream past.
    # Nothing steers it until a game starts.
    last_st = ''

    def title_view(self):
        c = self.cam
        self.bgD, self.bgR, self.bgU = tuple(c.f), tuple(c.r), tuple(c.u)
        self.bgT, self.bgSw, self.skyK = 9.0, False, None
        self.bg_light()

    def title_update(self, dt):
        if self.last_st != 'title':
            self.title_view()
        self.bgT += dt
        self.sbT -= dt
        self.flash = max(0, self.flash-dt*1.6)
        self.shake = max(0, self.shake-dt*1.8)
        self.cam.p = ad(self.cam.p, self.cam.f, 300*dt)
        self.step_particles(dt, False)

    # The game is lost: lossK 'ship' (your ship destroyed) or 'bases' (the last starbase gone). Either way the loss music
    # plays once, the ship is out of your hands, and every 2 s a line of the summary appears (at 2, 4, 6 and 8 s;
    # clicking to continue works from 9 s).
    #  ship:  a white flash and a hard shake, the alarms cut off, and the wreck tumbles and drifts through its own debris
    #         and sparks while the cockpit readouts flicker and go dark one by one; a voice: "Hull integrity lost. Ship
    #         destroyed."
    #  bases: the map flashes each lost starbase red in turn while the enemy fleets close in on the last one; the ship
    #         powers down, its engine winding down, the lights dimming and the readouts failing, and drifts to a stop;
    #         a voice: "The last Starbase has been destroyed." ... "The Federation has fallen."
    LOSS_CUE = (2, 4, 6, 8)
    # When the power fails, the lights of the cockpit's instruments and the panel's readouts stop working one by one,
    # each flickering for 0.45 s first. The second each fails, (ship destroyed, last starbase lost):
    #   0 the console (its screen, warning lights and coloured lamps)  1 the speed and energy dials  2 the fuel and
    #   damage dials  3 the front radar  4 the rear radar  5 the sector map (never, as the Federation falls)
    #   6 the gauges and status
    LOSS_T = ((.5, 4.6), (.9, 5), (1.3, 5.4), (1.7, 5.8), (2.1, 6.2), (2.5, 99), (2.9, 6.6))
    PWZ = (True,)*7

    def pw(self, i):
        return not (self.st == 'over' and self.lossK) or self.PWZ[i]

    def power_tick(self):
        if self.st != 'over' or not self.lossK:
            return
        t = now()-self.lossAt
        self.PWZ = tuple(t < z[0 if self.lossK == 'ship' else 1]-.45 or
                         (t < z[0 if self.lossK == 'ship' else 1] and random.random() < .5) for z in self.LOSS_T)
    lossK, lossAt, lossStep, lossVo, lossMap, nSpk, pwr, wflash, kills = '', 0.0, 0, 0, 0, 0.0, 1.0, 0.0, 0
    lossV = (0.0, 0.0, 0.0)
    SBlost = []

    def lose(self, msg=None):
        self.st = 'over'
        self.DK = None
        if msg:
            self.overMsg = msg
        self.lossK = 'bases' if msg else 'ship'
        self.lossAt, self.lossStep, self.lossVo, self.lossMap, self.nSpk, self.pwr = now(), 0, 0, 0, 0.0, 1.0
        self.mdown = False
        cam = self.cam
        if self.lossK == 'ship':
            self.wflash, self.shake = 1.0, 1.6
            self.lossV = mul(cam.f, max(60, self.th*100))
            for _ in range(18):  # pieces of the ship, drifting, trailing embers
                d = nm(ad(rv(1), cam.f, .9))
                self.PT.append(Obj(k='c', p=ad(cam.p, d, rnd(70, 260)), v=rv(rnd(10, 50)), l=rnd(6, 10), L=10, rot=0,
                                   sz=rnd(4, 10), c=(200, 200, 205)))
        else:
            self.lossV = mul(cam.f, self.th*100)
        self.audio.play_music('loss')

    # Docking: stop (speed 0) within 200 units of a starbase. A chime (dong-ding), then "Docking sequence initiated."
    # and, a second later, "Prepare to accept repair drone." The hangar door in the end of the starbase facing you opens, the repair drone
    # flies out, the door shuts behind it, and the drone flies to you and works on the ship with a run of buzzes, whirs
    # and crackles and sparks at its tools (3.6 s); fuel is back to 100% and damage to 0, and the voice announces it.
    # Then the drone turns round slowly, the door opens, the drone flies home and in through the doorway, the door
    # shuts, and a second chime and "It is now safe to depart." end it. From the first chime to the last word you can't
    # steer, change speed or warp. The phases: bell, open, emerge, out, work, wait, turn, back, enter, close, bell2.
    DK = None
    DKV = (5.1, 2.8, 1.8)  # the three announcements' lengths (s)

    def dk_lock(self):
        return bool(self.DK)

    def dk_start(self):
        B = self.BASE
        sg = 1 if dot(B.f, sub(self.cam.p, B.p)) >= 0 else -1
        drone_label(getattr(B, 'dn', 1))
        self.audio.play('bell')
        self.DK = Obj(ph='bell', t=0.0, T=0.0, nB=0.0, sg=sg, dO=0.0, dT=0.0, hid=True, v=False, v2=False,
                      dm0=self.dmg, fu0=self.fuel, ofs=DKMID,
                      e=Obj(dr=True, p=tuple(B.p), r=(1, 0, 0), u=(0, 1, 0), f=(0, 0, 1), gI=1.0, gk=1.0, cp=None))

    def draw_door(self, surf):
        """The hangar door facing you, open as far as the docking has it. While it's open, the bay behind it is drawn
        first, cut to the door's opening, with the part of the drone inside the bay (lit up more as the opening
        widens), then the door's blades and frame over them."""
        B, D = self.BASE, self.DK
        sg = 1 if dot(B.f, sub(self.cam.p, B.p)) >= 0 else -1
        dp = ad(B.p, B.f, sg*DOOR_Z*SBM.s)
        if dot(nm(sub(self.cam.p, dp)), B.f)*sg <= .06:
            return
        o = D.dO if D and D.sg == sg else 0.0
        if o > 0:
            s, ca, sa = SBM.s, math.cos(B.ang), math.sin(B.ang)
            R_ = DOOR_R
            ri, tw = min(R_, o*R_*1.08), o*.5
            N = 8 if ri < R_*.98 else 16

            def wB(x, y, z):
                x, y, z = x*s, y*s, z*s
                x, y = x*ca-y*sa, x*sa+y*ca
                return ad(ad(ad(B.p, B.r, x), B.u, y), B.f, z)
            ap = []
            for j in range(N):
                a = j/N*6.2832+(tw if N == 8 else 0)
                ap.append(self.pr(wB(ri*math.cos(a), ri*math.sin(a), sg*(DOOR_Z+.005))))
            if all(p[2] > 2 for p in ap):
                xs, ys = [p[0] for p in ap], [p[1] for p in ap]
                rect = pygame.Rect(int(min(xs))-1, int(min(ys))-1, int(max(xs)-min(xs))+3, int(max(ys)-min(ys))+3).clip(surf.get_rect())
                if rect.w > 0 and rect.h > 0:
                    before = surf.subsurface(rect).copy()
                    lit = .45+.55*o
                    old = surf.get_clip()
                    surf.set_clip(rect)
                    self.draw_ship(surf, Obj(M=BAYM[0 if sg > 0 else 1], b=True, p=B.p, r=B.r, u=B.u, f=B.f, ang=B.ang, lit=lit))
                    e = D.e
                    if not D.hid and getattr(e, 'cp', None) is not None:
                        self.draw_drone(surf, Obj(**{**e.__dict__, 'cp': (e.cp[0], mul(e.cp[1], -1)), 'lit': lit}))
                    surf.set_clip(old)
                    # keep what was drawn only inside the opening
                    drawn = surf.subsurface(rect).copy().convert_alpha()
                    msk = pygame.Surface(rect.size, pygame.SRCALPHA)
                    pygame.draw.polygon(msk, (255, 255, 255, 255), [(p[0]-rect.x, p[1]-rect.y) for p in ap])
                    drawn.blit(msk, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                    before.blit(drawn, (0, 0))
                    surf.blit(before, rect.topleft)
        self.draw_ship(surf, Obj(M=door_model(o, sg), b=True, p=B.p, r=B.r, u=B.u, f=B.f, ang=B.ang))

    def dk_update(self, dt):
        D, cam, B = self.DK, self.cam, self.BASE
        if not B:
            self.DK = None
            return
        e, s = D.e, DRM.s
        D.t += dt
        D.T += dt
        ax = mul(B.f, D.sg)
        dp = ad(B.p, ax, DOOR_Z*SBM.s)

        def hov():  # where it works, bobbing a little
            return ad(ad(ad(cam.p, cam.f, 32), cam.u, D.ofs[1]+math.sin(D.T*2.2)*.6), cam.r, D.ofs[0]+math.sin(D.T*1.3)*.5)

        def ez(x):
            x = cl(x, 0, 1)
            return x*x*(3-2*x)

        def lerp(a, b, k):
            return tuple(a[n]+(b[n]-a[n])*k for n in range(3))

        def bez(a, b, c, k):
            return tuple((1-k)*(1-k)*a[n]+2*(1-k)*k*b[n]+k*k*c[n] for n in range(3))

        def bez_d(a, b, c, k):
            return tuple((1-k)*(b[n]-a[n])+k*(c[n]-b[n]) for n in range(3))

        def aim(f):
            """Point the drone along f, its top toward the top of your view."""
            e.f = nm(f)
            u = ad(cam.u, e.f, -dot(cam.u, e.f))
            if vlen(u) < .15:
                u = ad(cam.r, e.f, -dot(cam.r, e.f))
            e.u = nm(u)
            e.r = cr(e.u, e.f)

        def to_cam():
            return nm(sub(cam.p, e.p))

        def say(i, m, key):
            self.msg, self.msgT = m, self.DKV[i]+.6
            self.audio.voice(key, m)

        def door(o):
            D.dT = o
            self.audio.play('door')
        # the door eases toward open or shut (1.3 s) with a motor hum, and a clunk as it stops
        d0 = D.dO
        D.dO = min(D.dT, d0+dt/1.3) if D.dT > d0 else max(D.dT, d0-dt/1.3)
        if d0 != D.dO and D.dO == D.dT:
            self.audio.play('clunk')
        home = ad(dp, ax, 18)
        e.cp = None
        if D.ph == 'bell':
            if not D.v and D.t >= 1.2:
                D.v = True
                say(0, 'Docking sequence initiated.', 'vdock')
            if not getattr(D, 'vp', False) and D.t >= 4:
                D.vp = True
                self.msg, self.msgT = 'Prepare to accept repair drone.', 2.3
            if D.t >= 1.2+self.DKV[0]:
                D.ph, D.t = 'open', 0.0
                door(1)
        elif D.ph == 'open':  # waiting in the bay as the door opens
            D.hid = False
            e.p = ad(dp, ax, -8)
            aim(ax)
            e.cp = (dp, ax)
            if D.dO >= 1:
                D.ph, D.t = 'emerge', 0.0
        elif D.ph == 'emerge':  # out of the hangar along the axle, cut off at the doorway until it's clear
            e.p = ad(dp, ax, -8+22*ez(D.t/2.4))
            aim(ax)
            e.cp = (dp, ax)
            if D.t >= 2.4:
                D.ph, D.t, D.a = 'out', 0.0, tuple(e.p)
                D.dur = max(2.6, vlen(sub(hov(), e.p))/45)
                door(0)
        elif D.ph == 'out':  # a smooth curve out from the axle to you, turning to face you as it arrives
            k = min(1.0, D.t/D.dur)
            c1 = ad(D.a, ax, 30)
            hv = hov()
            e.p = bez(D.a, c1, hv, ez(k))
            aim(lerp(nm(bez_d(D.a, c1, hv, ez(k))), to_cam(), ez((k-.5)/.5)))
            if k >= 1:
                D.ph, D.t, D.sp, D.si, D.mv = 'work', 0.0, dk_spots(D.dm0), 0, False
        elif D.ph == 'work':
            # the work: at each spot round your window in turn (dk_spots), gliding from one to the next with its arms
            # half folded; fuel and damage come back a little at a time as it goes
            WT, MT = (2.2 if len(D.sp) > 1 else 3.6), 1.0
            if D.mv:
                D.ofs = tuple(D.sp[D.si-1][n]+(D.sp[D.si][n]-D.sp[D.si-1][n])*ez(D.t/MT) for n in range(4))
                if D.t >= MT:
                    D.mv, D.t = False, 0.0
            e.p = hov()
            aim(sub(ad(ad(cam.p, cam.r, D.ofs[0]*.35), cam.u, D.ofs[1]*.35), e.p))  # at the part of the ship behind that spot
            if not D.mv:
                # sparks from the drill and the saw, and the welding torch's blue flashes
                W = lambda q: ad(ad(ad(e.p, e.r, q[0]*s), e.u, q[1]*s), e.f, q[2]*s)
                T = D.arms[1] if getattr(D, 'arms', None) else {}
                if D.t > (.25 if D.si else .6):
                    if 'drill' in T and random.random() < dt*25:
                        for _ in range(2):
                            self.PT.append(Obj(k='s', p=W(T['drill']), v=rv(rnd(8, 25)), l=rnd(.1, .25), L=.25))
                    if 'saw' in T and random.random() < dt*40:
                        for _ in range(3):
                            self.PT.append(Obj(k='s', p=W(T['saw']), v=ad(rv(rnd(8, 20)), e.u, -rnd(15, 35)), l=rnd(.15, .35), L=.35))
                    if 'torch' in T and random.random() < dt*20:
                        q = W(T['torch'])
                        self.PT.append(Obj(k='g', p=q, v=(0, 0, 0), l=.1, L=.1, s=.45, c=(150, 200, 255)))
                        self.PT.append(Obj(k='s', p=q, v=rv(rnd(6, 18)), l=rnd(.08, .2), L=.2))
                if D.t >= D.nB:  # the repair noises: now and then a power drill, a hammer or a sander; buzzes, whirs, crackles
                    D.nB = D.t+rnd(.1, .32)
                    r = random.random()
                    tool = 'ddrill' if r < .12 else 'dhammer' if r < .22 else 'dsander' if r < .32 else None
                    snd = getattr(self.audio, 'snd', None)
                    if tool and (not isinstance(snd, dict) or tool in snd):  # (skipped if its recording is missing)
                        self.audio.play(tool, {'ddrill': .7, 'dhammer': .9, 'dsander': .6}[tool])
                        D.nB = D.t+{'ddrill': 1.5, 'dhammer': 1.4, 'dsander': 1.6}[tool]
                    else:
                        r = random.random()
                        self.audio.play('rbuzz'+str(random.randrange(4)) if r < .55 else 'rwhir' if r < .8 else 'rcrack')
                p = (D.si+min(1.0, D.t/WT))/len(D.sp)
                self.dmg, self.fuel = D.dm0*(1-p), D.fu0+(100-D.fu0)*p
                if D.t >= WT:
                    D.si, D.t, D.nB = D.si+1, 0.0, 0.0
                    if D.si < len(D.sp):
                        D.mv = True
                        self.audio.play('dmove')
                    else:
                        self.fuel, self.dmg = 100.0, 0.0
                        self.audio.play('dock')
                        say(1, 'Fuel status full. Damage repaired.', 'vrep')
                        D.ph, D.t, D.ofs0 = 'wait', 0.0, D.ofs
        elif D.ph == 'wait':  # back to the middle, the arms folding while the announcement plays, then a slow turn toward home
            D.ofs = tuple(D.ofs0[n]+(DKMID[n]-D.ofs0[n])*ez(D.t/1.4) for n in range(4))
            e.p = hov()
            aim(to_cam())
            if D.t >= self.DKV[1]:
                D.ph, D.t, D.f0, D.u0 = 'turn', 0.0, tuple(e.f), tuple(e.u)
                D.c1 = ad(home, ax, 35)
                g = nm(sub(D.c1, e.p))
                gp = nm(ad(g, D.u0, -dot(g, D.u0)))
                D.yaw = math.atan2(dot(cr(D.f0, gp), D.u0), dot(D.f0, gp))
        elif D.ph == 'turn':
            e.p = hov()
            aim(rotV(D.f0, D.u0, D.yaw*ez(D.t/3.2)))
            if D.t >= 3.2:
                D.ph, D.t, D.a, D.fT = 'back', 0.0, tuple(e.p), tuple(e.f)
                D.dur = max(2.8, vlen(sub(home, e.p))/45)
                door(1)
        elif D.ph == 'back':  # home along a curve that lines it up with the axle, then in through the doorway
            k = min(1.0, D.t/D.dur)
            e.p = bez(D.a, D.c1, home, ez(k))
            aim(lerp(D.fT, nm(bez_d(D.a, D.c1, home, ez(k))), ez(k/.35)))
            if k >= 1 and D.dO >= 1:
                D.ph, D.t = 'enter', 0.0
        elif D.ph == 'enter':
            e.p = ad(dp, ax, 18-32*ez(D.t/2.6))
            aim(mul(ax, -1))
            e.cp = (dp, ax)
            if D.t >= 2.6:
                D.ph, D.t = 'close', 0.0
                door(0)
        elif D.ph == 'close':  # parked in the bay as the door shuts
            e.p = ad(dp, ax, -14)
            aim(mul(ax, -1))
            e.cp = (dp, ax)
            D.hid = D.dO <= 0
            if D.dO <= 0 and D.t >= 1.6:
                D.ph, D.t = 'bell2', 0.0
                self.audio.play('bell')
        elif D.ph == 'bell2':
            if not D.v2 and D.t >= 1.2:
                D.v2 = True
                say(2, 'It is now safe to depart.', 'vdepart')
            if D.t >= 1.2+self.DKV[2]:
                self.DK = None
                return
        # the arms: folded in flight, unfolding as the work starts and folding again after it
        if D.ph == 'work':
            k = 1-.6*math.sin(math.pi*cl(D.t, 0, 1)) if D.mv else 1.0 if D.si else ez(D.t/.6)
        else:
            k = 1-ez(D.t/.5) if D.ph == 'wait' else 0.0
        D.arms = drone_arms(D.T, k, D.ofs[2:])

    def draw_drone(self, surf, e):
        """The drone with its arms. Faces of the arms that the body hides (any corner of them seen through the body's hull,
        from where you are) are drawn before the body and the rest after it, so an arm never shows through the body."""
        A = self.DK.arms[0] if self.DK and getattr(self.DK, 'arms', None) else None
        if A is None:
            self.draw_ship(surf, e)
            self.drone_lamp(surf, e)
            return
        s = DRM.s
        d = sub(self.cam.p, e.p)
        C = np.array([dot(d, e.r)/s, dot(d, e.u)/s, dot(d, e.f)/s])
        N, Dd = DRM.hull
        num = Dd-N@C                       # per plane
        den = (np.array(A.v, float)-C)@N.T  # per corner and plane
        par = np.abs(den) < 1e-9
        t = num/np.where(par, 1, den)
        lo = np.maximum(0, np.where(den < -1e-9, t, -np.inf).max(1))
        hi = np.minimum(1, np.where(den > 1e-9, t, np.inf).min(1))
        hid = (lo < hi) & ~(par & (num < 0)).any(1)
        bk = (hid[A.idx] & A.mask).any(1)
        cp = getattr(e, 'cp', None)
        lit = getattr(e, 'lit', None)
        self.draw_ship(surf, Obj(M=A, p=e.p, r=e.r, u=e.u, f=e.f, cp=cp, fm=bk, lit=lit))
        self.draw_ship(surf, e)
        self.draw_ship(surf, Obj(M=A, p=e.p, r=e.r, u=e.u, f=e.f, cp=cp, fm=~bk, lit=lit))
        self.drone_lamp(surf, e)

    def drone_lamp(self, surf, e):
        """The drone's blue lens glows, flickering while it works; it fades as the drone turns away."""
        s = DRM.s
        lp = ad(e.p, e.f, 1.0*s)
        x, y, z = self.pr(lp)
        cp = getattr(e, 'cp', None)
        if z < 5 or (cp is not None and dot(sub(lp, cp[0]), cp[1]) < 0):
            return
        vis = cl(dot(e.f, nm(sub(self.cam.p, lp)))*2.5+.5, 0, 1)
        if vis <= 0:
            return
        a = (.55+.4*random.random() if (self.DK and self.DK.ph == 'work') else .6)*vis
        R = min(200, .4*s*F/z)
        n = max(2, int(2*R))
        spr = pygame.transform.smoothscale(halo_tex(), (n, n))
        spr.fill((int(150*a), int(215*a), int(250*a)), special_flags=pygame.BLEND_RGB_MULT)
        surf.blit(spr, (int(x-R), int(y-R)), special_flags=pygame.BLEND_RGB_ADD)

    def loss_ready(self):
        return now() >= self.lossAt+9

    def loss_update(self, dt):
        cam, t = self.cam, now()-self.lossAt
        self.sbT -= dt
        self.bgT += dt
        self.flash = max(0, self.flash-dt*1.6)
        self.shake = max(0, self.shake-dt*1.8)
        self.wflash = max(0, self.wflash-dt*1.3)
        self.msgT -= dt
        for l in self.LS:
            l.p = ad(l.p, l.v, dt)
            l.l -= dt
        self.LS = [l for l in self.LS if l.l > 0]
        for m in self.EM:
            m.p = ad(m.p, m.v, dt)
            m.l -= dt
        self.EM = [m for m in self.EM if m.l > 0]
        self.step_particles(dt, True)
        if self.lossK == 'ship':
            turn(cam, .12*dt, .07*dt, .35*dt)
            cam.p = ad(cam.p, self.lossV, dt)
            self.lossV = mul(self.lossV, 1-.12*dt)
            if t < 6 and t >= self.nSpk:  # electrical sparks arcing in the wreck for the first 6 s
                self.nSpk = t+rnd(.25, .8)
                c = ad(cam.p, nm(ad(rv(1), cam.f, 1.2)), rnd(70, 180))
                for _ in range(12):
                    self.PT.append(Obj(k='s', p=c, v=rv(rnd(100, 400)), l=rnd(.2, .5), L=.5))
                self.PT.append(Obj(k='g', p=c, v=(0, 0, 0), l=.25, L=.25, s=22, c=(150, 200, 255)))
            for e in self.EN:  # any enemies left keep flying their runs round the drifting wreck, their guns silent
                e.cd = 99
                self.upd_enemy(e, dt)
                self.e_smoke(e, dt)
            if self.lossVo < 1 and t >= .7:
                self.lossVo = 1
                self.audio.voice('vhull', 'Hull integrity lost. Ship destroyed.')
        else:
            x = cl(1-(t-.5)/6.5, 0, 1)
            self.pwr = x*x*(3-2*x)
            cam.p = ad(cam.p, self.lossV, dt*self.pwr)
            k = min(len(self.SBlost), math.floor((t-1)/.45)+1)  # a lost starbase lights up red every 0.45 s
            while t >= 1 and self.lossMap < k:
                self.lossMap += 1
                self.audio.play('dun')
            if self.lossVo < 1 and t >= .7:
                self.lossVo = 1
                self.audio.voice('vlast', 'The last Starbase has been destroyed.')
            if self.lossVo < 2 and t >= 4:
                self.lossVo = 2
                self.audio.voice('vfallen', 'The Federation has fallen.')
        while self.lossStep < len(self.LOSS_CUE) and t >= self.LOSS_CUE[self.lossStep]:
            self.lossStep += 1
            if self.lossK == 'ship':  # each line comes with a far-off explosion: what is left of the ship breaking up
                self.audio.play('boom', .45)
                self.boom(ad(cam.p, nm(ad(rv(1), cam.f, 1)), rnd(700, 1100)), .7)

    def loss_fx(self):
        if self.st != 'over' or not self.lossK:
            return
        s, t = self.screen, now()-self.lossAt
        if self.lossK == 'bases':
            shade(s, (0, 0, VW, LH), (0, 0, 0), (1-self.pwr)*.55)
            self.loss_map(t)
        if self.wflash > 0:
            shade(s, (0, 0, VW, LH), (255, 250, 240), min(1, self.wflash*1.2))

    def loss_map(self, t):
        """The sector map as the Federation falls: the lost starbases light up red in turn, and the fleets close in on
        the last."""
        s = self.screen
        s.set_clip((1206, 40, 368, 368))
        for y in range(8):
            for x in range(8):
                X, Y = 1206+x*46, 40+y*46
                s.fill((10, 13, 22), (X, Y, 45, 45))
                pygame.draw.rect(s, (38, 48, 74), (X, Y, 46, 46), 1)
        for i, (x, y) in enumerate(self.SBlost[:self.lossMap]):
            X, Y = 1206+x*46, 40+y*46
            age, pu = t-1-i*.45, .6+.4*math.sin(t*5+i)
            col = (255, 208, 192) if age < .3 else (int(255*(.55+.45*pu)), int((40+30*pu)*(.55+.45*pu)), int(40*(.55+.45*pu)))
            pygame.draw.circle(s, col, (X+22, Y+22), 14 if age < .3 else 11)
            pygame.draw.line(s, (48, 0, 0), (X+15, Y+15), (X+29, Y+29), 3)
            pygame.draw.line(s, (48, 0, 0), (X+29, Y+15), (X+15, Y+29), 3)
        tg = self.SBlost[-1] if self.SBlost else tuple(self.ps)
        e0 = cl((t-1.5)/6, 0, 1)
        e = e0*e0*(3-2*e0)
        fl = [(x, y, len(self.FL[y][x])) for y in range(8) for x in range(8) if self.FL[y][x]]
        fl += [(o.x, o.y, len(o.s)) for o in self.OF]
        for i, (x, y, n) in enumerate(fl):
            a, r = i*2.4, .55+.25*(i % 3)
            fx, fy = x+(tg[0]+math.cos(a)*r-x)*e, y+(tg[1]+math.sin(a)*r-y)*e
            X, Y = 1206+fx*46, 40+fy*46
            pygame.draw.polygon(s, (255, 74, 74), [(X+22, Y+8), (X+36, Y+22), (X+22, Y+36), (X+8, Y+22)])
            tx(s, n, X+22, Y+28, '#000', 16, 'center')
        X, Y = 1206+self.ps[0]*46, 40+self.ps[1]*46
        pygame.draw.rect(s, (93, 255, 122), (X+6, Y+6, 33, 33), 3)
        s.set_clip(None)

    def win_ready(self):
        return now() >= self.winAt+9

    def win_update(self, dt):
        cam = self.cam
        self.sbT -= dt
        self.bgT += dt
        self.rsh = max(0, self.rsh-dt/.7)
        cam.p = ad(cam.p, cam.f, max(2, self.th)*100*dt)
        for l in self.LS:
            l.p = ad(l.p, l.v, dt)
            l.l -= dt
        self.LS = [l for l in self.LS if l.l > 0]
        for m in self.EM:
            m.p = ad(m.p, m.v, dt)
            m.l -= dt
        self.EM = [m for m in self.EM if m.l > 0]
        self.step_particles(dt, True)
        self.flash = max(0, self.flash-dt*1.6)
        self.shake = max(0, self.shake-dt*1.8)
        self.msgT -= dt
        if self.BASE:
            self.BASE.ang += .5*dt
        if self.winAt == math.inf and not self.PT:
            self.winAt = now()
            self.audio.play_music('coda')
        t = now()-self.winAt
        while self.winStep < len(self.WIN_CUE) and t >= self.WIN_CUE[self.winStep]:
            self.winStep += 1
            self.audio.play('boom', 1)

    def step_particles(self, dt, full):
        PT = self.PT
        for p in PT:  # newly appended trail glows are processed too, as in the original
            p.l -= dt
            p.p = ad(p.p, p.v, dt)
            if not full:
                continue
            if p.k == 's':
                p.v = mul(p.v, 1-1.2*dt)
            elif p.k == 'c':
                p.v = mul(p.v, 1-.3*dt)
                if random.random() < dt*20:
                    PT.append(Obj(k='g', p=p.p, v=(0, 0, 0), l=.5, L=.5, s=9, c=(255, 140, 40)))
        self.PT = [p for p in PT if p.l > 0]

    # ------------------------------------------------ rendering
    def pr(self, w):
        c = self.cam
        d = (w[0]-c.p[0], w[1]-c.p[1], w[2]-c.p[2])
        z = dot(d, c.f)
        zz = z if abs(z) > 1e-9 else 1e-9
        return (CX+dot(d, c.r)/zz*F, CY-dot(d, c.u)/zz*F, z)

    def draw_ship(self, surf, e):
        M = getattr(e, 'M', None) or (SBM if getattr(e, 'b', False) else DRM if getattr(e, 'dr', False) else TY[e.t].m)
        V = M.V
        if getattr(e, 'b', False):
            ca, sa = math.cos(e.ang), math.sin(e.ang)
            V = np.column_stack([V[:, 0]*ca-V[:, 1]*sa, V[:, 0]*sa+V[:, 1]*ca, V[:, 2]])
        W = V@np.array([e.r, e.u, e.f])+np.array(e.p)
        c = self.cam
        d = W-np.array(c.p)
        z = d@np.array(c.f)
        zs = np.where(np.abs(z) > 1e-9, z, 1e-9)
        PX = (CX+(d@np.array(c.r))/zs*F).clip(-30000, 30000)
        PY = (CY-(d@np.array(c.u))/zs*F).clip(-30000, 30000)
        fz = z[M.idx]
        ok = np.where(M.mask, fz, np.inf).min(1) >= 2
        fm = getattr(e, 'fm', None)  # only these faces
        if fm is not None:
            ok &= fm
        if not ok.any():
            return
        zm = np.where(M.mask, fz, 0).sum(1)/M.cnt
        a, b, cc = W[M.idx[:, 0]], W[M.idx[:, 1]], W[M.idx[:, 2]]
        n = np.cross(b-a, cc-a)
        n /= (np.linalg.norm(n, axis=1)[:, None]+1e-12)
        if getattr(M, 'lit', None) is not None:  # lit from within, evenly
            sh, sp = np.full(len(n), M.lit), np.zeros(len(n))
        else:
            sh, sp = shade_np(n, np.array(c.p)-a, self.LT)
        lt = getattr(e, 'lit', None)  # how brightly
        if lt is not None:
            sh, sp = sh*lt, sp*lt
        seen = ((np.array(c.p)-a)*n).sum(1) > 0  # the viewer is on the side each face's normal points to
        col = np.minimum(255, M.cols*sh[:, None]+255*sp[:, None]).astype(int)
        sm = getattr(M, 'cn', None) is not None and getattr(M, 'lit', None) is None
        if sm:  # smooth shading: each face painted as a gradient (smooth_shade)
            g0, g1, gd, gt, gK, shm, colm = self.smooth_shade(M, e, W, PX, PY, lt)
            col = colm
        base = getattr(e, 'b', False)
        gl = getattr(M, 'gl', None)
        gI = getattr(e, 'gI', 1.0)
        abk = getattr(e, 'abk', 0.0)  # afterburner plume (0 for ships without one, such as the How To Play pictures)
        if gl is not None and not base:  # engine glow: self-lit, whiter when bright
            gc = M.cols[gl]
            col[gl] = np.minimum(255, gc*min(gI, 1)+(255-gc)*max(0, gI-1)*.6).astype(int)
        PXl, PYl = PX.tolist(), PY.tolist()
        faces = M.faces
        # e.cp = (point, normal): a plane the model is cut off at (the repair drone in a hangar doorway); only what's on
        # the normal's side shows, faces crossing it are clipped
        cp = getattr(e, 'cp', None)
        if cp is not None:
            sdv = ((W-np.array(cp[0]))@np.array(cp[1])).tolist()
            Wl = W.tolist()
        if getattr(M, 'cull', False):  # a closed shell: only the faces turned toward you
            front = (n*(np.array(c.p)-a)).sum(1) > 0
            ok &= front
            zm = spoke_sort(zm, front)
        order = np.nonzero(ok)[0] if getattr(M, 'ns', False) else np.nonzero(ok)[0][np.argsort(-zm[ok])]
        for k in order.tolist():
            clipped = False
            if cp is not None:
                ii = faces[k]
                sd = [sdv[i] for i in ii]
                if max(sd) < 0:
                    continue
                if min(sd) < 0:
                    pw = []
                    for m_ in range(len(ii)):
                        m1 = (m_+1) % len(ii)
                        A_, B_, sa, sb = Wl[ii[m_]], Wl[ii[m1]], sd[m_], sd[m1]
                        if sa >= 0:
                            pw.append(A_)
                        if (sa >= 0) != (sb >= 0):
                            t_ = sa/(sa-sb)
                            pw.append([A_[n_]+(B_[n_]-A_[n_])*t_ for n_ in range(3)])
                    pq = [self.pr(q_) for q_ in pw]
                    if min(q_[2] for q_ in pq) < 2:
                        continue
                    pts = [(q_[0], q_[1]) for q_ in pq]
                    clipped = True
            if not clipped:
                pts = [(PXl[i], PYl[i]) for i in faces[k]]
            cc_ = col[k]
            fc = (int(cc_[0]), int(cc_[1]), int(cc_[2]))
            if sm and gK[k] > 1 and not clipped:  # a gradient, in narrow bands of colour across the face
                K, t0, t1, c0, c1 = int(gK[k]), float(gt[k, 0]), float(gt[k, 1]), g0[k], g1[k]
                dx_, dy_ = float(gd[k, 0]), float(gd[k, 1])
                ts = [x_*dx_+y_*dy_ for x_, y_ in pts]
                w_ = (t1-t0)/K
                for m_, sl in enumerate(bands(pts, ts, [t0+q_*w_ for q_ in range(1, K)])):
                    if sl:
                        f_ = (m_+.5)/K
                        pygame.draw.polygon(surf, (int(c0[0]+(c1[0]-c0[0])*f_), int(c0[1]+(c1[1]-c0[1])*f_), int(c0[2]+(c1[2]-c0[2])*f_)), sl)
            else:
                pygame.draw.polygon(surf, fc, pts)
            if sm:  # a faint seam round each plate
                pygame.draw.polygon(surf, (fc[0]*88//100, fc[1]*88//100, fc[2]*88//100), pts, 1)
            elif not (getattr(M, 'ne', False) or k in getattr(M, 'nef', ()) or (gl is not None and gl[k])):  # no panel lines
                pygame.draw.polygon(surf, (fc[0]*62//100, fc[1]*62//100, fc[2]*62//100), pts, 1)
            dk = M.d.get(k)
            if dk and not clipped:
                draw_deco(surf, dk, faces[k], PXl, PYl, float(shm[k] if sm else sh[k]), M.s*F/float(z[faces[k][0]]), fc, 1 if seen[k] else -1)
        if getattr(M, 'gp', None) and not base:  # engine halos, seen mostly from behind
            for gx, gy, gz, gr, gcol in M.gp:
                wp = ad(ad(ad(e.p, e.r, gx*M.s), e.u, gy*M.s), e.f, gz*M.s)
                px, py, pz = self.pr(wp)
                if pz < 2 or (cp is not None and dot(sub(wp, cp[0]), cp[1]) < 0):
                    continue
                fb = -dot(nm(sub(c.p, wp)), e.f)
                vis = cl(fb*1.4+.25, 0, 1)
                R = min(900, gr*M.s*F/pz*(1.6+1.2*gI))
                n = int(2*R)
                if vis > 0 and n >= 2:
                    al = .5*vis*min(1.6, gI)
                    spr = pygame.transform.smoothscale(halo_tex(), (n, n))
                    spr.fill(tuple(min(255, int(k*al)) for k in gcol), special_flags=pygame.BLEND_RGB_MULT)
                    surf.blit(spr, (int(px-R), int(py-R)), special_flags=pygame.BLEND_RGB_ADD)
                # afterburner plume: a stretched glow trailing back from the engine, white-hot at its root; seen from
                # behind and the sides, hidden by the ship from straight ahead
                pv = cl(fb*1.2+.9, 0, 1)
                if abk > .02 and pv > 0:
                    tx, ty, tz = self.pr(ad(wp, e.f, -gr*M.s*4*abk))
                    rp = gr*M.s*F/pz*1.15
                    if tz < 2 or rp < .5 or rp > 900:
                        continue
                    dx, dy = tx-px, ty-py
                    lh = min(1400, math.hypot(dx, dy)/2+rp)
                    pa = .6*pv*abk*(.8+.2*min(gI, 1.5))
                    spr = pygame.transform.smoothscale(halo_tex(), (max(2, int(2*lh)), max(2, int(2*rp))))
                    spr.fill(tuple(min(255, int((k*.7+255*.3)*pa)) for k in gcol), special_flags=pygame.BLEND_RGB_MULT)
                    spr = pygame.transform.rotate(spr, -math.degrees(math.atan2(dy, dx)))
                    w2, h2 = spr.get_size()
                    surf.blit(spr, (int(px+dx/2-w2/2), int(py+dy/2-h2/2)), special_flags=pygame.BLEND_RGB_ADD)

    def smooth_shade(self, M, e, W, PX, PY, lt):
        """Smooth shading for a model with corner normals (M.cn): each corner lit as the curved surface there, and the
        face painted as a straight gradient across the screen that best fits its corners' colours. Returns the colours
        at the gradient's two ends, its direction on the screen and its span along it, how many bands of colour to paint
        it in (1 = plain), and each face's average brightness and colour. The lighting is as shade_np's, with a keener
        highlight, as on polished metal, and without turning a normal round to face you (a closed shell shows only faces
        turned toward you; at the outline a corner's normal may turn away a little, and it darkens there)."""
        c = self.cam
        N = M.cn
        if getattr(e, 'b', False):
            ca, sa = math.cos(e.ang), math.sin(e.ang)
            N = np.stack([N[..., 0]*ca-N[..., 1]*sa, N[..., 0]*sa+N[..., 1]*ca, N[..., 2]], -1)
        N = N@np.array([e.r, e.u, e.f])
        Vv = np.array(c.p)-W[M.idx]
        Vv /= np.linalg.norm(Vv, axis=2)[..., None]+1e-12
        L = self.LT
        nv, nl = (N*Vv).sum(2), N@L
        df = np.maximum(0, nl)
        sh = np.maximum(.22, .34+.2*nv+.62*df)
        hv = L[None, None, :]+Vv
        hv /= np.linalg.norm(hv, axis=2)[..., None]+1e-12
        sp = np.where(df > 0, .45*np.maximum(0, (N*hv).sum(2))**18, 0)
        if lt is not None:
            sh, sp = sh*lt, sp*lt
        C = np.minimum(255, M.cols[:, None, :]*sh[..., None]+255*sp[..., None])
        msk = M.mask
        cnt = M.cnt[:, None]
        X, Y = PX[M.idx], PY[M.idx]
        mx, my = np.where(msk, X, 0).sum(1, keepdims=True)/cnt, np.where(msk, Y, 0).sum(1, keepdims=True)/cnt
        dx, dy = np.where(msk, X-mx, 0), np.where(msk, Y-my, 0)
        lum = C@np.array([.3, .59, .11])
        lm = np.where(msk, lum, 0).sum(1, keepdims=True)/cnt
        ds = np.where(msk, lum-lm, 0)
        sxx, sxy, syy = (dx*dx).sum(1), (dx*dy).sum(1), (dy*dy).sum(1)
        sxs, sys_ = (dx*ds).sum(1), (dy*ds).sum(1)
        det = sxx*syy-sxy*sxy
        okd = det > 1e-6
        det = np.where(okd, det, 1)
        gx, gy = (syy*sxs-sxy*sys_)/det, (sxx*sys_-sxy*sxs)/det
        gn = np.hypot(gx, gy)
        okd &= gn > 1e-9
        gn = np.where(okd, gn, 1)
        ux, uy = np.where(okd, gx/gn, 1), np.where(okd, gy/gn, 0)
        t = dx*ux[:, None]+dy*uy[:, None]
        tmin, tmax = np.where(msk, t, np.inf).min(1), np.where(msk, t, -np.inf).max(1)
        Cm = np.where(msk[..., None], C, 0).sum(1)/cnt
        tt = (t*t).sum(1)
        beta = (t[..., None]*np.where(msk[..., None], C-Cm[:, None, :], 0)).sum(1)/np.maximum(tt, 1e-9)[:, None]
        c0, c1 = np.clip(Cm+beta*tmin[:, None], 0, 255), np.clip(Cm+beta*tmax[:, None], 0, 255)
        span = tmax-tmin
        K = np.clip(np.ceil(np.abs(c1-c0).max(1)/5), 1, 10)
        K = np.where(okd, np.minimum(K, np.maximum(1, np.floor(span/7))), 1)  # small faces plain, in their average colour
        base = (mx[:, 0]*ux+my[:, 0]*uy)
        shm = np.where(msk, sh, 0).sum(1)/M.cnt
        return c0, c1, np.stack([ux, uy], 1), np.stack([tmin+base, tmax+base], 1), K, shm, Cm.astype(int)

    def draw_nebula(self, v, tex, x, y, size, h=None, a=1.0):
        """Add tex to v, scaled to size x h (h defaults to size) at x, y, with brightness a; only the visible part is scaled."""
        h = size if h is None else h
        if size < 2 or h < 2:
            return
        dr = pygame.Rect(math.floor(x), math.floor(y), math.ceil(size), math.ceil(h))
        vis = dr.clip(v.get_rect())
        if vis.w <= 0 or vis.h <= 0:
            return
        kx, ky = tex.get_width()/size, tex.get_height()/h
        sx0, sy0 = (vis.x-x)*kx, (vis.y-y)*ky
        src = pygame.Rect(int(sx0), int(sy0), max(1, math.ceil(sx0+vis.w*kx)-int(sx0)), max(1, math.ceil(sy0+vis.h*ky)-int(sy0))).clip(tex.get_rect())
        if src.w <= 0 or src.h <= 0:
            return
        # scale the covering source region, then offset for the fractional start
        ow, oh = max(1, round(src.w/kx)), max(1, round(src.h/ky))
        piece = pygame.transform.smoothscale(tex.subsurface(src), (ow, oh))
        if a < 1:
            k = max(0, int(a*255))
            piece.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
        if self.RS is not None:
            piece.fill(self.RS[2], special_flags=pygame.BLEND_RGB_MULT)
        v.blit(piece, (round(x+src.x/kx), round(y+src.y/ky)), special_flags=pygame.BLEND_RGB_ADD)

    def bg_next(self):
        """Move on to the next background picture, placed straight ahead."""
        c = self.cam
        self.bgI, self.bgD, self.bgR, self.bgU = (self.bgI+1) % len(self.PIX), tuple(c.f), tuple(c.r), tuple(c.u)
        self.bgSw, self.skyK = True, None
        self.bg_light()

    def bg_light(self):
        """Point the light at the brightest part of the current picture, where it sits in the sky."""
        if not self.PIX:
            self.LT = LT0
            return
        A = self.PIX[self.bgI % len(self.PIX)]
        u, v = self.BGL[self.bgI % len(self.PIX)]
        W = 1.05
        H = W*A.shape[0]/A.shape[1]
        self.LT = np.array(nm(ad(ad(self.bgD, self.bgR, (2*u-1)*W), self.bgU, (1-2*v)*H)))

    def bg_alpha(self):
        """During a warp (8 s) the picture fades out from 2.5 s, as the red shift reaches full, to the 4 s midpoint, where
        the next sector's picture replaces it; that one fades in by 5.5 s, as the red shift starts to clear."""
        if self.st != 'warp':
            return min(1, self.bgT/1.5)
        e_ = 8-self.wt
        return cl((4-e_)/1.5 if e_ < 4 else (e_-4)/1.5, 0, 1)

    def bg_scale(self):
        """Size during a warp, as if flying through: the old picture grows to 3x, faster and faster, while it fades
        (2.5-4 s); the new one starts at 0.35x at the midpoint and grows, slowing down, to full size as the warp ends."""
        if self.st != 'warp':
            return 1.0
        e_ = 8-self.wt
        if e_ < 4:
            t = cl((e_-2.5)/1.5, 0, 1)
            return 1+2*t*t
        t = cl((e_-4)/4, 0, 1)
        return .35+.65*(1-(1-t)*(1-t))

    def sky_pic(self, v):
        """Draw the current picture on a patch of the sky at infinity: the tangent plane one unit out along bgD, with bgR
        and bgU across it, so every point of the picture moves like a fixed direction. Each view
        ray (one per 2 x 2 pixels) is intersected with that plane; the result is kept until the view or the picture changes."""
        cam = self.cam
        sc_ = self.bg_scale()
        key = (self.bgI, round(sc_, 5), self.st == 'warp', tuple(round(k, 5) for k in cam.r+cam.u+cam.f))
        if key != self.skyK:
            A = self.PIXA[self.bgI % len(self.PIXA)]
            ih, iw = A.shape[:2]
            W = 1.05*sc_
            H = W*ih/iw
            X, Y = (self.skyX4, self.skyY4) if self.st == 'warp' else (self.skyX, self.skyY)
            loc = lambda d: (dot(d, cam.r), dot(d, cam.u), dot(d, cam.f))
            (d0, d1, d2), (r0, r1, r2), (u0, u1, u2) = loc(self.bgD), loc(self.bgR), loc(self.bgU)
            den = X*d0+Y*d1+F*d2
            ok = den > 1e-6
            den = np.where(ok, den, 1)
            s = (X*r0+Y*r1+F*r2)/den/W
            t = (X*u0+Y*u1+F*u2)/den/H
            ok &= (np.abs(s) < 1) & (np.abs(t) < 1)
            out = np.zeros(ok.shape+(3,), np.uint8)
            if ok.any():
                ix = np.clip(((s[ok]+1)*.5*iw).astype(int), 0, iw-1)
                iy = np.clip(((1-t[ok])*.5*ih).astype(int), 0, ih-1)
                out[ok] = A[iy, ix]
                self.skyS = pygame.transform.smoothscale(pygame.surfarray.make_surface(out.swapaxes(0, 1)), (VW, LH))
            else:
                self.skyS = None
            self.skyK = key
        if self.skyS is None:
            return
        piece, a = self.skyS, self.bg_alpha()
        if a < 1 or self.RS is not None:
            piece = piece.copy()
            if a < 1:
                k = max(0, int(a*255))
                piece.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
            if self.RS is not None:
                piece.fill(self.RS[2], special_flags=pygame.BLEND_RGB_MULT)
        v.blit(piece, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    _NEBT, _GLOW = {}, {}

    _LOGO = []

    def logo(self):
        """The opening screen's title (art/title-logo.png, made by tools/make_title_logo.py) at half its size, or None."""
        if not self._LOGO:
            try:
                im = pygame.image.load(os.path.join(os.path.dirname(SOUND_DIR), 'art', 'title-logo.png')).convert_alpha()
                self._LOGO.append(pygame.transform.smoothscale(im, (im.get_width()//2, im.get_height()//2)))
            except Exception:
                self._LOGO.append(None)
        return self._LOGO[0]

    def fixed_sky(self, v):
        """Draw the fixed stars and their small nebulae (make_fixed_sky) for where you're looking, added to the dark."""
        global FIXED_SKY
        if FIXED_SKY is None:
            FIXED_SKY = make_fixed_sky()
        D, B, C, NB = FIXED_SKY
        cam = self.cam
        # During a warp (8 s) the fixed stars and nebulae ahead stream toward you with the near stars: the view of them
        # spreads out from the middle, faster and faster, so they streak out past the edges and fade by the midpoint
        # (4 s); then they come out of the middle again, spreading, slowing down, to their places as the warp ends.
        W = self.st == 'warp'
        e = 8-self.wt
        s = sky_zoom(e) if W else 1.0
        s0 = sky_zoom(max(4, e-.06) if e >= 4 else max(0, e-.06)) if W else 1.0
        fd = (cl((4-e)/.8, 0, 1) if e < 4 else cl(e-4, 0, 1))*min(1, math.sqrt(s)) if W else 1.0
        if fd <= 0:
            return
        for i, (d, r, c, al) in enumerate(NB):
            z = dot(d, cam.f)
            if z < .2:
                continue
            x, y, Rr = CX+dot(d, cam.r)/z*F*s, CY-dot(d, cam.u)/z*F*s, r/z*F*s
            if x < -Rr or x > VW+Rr or y < -Rr or y > LH+Rr or Rr > 400:
                continue
            key = (i, int(Rr/3))
            if key not in self._NEBT:  # a soft cloud: brightest in the middle, half as bright halfway out, clear at the edge
                n = max(2, int(Rr))
                t = np.hypot(*np.mgrid[-n:n+1, -n:n+1])/n
                a = np.where(t < .5, al+(al*.45-al)*t/.5, al*.45*np.clip((1-t)/.5, 0, 1))
                img = (np.array(c, float)[None, None, :]*a[:, :, None]).astype(np.uint8)
                self._NEBT[key] = pygame.surfarray.make_surface(img.swapaxes(0, 1))
            tex = self._NEBT[key]
            if self.RS is not None or fd < 1:
                tex = tex.copy()
                tx_ = self.tc((255, 255, 255))
                tex.fill(tuple(int(k*fd) for k in tx_), special_flags=pygame.BLEND_RGB_MULT)
            v.blit(tex, (int(x-tex.get_width()/2), int(y-tex.get_height()/2)), special_flags=pygame.BLEND_RGB_ADD)
        cf, crr, cu = np.array(cam.f), np.array(cam.r), np.array(cam.u)
        z = D@cf
        zs = np.where(z > .05, z, 1)
        X0, Y0 = (D@crr)/zs*F, -(D@cu)/zs*F
        X, Y = CX+X0*s, CY+Y0*s
        ok = (z > .05) & (X > -6) & (X < VW+6) & (Y > -6) & (Y < LH+6)
        if s < 1:  # coming out of the middle: just those that will be in view
            ok &= (np.abs(X0) <= VW*.7) & (np.abs(Y0) <= LH*.7)
        for i in np.nonzero(ok)[0].tolist():
            b, x, y = B[i], X[i], Y[i]
            col = self.tc(tuple(int(k*b*fd) for k in C[i]))
            if W:
                px, py = CX+X0[i]*s0, CY+Y0[i]*s0
                if math.hypot(x-px, y-py) > 1.5:  # streaking
                    pygame.draw.line(v, col, (px, py), (x, y), 2 if b > .55 else 1)
                    continue
            if b > .75:  # a bright one, with a small glow
                gk = (tuple(C[i]), int(b*10))
                if gk not in self._GLOW:
                    gl = pygame.transform.smoothscale(halo_tex(), (11, 11))
                    gl.fill(tuple(int(k*(b-.6)*.8) for k in C[i]), special_flags=pygame.BLEND_RGB_MULT)
                    self._GLOW[gk] = gl
                v.blit(self._GLOW[gk], (int(x)-5, int(y)-5), special_flags=pygame.BLEND_RGB_ADD)
            s = 2 if b > .55 else 1
            v.fill(col, (int(x-s/2), int(y-s/2), s, s), special_flags=pygame.BLEND_RGB_ADD)

    def scene(self):
        v, cam, st = self.view, self.cam, self.st
        self.red_shift_setup()
        v.fill(self.tc(BGC))
        self.fixed_sky(v)
        for b in self.BG:
            x, y, z = dot(b.d, cam.r), dot(b.d, cam.u), dot(b.d, cam.f)
            if z < .15:
                continue
            sx, sy, R = CX+x/z*F, CY-y/z*F, b.r*F/z
            self.draw_nebula(v, b.t, sx-R, sy-R, 2*R)
        if self.PIX:
            self.sky_pic(v)
        vel = 14000*max(.1, self.rsh) if st == 'warp' else self.th*100*(1 if self.fuel > 0 else 0)
        if st == 'over':  # no streaks in the wreck; slowing streaks as the ship powers down
            vel *= self.pwr if self.lossK == 'bases' else 0
        P = np.array(cam.p)
        d = np.mod(self.stars-P, SSZ)-SSZ/2
        cf, crr, cu = np.array(cam.f), np.array(cam.r), np.array(cam.u)
        z = d@cf
        dr_, du_ = d@crr, d@cu
        zs = np.where(z > 1, z, 1)
        x = CX+dr_/zs*F
        y = CY-du_/zs*F
        m = (z >= 30) & (x >= 0) & (x <= VW) & (y >= 0) & (y <= LH)
        br = np.clip(1.2-np.linalg.norm(d, axis=1)/3500, .2, 1)
        z2 = z+vel*.05
        z2s = np.where(z2 > 1, z2, 1)
        x2, y2 = CX+dr_/z2s*F, CY-du_/z2s*F
        streak = vel > 0
        for i in np.nonzero(m)[0].tolist():
            bb = br[i]
            c = (int(210*bb), int(225*bb), int(255*bb))
            if self.RS is not None:
                c = self.tc(c)
            w = 2 if bb > .5 else 1
            if streak and z2[i] > 30:
                pygame.draw.line(v, c, (x[i], y[i]), (x2[i], y2[i]), w)
            else:
                v.fill(c, (int(x[i]), int(y[i]), w, w))
        ships = self.EN+[self.DK.e] if self.DK and not self.DK.hid else self.EN
        sh = sorted(((dot(sub(e.p, cam.p), cam.f), e) for e in ships), key=lambda a: -a[0])
        if self.BASE and dot(sub(self.BASE.p, cam.p), cam.f) > 20:
            self.draw_ship(v, self.BASE)
            self.draw_door(v)
        for zz, e in sh:
            if zz > 20:
                if getattr(e, 'dr', False):
                    self.draw_drone(v, e)
                else:
                    self.draw_ship(v, e)
        if self.BASE:
            Pb = self.pr(self.BASE.p)
            if Pb[2] > 20:
                circle(v, (255, 211, 74), Pb, max(28, 130/Pb[2]*F), 2)
        A = self.addl
        if self.LS or self.EM:
            A.fill((0, 0, 0))
            for l in self.LS:
                a, b = self.pr(l.p), self.pr(ad(l.p, l.v, -.055))
                if a[2] < 3 or b[2] < 3:
                    continue
                # halo, glow, core: the canvas 'lighter' layers summed, with round caps
                for col, w in (((18, 56, 26), 16), ((74, 255, 114), 10), ((255, 255, 255), 4)):
                    pygame.draw.line(A, col, ipt(a), ipt(b), w)
                    circle(A, col, a, w/2)
                    circle(A, col, b, w/2)
            for mm in self.EM:
                Pm = self.pr(mm.p)
                if Pm[2] < 3:
                    continue
                if getattr(mm, 'k', 'M') == 'L':  # a Hawk's laser bolt: a red streak 66 units long with a pink-white core
                    Q = self.pr(ad(mm.p, mm.v, -.03))
                    if Q[2] < 3:
                        continue
                    w = max(1.5, 7/Pm[2]*F)
                    for col, k in (((89, 10, 10), 2.6), ((230, 45, 36), 1.3), ((255, 208, 208), .45)):
                        ww = max(1, int(w*k))
                        pygame.draw.line(A, col, ipt(Pm), ipt(Q), ww)
                        circle(A, col, Pm, ww/2)
                        circle(A, col, Q, ww/2)
                    continue
                r = max(2.5, 14/Pm[2]*F)
                Q = self.pr(ad(mm.p, mm.v, -.06))
                if Q[2] > 3:
                    pygame.draw.line(A, (153, 48, 24), ipt(Pm), ipt(Q), max(1, int(r)))
                circle(A, (255, 208, 160), Pm, r*.7)
            v.blit(A, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        # debris ('c' particles) is not drawn as shapes: each piece shows only as the trail of glowing embers it leaves
        sparks = False
        for p in self.PT:
            if p.k == 'g':
                Pp = self.pr(p.p)
                if Pp[2] < 5:
                    continue
                q = p.l/p.L
                glow(v, Pp[0], Pp[1], max(1.5, p.s*(1.7-q)/Pp[2]*F), p.c, q)
            elif p.k == 's':
                sparks = True
        if sparks:
            A.fill((0, 0, 0))
            for p in self.PT:
                if p.k != 's':
                    continue
                Pp = self.pr(p.p)
                if Pp[2] < 5:
                    continue
                Q = self.pr(ad(p.p, p.v, -.07))
                if Q[2] < 5:
                    continue
                q = max(0, p.l/p.L)
                pygame.draw.line(A, (int(255*q), int((180+q*60)*q), int(90*q)), ipt(Pp), ipt(Q), 2)
            v.blit(A, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        if st in ('play', 'warp'):
            gc = (74, 206, 115)  # reticle stays green during the warp red-shift
            for a, b in ((-30, -12), (12, 30)):
                pygame.draw.line(v, gc, (CX+a, CY), (CX+b, CY), 2)
                pygame.draw.line(v, gc, (CX, CY+a), (CX, CY+b), 2)
            pygame.draw.circle(v, gc, (CX, CY), 7, 2)
        if self.tgt and st == 'play':
            Pt = self.pr(self.tgt.p)
            R = min(5000, max(26, TY[self.tgt.t].m.r*1.3/Pt[2]*F))
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                pygame.draw.lines(v, (255, 74, 74), False, [ipt((Pt[0]+sx*R, Pt[1]+sy*R*.6)), ipt((Pt[0]+sx*R, Pt[1]+sy*R)),
                                                           ipt((Pt[0]+sx*R*.6, Pt[1]+sy*R))], 2)
        if self.mode == 'mouse' and self.mx < VW and st == 'play':
            pygame.draw.circle(v, (64, 112, 132), (int(self.mx), int(self.my)), 12, 1)
        if self.flash > 0:
            shade(v, (0, 0, VW, LH), (255, 30, 20), self.flash*.35)

    def red_shift_setup(self):
        """The warp red-shift (canvas multiply + color + lighter composites) is a linear
        colour transform M*rgb+c. Only background, stars, nebulae and the crosshair are on
        screen during a warp, so it is applied to their colours as they are drawn."""
        if self.rsh <= 0:
            self.RS = None
            return
        a = min(1, self.rsh)
        m = np.array([1-a+a*k/255 for k in (255, 42, 16)])
        tint = np.array([255, 42, 16])/(.3*255+.59*42+.11*16)
        b = a*.85
        M = (1-b)*np.diag(m)+b*np.outer(tint, np.array([.3, .59, .11])*m)
        c = np.array([255, 32, 0])*self.rsh*.16
        self.RS = (M, c, tuple(int(255*min(1, r)) for r in M.sum(1)))

    def tc(self, rgb):
        if self.RS is None:
            return rgb
        M, c, _ = self.RS
        o = M@np.array(rgb, float)+c
        return tuple(int(min(255, max(0, k))) for k in o)

    # ------------------------------------------------ cockpit / panel statics
    def build_static(self):
        ck = pygame.Surface((VW, LH), pygame.SRCALPHA)
        ck.fill((0, 0, 0, 0))
        X, Y = np.meshgrid(np.arange(VW)+.5, np.arange(LH)+.5, indexing='ij')
        t = np.clip((np.hypot(X-CX, Y-CY)-300)/460, 0, 1)
        pygame.surfarray.pixels_alpha(ck)[...] = (t*.4*255).astype(np.uint8)
        for sd in (0, 1):
            Xf = (lambda q: VW-q) if sd else (lambda q: q)
            P = [(Xf(p[0]), p[1]) for p in ((300, 0), (348, 0), (64.5, 900), (12, 900))]
            xs = [p[0] for p in P]
            bx0 = int(min(xs))-2
            bbox = (bx0, 0, int(max(xs))+3-bx0, LH)
            grad_shape(ck, bbox, (Xf(174), 393), (Xf(218), 407),
                       [(0, '#10131b'), (.35, '#3b4252'), (.5, '#5b6478'), (1, '#12151d')],
                       lambda m, ox, oy, P=P: pygame.draw.polygon(m, (255, 255, 255, 255), [(p[0]+ox, p[1]+oy) for p in P]))
            pygame.draw.polygon(ck, (5, 7, 10), P, 3)
            for k in range(1, 10):
                u = k/10
                pygame.draw.circle(ck, (138, 147, 168), (round(Xf(324-u*254)), round(u*800)), 3)
        D = [(0, 826), (220, 792), (400, 776), (780, 776), (960, 792), (1180, 826), (1180, 900), (0, 900)]
        grad_shape(ck, (0, 770, VW, 130), (0, 776), (0, 900), [(0, '#272c39'), (1, '#0b0d13')],
                   lambda m, ox, oy: pygame.draw.polygon(m, (255, 255, 255, 255), [(p[0]+ox, p[1]+oy) for p in D]))
        pygame.draw.lines(ck, (89, 98, 122), False, D[:6], 2)
        cc = [(400, 776), (780, 776), (850, 900), (330, 900)]
        pygame.draw.polygon(ck, (22, 26, 36), cc)
        pygame.draw.polygon(ck, (61, 69, 88), cc, 2)
        ck.fill((4, 18, 12), (470, 810, 240, 44))
        pygame.draw.rect(ck, (47, 138, 106), (470, 810, 240, 44), 1)
        for cx, cy, lb in ((118, 856, 'SPD'), (215, 860, 'ENG'), (VW-215, 860, 'FUEL'), (VW-118, 856, 'DMG')):
            r = 34
            pygame.draw.circle(ck, (5, 7, 10), (cx, cy), r+6)
            grad_shape(ck, (cx-r-6, cy-r-6, 2*r+12, 2*r+12), (cx, cy-r), (cx, cy+r), [(0, '#8a91a0'), (1, '#2a2e38')],
                       lambda m, ox, oy, cx=cx, cy=cy: pygame.draw.circle(m, (255, 255, 255, 255), (cx+ox, cy+oy), r+5, 4))
            pygame.draw.circle(ck, (8, 20, 15), (cx, cy), r)
            for i in range(11):
                a = (135+27*i)*math.pi/180
                c, s = math.cos(a), math.sin(a)
                red = (i >= 8 and lb == 'DMG') or (i <= 2 and lb == 'FUEL')
                pygame.draw.line(ck, (255, 90, 90) if red else (127, 232, 255), (cx+c*r*.76, cy+s*r*.76), (cx+c*r*.92, cy+s*r*.92), 1 if i % 5 else 2)
            tx(ck, lb, cx, cy+r*.62, '#6fb6a0', 10, 'center')
        for i in range(4):
            for r in range(2):
                self.tog(ck, 285+i*25, 836+r*32, (i*7+r*5+3) % 3 != 0)
                self.tog(ck, VW-285-i*25, 836+r*32, (i*5+r*3+1) % 3 != 1)
        self.cockpit_s = ck
        self.radar_bg = self.make_radar(50)
        self.led_glow = {}

    @staticmethod
    def tog(s, x, y, on):
        s.fill((6, 8, 11), (x-7, y-3, 14, 22))
        s.fill((58, 64, 78), (x-5, y-1, 10, 18))
        ey = y-4 if on else y+16
        pygame.draw.line(s, (207, 213, 226), (x, y+8), (x, ey), 4)
        pygame.draw.circle(s, (232, 238, 248) if on else (138, 145, 160), (x, ey), 4)

    @staticmethod
    def make_radar(r):
        n = 2*r+4
        s = pygame.Surface((n, n), pygame.SRCALPHA)
        X, Y = np.meshgrid(np.arange(n)-n/2+.5, np.arange(n)-n/2+.5, indexing='ij')
        t = np.clip((np.hypot(X+r*.3, Y+r*.3)-r*.1)/(r*1.2), 0, 1)[..., None]
        rgb = np.array([22, 52, 44])*(1-t)+np.array([4, 16, 13])*t
        pygame.surfarray.pixels3d(s)[...] = rgb.astype(np.uint8)
        pa = pygame.surfarray.pixels_alpha(s)
        pa[...] = np.where(np.hypot(X, Y) <= r, 255, 0).astype(np.uint8)
        del pa
        c = n//2
        pygame.draw.circle(s, (47, 138, 106), (c, c), r, 2)
        lc = (30, 90, 70)
        pygame.draw.circle(s, lc, (c, c), r//2, 1)
        pygame.draw.line(s, lc, (c-r+2, c), (c+r-2, c))
        pygame.draw.line(s, lc, (c, c-r+2), (c, c+r-2))
        return s

    def dial_needle(self, s, cx, cy, f, warn, lit=True, lb=''):
        r = 34
        if not lit:  # its lights off: a dark face, unlit markings, the needle dropped to zero
            pygame.draw.circle(s, (4, 6, 5), (cx, cy), r)
            for i in range(11):
                a = (135+27*i)*math.pi/180
                pygame.draw.line(s, (30, 38, 42), (cx+math.cos(a)*r*.76, cy+math.sin(a)*r*.76),
                                 (cx+math.cos(a)*r*.92, cy+math.sin(a)*r*.92), 1 if i % 5 else 2)
            tx(s, lb, cx, cy+r*.62, '#26332f', 10, 'center')
            f, col = 0, (74, 80, 90)
        else:
            col = (255, 90, 90) if warn else (255, 179, 71)
        a = (135+270*cl(f, 0, 1))*math.pi/180
        pygame.draw.line(s, col, (cx, cy), (cx+math.cos(a)*r*.82, cy+math.sin(a)*r*.82), 3)
        pygame.draw.circle(s, (204, 204, 221), (cx, cy), 4)

    def led(self, s, x, y, c, on):
        rgb = hexc(c)
        pygame.draw.circle(s, rgb if on else (28, 31, 38), (x, y), 5)
        pygame.draw.circle(s, (5, 7, 10), (x, y), 6, 1)
        if on:
            g = self.led_glow.get(c)
            if g is None:
                g = pygame.Surface((28, 28))
                g.fill((0, 0, 0))
                pygame.draw.circle(g, tuple(int(k*.3) for k in rgb), (14, 14), 13)
                self.led_glow[c] = g
            s.blit(g, (x-14, y-14), special_flags=pygame.BLEND_RGB_ADD)

    # A short in the instrument panel: bursts of electrical sparks for about 1.3 s, each with a blue-white arc flash and
    # a zap, and smoke curling up from the spot for about 2.2 s, until the last spark and puff have died away. Spots are
    # on the dials, switches, lights and screen, a different one from last time.
    CFXO = ((118, 826), (215, 830), (965, 830), (1062, 826), (298, 838), (882, 838), (482, 812), (698, 812), (590, 796),
            (560, 876))

    def cfx_start(self):
        k = random.randrange(len(self.CFXO))
        while k == self.cfx_last:
            k = random.randrange(len(self.CFXO))
        self.cfx_last = k
        x, y = self.CFXO[k]
        self.CFX.append(Obj(x=x, y=y, t=0.0, nb=0.0, sp=[], sm=[], fl=[]))

    def cfx_update(self, dt):
        for c in self.CFX:
            c.t += dt
            if c.t < 1.3 and c.t >= c.nb:
                c.nb = c.t+rnd(.06, .25)
                for _ in range(5+random.randrange(8)):
                    c.sp.append(Obj(x=c.x+rnd(-4, 4), y=c.y+rnd(-3, 3), vx=rnd(-260, 260), vy=rnd(-420, -80), l=rnd(.25, .7), a=0.0))
                c.fl.append(Obj(l=.09, a=0.0))
                self.audio.play('zap')
            if c.t < 2.2 and random.random() < dt*18:
                c.sm.append(Obj(x=c.x+rnd(-6, 6), y=c.y+rnd(-4, 2), vx=rnd(-15, 15), vy=rnd(-45, -25), l=rnd(2.2, 3.4), a=0.0))
            for p in c.sp:
                p.a += dt
                p.x += p.vx*dt
                p.y += p.vy*dt
                p.vy += 1100*dt
            for s in c.sm:
                s.a += dt
                s.x += s.vx*dt
                s.y += s.vy*dt
                s.vx *= 1-dt*.3
            for f in c.fl:
                f.a += dt
            c.sp = [p for p in c.sp if p.a < p.l]
            c.sm = [s for s in c.sm if s.a < s.l]
            c.fl = [f for f in c.fl if f.a < f.l]
        self.CFX = [c for c in self.CFX if c.t < 2.2 or c.sp or c.sm]

    _PUFF = {}

    def puff(self, r):
        # a soft grey smoke puff of radius r (cached by size): opaque in the middle, fading to clear at the edge
        r = max(2, int(r))
        if r not in self._PUFF:
            d = np.hypot(*np.mgrid[-r:r+1, -r:r+1])/r
            a = (np.clip(1-d, 0, 1)**1.5*255).astype(np.uint8)
            srf = pygame.Surface((2*r+1, 2*r+1), pygame.SRCALPHA)
            srf.fill((255, 255, 255, 0))
            pygame.surfarray.pixels_alpha(srf)[:] = a
            self._PUFF[r] = srf
        return self._PUFF[r]

    def cockpit_fx(self):
        if not self.CFX:
            return
        s = self.screen
        s.set_clip((0, 0, VW, LH))
        for c in self.CFX:
            for p in c.sm:  # the smoke: soft grey puffs rising, spreading and thinning
                k = p.a/p.l
                r, al, sh = 6+34*k, .6*(1-k)*min(1, p.a/.2), int(70+50*k)
                if al <= 0:
                    continue
                pf = self.puff(r).copy()
                pf.fill((sh, sh, sh+6, int(al*255)), special_flags=pygame.BLEND_RGBA_MULT)
                s.blit(pf, (int(p.x-pf.get_width()/2), int(p.y-pf.get_height()/2)))
            for f in c.fl:  # the arc flashes
                al = 1-f.a/f.l
                if al > 0:
                    hl = pygame.transform.smoothscale(halo_tex(), (52, 52))
                    hl.fill((int(200*al), int(225*al), int(255*al)), special_flags=pygame.BLEND_MULT)
                    s.blit(hl, (c.x-26, c.y-26), special_flags=pygame.BLEND_ADD)
            for p in c.sp:  # the sparks: short streaks, white-yellow cooling to orange as they fall
                k = p.a/p.l
                col = (255, int(235-120*k), int(170-150*k))
                pygame.draw.line(s, col, (p.x, p.y), (p.x-p.vx*.025, p.y-p.vy*.025), 2)
        s.set_clip(None)

    def cockpit(self):
        s = self.screen
        t = now()
        bk = lambda p, ph: math.sin(t*p+ph) > 0
        s.blit(self.cockpit_s, (0, 0))
        if self.pw(0):
            tx(s, self.mode.upper()+' CONTROL', 590, 828, '#5dff7a', 12, 'center')
            pl = self.st in ('play', 'warp')
            w = 'DMG CRITICAL' if pl and self.dmgAl else 'FUEL CRITICAL' if pl and self.fuelAl else ''
            tx(s, 'SPD '+str(self.th)+'   '+(w or 'SYS NOMINAL'), 590, 846, '#ff3a3a' if w else '#5dff7a', 12, 'center')
        else:  # a dead screen
            s.fill((2, 4, 3), (470, 810, 240, 44))
            pygame.draw.rect(s, (26, 42, 36), (470, 810, 240, 44), 1)
        self.dial_needle(s, 118, 856, self.th/10, False, self.pw(1), 'SPD')
        self.dial_needle(s, 215, 860, self.energy/100, self.energy < 20, self.pw(1), 'ENG')
        self.dial_needle(s, VW-215, 860, self.fuel/100, self.fuel <= 25, self.pw(2), 'FUEL')
        self.dial_needle(s, VW-118, 856, self.dmg/100, self.dmg > 50, self.pw(2), 'DMG')
        L = [('#ff3a3a', self.dmg > 50 and bk(8, 0)), ('#ffb02e', self.fuel <= 25 and bk(5, 1)), ('#3aff6a', True),
             ('#3ad0ff', bk(1.2, 0)), ('#ff5a3a', bool(self.tgt) and self.st == 'play'), ('#ffe23a', bool(self.BASE) and bk(3, 2)),
             ('#7aff3a', self.cool > 0 and self.st == 'play'), ('#5a7aff', bk(2.3, 4))]
        for i, (c, on) in enumerate(L):
            self.led(s, 440+i*43, 796, c, on and self.pw(0))
        for i, c in enumerate(('#ff4a4a', '#ffb02e', '#3aff6a', '#3ad0ff', '#c05aff')):
            on = bk(1+i*.45, i*1.7) and self.pw(0)
            s.fill(hexc(c) if on else (32, 36, 46), (456+i*52, 872, 28, 16))
            pygame.draw.rect(s, (5, 7, 10), (456+i*52, 872, 28, 16), 1)
        self.radar(95, 95, 50, True, 'FRONT', self.pw(3))
        self.radar(VW-95, 95, 50, False, 'REAR', self.pw(4))

    def credits(self):
        s = self.screen
        f = font(12)
        y = 792
        for p in ('This game was inspired by the classic Atari 8-bit game Star Raiders from 1979.',
                  'Programmed by David W. Irish, using Claude AI. Take a bow, Claude, you’re AWESOME!',
                  'with help and porting by Roland Teague',
                  'Email or Paypal: dwirish@comcast.net'):
            if p.startswith('with help'):
                y -= 5  # sits right under the Programmed-by line
            co = '#7fe8ff' if p.startswith('Email') else '#9ab'
            ln = ''
            for w in p.split(' '):
                t = ln+' '+w if ln else w
                if f.size(t)[0] > 368 and ln:
                    tx(s, ln, 1390, y, co, 12, 'center')
                    y += 15
                    ln = w
                else:
                    ln = t
            tx(s, ln, 1390, y, co, 12, 'center')
            y += 20

    def radar(self, cx, cy, r, front, lb, lit=True):
        s, cam = self.screen, self.cam
        if not lit:  # its lights off: a dark screen, no grid, no blips (the label is painted on)
            pygame.draw.circle(s, (3, 5, 4), (cx, cy), r)
            pygame.draw.circle(s, (27, 38, 34), (cx, cy), r, 2)
            tx(s, lb, cx, cy+r+20, '#9ab', 14, 'center')
            return
        s.blit(self.radar_bg, (cx-r-2, cy-r-2))

        def place(d):
            x = dot(d, cam.r)/4500*r*(1 if front else -1)
            y = -dot(d, cam.u)/4500*r
            m = math.hypot(x, y)
            if m > r*.94:
                x, y = x*r*.94/m, y*r*.94/m
            return cx+x, cy+y
        for e in self.EN:
            d = sub(e.p, cam.p)
            if (dot(d, cam.f) >= 0) != front:
                continue
            x, y = place(d)
            circle(s, hexc(('#ffa04a', '#ff4a4a', '#ffe14a')[e.t]), (x, y), 4.5 if e is self.tgt else 3.5)
            if e is self.tgt:
                circle(s, (255, 255, 255), (x, y), 7, 1)
        if self.BASE:
            d = sub(self.BASE.p, cam.p)
            if (dot(d, cam.f) >= 0) == front:
                circle(s, (255, 211, 74), place(d), 5, 2)
        tx(s, lb, cx, cy+r+20, '#9ab', 14, 'center')

    def panel(self):
        s, st = self.screen, self.st
        s.fill((13, 16, 24), (VW, 0, LW-VW, LH))
        s.fill((42, 51, 80), (VW, 0, 4, LH))
        tx(s, 'SECTOR MAP', 1206, 30, '#9ab', 16)
        hx_, hy_ = math.floor((self.mx-1206)/46), math.floor((self.my-40)/46)
        for y in range(8):
            for x in range(8):
                X, Y = 1206+x*46, 40+y*46
                f = self.FL[y][x] if self.FL else None
                s.fill((29, 42, 68) if (x == hx_ and y == hy_) else (10, 13, 22), (X, Y, 45, 45))
                pygame.draw.rect(s, (38, 48, 74), (X, Y, 46, 46), 1)
                if not self.pw(5):  # the map's lights off
                    continue
                if f:
                    pygame.draw.polygon(s, (255, 74, 74), [(X+22, Y+8), (X+36, Y+22), (X+22, Y+36), (X+8, Y+22)])
                    tx(s, len(f), X+22, Y+28, '#000', 16, 'center')
                if self.SB and self.SB[y][x]:
                    pygame.draw.circle(s, (255, 211, 74), (X+22, Y+22), 10)
                if x == self.ps[0] and y == self.ps[1]:
                    pygame.draw.rect(s, (93, 255, 122), (X+5, Y+5, 35, 35), 3)
        if 0 <= hx_ < 8 and 0 <= hy_ < 8 and (hx_ != self.ps[0] or hy_ != self.ps[1]):
            c = self.wc(hx_, hy_)
            low = self.fuel < c
            tx(s, 'WARP COST '+str(c)+'% FUEL'+(' - LOW' if low else ''), 1574, 30, '#ff5a5a' if low else '#ffd34a', 13, 'right')
        else:
            tx(s, 'CLICK A SECTOR TO WARP', 1574, 30, '#6a7a9a', 13, 'right')
        bx, by = 1206, 416
        s.fill((58, 106, 58) if self.paused else (26, 34, 56), (bx, by, 120, 32))
        pygame.draw.rect(s, (90, 106, 160), (bx, by, 120, 32), 1)
        tx(s, 'RESUME' if self.paused else 'PAUSE', 1266, by+23, '#fff', 18, 'center')
        s.fill((26, 58, 74), (1332, by, 124, 32))
        pygame.draw.rect(s, (127, 232, 255), (1332, by, 124, 32), 1)
        tx(s, 'HOW TO PLAY', 1394, by+21, '#fff', 14, 'center')
        ex = self.st in ('title', 'exit')  # EXIT GAME only on the opening screen; ABORT during a game
        s.fill((90, 26, 26) if ex else (90, 58, 16), (1462, by, 112, 32))
        pygame.draw.rect(s, (192, 80, 80) if ex else (224, 160, 64), (1462, by, 112, 32), 1)
        tx(s, 'EXIT GAME' if ex else 'ABORT', 1518, by+22, '#fff', 15, 'center')
        for b in BTN:
            isrev = b.k == 'rev'
            on = self.revY if isrev else self.mode == b.k
            s.fill(((122, 90, 26) if isrev else (42, 106, 74)) if on else (26, 34, 56), (b.x, 456, b.w, 26))
            pygame.draw.rect(s, ((255, 179, 71) if isrev else (93, 255, 122)) if on else (90, 106, 160), (b.x, 456, b.w, 26), 1)
            tx(s, b.l, b.x+b.w/2, 473, '#fff' if on else '#9ab', 11, 'center')
        hn = {'mouse': ('Mouse to steer, click to fire,', 'W/S speed, Space also fires'),
              'keyboard': ('Arrow keys to steer, W-faster,', 'S-slower, Space to fire lasers'),
              'touch': ('One finger steers; auto-fire at targets.', 'Use the + / - buttons for speed'),
              'joystick': ('Stick to steer, button 1 fires,' if self.pad() else 'No joystick found - plug one in',
                           'Y-axis reversed. W/S or D-pad speed' if self.revY else 'W/S or D-pad speed, Space fires')}[self.mode]
        tx(s, hn[0], 1390, 500, '#9ab', 12, 'center')
        tx(s, hn[1], 1390, 514, '#9ab', 12, 'center')
        # skill level: - [n] +
        tx(s, 'SKILL LEVEL', 1390, 550, '#9ab', 14, 'center')
        ti = self.st == 'title'  # the level can only be changed before a game starts
        for x, l, on in ((1318, '-', ti and self.skill > 1), (1426, '+', ti and self.skill < 10)):
            s.fill((26, 34, 56), (x, 560, 36, 32))
            pygame.draw.rect(s, (90, 106, 160) if on else (42, 51, 80), (x, 560, 36, 32), 1)
            tx(s, l, x+18, 583, '#fff' if on else '#3a4a6a', 22, 'center')
        s.fill((10, 13, 22), (1360, 560, 60, 32))
        pygame.draw.rect(s, (127, 232, 255), (1360, 560, 60, 32), 1)
        tx(s, self.skill, 1390, 584, '#7fe8ff', 20, 'center')
        lit = self.pw(6)  # the gauges and status lines, lit or with their lights off
        tc = '#7fe8ff' if lit else '#252c3c'
        for lb, v, y, c in (('ENERGY', self.energy, 650, (58, 208, 106)), ('FUEL', self.fuel, 676, (224, 176, 48)), ('DAMAGE', self.dmg, 702, (224, 64, 64))):
            tx(s, lb, 1206, y, tc)
            pygame.draw.rect(s, (58, 70, 102) if lit else (30, 37, 56), (1330, y-16, 245, 19), 1)
            w = int(240*cl(v, 0, 100)/100)
            if w > 0 and lit:
                s.fill(c, (1332, y-14, w, 14))
        left = sum(len(f) for r in self.FL for f in r if f) if self.FL else 0
        tx(s, 'SPEED  '+str(self.th)+' / 10', 1206, 730, tc, 16)
        tx(s, 'SCORE  '+str(self.score).zfill(6), 1574, 730, tc, 16, 'right')
        tx(s, 'SECTOR '+str(self.ps[0]+1)+','+str(self.ps[1]+1), 1206, 750, tc, 16)
        tx(s, 'ENEMIES  '+str(left)+('+' if self.OF else ''), 1574, 750, tc, 16, 'right')
        s.fill((42, 51, 80), (1206, 760, 368, 2))
        cam = self.cam
        if self.tgt and st == 'play':
            d = sub(self.tgt.p, cam.p)
            T = TY[self.tgt.t]
            tx(s, 'TARGET  '+T.n+'  ('+str(T.pts)+')', 1206, 780, '#ff7a7a', 16)
            tx(s, 'DIST  '+str(round(vlen(d))), 1206, 800, '#ff7a7a', 16)
            tx(s, 'X '+str(round(dot(d, cam.r)))+'  Y '+str(round(dot(d, cam.u)))+'  Z '+str(round(dot(d, cam.f))), 1206, 818, '#ff7a7a', 16)
        else:
            tx(s, 'NO TARGET', 1206, 780, '#5a6a8a')
        if self.BASE and st in ('play', 'warp'):
            tx(s, 'STARBASE  DIST '+str(round(vlen(sub(self.BASE.p, cam.p)))), 1206, 838, '#ffd34a', 16)
        bl = math.floor(now()/.4) % 2 == 0
        pl = st in ('play', 'warp')
        if self.sbT > 0:
            tx(s, 'Starbase Destroyed!', 1390, 852, '#ff3a3a', 20, 'center')
        if pl and self.dmgAl and bl:
            tx(s, 'Damage level critical!', 1390, 870, '#ff3a3a', 20, 'center')
        if pl and self.fuelAl and bl:
            tx(s, 'Fuel status critical!', 1390, 888, '#ff3a3a', 20, 'center')
        if st in ('title', 'over', 'win') and self.sbT <= 0:
            self.credits()

    def overlay(self):
        s, st = self.screen, self.st
        T = lambda t, y, z, c='#fff': tx(s, t, CX, y, c, z, 'center')
        if self.mode == 'touch' and st == 'play':
            o = pygame.Surface((VW, LH), pygame.SRCALPHA)
            o.fill((0, 0, 0, 0))
            for y0, lab in ((360, '+'), (450, '−')):
                o.fill((26, 34, 56), (1085, y0, 76, 80))
                pygame.draw.rect(o, (127, 232, 255), (1085, y0, 76, 80), 2)
                tx(o, lab, 1123, y0+56, '#fff', 44, 'center')
            tx(o, 'SPD '+str(self.th), 1123, 350, '#7fe8ff', 14, 'center')
            if self.tid is not None:
                pygame.draw.circle(o, (127, 232, 255), ipt(self.tst), 55, 2)
                pygame.draw.circle(o, (127, 232, 255), ipt((self.tst[0]+self.TN[0]*55, self.tst[1]+self.TN[1]*55)), 18)
            o.set_alpha(140)
            s.blit(o, (0, 0))
        if self.BASE and st == 'play':
            tx(s, 'LASERS OFFLINE - STARBASE SECTOR', CX, 60, '#ffd34a', 18, 'center')
        if st in ('play', 'warp') and math.floor(now()/.4) % 2 == 0:
            # the critical warnings, large and blinking at the top of the view as well as in the panel
            y = 92
            if self.dmgAl:
                tx(s, 'DAMAGE LEVEL CRITICAL', CX, y, '#ff3a3a', 24, 'center')
                y += 26
            if self.fuelAl:
                tx(s, 'FUEL STATUS CRITICAL', CX, y, '#ff3a3a', 24, 'center')
        if self.msgT > 0 and st == 'play':
            shade(s, (100, 120, VW-200, 70), (0, 0, 0), .65)
            pygame.draw.rect(s, (255, 211, 74), (100, 120, VW-200, 70), 1)
            tx(s, self.msg, CX, 166, '#ffd34a', 28, 'center')
        if st == 'title':
            shade(s, (0, 0, VW, LH), (0, 0, 0), .6)
            logo = self.logo()
            if logo:  # the title, "Raiderz!" spray-painted like graffiti, its baseline at 345
                s.blit(logo, (CX-logo.get_width()//2, 345-163))
            else:
                T('Raiderz!', 380, 110, '#e0302a')
            T('Revision F1', 418, 24, '#7fe8ff')
            T('Destroy enemy fighters. Protect Star Bases. Stay alive!', 450, 26, '#9ab')
            T('Pick Joystick, Mouse or Keyboard in the panel   |   Space: fire   W/S: speed 0-10', 500, 18, '#7fe8ff')
            T('CLICK OR PRESS SPACE TO LAUNCH', 620, 34, '#fff' if math.floor(now()/.5) % 2 else '#5a6a8a')
            T('Original Game by David W. Irish', 710, 22, '#9ab')
            T('with help and porting by Roland Teague', 744, 22, '#9ab')
            if self.audio.ok and 'coda' not in self.audio.music and not getattr(self.audio, 'failed', False):
                T('preparing sound…', 680, 14, '#5a6a8a')
        elif self.paused:
            shade(s, (0, 0, VW, LH), (0, 0, 0), .5)
            T('PAUSED', CY, 60)
        elif st == 'warp':
            T('HYPERSPACE', CY+300, 30, '#7fe8ff')
        elif st == 'over':
            bases = self.lossK == 'bases'
            shade(s, (0, 0, VW, LH), (20, 0, 10) if bases else (60, 0, 0), .2 if bases else .25)
            n, k = self.lossStep, self.kills
            killed = 'You destroyed '+str(k)+(' enemy ship' if k == 1 else ' enemy ships')
            left = sum(1 for r in self.SB for b in r if b)
            if n >= 1:
                T(self.overMsg, 150, 54 if bases else 64, '#ff4a4a')
            if n >= 2:
                T('The Federation has fallen' if bases else killed, 235, 34 if bases else 30)
            if n >= 3:
                if bases:
                    T(killed, 290, 30)
                else:
                    T(str(left)+(' starbase still stands' if left == 1 else ' starbases still stand'), 290, 30, '#ffd34a')
            if n >= 4:
                T('SCORE '+str(self.score), 380, 56)
            if self.loss_ready():
                T('CLICK TO CONTINUE', 580, 24, '#9ab')
        elif st == 'win':
            shade(s, (0, 0, VW, LH), (0, 40, 10), .3)
            n = self.winStep
            if n >= 1:
                T('Congratulations!', 150, 72, '#5dff7a')
            if n >= 2:
                T('You defeated all enemy ships!', 235, 34); T('and saved the federation!', 280, 34)
            if n >= 3:
                T('You saved '+str(self.sbLeft)+(' starbase' if self.sbLeft == 1 else ' starbases'), 350, 28, '#ffd34a')
                T('STARBASE BONUS  '+str(self.sbLeft)+' x 1000 = '+str(self.sbBonus), 392, 22, '#ffd34a')
            if n >= 4:
                T('SCORE '+str(self.score), 480, 60)
            if self.win_ready():
                T('CLICK TO CONTINUE', 580, 24, '#9ab')

    def render(self):
        s = self.screen
        self.power_tick()
        s.fill((0, 0, 0))
        self.scene()
        if self.shake > 0:
            s.fill(BGC, (0, 0, VW, LH))
            s.set_clip((0, 0, VW, LH))
            s.blit(self.view, (round(rnd(-1, 1)*self.shake*14), round(rnd(-1, 1)*self.shake*14)))
            s.set_clip(None)
        else:
            s.blit(self.view, (0, 0))
        self.cockpit()
        self.cockpit_fx()
        self.panel()
        self.loss_fx()
        self.overlay()

    # ------------------------------------------------ How To Play screen
    HT_RET = pygame.Rect(1346, 28, 226, 50)

    def ht_show(self):
        if self.ht:
            return
        if self.ht_bg is None:
            self.ht_build()
        self.ht, self.ht_wasP = True, self.paused
        if self.st in ('play', 'warp'):
            self.paused = True
        self.mdown, self.tid, self.TN = False, None, [0.0, 0.0]
        self.KD.clear()

    def ht_hide(self):
        if not self.ht:
            return
        self.ht = False
        for v in self.ht_views:
            v.drag = None
        if self.st in ('play', 'warp'):
            self.paused = self.ht_wasP

    def ht_down(self, x, y):
        if self.HT_RET.collidepoint(x, y):
            self.ht_hide()
            return
        for v in self.ht_views:
            if v.rect.collidepoint(x, y):
                v.drag = (x, y, v.yaw, v.pitch)
                return

    def ht_move(self, x, y):
        for v in self.ht_views:
            if v.drag:
                v.yaw = v.drag[2]+(x-v.drag[0])*.012
                v.pitch = cl(v.drag[3]+(y-v.drag[1])*.012, -.9, .9)

    def ht_up(self):
        for v in self.ht_views:
            v.drag = None

    def ht_pictures(self):
        """Render the labelled cockpit and control-panel pictures with this game's own drawing code."""
        rs, ns = random.getstate(), np.random.get_state()
        random.seed(7)
        np.random.seed(7)
        try:
            g = Game(pygame.Surface((LW, LH)).convert(), _Quiet())
            g.new_game()
            g.mode, g.mx, g.my = 'keyboard', float(CX), float(CY)
            g.cam = Obj(p=(0, 0, 0), r=(1, 0, 0), u=(0, 1, 0), f=(0, 0, 1))

            def mk(t, p, yw, pt, rl):
                e = Obj(t=t, p=p, r=(-1, 0, 0), u=(0, 1, 0), f=(0, 0, -1), hp=TY[t].hp, mhp=TY[t].hp, cd=99, mode='atk', mt=0, bd=(0, 0, 1))
                turn(e, yw, pt, rl)
                return e
            g.EN = [mk(1, (60, -20, 900), .5, .25, -.5), mk(0, (-420, 150, 1900), -.6, .1, .3), mk(2, (700, 60, -1400), 0, 0, 0)]
            g.PT, g.EM, g.BASE = [], [], None
            g.th, g.energy, g.fuel, g.dmg, g.score, g.st, g.paused = 4, 82.0, 64.0, 20.0, 1300, 'play', False
            g.LS = [Obj(p=(-40, -25, 400), v=(0, 0, 5200), l=1.0)]
            g.tgt = g.EN[0]
            g.render()
            shot = g.screen
        finally:
            random.setstate(rs)
            np.random.set_state(ns)

        def marker(s, x, y, n, r):
            pygame.draw.circle(s, (10, 14, 24), (x, y), r+2)
            pygame.draw.circle(s, (255, 211, 74), (x, y), r)
            tx(s, n, x, y+r*.45, (10, 14, 24), int(r*1.3), 'center')
        ck = shot.subsurface((0, 0, VW, LH)).copy()
        for n, (x, y) in enumerate([(545, 405), (728, 378), (165, 38), (1015, 38), (470, 600), (166, 768), (410, 796), (1014, 768)], 1):
            marker(ck, x, y, n, 15)
        pn = shot.subsurface((VW, 0, LW-VW, 840)).copy()
        for n, y in enumerate([220, 432, 469, 670, 735, 795], 1):
            marker(pn, 13, y, n, 11)
        return pygame.transform.smoothscale(ck, (606, 462)), pygame.transform.smoothscale(pn, (206, 412))

    def ht_build(self):
        ck, pn = self.ht_pictures()
        s = pygame.Surface((LW, LH)).convert()
        s.fill(BGC)
        mono = lambda z: font(z)
        def sec(r, title, hint=None):
            s.fill((13, 16, 24), r)
            pygame.draw.rect(s, (42, 51, 80), r, 1)
            tx(s, title, r[0]+16, r[1]+30, '#9aabbb', 17)
            if hint:
                tx(s, hint, r[0]+r[2]-16, r[1]+28, '#6a7a9a', 12, 'right')

        def rich(segs, x, y, w, z=14, lh=19):
            """Word-wrapped text in coloured runs; returns the y below the last line."""
            px, asc, sp = x, mono(z).get_ascent(), mono(z).size(' ')[0]
            for txt, c in segs:
                for i, word in enumerate(txt.split(' ')):
                    if word == '':
                        if i == 0:
                            px += sp
                        continue
                    ww = mono(z).size(word)[0]
                    if px > x and px+ww > x+w:
                        px, y = x, y+lh
                    tx(s, word, px, y+asc, c, z)
                    px += ww+(sp if i < len(txt.split(' '))-1 else 0)
            return y+lh

        def keyitem(n, label, rest, x, y, w):
            pygame.draw.circle(s, (255, 211, 74), (x+11, y+10), 11)
            tx(s, str(n), x+11, y+15, (10, 14, 24), 13, 'center')
            return rich([(label, '#7fe8ff'), (rest, '#e8ecff')], x+31, y, w-31)

        # header
        tx(s, 'RAIDERZ', 28, 78, '#5dff7a', 64)
        x = 28+mono(64).size('RAIDERZ')[0]+28
        tx(s, 'How to play', x, 66, '#7fe8ff', 24)
        x += mono(24).size('How to play')[0]+28
        rich([('Win', '#5dff7a'), (' by destroying every enemy fleet before they wipe out your starbases. You ', '#e8ecff'),
              ('lose', '#ff7a7a'), (' if your ship reaches 100% damage or your last starbase falls. ', '#e8ecff'),
              ('Bonus:', '#ffd34a'), (' 1000 points for each starbase left when you win; each one lost costs 1000.', '#e8ecff')], x, 30, 1320-x, 15, 21)
        pygame.draw.line(s, (42, 51, 80), (28, 102), (1572, 102), 2)
        # cockpit
        sec((28, 118, 640, 706), 'THE COCKPIT')
        s.blit(ck, (45, 166))
        pygame.draw.rect(s, (42, 51, 80), (44, 165, 608, 464), 1)
        left = [(1, 'Reticle:', ' your lasers fire straight at it'), (2, 'Target brackets:', " the enemy you're locked on"),
                (3, 'Front radar:', ' enemies ahead'), (4, 'Rear radar:', ' enemies behind')]
        right = [(5, 'Laser shot:', ' keeps its path when you turn, so aim ahead'), (6, 'Speed and energy', ' dials'),
                 (7, 'Status lights:', ' damage, fuel, target, starbase'), (8, 'Fuel and damage', " dials turn red when it's bad")]
        y = 646
        for a, b in zip(left, right):
            y = max(keyitem(*a, 45, y, 294), keyitem(*b, 357, y, 294))+6
        # control panel
        sec((690, 118, 330, 722), 'CONTROL PANEL')
        s.blit(pn, (752, 166))
        pygame.draw.rect(s, (42, 51, 80), (751, 165, 208, 414), 1)
        y = 592
        for item in [(1, 'Sector map:', ' fleets (red), starbases (yellow), you (green)'), (2, 'Pause, How To Play', ' and Exit game (Abort during a game)'),
                     (3, 'Control mode', ' buttons'), (4, 'Energy, fuel, damage', ''),
                     (5, 'Speed, score, sector, enemies', ' (+ = more waiting)'), (6, 'Target:', ' type, points, distance')]:
            y = keyitem(*item, 707, y, 296)+5
        rich([('Click a sector to warp.', '#ffd34a'), (' A jump costs 6% to 33% fuel.', '#9aabbb')], 707, y+8, 296, 13, 18)
        # controls
        sec((1042, 118, 530, 244), 'CONTROLS')
        cols = (1059, 1152, 1380)
        for i, h in enumerate(('Mode', 'Steer', 'Fire')):
            tx(s, h, cols[i], 178, '#9aabbb', 13)
        pygame.draw.line(s, (42, 51, 80), (1059, 188), (1555, 188), 1)
        for r, row in enumerate((('Mouse', 'Move away from center', 'Hold left button'), ('Keyboard', 'Arrow keys', 'Hold Space'),
                                 ('Joystick', 'Stick', 'Button 1'), ('Touch', 'Drag one finger', 'Automatic'))):
            yy = 210+r*32
            for i, cell in enumerate(row):
                tx(s, cell, cols[i], yy, '#7fe8ff' if i == 0 else '#e8ecff', 14)
            pygame.draw.line(s, (42, 51, 80), (1059, yy+10), (1555, yy+10), 1)
        rich([('Every mode: ', '#e8ecff'), ('Space', '#ffd34a'), (' fires, ', '#e8ecff'), ('W/S', '#ffd34a'),
              (' speed 0 to 10, ', '#e8ecff'), ('P', '#ffd34a'), (' pauses.', '#e8ecff')], 1059, 326, 496, 13, 18)
        # enemy ships (models are drawn live on top of these cards)
        sec((1042, 378, 530, 296), 'ENEMY SHIPS', 'drag to turn')
        self.ht_views = []
        for i, T in enumerate(TY):
            cx = 1059+i*(158+11)
            s.fill((22, 28, 44), (cx, 427, 158, 230))
            pygame.draw.rect(s, (42, 51, 80), (cx, 427, 158, 230), 1)
            tx(s, T.n, cx+9, 576, '#ff7a7a', 16)
            for j, (k, v) in enumerate((('Points', T.pts), ('Hits', f'{T.hp} to {T.hp*6}'), ('Speed', f'{T.sp+1} to {T.sp+6}'),
                                        ('Missile' if i else 'Lasers', ('1% a hit', '20% dmg', '30% dmg')[i]))):
                tx(s, k, cx+9, 597+j*18, '#9aabbb', 13)
                tx(s, v, cx+76, 597+j*18, '#e8ecff', 13)
            self.ht_views.append(Obj(rect=pygame.Rect(cx+1, 435, 156, 126), M=T.m, yaw=.9+i*1.3, pitch=.35, spin=0.0, base=False, drag=None, k=None))
        # starbases
        sec((1042, 690, 530, 194), 'STARBASES')
        s.fill((22, 28, 44), (1059, 736, 132, 132))
        pygame.draw.rect(s, (42, 51, 80), (1059, 736, 132, 132), 1)
        self.ht_views.append(Obj(rect=pygame.Rect(1060, 737, 130, 130), M=SBM, yaw=.9+3*1.3, pitch=.35, spin=0.0, base=True, drag=None, k=None))
        y = 742
        for lab, rest in (('Dock:', ' stop within 200 units; the drone refuels and repairs you.'), ('Lasers are off', ' in starbase sectors.'),
                          ('Danger:', ' fleets in all 8 sectors round a base destroy it. Big fleets move more often.')):
            pygame.draw.circle(s, (232, 236, 255), (1209, y+9), 2)
            y = rich([(lab, '#ffd34a'), (rest, '#e8ecff')], 1219, y, 336)+5
        self.ht_bg = s

    def draw_model(self, v):
        """Draw a slowly turning model inside its box, fitted so it never leaves the box."""
        M, r = v.M, v.rect
        V = M.V
        R = float(np.linalg.norm(V, axis=1).max())
        d = R*3.2
        if v.k is None:
            mx = my = 1e-9
            for a in np.arange(0, 6.283, .26):
                for p in np.arange(-.9, .91, .3):
                    ca, sa, cp, sp = math.cos(a), math.sin(a), math.cos(p), math.sin(p)
                    X = V[:, 0]*ca+V[:, 2]*sa
                    Z = -V[:, 0]*sa+V[:, 2]*ca
                    Y = V[:, 1]*cp-Z*sp
                    q = 1/(d+V[:, 1]*sp+Z*cp)
                    mx, my = max(mx, float(np.abs(X*q).max())), max(my, float(np.abs(Y*q).max()))
            v.k = min(r.w*.47/mx, r.h*.47/my)
        x, y, z = V[:, 0], V[:, 1], V[:, 2]
        if v.base:
            ca, sa = math.cos(v.spin), math.sin(v.spin)
            x, y = x*ca-y*sa, x*sa+y*ca
        cy, sy, cp, sp = math.cos(v.yaw), math.sin(v.yaw), math.cos(v.pitch), math.sin(v.pitch)
        X = x*cy+z*sy
        Z = -x*sy+z*cy
        P = np.column_stack([X, y*cp-Z*sp, y*sp+Z*cp])
        q = v.k/(d+P[:, 2])
        SX, SY = (r.centerx+P[:, 0]*q).tolist(), (r.centery-P[:, 1]*q).tolist()
        zm = np.where(M.mask, P[M.idx, 2], 0).sum(1)/M.cnt
        a, b, c = P[M.idx[:, 0]], P[M.idx[:, 1]], P[M.idx[:, 2]]
        n = np.cross(b-a, c-a)
        n /= (np.linalg.norm(n, axis=1)[:, None]+1e-12)
        sh, sp = shade_np(n, np.array([0, 0, -d])-a, np.array([LT0[0], LT0[1], -LT0[2]]))
        seen = ((np.array([0, 0, -d])-a)*n).sum(1) > 0  # the viewer is on the side each face's normal points to
        col = np.minimum(255, M.cols*sh[:, None]+255*sp[:, None]).astype(int)
        s = self.screen
        s.set_clip(r)
        for k in np.argsort(-zm).tolist():
            pts = [(SX[i], SY[i]) for i in M.faces[k]]
            fc = (int(col[k][0]), int(col[k][1]), int(col[k][2]))
            pygame.draw.polygon(s, fc, pts)
            if not (getattr(M, 'ne', False) or k in getattr(M, 'nef', ())):  # no panel lines on the Hawk, Raider, Striker body
                pygame.draw.polygon(s, (fc[0]*62//100, fc[1]*62//100, fc[2]*62//100), pts, 1)
            dk = M.d.get(k)
            if dk:
                draw_deco(s, dk, M.faces[k], SX, SY, float(sh[k]), M.s*v.k/(d+float(P[M.faces[k][0], 2])), fc, 1 if seen[k] else -1)
        s.set_clip(None)

    def ht_draw(self, dt):
        s, t = self.screen, now()
        s.blit(self.ht_bg, (0, 0))
        for v in self.ht_views:
            if not v.drag:
                v.yaw += dt*.6
                v.pitch += (.55*math.sin(t/2.6+v.yaw*.2)-v.pitch)*min(1, dt*1.5)
            if v.base:
                v.spin += dt*.5
            self.draw_model(v)
        r = self.HT_RET
        lit = int(t*2) % 2 == 0
        s.fill((93, 255, 122) if lit else (15, 42, 24), r)
        pygame.draw.rect(s, (93, 255, 122), r, 2)
        tx(s, 'RETURN TO GAME', r.centerx, r.centery+7, (2, 3, 10) if lit else (93, 255, 122), 20, 'center')


    # ------------------------------------------------ frame + events
    def frame(self, dt):
        active = not self.paused and self.st in ('play', 'warp')
        down = self.st == 'over' and self.lossK == 'bases'  # the engine winding down as the power fails
        lv = round(self.th*self.pwr) if self.fuel > 0 else 0
        self.audio.ambient(active or (down and lv > 0), 1 if self.st == 'warp' else (lv if down else (self.th if self.fuel > 0 else 0)))
        self.audio.siren(self.dmg > 50 and active)
        self.audio.title(self.st == 'title')
        self.audio.whoosh(active, *self.enemy_whoosh())
        self.audio.fuel_tone(self.fuel <= 25 and active)
        if self.ht:
            self.ht_draw(dt)
            return
        if not self.paused:
            self.cfx_update(dt)
        if active:
            self.update(dt)
        elif self.st == 'win':
            self.win_update(dt)
        elif self.st == 'title':
            self.title_update(dt)
        elif self.st == 'over':
            self.loss_update(dt)
        self.last_st = self.st
        self.render()

    def abort_game(self):
        """Abort: end the game at once and go back to the title screen (whose button is Exit again); the music starts
        as usual when you launch the next game."""
        self.audio.stop_music()
        self.audio.stop_effects()
        self.set_paused(False)
        self.mdown, self.tid = False, None
        self.EN, self.LS, self.EM, self.PT, self.BASE = [], [], [], [], None
        self.dmgAl = self.fuelAl = False
        self.msgT = self.sbT = self.rsh = self.flash = self.shake = 0
        self.lossK, self.pwr, self.wflash, self.DK = '', 1.0, 0.0, None
        self.st = 'title'

    def set_paused(self, p):
        self.paused = p

    def panel_click(self):
        mx, my = self.mx, self.my
        if 416 <= my <= 448:
            if 1206 <= mx <= 1326:
                if self.st not in ('win', 'over'):
                    self.set_paused(not self.paused)
            elif 1332 <= mx <= 1456:
                self.ht_show()
            elif 1462 <= mx <= 1574:
                if self.st in ('title', 'exit'):
                    raise SystemExit
                self.abort_game()
            return
        if 560 <= my <= 592:
            if self.st == 'title':
                if 1318 <= mx <= 1354:
                    self.skill = max(1, self.skill-1)
                elif 1426 <= mx <= 1462:
                    self.skill = min(10, self.skill+1)
            return
        if 456 <= my <= 482:
            for b in BTN:
                if b.x <= mx <= b.x+b.w:
                    if b.k == 'rev':
                        self.revY = not self.revY
                    else:
                        self.mode = b.k
                        self.mdown = False
            return
        x, y = math.floor((mx-1206)/46), math.floor((my-40)/46)
        if 0 <= x < 8 and 0 <= y < 8 and not self.paused and self.st == 'play' and not self.dk_lock() and (x != self.ps[0] or y != self.ps[1]):
            c = self.wc(x, y)
            if self.fuel >= c:
                self.fuel -= c
                self.st, self.wt, self.wd = 'warp', 8.0, [x, y]
                self.bgSw = False
                self.BASE, self.EN, self.EM, self.LS, self.tgt, self.DK = None, [], [], [], None, None
                self.audio.play('warp')
            else:
                self.msg, self.msgT = 'Not enough fuel to warp there ('+str(c)+'% needed).', 2.5

    def on_title_panel(self, x, y):
        return x >= VW and ((456 <= y <= 482) or (416 <= y <= 448 and x >= 1332) or (560 <= y <= 592 and 1318 <= x <= 1462))

    def mouse_down(self):
        mx, my = self.mx, self.my
        if self.ht:
            self.ht_down(mx, my)
            return
        if self.st == 'title':
            if self.on_title_panel(mx, my):
                self.panel_click()
            else:
                self.new_game()
            return
        if (self.st == 'over' and self.loss_ready()) or (self.st == 'win' and self.win_ready()):
            self.audio.stop_music()
            self.st = 'title'
            return
        if self.st in ('win', 'over') and mx < VW:
            return
        if mx >= VW:
            self.panel_click()
            return
        if not self.paused and self.st == 'play' and self.mode == 'mouse':
            self.mdown = True

    def touch_down(self, fid, x, y):
        self.mx, self.my = x, y
        if self.ht:
            self.ht_down(x, y)
            return
        if self.st == 'title':
            if x < VW:
                self.mode = 'touch'
            if self.on_title_panel(x, y):
                self.panel_click()
            else:
                self.new_game()
            return
        if (self.st == 'over' and self.loss_ready()) or (self.st == 'win' and self.win_ready()):
            self.audio.stop_music()
            self.st = 'title'
            return
        if self.st in ('win', 'over') and x < VW:
            return
        if x >= VW:
            self.panel_click()
            return
        if self.mode != 'touch' or self.st != 'play' or self.paused:
            return
        if 1085 <= x <= 1161 and 360 <= y <= 440:
            if not self.dk_lock():
                self.th = min(10, self.th+1)
            return
        if 1085 <= x <= 1161 and 450 <= y <= 530:
            if not self.dk_lock():
                self.th = max(0, self.th-1)
            return
        if self.tid is None:
            self.tid, self.tst = fid, [x, y]

    def touch_move(self, fid, x, y):
        if self.ht:
            self.ht_move(x, y)
            return
        if fid != self.tid:
            return
        f = lambda v: 0 if abs(v) < .08 else cl(v, -1, 1)
        self.TN = [f((x-self.tst[0])/110), f((y-self.tst[1])/110)]

    def touch_up(self, fid):
        if self.ht:
            self.ht_up()
            return
        if fid == self.tid:
            self.tid, self.TN = None, [0.0, 0.0]

    def key_down(self, e):
        if self.ht:
            return
        k = e.key
        names = {pygame.K_LEFT: 'left', pygame.K_RIGHT: 'right', pygame.K_UP: 'up', pygame.K_DOWN: 'down', pygame.K_SPACE: 'space'}
        if k in names:
            self.KD[names[k]] = True
        if self.st in ('win', 'over') and k in (pygame.K_w, pygame.K_s, pygame.K_p):
            pass  # the ship is no longer under your control
        elif k == pygame.K_w:
            if not self.dk_lock():
                self.th = min(10, self.th+1)
        elif k == pygame.K_s:
            if not self.dk_lock():
                self.th = max(0, self.th-1)
        elif k == pygame.K_p:
            self.set_paused(not self.paused)
        elif k == pygame.K_SPACE:
            if self.st == 'title':
                self.new_game()
            elif (self.st == 'over' and self.loss_ready()) or (self.st == 'win' and self.win_ready()):
                self.audio.stop_music()
                self.st = 'title'

    def key_up(self, e):
        names = {pygame.K_LEFT: 'left', pygame.K_RIGHT: 'right', pygame.K_UP: 'up', pygame.K_DOWN: 'down', pygame.K_SPACE: 'space'}
        if e.key in names:
            self.KD[names[e.key]] = False


def to_logical(fx, fy):
    ww, wh = pygame.display.get_window_size()
    k = min(ww/LW, wh/LH)
    ox, oy = (ww-LW*k)/2, (wh-LH*k)/2
    return (fx*ww-ox)/k, (fy*wh-oy)/k


def main():
    global FONT_PATH
    fullscreen = '--windowed' not in sys.argv  # fullscreen unless asked for a window (--fullscreen still accepted)
    pygame.mixer.pre_init(SR, -16, 2, 1024)
    pygame.init()
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(SR, -16, 2, 1024)
    except pygame.error as ex:  # play on without sound, but say why (in the terminal)
        print('raiderz: no sound device:', ex, file=sys.stderr)
    for name in ('couriernew', 'liberationmono', 'dejavusansmono', 'freemono'):
        FONT_PATH = pygame.font.match_font(name, bold=True)
        if FONT_PATH:
            break
    flags = pygame.SCALED | pygame.RESIZABLE | (pygame.FULLSCREEN if fullscreen else 0)
    try:
        screen = pygame.display.set_mode((LW, LH), flags, vsync=1)
    except pygame.error:
        screen = pygame.display.set_mode((LW, LH), flags)
    pygame.display.set_caption('Raiderz')
    pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_CROSSHAIR)
    audio = Audio()
    game = Game(screen, audio)
    pygame.joystick.init()
    clock = pygame.time.Clock()
    last = time.perf_counter()
    try:
        while True:
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    raise SystemExit
                elif e.type == pygame.MOUSEMOTION and not getattr(e, 'touch', False):
                    game.mx, game.my = e.pos
                    if game.ht:
                        game.ht_move(*e.pos)
                elif e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 2, 3) and not getattr(e, 'touch', False):
                    game.mx, game.my = e.pos
                    game.mouse_down()
                elif e.type == pygame.MOUSEBUTTONUP and not getattr(e, 'touch', False):
                    game.mdown = False
                    game.ht_up()
                elif e.type == pygame.FINGERDOWN:
                    game.touch_down(e.finger_id, *to_logical(e.x, e.y))
                elif e.type == pygame.FINGERMOTION:
                    game.touch_move(e.finger_id, *to_logical(e.x, e.y))
                elif e.type == pygame.FINGERUP:
                    game.touch_up(e.finger_id)
                elif e.type == pygame.KEYDOWN:
                    if e.key == pygame.K_F11:
                        pygame.display.toggle_fullscreen()
                    elif e.key == pygame.K_ESCAPE and game.ht:
                        game.ht_hide()
                    elif e.key == pygame.K_ESCAPE and screen.get_flags() & pygame.FULLSCREEN:
                        pygame.display.toggle_fullscreen()
                    else:
                        game.key_down(e)
                elif e.type == pygame.KEYUP:
                    game.key_up(e)
                elif e.type == pygame.WINDOWFOCUSLOST:
                    game.KD.clear()
                    game.mdown = False
                elif e.type == pygame.JOYDEVICEADDED:
                    j = pygame.joystick.Joystick(e.device_index)
                    game.joys[j.get_instance_id()] = j
                elif e.type == pygame.JOYDEVICEREMOVED:
                    game.joys.pop(e.instance_id, None)
            t = time.perf_counter()
            dt = min(.05, t-last)
            last = t
            game.frame(dt)
            pygame.display.flip()
            clock.tick(120)
    except SystemExit:
        pass
    finally:
        speech_cancel()
        pygame.quit()


if __name__ == '__main__':
    main()
