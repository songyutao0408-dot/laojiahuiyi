"""枣树：主干先歪出去再拐回来，树皮纵向深裂，枝条之字形、梢头下垂，挂着 260 颗枣；
弯出来的粗枝上绑着秋千。"""
import math

import numpy as np

from core.plants import add_limb, blade, orient, place, unit, wander
from core.shapes import Merge, frame, put, rbox, tube
from core.util import LAYOUT, collection, fbm, grid_faces, mesh, noise, obj, rounded_box, sample, smooth, yard
from materials import lib


def bark_limb(g, path, rad, sides=60, depth=.02, seed=0):
    """粗枝干：竖着的深裂纹，用树皮贴图真位移"""
    P, F, U = tube(path, rad, sides, False)
    n = len(path)
    P = P.reshape(sides + 1, n, 3)
    U = U.reshape(sides + 1, n, 2)
    q = P + seed * 3.1
    u = U[..., 0] / U[-1, 0, 0]                                            # 0..1 绕一圈
    d = depth * (sample('polyhaven/bark_brown_01_disp.jpg', np.round(max(1, U[-1, 0, 0] / .5)) * u, U[..., 1] / .8) - .5) * 1.6
    d = d + .25 * depth * fbm(q * [1, 1, .3], 24, 4, seed)
    N = P - np.asarray(path)[None]
    N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-6)
    lump = 1 + .10 * noise(q, 5, seed)
    r = np.linalg.norm(P - np.asarray(path)[None], axis=-1, keepdims=True)
    P = np.asarray(path)[None] + N * (r * lump[..., None] + d[..., None])
    P[-1] = P[0]
    g.add(P, F, U)


