"""影背墙和茅厕之间：一片洋姜、几块老青石板；东北屋窗下一丛指甲桃。"""
import math

import numpy as np

from core.plants import add_limb, blade, flower, orient, place, unit, wander
from core.shapes import Merge, lathe, rbox
from core.util import LAYOUT, collection, mesh, noise, obj, smooth, yard
from materials import lib


def slabs():
    B = LAYOUT['BACK_YARD']
    col = collection('青石板')
    st, q = lib.bluestone('院里青石板'), B['slabSize']
    for i, s in enumerate(B['slabs']):
        x, y, _ = yard(s['x'], 0, s['z'])
        rbox('青石板', (q['l'], q['w'], q['t']), st, col, None, (x, y, s['y'] + q['t'] / 2 - .015 + (.01 if s['y'] else 0)),
             (.006 * math.sin(i * 3), .008 * math.cos(i * 2), math.radians(s['rot'])), res=.013, r=.010, seed=i + 60, rough=.005, chips=26, chip_size=.055, big=.010)


def sun_flower(rng):
    """洋姜花：十来片黄瓣，中间一个小花盘"""
    g = Merge()
    n = rng.integers(11, 15)
    for i in range(n):
        a = 2 * math.pi * i / n + rng.normal(0, .06)
        P, F, U = blade(rng.uniform(.030, .040), .0065, .5, .8, .7, .3, rng.uniform(-.05, .35), .0, seed=i, nu=5, nv=8)
        d = [math.cos(a), math.sin(a), rng.uniform(-.05, .3)]
        g.add(P, F, U, tag=rng.random() * .3, M=(orient(d), (.009 * math.cos(a), .009 * math.sin(a), 0)))
    P, F, U, A, Z = lathe([(0, .009), (.006, .009), (.011, .005), (.012, -.001), (.010, -.008), (.004, -.014), (0, -.015)], 40, 40, .001, 2, fine=.0012)
    c = Merge()
    c.add(P, F, U)
    return g.mesh('洋姜花瓣'), c.mesh('洋姜花盘')


def artichoke_plant(i, rng):
    """一棵洋姜：2 米来高的粗杆，叶子卵形粗糙，梢头分几个杈开花"""
    st, lv = Merge(), Merge()
    H = rng.uniform(1.75, 2.35)
    path, d = wander(rng, (0, 0, -.03), (rng.normal(0, .05), rng.normal(0, .05), 1), H, 26, .025, .02)
    add_limb(st, path, .0125, .005, 9)
    heads = [(path[-1], d)]
    t = np.linspace(0, 1, len(path))
    at = lambda u: np.array([np.interp(u, t, path[:, c]) for c in range(3)])

    def leaf(p, a, L, dz):
        dd = unit([math.cos(a), math.sin(a), dz])
        P, F, U = blade(L, L * .27, .32, 1.0, .5, .3, rng.uniform(.25, .75), .025, 14, .10, rng.integers(99), 7, 16)
        n = np.linspace(0, 1, 5)
        lv.add(P + [0, L * .16, 0], F, U, tag=rng.random() * .4, M=(orient(dd, (0, 0, 1), rng.normal(0, .3)), p))
        add_limb(st, np.array([p, p + dd * L * .17]), .0028, .0018, 5)
    k = 0
    u = .16
    while u < .98:
        a = k * 1.57 + rng.normal(0, .25)
        L = np.interp(u, [.1, .35, .8, 1], [.13, .235, .17, .09]) * rng.uniform(.85, 1.15)
        if u > .22 or rng.random() < .5:
            leaf(at(u), a, L, rng.uniform(-.1, .5))
            if u < .72:
                leaf(at(u), a + math.pi, L * rng.uniform(.85, 1.1), rng.uniform(-.1, .5))
        k += 1
        u += .036
    for j in range(rng.integers(4, 8)):
        v = rng.uniform(.68, .97)
        a = rng.uniform(0, 6.28)
        p2, d2 = wander(rng, at(v), unit([math.cos(a) * .6, math.sin(a) * .6, 1]), rng.uniform(.18, .5), 9, .05, .03)
        add_limb(st, p2, .0045, .0024, 6)
        heads.append((p2[-1], d2))
        for q in (3, 6):
            leaf(p2[q], a + rng.normal(0, 1.2), rng.uniform(.06, .10), .5)
    return st.mesh(f'洋姜杆{i}'), lv.mesh(f'洋姜叶{i}'), heads


def artichoke():
    q = LAYOUT['BACK_YARD']['jerusalemArtichoke']
    col = collection('洋姜')
    rng = np.random.default_rng(71)
    leaf = lib.leaf('洋姜叶', lib.lin(62, 90, 36), lib.lin(114, 130, 54), gloss=.2, rough=.72, tag=True)
    stem = lib.plain('洋姜杆', lib.lin(116, 110, 62), .8)
    yl = lib.petal('洋姜花瓣', lib.lin(232, 168, 22), lib.lin(244, 196, 46))
    dc = lib.plain('洋姜花盘', lib.lin(150, 100, 30))
    fl = [sun_flower(rng) for _ in range(5)]
    ps = [artichoke_plant(i, rng) for i in range(12)]
    x0, x1, y0, y1 = q['x0'], q['x1'], -q['z1'], -q['z0']
    spots = []
    for _ in range(4000):
        p = np.array([rng.uniform(x0 + .1, x1 - .1), y0 + .05 + (y1 - y0 - .1) * rng.random() ** 1.15])
        if all(np.hypot(*(p - s)) > .20 for s in spots):
            spots.append(p)
        if len(spots) == 118:
            break
    for p in spots:
        st, lv, heads = ps[rng.integers(12)]
        a, s = rng.uniform(0, 6.28), rng.uniform(.82, 1.06)
        for n_, me, m in (('洋姜杆', st, stem), ('洋姜叶', lv, leaf)):
            o = obj(n_, me, m, col, (p[0], p[1], 0), (0, 0, a), (s, s, s))
        c, sn = math.cos(a), math.sin(a)
        R = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1]])
        for h, d in heads:
            if rng.random() < .22:
                continue
            w = R @ h * s + [p[0], p[1], 0]
            nn = unit(R @ d + rng.normal(0, .35, 3) + [-.25, -.35, .1])       # 花朝着太阳
            f = fl[rng.integers(5)]
            M = orient(np.cross(nn, [.3, 1, 0]), nn)
            k = rng.uniform(.95, 1.3)
            place('洋姜花', f[0], col, w + nn * .012, M, k, yl)
            place('洋姜花盘', f[1], col, w + nn * .012, M, k, dc)


