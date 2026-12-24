"""院外：收过秋的地、土路、一圈杨树林、远处几座平顶房，都淡在雾气里；墙根长些杂草。"""
import math

import numpy as np

from core.plants import add_limb, blade, orient, unit, wander
from core.shapes import Merge, rbox
from core.util import collection, fbm, grid_faces, mesh, noise, obj
from materials import lib


def poplar(i, rng, leaves=11000):
    """杨树：又高又直，枝子往上收"""
    w, l = Merge(), Merge()
    H = rng.uniform(13, 18)
    path, _ = wander(rng, (0, 0, -.2), (0, 0, 1), H, 24, .02, .03)
    add_limb(w, path, .19, .025, 9)
    t = np.linspace(0, 1, 25)
    pts = []
    for k in range(64):
        u = rng.uniform(.20, .97)
        p = np.array([np.interp(u, t, path[:, c]) for c in range(3)])
        a = k * 2.4
        L = 2.6 * (1 - u) ** .6 * rng.uniform(.7, 1.15) + .5
        b, _ = wander(rng, p, unit([math.cos(a) * .75, math.sin(a) * .75, .95]), L, 8, .08, .05)
        add_limb(w, b, .035 * (1 - u * .6), .006, 4)
        pts.append(b[2:])
    pts = np.concatenate(pts)
    c = pts[rng.integers(len(pts), size=leaves)] + rng.normal(0, .30, (leaves, 3))
    s = rng.uniform(.075, .135, leaves)[:, None]
    d = rng.normal(0, 1, (leaves, 3)) + [0, 0, -.5]
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    e = np.cross(d, rng.normal(0, 1, (leaves, 3)))
    e /= np.linalg.norm(e, axis=1, keepdims=True)
    V = np.stack([c - d * s, c + e * s * .85 - d * s * .15, c + d * s * 1.1, c - e * s * .85 - d * s * .15], 1).reshape(-1, 3)
    F = np.arange(leaves * 4).reshape(-1, 4)
    tag = np.repeat(rng.random(leaves), 4)
    return w.mesh(f'杨树干{i}'), mesh(f'杨树叶{i}', V, F, smooth_shade=False, attrs={'tag': tag})


def weeds(col, rng):
    """墙根和路边的野草"""
    from buildings.earth_walls import tuft
    g1, g2 = lib.grass('野草', lib.lin(96, 116, 50), lib.lin(142, 142, 70)), lib.grass('枯草', lib.lin(168, 146, 92), lib.lin(196, 172, 116))
    ms = []
    for i in range(10):
        me = tuft(rng, rng.integers(30, 70), rng.uniform(.14, .34), False).mesh(f'野草{i}')
        me.materials.append(g1 if i % 3 else g2)
        ms.append(me)
    for _ in range(1500):
        if rng.random() < .55:                                               # 贴着院墙外边
            k = rng.integers(4)
            u, o = rng.uniform(-9.6, 9.6), abs(rng.normal(0, .5)) + .12
            x, y = [(-7.55 - o, u), (7.55 + o, u), (u * .8, -9.05 - o), (u * .8, 9.05 + o)][k]
            if k == 0 and -8.0 < y < -5.1 or noise(np.array([[x, y, 0]]), .55, 6)[0] < rng.uniform(-.2, .5):
                continue
        else:
            a, r = rng.uniform(0, 6.28), rng.uniform(13, 34)
            x, y = r * math.cos(a), r * math.sin(a)
            if abs(x + 11.2) < 2.4 or noise(np.array([[x, y, 0]]), .2, 3)[0] < 0:
                continue
        s = rng.uniform(.7, 1.5)
        obj('野草', ms[rng.integers(10)], None, col, (x, y, -.01), (0, 0, rng.uniform(0, 6.28)), (s, s, s))
    for _ in range(130):                                                    # 院里墙根零星几棵
        k = rng.integers(3)
        o = abs(rng.normal(0, .05)) + .08
        x, y = [(-7.05 + o, rng.uniform(-5.3, -3.3)), (rng.uniform(-6.5, 5), -8.55 + o), (7.05 - o, rng.uniform(-3.2, 3.6))][k]
        s = rng.uniform(.35, .85)
        obj('野草', ms[rng.integers(10)], None, col, (x, y, 0), (0, 0, rng.uniform(0, 6.28)), (s, s, s))


