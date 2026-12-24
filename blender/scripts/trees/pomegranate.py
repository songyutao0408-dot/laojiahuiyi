"""石榴树：从根上分出三根拧着的枝干，小叶子狭长发亮，挂着 28 个红石榴，4 个咧开了口。"""
import math

import numpy as np

from core.plants import add_limb, blade, orient, place, unit, wander
from core.shapes import Merge, lathe, tube
from core.util import LAYOUT, collection, fbm, grid_faces, mesh, noise, obj, sample, smooth, yard
from materials import lib


def fruit(i, r, split, rng):
    """石榴：圆鼓鼓带棱，顶上一圈花萼。果子挂着，花萼朝下 → 局部 +z 是花萼那头"""
    prof = [(0, -r * .97), (r * .5, -r * .86), (r * .93, -r * .35), (r, r * .1), (r * .82, r * .58), (r * .45, r * .88), (r * .26, r * .99), (r * .24, r * 1.10), (r * .36, r * 1.32), (r * .32, r * 1.33), (r * .18, r * 1.08), (0, r * 1.0)]
    P, F, U, A, Z = lathe(prof, 90, 90, r * .02, i, fine=r * .008)
    R = np.hypot(P[..., 0], P[..., 1])
    rib = 1 + .035 * np.cos(A * 6 + i) * smooth(-r, 0, Z) * (Z < r)
    crown = Z > r * 1.12                                                        # 花萼裂成六瓣
    rib = rib * np.where(crown, 1 + .35 * (np.abs(np.cos(A * 3)) - .5), 1)
    P[..., 0] *= rib
    P[..., 1] *= rib
    P[..., 2] = np.where(crown, r * 1.12 + (Z - r * 1.12) * (.25 + 1.1 * np.abs(np.cos(A * 3))), Z)
    op = np.zeros_like(Z)
    seeds = []
    if split:                                                                  # 咧开：从花萼往下裂一道口子
        da = (A - math.pi + math.pi) % (2 * math.pi) - math.pi
        w = .62 * np.sin(np.clip((r * .92 - Z) / (r * 1.45), 0, 1) * math.pi) ** .8
        k = smooth(1.08, .86, np.abs(da) / np.maximum(w + .06 * noise(P, 60, 3), .02)) * (w > .03)
        P = P * (1 - .26 * k)[..., None]
        op = smooth(.05, .3, k)
        for _ in range(95):
            z = rng.uniform(-r * .42, r * .78)
            ww = .62 * math.sin(np.clip((r * .92 - z) / (r * 1.45), 0, 1) * math.pi) ** .8
            a = rng.uniform(-ww, ww) * .82
            q = math.sqrt(max(r * r - z * z, 0)) * rng.uniform(.74, .84)
            seeds.append((q * math.cos(a), q * math.sin(a), z))
    return mesh(f'石榴{i}', P, F, U, attrs={'open': op}), seeds


