"""菜地：竹竿搭的人字架，北畦丝瓜、南畦豆角。"""
import math

import numpy as np

from core.plants import add_limb, blade, flower, orient, palmate, place, unit
from core.shapes import Merge, frame, lathe, tube
from core.util import LAYOUT, collection, grid_faces, mesh, noise, obj, smooth
from materials import lib

G = LAYOUT['GARDEN']
RIDGES = (5.52, 6.58)                      # 两条垄的 x
APEX, TOP = 6.05, 1.95                     # 竹竿交叉的地方


def poles(col, bed, rng):
    """每 0.5 m 一对斜靠成人字，顶上一根横竿；返回每根竿 (脚, 头)"""
    bam = lib.wood('竹竿', lib.lin(176, 148, 92), lib.lin(112, 86, 50), .8, .5, gloss=.1)
    y0, y1 = -bed['z1'] + .15, -bed['z0'] - .15
    n = int(round((y1 - y0) / .5)) + 1
    out = []

    def cane(a, b, r):
        a, b = np.array(a, float), np.array(b, float)
        L = np.linalg.norm(b - a)
        t = np.linspace(0, 1, int(L / .02))
        node = np.exp(-(((t * L / .24 + a[1] * 7) % 1 - .5) / .035) ** 2)
        P, F, U = tube(a + np.outer(t, b - a) + np.outer(np.sin(t * np.pi), rng.normal(0, .012, 3)), r * (1 - .35 * t) + .0022 * node, 10)
        obj('竹竿', mesh('竹竿', P, F, U), bam, col)
    for i in range(n):
        y = y0 + i * (y1 - y0) / (n - 1)
        for s, x in enumerate(RIDGES):
            foot = np.array([x + rng.normal(0, .02), y + rng.normal(0, .03) + s * .03, .02])
            d = np.array([APEX - x, 0, TOP - .02])
            head = foot + d * rng.uniform(1.08, 1.2)
            cane(foot, head, .0125)
            out.append((foot, head))
    cane((APEX, y0 - .15, TOP + .02), (APEX + .02, y1 + .15, TOP + .03), .0135)
    str_ = lib.plain('绑绳', lib.lin(150, 118, 76))
    for i in range(n):
        y = y0 + i * (y1 - y0) / (n - 1)
        t = np.linspace(0, 2 * np.pi * 3, 40)
        P, F, U = tube(np.stack([APEX + .025 * np.cos(t), y + .012 + .02 * np.sin(t * .5), TOP + .015 + .028 * np.sin(t)], -1), .0022, 5)
        obj('绑绳', mesh('绑绳', P, F), str_, col)
    return out, (y0, y1)


def vines(g, rng, canes, y01, r=.0035):
    """藤子绕着竹竿往上爬，爬到顶再顺着横竿走；返回叶子能长的点 (位置, 朝外的方向)"""
    pts = []
    for foot, head in canes:
        for k in range(2):
            t = np.linspace(0, rng.uniform(.82, 1.02), 90)
            a = t * 24 + rng.uniform(0, 6.28)
            rad = .022 + .018 * np.abs(np.sin(t * 9 + k))
            p = foot + np.outer(t, head - foot) + np.stack([rad * np.cos(a), rad * np.sin(a) * 1.5, .0 * a], -1)
            add_limb(g, p, r, r * .55, 6)
            out = 1 if foot[0] > APEX else -1
            pts += [(q, out, tt) for q, tt in zip(p[6::3], t[6::3])]
    for k in range(5):
        y = np.linspace(*y01, 160)
        p = np.stack([APEX + .05 * np.sin(y * 5 + k * 2), y, TOP + .03 + .045 * np.sin(y * 7 + k * 1.7)], -1)
        add_limb(g, p, r * .8, r * .5, 6)
        pts += [(q, rng.choice([-1, 1]), 1.0) for q in p[::3]]
    return pts