def smooth_path(pts, n):
    pts = np.asarray(pts, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    from core.shapes import hermite
    t = np.linspace(0, d[-1], n)
    m = np.gradient(pts, d, axis=0)
    k = np.clip(np.searchsorted(d, t) - 1, 0, len(d) - 2)
    h = (d[k + 1] - d[k])[:, None]
    s = ((t - d[k]) / (d[k + 1] - d[k]))[:, None]
    return ((2 * s ** 3 - 3 * s ** 2 + 1) * pts[k] + (s ** 3 - 2 * s ** 2 + s) * h * m[k] + (-2 * s ** 3 + 3 * s ** 2) * pts[k + 1] + (s ** 3 - s ** 2) * h * m[k + 1])


def sprig(i, rng):
    """枣吊：十来片叶子排成两列，往下耷拉"""
    g, w = Merge(), Merge()
    L = rng.uniform(.16, .25)
    t = np.linspace(0, 1, 12)
    path = np.stack([.012 * np.sin(t * 9 + i), L * t, -.05 * t ** 2], -1)
    add_limb(w, path, .0014, .0007, 4)
    n = rng.integers(10, 14)
    for k in range(n):
        u = (k + 1) / n
        s = 1 if k % 2 else -1
        p = np.array([np.interp(u, t, path[:, c]) for c in range(3)])
        P, F, U = blade(rng.uniform(.036, .055), rng.uniform(.011, .016), .38, .8, .55, .35, rng.uniform(.0, .4), .02, 9, .12, k + i * 20, 5, 10)
        g.add(P, F, U, tag=rng.random() * .5, M=(orient([s * .9, .55, -.1], (0, 0, 1), rng.normal(0, .3)), p))
    return g.mesh(f'枣叶{i}'), w.mesh(f'枣吊{i}')


def build():
    T, SW = LAYOUT['TREES'][3], LAYOUT['SWING']
    col = collection('枣树')
    rng = np.random.default_rng(46)
    root = np.array(yard(T['x'], 0, T['z']))
    H, C, r0 = T['height'], T['crown'], T['trunkRadius']
    bk = lib.bark('枣树皮', (.52, .43, .36, 1))
    g = Merge()
    # 主干：先往东南歪，再拐回来
    trunk = smooth_path([(0, 0, -.1), (.07, .11, .4), (.22, .36, 1.0), (.22, .37, 1.5), (.06, .10, 2.05), (-.07, -.12, 2.6), (.02, .03, 3.3)], 260)
    z = trunk[:, 2]
    rad = np.interp(z, [-.1, .1, 1.6, 2.6, 3.3], [r0 * 1.35, r0 * 1.08, r0 * .86, r0 * .62, r0 * .42])
    bark_limb(g, trunk, rad, 190, .048, 1)
    ends = []

    def grow(q, d, L, r, lv):
        p, e = wander(rng, q, d, L, max(6, int(L / .11)), .10, (.03, -.02, -.055)[lv], .32)
        if lv == 0:
            bark_limb(g, smooth_path(p, 60), np.linspace(r, r * .45, 60), 26, .010, len(g.V))
        else:
            add_limb(g, p, r, r * .35, 7 if lv == 1 else 5)
        if lv == 2:
            for i in range(2, len(p)):
                ends.append((p[i], unit(p[i] - p[i - 1])))
            return
        for j in range((6, 6)[lv]):
            f = rng.uniform(.3, 1)
            s = unit(np.cross(e, rng.normal(0, 1, 3)))
            grow(p[int(f * (len(p) - 1))], unit(e * .6 + s * .9 + [0, 0, .12]), L * rng.uniform(.42, .62), r * .42, lv + 1)
    for k in range(9):
        zz = rng.uniform(2.1, 3.3) if k < 8 else 3.3
        q = trunk[np.argmin(np.abs(z - zz))]
        a = k * 2.4 + rng.normal(0, .2)
        grow(q, unit([math.cos(a), math.sin(a), rng.uniform(.35, 1.1) if k < 7 else 2]), rng.uniform(1.5, 1.9), .055, 0)
    # 秋千那根粗枝：几乎是平的，梢头翘起来
    d = np.array([SW['dir'][0], -SW['dir'][1], 0.0])
    d /= np.linalg.norm(d)
    q0 = trunk[np.argmin(np.abs(z - SW['branchFrom']))]
    base0 = np.array([0, 0, SW['branchFrom']])
    BL = SW['branchLength']
    pts = [q0, base0 + d * .35 + [0, 0, .07], base0 + d * .8 + [0, 0, .13], base0 + d * 1.4 + [0, 0, .15], base0 + d * 1.85 + [0, 0, .22], base0 + d * BL + [0, 0, .5]]
    br = smooth_path(pts, 200)
    bark_limb(g, br, np.linspace(.082, .032, 200), 60, .012, 7)
    for f in (.72, .82, .9, .97):
        i = int(f * 199)
        s = unit(np.cross(d, [0, 0, 1])) * (1 if f in (.72, .9) else -1)
        grow(br[i], unit(d * .7 + s * .7 + [0, 0, .5]), .75, .022, 1)
    pts = np.concatenate(g.V)
    hi = pts[:, 2] > 2.5
    fz = (H - 2.4) / (np.percentile(pts[hi, 2], 99.8) - 2.4)
    fr = C / np.percentile(np.hypot(pts[hi, 0], pts[hi, 1]), 99)

    def S(p):
        p = np.asarray(p)
        k = smooth(2.3, 3.2, p[..., 2])
        return np.stack([p[..., 0] * (1 + (fr - 1) * k), p[..., 1] * (1 + (fr - 1) * k), np.where(p[..., 2] > 2.4, 2.4 + (p[..., 2] - 2.4) * fz, p[..., 2])], -1)
    g.V = [S(v) for v in g.V]
    obj('枣树枝干', g.mesh('枣树枝干'), bk, col, tuple(root))

    leaf = lib.leaf('枣叶', lib.lin(66, 92, 32), lib.lin(120, 134, 50), gloss=.6, rough=.32, tag=True)
    twig = lib.plain('枣吊', lib.lin(128, 122, 70))
    ss = [sprig(i, rng) for i in range(12)]
    n = 0
    for p, e in ends:
        for _ in range(3 if rng.random() < .8 else 2):
            a = rng.uniform(0, 6.28)
            M = orient(unit([math.cos(a), math.sin(a), rng.uniform(-1.1, .25)]), unit(rng.normal(0, .3, 3) + [0, 0, 1]))
            k, s = rng.integers(12), rng.uniform(.85, 1.25)
            q = root + S(p[None])[0]
            place('枣叶', ss[k][0], col, q, M, s, leaf)
            place('枣吊', ss[k][1], col, q, M, s, twig)
            n += 1
    print('枣吊', n)
    ju = []
    for i in range(5):
        V, F, U = rounded_box((.021, .021, .029), .0035, r=.0104, rough=.0002, seed=i)
        ju.append(mesh(f'枣{i}', V, F, U))
    skin = lib.jujube_skin()
    for i in rng.choice(len(ends), 260, replace=len(ends) < 260):
        p = root + S(ends[i][0][None])[0]
        a = rng.uniform(0, 6.28)
        q = p + [.05 * math.cos(a), .05 * math.sin(a), -rng.uniform(.03, .09)]
        P, F, U = tube([p, (p + q) / 2 + [0, 0, .012], q], .0008, 4, False)
        obj('枣柄', mesh('枣柄', P, F), twig, col)
        place('枣', ju[rng.integers(5)], col, q - [0, 0, .014], orient(rng.normal(0, .25, 3) + [0, 1, 0]), rng.uniform(.85, 1.2), skin)
    pole(root, col)
    swing(root, br, d, SW)


POLE = ((.40, .30, .02), (.17, .13, 2.62))                                     # 竹竿靠在哪：脚、梢（离树根）


def pole(root, col):
    """打枣的竹竿：两米六，靠在树干东北边"""
    a, b = np.array(POLE[0]), np.array(POLE[1])
    n = 220
    t = np.linspace(0, 1, n)
    L = np.linalg.norm(b - a)
    P = a + (b - a) * t[:, None] + np.outer(np.sin(t * np.pi) * .018, [.6, -.8, 0])
    node = np.min([np.abs(t * L - (.10 + .245 * i)) for i in range(11)], 0)                # 一节一节的
    r = np.interp(t, [0, 1], [.0155, .0085]) * (1 + .13 * np.exp(-(node / .006) ** 2))
    V, F, U = tube(P, r, 12)
    obj('竹竿', mesh('竹竿', V, F, U), lib.wood('打枣竹竿', lib.lin(188, 160, 100), lib.lin(120, 92, 54), .8, .42, gloss=.2), col, tuple(root))


def rope(path, r=.0075, col=None, mat=None, strands=3, pitch=.032):
    """三股拧的麻绳"""
    path = np.asarray(path, float)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    t = np.linspace(0, L[-1], max(8, int(L[-1] / .0035)))
    P0 = np.stack([np.interp(t, L, path[:, c]) for c in range(3)], -1)
    T = np.gradient(P0, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    u = np.cross(T, [.31, .22, .1])
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    v = np.cross(T, u)
    g = Merge()
    for k in range(strands):
        a = 2 * np.pi * (t / pitch + k / strands)
        P, F, U = tube(P0 + r * .52 * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * v), r * .56, 7, True)
        g.add(P, F, U, tag=k * .3)
    return g


def swing(root, br, d, SW):
    """两根麻绳绑在枝上，底下一块旧木板"""
    col = collection('秋千')
    along = br @ d - (br[0] @ d) * 0
    mat = lib.fiber('秋千麻绳', lib.lin(120, 94, 62), lib.lin(178, 148, 104), .85, .2)
    side = np.array([-d[1], d[0], 0])
    sh = SW['seatHeight']
    for s in (-1, 1):
        a = SW['hang'] + s * SW['ropeGap'] / 2
        i = int(np.argmin(np.abs(along - a)))
        c = br[i]
        r = np.interp(i, [0, 199], [.082, .032]) + .010
        t = np.linspace(0, 2 * np.pi * 3, 90)                                # 在枝上绕三圈
        ring = c + np.outer(np.cos(t) * r, side) + np.outer(np.sin(t) * r, [0, 0, 1]) + np.outer((t / t[-1] - .5) * .045, d)
        obj('绳圈', rope(ring).mesh('绳圈'), mat, col, tuple(root))
        for q in (-1, 1):                                                   # 每边两股，从座板底下兜过去
            top = c + side * q * r * .8 + [0, 0, -.02]
            mid = np.array([*(c + d * 0)[:2], c[2] - .16])
            end = np.array([*(c[:2] + side[:2] * q * .085), sh + .035])
            low = np.array([*(c[:2] + side[:2] * q * .098), sh - .012])
            obj('秋千绳', rope([top, mid + side * q * .006, mid * .5 + end * .5 + side * q * .002, end, low], .0062).mesh('秋千绳'), mat, col, tuple(root))
        obj('兜绳', rope([[*(c[:2] - side[:2] * .1), sh - .012], [*(c[:2] + side[:2] * .1), sh - .012]], .0062).mesh('兜绳'), mat, col, tuple(root))
        t = np.linspace(0, 2 * np.pi * 2.5, 60)
        k = np.array([c[0], c[1], c[2] - .16])
        obj('绳结', rope(k + np.stack([.014 * np.cos(t), .014 * np.sin(t), (t / t[-1] - .5) * .04], -1), .0055).mesh('绳结'), mat, col, tuple(root))
    wd = lib.wood('秋千板', lib.lin(136, 108, 76), lib.lin(56, 42, 30), 1.2, .6, gloss=.08)
    m = br[int(np.argmin(np.abs(along - SW['hang'])))]
    rbox('秋千板', (SW['ropeGap'] + .16, .19, .028), wd, col, None, (root[0] + m[0], root[1] + m[1], sh + .004), (0, 0, math.atan2(d[1], d[0])), res=.007, r=.007, seed=5, rough=.0015, chips=8)