def sprig(i, rng, n=15):
    """一小枝叶子：对生、狭长"""
    g, w = Merge(), Merge()
    L = rng.uniform(.13, .22)
    t = np.linspace(0, 1, 12)
    path = np.stack([.02 * np.sin(t * 3 + i), L * t, .015 * np.sin(t * 4 + i) - .03 * t ** 2], -1)
    add_limb(w, path, .0022, .0008, 5)
    for k in range(n):
        u = (k // 2 * 2 + 1) / (n + 1)
        a = (k // 2) * 1.3 + (k % 2) * math.pi + rng.normal(0, .2)
        p = np.array([np.interp(u, t, path[:, c]) for c in range(3)])
        d = unit([math.cos(a) * .85, .65, math.sin(a) * .5 + .15])
        P, F, U = blade(rng.uniform(.042, .068), rng.uniform(.0075, .011), .5, .75, .75, .5, rng.uniform(-.1, .35), .01, seed=k + i * 20, nu=5, nv=9)
        g.add(P, F, U, tag=rng.random() * .5, M=(orient(d, (0, 0, 1), rng.normal(0, .4)), p))
    return g.mesh(f'石榴叶{i}'), w.mesh(f'石榴梢{i}')


def build():
    T = LAYOUT['TREES'][2]
    col = collection('石榴树')
    rng = np.random.default_rng(16)
    root = np.array(yard(T['x'], 0, T['z']))
    bk = lib.bark('石榴树皮', (.80, .72, .62, 1))
    H, C = T['height'], T['crown']
    g, tips, bear = Merge(), [], []
    for k in range(3):
        a = 2 * math.pi * k / 3 + .5
        base = np.array([.07 * math.cos(a), .07 * math.sin(a), -.05])
        path, d = wander(rng, base, [math.cos(a) * .42, math.sin(a) * .42, 1], 1.35, 16, .19, .06)
        path = np.repeat(path, 1, 0)
        s = np.linspace(0, len(path) - 1, 120)
        path = np.stack([np.interp(s, range(len(path)), path[:, c]) for c in range(3)], -1)
        kern = np.hanning(17) / np.hanning(17).sum()
        path = np.stack([np.convolve(np.pad(path[:, c], 8, 'edge'), kern, 'valid') for c in range(3)], -1)
        r = np.linspace(.062, .036, 120) + .03 * np.exp(-np.linspace(0, 1.35, 120) / .1)
        P, F, U = tube(path, r, 40, False)
        P = P.reshape(41, 120, 3)
        A = np.linspace(0, 2 * np.pi, 41)[:, None]
        tw = 1 + .16 * np.sin(A * 3 + np.linspace(0, 7, 120)[None]) + .10 * fbm(np.stack([np.cos(A) + 0 * P[..., 0], np.sin(A) + 0 * P[..., 0], P[..., 2] * 3], -1), 2, 4, k)
        P = path[None] + (P - path[None]) * tw[..., None]                      # 拧着长的筋
        g.add(P, F, U)
        for j in range(6):
            q = path[int(rng.uniform(.45, 1) * 119)] if j else path[-1]
            b = a + rng.normal(0, .9)
            dd = unit([math.cos(b) * .8, math.sin(b) * .8, rng.uniform(.5, 1.4)])
            p2, d2 = wander(rng, q, dd, rng.uniform(.7, 1.1), 12, .13, .02)
            add_limb(g, p2, .024, .009, 9)
            for m in range(7):
                q3 = p2[rng.integers(3, 13)]
                d3 = unit(d2 * .5 + rng.normal(0, .8, 3) + [0, 0, .25])
                p3, _ = wander(rng, q3, d3, rng.uniform(.3, .6), 8, .16, -.02)
                add_limb(g, p3, .0085, .003, 6)
                tips += [(p3[i], unit(p3[i] - p3[i - 1])) for i in (3, 5, 7, 8)]
                bear.append(p3[-2])
    pts = np.concatenate(g.V)
    # 收进目标的树高和冠幅
    zc = np.percentile(pts[:, 2], 99.7)
    rc = np.percentile(np.hypot(pts[:, 0], pts[:, 1]), 98.5)
    fz, fr = (H - .15) / zc, (C - .15) / rc
    S = lambda p: np.asarray(p) * np.stack([1 + (fr - 1) * smooth(.3, 1.4, np.asarray(p)[..., 2]), 1 + (fr - 1) * smooth(.3, 1.4, np.asarray(p)[..., 2]), np.full(np.shape(p)[:-1], fz)], -1)
    g.V = [S(v) for v in g.V]
    obj('石榴枝干', g.mesh('石榴枝干'), bk, col, tuple(root))
    leaf = lib.leaf('石榴叶', lib.lin(52, 82, 30), lib.lin(104, 124, 42), gloss=.6, rough=.3, tag=True)
    twig = lib.plain('石榴梢', lib.lin(124, 84, 58))
    ss = [sprig(i, rng) for i in range(10)]
    for p, d in tips:
        for _ in range(3):
            M = orient(unit(d + rng.normal(0, .75, 3)), unit(rng.normal(0, .4, 3) + [0, 0, 1]))
            q = root + S(p[None])[0] + rng.normal(0, .045, 3)
            k, s = rng.integers(10), rng.uniform(.8, 1.2)
            place('石榴叶', ss[k][0], col, q, M, s, leaf)
            place('石榴梢', ss[k][1], col, q, M, s, twig)
    skin = lib.pomegranate_skin()
    aril = lib.M('石榴籽')
    aril = aril.done(aril.bsdf(lib.lin(178, 22, 30), .12, None, **{'Subsurface_Weight': .5, 'Subsurface_Radius': (.01, .002, .002), 'Specular_IOR_Level': .6, 'Coat_Weight': .5}))
    from core.util import rounded_box
    V, F, U = rounded_box((.0075, .0075, .010), .0025, r=.0035, rough=0)
    am = mesh('籽', V, F)
    am.materials.append(aril)
    fr_ = [fruit(i, .038, i >= 5, rng) for i in range(9)]
    order = rng.permutation(len(bear))
    pick, n = [], 0
    for i in order:
        p = S(bear[i][None])[0]
        if p[2] < .95 or any(np.linalg.norm(p - q) < .2 for q in pick):
            continue
        pick.append(p)
        big = n in (2, 9, 15, 22)
        me, seeds = fr_[5 + (n % 4)] if big else fr_[n % 5]
        me.materials.clear()
        me.materials.append(skin)
        s = rng.uniform(.9, 1.22)
        # 花萼朝下、偏一点；咧口的朝南
        d = unit([rng.normal(0, .3), rng.normal(0, .25) - (.35 if big else 0), -1])
        M = orient(d, (0, -1, .2))
        M = np.stack([M[:, 2], M[:, 0], M[:, 1]], 1) if big else np.stack([M[:, 0], M[:, 2] * -1, M[:, 1]], 1)
        c = root + p + d * .038 * s + [0, 0, -.045]
        place('石榴', me, col, c, M, s)
        for q in (seeds if big else []):
            place('石榴籽', am, col, c + M @ (np.array(q) * s), orient(rng.normal(0, 1, 3)), s * rng.uniform(.85, 1.15))
        P, F2, U2 = tube([root + p + [0, 0, .01], root + p + [0, 0, -.02], c - d * .036 * s], .0028, 6)
        obj('果柄', mesh('果柄', P, F2), twig, col)
        n += 1
        if n == 28:
            break