def loofah(col, rng, pts):
    leaf = lib.leaf('丝瓜叶', lib.lin(58, 88, 34), lib.lin(112, 130, 48), gloss=.25, rough=.65, tag='vein')
    dry = lib.leaf('丝瓜黄叶', lib.lin(150, 134, 58), lib.lin(134, 104, 56), gloss=.2, rough=.7, tag='vein')
    ms = []
    for i in range(9):
        g = Merge()
        P, F, U, v = palmate(.115, 5 if i % 3 else 7, .5, i, rng.uniform(.1, .35), rng.uniform(.2, .55))
        g.add(P, F, U, vein=v)
        t = np.linspace(0, 1, 7)
        S, F, U = tube(np.stack([t * 0, -.10 * (1 - t), -.03 * (1 - t) ** 2], -1), .0022, 5)
        g.add(S, F, vein=.8)
        ms.append(g.mesh(f'丝瓜叶{i}'))
    n = 0
    for p, out, t in pts:
        k = .50 if t < .25 else .9
        if rng.random() > k:
            continue
        d = unit([out * rng.uniform(.4, 1), rng.normal(0, .8), rng.uniform(-.75, .1)])
        M = orient(d, unit([out * .9, rng.normal(0, .3), rng.uniform(.4, 1.1)]), rng.normal(0, .25))
        s = rng.uniform(.65, 1.3)
        place('丝瓜叶', ms[rng.integers(9)], col, p + d * .10 * s, M, s, dry if rng.random() < (.16 if t < .4 else .04) else leaf).name = '丝瓜叶'
        n += 1
    print('丝瓜叶', n)
    # 黄花
    yl = lib.petal('丝瓜花', lib.lin(236, 190, 40), lib.lin(246, 212, 70), lib.lin(206, 160, 30))
    fm = [flower(rng, [(5, .042, .021, .22)], .5, .06).mesh(f'丝瓜花{i}') for i in range(3)]
    for m in fm:
        m.materials.append(yl)
    hi = [q for q in pts if q[2] > .45]
    for i in rng.choice(len(hi), 30, replace=False):
        p, out, t = hi[i]
        n_ = unit([out, rng.normal(0, .4), rng.uniform(.1, .7)])
        M = orient(np.cross(n_, [0, 1, 0]), n_)
        place('丝瓜花', fm[rng.integers(3)], col, p + n_ * .13 + [0, 0, rng.uniform(-.03, .07)], M, rng.uniform(.8, 1.15))
    # 丝瓜：30~45 cm，有棱，垂着
    m = lib.M('丝瓜皮')
    q = m.jitter(m.obj(), 5)
    c = m.mix(m.step(m.noise(m.map(q, (60, 60, 4)), 1.0, 4), .4, .65), lib.lin(92, 122, 50), lib.lin(136, 158, 78))
    c = m.mix(m.math('MULTIPLY', m.attr('tag'), .8), c, lib.lin(52, 80, 32))
    skin = m.done(m.bsdf(c, .5, m.bump(m.noise(q, 90, 5), .001), **{'Specular_IOR_Level': .35}))
    under = [q for q in pts if .42 < q[2] < 1.01]
    done = []
    for i in rng.permutation(len(under)):
        p, out, t = under[i]
        if any(np.linalg.norm(p - e) < .28 for e in done):
            continue
        done.append(p)
        L = rng.uniform(.30, .45)
        P, F, U, A, Z = lathe([(0, 0), (.008, -.002), (.012, -.03), (.019, -.10), (.024, -L * .55), (.027, -L * .82), (.021, -L * .96), (.009, -L), (0, -L)], 90, 50, .0015, i, fine=.0003)
        rib = np.abs(np.cos(A * 5))
        P[..., :2] *= (1 + .07 * rib)[..., None]
        bend = .05 * rng.normal(0, 1)
        P[..., 0] += bend * (Z / L) ** 2
        o = place('丝瓜', mesh('丝瓜', P, F, U, attrs={'tag': rib ** 6}), col, p + [-out * .04, 0, -.10], orient([0, 1, 0]), 1, skin)
        o.rotation_euler[2] = rng.uniform(0, 6.28)
        S, F, U = tube([p, p + [-out * .025, 0, -.02], p + [-out * .04, 0, -.10]], .0028, 6)
        obj('瓜柄', mesh('瓜柄', S, F), leaf, col)
        if len(done) == 17:
            break
    tendrils(col, rng, hi, leaf, 46)