def impatiens():
    """指甲桃：五六棵挤一起，茎粗发青、根部发红，叶子披针形带细锯齿一圈圈往上长，大红重瓣花夹在叶腋里"""
    I = LAYOUT['YARD_ITEMS']['impatiens']
    col = collection('指甲桃')
    rng = np.random.default_rng(29)
    X, Y, _ = yard(I['x'], 0, I['z'])
    leaf = lib.leaf('指甲桃叶', lib.lin(66, 106, 44), lib.lin(112, 146, 66), gloss=.35, rough=.5, tag=True)
    m = lib.M('指甲桃茎')
    z = m.sep(m.pos())[2]
    stem = m.done(m.bsdf(m.mix(m.step(m.math('ADD', z, m.math('MULTIPLY', m.noise(m.pos(), 30, 3), .12)), .05, .30), lib.lin(150, 62, 58), lib.lin(136, 160, 84)), .35, None, **{'Subsurface_Weight': .1, 'Subsurface_Radius': (.01, .006, .003)}))
    red = lib.petal('指甲桃红花', lib.lin(206, 14, 26), lib.lin(226, 34, 44), lib.lin(170, 8, 22))
    pink = lib.petal('指甲桃粉花', lib.lin(236, 116, 146), lib.lin(244, 154, 172), lib.lin(220, 70, 110))
    fl = [flower(rng, [(5, .026, .017, .12), (5, .021, .014, .55), (5, .014, .010, .95), (4, .008, .006, 1.3)], .35, .22).mesh(f'指甲桃花{i}') for i in range(6)]
    fl2 = [flower(rng, [(5, .026, .017, .12), (5, .021, .014, .55), (5, .014, .010, .95)], .35, .22).mesh(f'指甲桃粉花{i}') for i in range(2)]
    for f in fl:
        f.materials.append(red)
    for f in fl2:
        f.materials.append(pink)
    st, lv, bud = Merge(), Merge(), Merge()
    spots = [(0, 0), (.17, .05), (-.15, .08), (.06, -.17), (-.10, -.14), (.22, -.12)]
    for i, (a0, b0) in enumerate(spots):
        H = rng.uniform(.5, .72)
        base = np.array([X + a0, Y + b0, .02])
        stems = [(base, unit([a0 * .5, b0 * .5, 1]), H, .0095)]
        for j in range(4):
            a = j * 1.6 + rng.normal(0, .3)
            stems.append((base + [0, 0, rng.uniform(.06, .2)], unit([math.cos(a) * .75, math.sin(a) * .75, 1]), H * rng.uniform(.55, .8), .0062))
        for p0, d0, L, r in stems:
            path, d = wander(rng, p0, d0, L, 14, .05, .05)
            add_limb(st, path, r, r * .45, 9)
            t = np.linspace(0, 1, len(path))
            n = int(L / .0125)
            for k in range(n):
                u = .12 + .88 * (k + 1) / n
                p = np.array([np.interp(u, t, path[:, c]) for c in range(3)])
                a = k * 2.4
                q = 1 - .5 * max(0, (u - .72) / .28)
                dd = unit([math.cos(a), math.sin(a), rng.uniform(-.15, .45) + 1.1 * max(0, u - .8) * 4])
                ll = rng.uniform(.105, .155) * q
                P, F, U = blade(ll, ll * .15, .48, .95, .8, .35, rng.uniform(.1, .5), .015, 16, .16, k, 5, 20)
                lv.add(P, F, U, tag=rng.random() * .4, M=(orient(dd, (0, 0, 1), rng.normal(0, .25)), p + dd * .012))
                if .25 < u < .97 and rng.random() < .27:
                    o = unit([math.cos(a + .5), math.sin(a + .5), rng.uniform(.0, .5)])
                    c = p + o * rng.uniform(.025, .05)
                    if rng.random() < .2:                                   # 花苞
                        V, F2, _ = blade(.016, .005, .5, .6, .6, .9, 0, 0, nu=5, nv=7)
                        bud.add(V, F2, M=(orient(o + [0, 0, -.6]), c))
                        bud.add(V, F2, M=(orient(o + [0, 0, -.6], (0, 0, -1)), c))
                    else:
                        sun = unit(o + [-.1, -.45, .25])
                        f = fl2[rng.integers(2)] if rng.random() < .1 else fl[rng.integers(6)]
                        place('指甲桃花', f, col, c, orient(np.cross(sun, [.2, .3, 1]), sun), rng.uniform(.75, 1.05))
                    add_limb(st, np.array([p, c]), .0011, .0009, 4)
    obj('指甲桃茎', st.mesh('指甲桃茎'), stem, col)
    obj('指甲桃叶', lv.mesh('指甲桃叶'), leaf, col)
    if bud.V:
        obj('指甲桃苞', bud.mesh('指甲桃苞'), leaf, col)


def build():
    slabs()
    artichoke()
    impatiens()