def houses(col, rng):
    """村里别人家的平顶房和院墙，只看个轮廓"""
    br, ea, rf = lib.far_plain('远处的砖', lib.lin(166, 124, 104)), lib.far_plain('远处的土墙', lib.lin(168, 136, 96)), lib.far_plain('远处的屋顶', lib.lin(128, 118, 104))
    dk = lib.far_plain('远处的窗', lib.lin(52, 46, 42))
    for x, y, w, a in ((-30, 14, 13, .06), (-31, -9, 12, -.05), (-14, 34, 14, .02), (9, 33, 13, -.04), (32, 20, 13, .08), (31, -6, 12, 0), (-52, 3, 14, .1), (50, 34, 12, -.1), (-6, -40, 14, 0), (20, -44, 13, .03)):
        h = rng.uniform(3.4, 4.0)
        q = rbox('远处的房', (w, 5.2, h), br, col, None, (x, y, h / 2), (0, 0, a), res=1.2, r=.03, rough=.01)
        rbox('远处房顶', (w + .4, 5.6, .16), rf, col, None, (x, y, h + .05), (0, 0, a), res=1.2, r=.03, rough=.01)
        for k in (-.33, .0, .3):
            rbox('远处的窗', (1.1, .1, 1.2 if k else 2.0), dk, col, None, (x + k * w, y - 2.6, 1.75 if k else 1.2), (0, 0, a), res=.6, r=.01, rough=0)
        for dx, dy, ww, dd in ((0, -11, w, .4), (-w / 2, -6.5, .4, 9), (w / 2, -6.5, .4, 9)):
            rbox('远处院墙', (ww, dd, 2.0), ea, col, None, (x + dx, y + dy, 1), (0, 0, a), res=.8, r=.08, rough=.03, big=.05)


def build():
    col = collection('院外')
    rng = np.random.default_rng(90)
    n = 260                                                                # 大地
    g = np.sign(np.linspace(-1, 1, n)) * np.abs(np.linspace(-1, 1, n)) ** 2.2 * 420
    g = np.unique(np.r_[g, [s * v for v in (7.2, 7.35, 7.5, 7.8, 8.65, 8.8, 8.95, 9.3) for s in (-1, 1)]])      # 院墙一圈加密，和院里的地接严
    n = len(g)
    X, Y = np.meshgrid(g, g, indexing='ij')
    k = np.clip(np.maximum(np.abs(X) - 7.2, np.abs(Y) - 8.65) / .15, 0, 1)
    Z = -.10 + .10 * k + .25 * k * fbm(np.stack([X, Y, X * 0], -1), .05, 4, 3) * np.clip((np.hypot(X, Y) - 15) / 20, 0, 1)
    obj('大地', mesh('大地', np.stack([X, Y, Z], -1), grid_faces(n, n)), lib.field(), col)
    ps = [poplar(i, rng) for i in range(6)]
    wd = lib.far_plain('杨树皮', lib.lin(150, 144, 128))
    lf = lib.far_leaf('杨树叶', lib.lin(92, 116, 48), lib.lin(166, 156, 66))
    cnt = 0
    for r0, m in ((44, 110), (60, 170), (84, 230), (116, 260)):
        for i in range(m):
            a = 2 * math.pi * (i + rng.uniform(-.4, .4)) / m
            r = r0 * rng.uniform(.88, 1.12)
            x, y = r * math.cos(a), r * math.sin(a)
            if r0 < 80 and noise(np.array([[x * .03, y * .03, r0]]), 1, 7)[0] < -.25:
                continue                                                   # 成片的，中间留豁口
            k = rng.integers(6)
            s, z = rng.uniform(.75, 1.15), rng.uniform(0, 6.28)
            obj('杨树干', ps[k][0], wd, col, (x, y, 0), (0, 0, z), (s, s, s))
            obj('杨树叶', ps[k][1], lf, col, (x, y, 0), (0, 0, z), (s, s, s))
            cnt += 1
    print('杨树', cnt)
    houses(col, rng)
    weeds(col, rng)