def tendrils(col, rng, pts, mat, n):
    g = Merge()
    for i in rng.choice(len(pts), n, replace=False):
        p, out, t = pts[i]
        s = np.linspace(0, 1, 60)
        a = s ** 2 * 34
        r = .010 * s ** .5 * (1 - .5 * s)
        d = unit([out, rng.normal(0, .8), rng.uniform(-.2, .8)])
        path = p + np.outer(s * rng.uniform(.08, .17), d) + np.stack([r * np.cos(a), r * np.sin(a), 0 * a], -1)
        P, F, U = tube(path, .0009, 4, False)
        g.add(P, F, vein=.6)
    obj('卷须', g.mesh('卷须'), mat, col)


def beans(col, rng, pts):
    leaf = lib.leaf('豆角叶', lib.lin(60, 92, 36), lib.lin(108, 134, 52), gloss=.3, rough=.55, tag=True)
    ms = []
    for i in range(8):                                                     # 三出复叶
        g = Merge()
        for a, L in ((0, .105), (1.45, .09), (-1.45, .09)):
            P, F, U = blade(L * rng.uniform(.9, 1.1), L * .33, .30, .9, .45, .25, rng.uniform(.15, .45), .02, seed=i * 5, nu=7, nv=12)
            c, s = math.cos(a), math.sin(a)
            R = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
            g.add(P + [0, .012, 0], F, U, tag=rng.random() * .15, M=(R, (0, .02 if a == 0 else 0, 0)))
        S, F, U = tube([(0, -.075, -.02), (0, -.03, -.004), (0, .03, 0)], .0014, 5)
        g.add(S, F)
        ms.append(g.mesh(f'豆角叶{i}'))
    n = 0
    for p, out, t in pts:
        for _ in range(2):
            if rng.random() > .72:
                continue
            d = unit([out * rng.uniform(.3, 1), rng.normal(0, .9), rng.uniform(-.6, .3)])
            M = orient(d, unit([out * .8, rng.normal(0, .4), rng.uniform(.4, 1.2)]), rng.normal(0, .3))
            s = rng.uniform(.7, 1.2)
            place('豆角叶', ms[rng.integers(8)], col, p + d * .075 * s, M, s, leaf)
            n += 1
    print('豆角叶', n)
    m = lib.M('豆角皮')
    q = m.jitter(m.obj(), 5)
    c = m.mix(m.rand(), lib.lin(126, 150, 74), lib.lin(164, 176, 108))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 30, 4), .55, .7), .4), c, lib.lin(140, 96, 92))
    pod = m.done(m.bsdf(c, .45, None, **{'Specular_IOR_Level': .4}))
    pm = []
    for i in range(7):
        L = rng.uniform(.30, .48)
        t = np.linspace(0, 1, 70)
        r = .0042 * (1 + .16 * np.cos(t * L / .018 * 2 * np.pi)) * np.minimum(np.minimum(t / .03, 1), np.minimum((1 - t) / .06, 1)) ** .6 + .0005
        pm.append(mesh(f'豆角{i}', *tube(np.stack([.03 * np.sin(t * 2.2 + i), .012 * np.sin(t * 5 + i), -L * t], -1), r, 9)))
    hi = [q for q in pts if .4 < q[2]]
    for i in rng.choice(len(hi), 34, replace=False):
        p, out, t = hi[i]
        for k in range(rng.integers(2, 5)):                                 # 一嘟噜两三根
            o = place('豆角', pm[rng.integers(7)], col, p + [out * .03, rng.normal(0, .008), -.03], orient([rng.normal(0, .06), 1, rng.normal(0, .06)]), rng.uniform(.8, 1.1), pod)
            o.rotation_euler[2] = rng.uniform(0, 6.28)
    fm = flower(rng, [(3, .016, .010, .5), (2, .010, .006, 1.0)], .4).mesh('豆角花')
    fm.materials.append(lib.petal('豆角花', lib.lin(196, 164, 206), lib.lin(226, 210, 228)))
    for i in rng.choice(len(hi), 24, replace=False):
        p, out, t = hi[i]
        place('豆角花', fm, col, p + [out * .09, 0, .03], orient([0, 1, .3], (out, 0, .4)), 1)


def build():
    col = collection('菜地')
    rng = np.random.default_rng(23)
    stem = lib.plain('藤子', lib.lin(112, 122, 62), .7)
    for bed, fn in zip(G['beds'], (loofah, beans)):
        canes, y01 = poles(col, bed, rng)
        g = Merge()
        pts = vines(g, rng, canes, y01)
        obj(bed['crop'] + '藤', g.mesh('藤'), stem, col)
        fn(col, rng, pts)
