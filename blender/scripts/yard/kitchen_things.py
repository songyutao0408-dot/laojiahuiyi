"""厨房墙上挂的、墙根堆的：筛子、辣椒、扫帚、坛子、瓦缸、劈柴、梯子、玉米筐、玉米秸。
每个函数都在 parent 的局部坐标里摆：x 沿墙、-y 朝外、z 朝上。"""
import math

import numpy as np

from core.shapes import Merge, euler, lathe, put, rbox, tube
from core.util import fbm, grid_faces, mesh, noise, smooth
from materials import lib


def bamboo():
    return lib.fiber('旧竹篾', lib.lin(112, 80, 42), lib.lin(186, 146, 86), .55, .4)


def sieve(col, parent, x, z, R=.30):
    """圆筛子：竹篾编的底，两道竹圈"""
    rng = np.random.default_rng(5)
    g = Merge()
    n = 46
    step = 2 * R / n
    for axis in (0, 1):
        for i in range(n):
            c = -R + (i + .5) * step
            h = math.sqrt(max(R * R - c * c, 0))
            if h < .02:
                continue
            m = max(6, int(2 * h / step * 2))
            s = np.linspace(-h, h, m)
            k = np.floor((s + R) / step).astype(int)
            up = np.cos(np.pi * ((s + R) / step - .5)) * (1 if (i + axis) % 2 else -1)
            up = np.clip(up * 1.4, -1, 1) * .0016 + .012 * (1 - (s ** 2 + c ** 2) / R ** 2)
            w = step * .40
            q = np.stack([np.stack([s, np.full(m, c + e), up], -1) for e in (-w, w)], 1)
            if axis:
                q = q[..., [1, 0, 2]]
            q = np.stack([q[..., 0], q[..., 2], q[..., 1]], -1)
            g.add(q, grid_faces(m, 2), tag=rng.random() * .8 + .1)
    a = np.linspace(0, 2 * np.pi, 97)
    for r, y, w in ((R + .004, -.012, .034), (R - .006, -.018, .03)):       # 竹圈
        ring = []
        for dr, dy in ((0, w / 2), (.006, w / 2), (.006, -w / 2), (0, -w / 2), (0, w / 2)):
            ring.append(np.stack([(r + dr) * np.cos(a), np.full_like(a, y + dy), (r + dr) * np.sin(a)], -1))
        P = np.stack(ring, 1)
        g.add(P, grid_faces(97, 5), tag=.35)
    for t in np.linspace(0, 2 * np.pi, 22, endpoint=False):                    # 缠的篾条
        c = np.array([(R + .001) * math.cos(t), -.014, (R + .001) * math.sin(t)])
        b = np.linspace(0, 2 * np.pi, 13)
        rad = np.array([math.cos(t), 0, math.sin(t)])
        path = c + np.outer(np.cos(b) * .010, rad) + np.outer(np.sin(b) * .022, [0, 1, 0])
        P, F, U = tube(path, .0022, 5, False)
        g.add(P, F, tag=.8)
    o = put('圆筛子', g.mesh('圆筛子'), bamboo(), col, parent, (x, -.035, z), (math.radians(-6), .3, 0))
    P, F, U = tube([(0, -.012, R + .005), (.004, -.004, R + .05), (0, .012, R + .075)], .002, 6)
    put('筛子绳', mesh('筛子绳', P, F), lib.plain('麻绳', lib.lin(150, 124, 88)), col, parent, (x, -.02, z))
    return o


def chilies(col, parent, x, z, L=.62, n=95):
    """一串干辣椒"""
    rng = np.random.default_rng(8)
    ms = []
    for i in range(7):
        le = rng.uniform(.065, .105)
        t = np.linspace(0, 1, 16)
        b = rng.uniform(.1, .5)
        path = np.stack([le * b * t ** 2, .006 * np.sin(t * 5 + i), -le * t * (1 - .15 * t)], -1)
        rad = .0095 * (np.minimum(t / .1, 1) ** .5) * (1 - t ** 2.2) ** .8 + .0006
        P, F, U = tube(path, rad, 12)
        P = P * (1 + .10 * noise(P, 70, i))[:, None]
        me = mesh(f'辣椒{i}', P, F, U)
        me.materials.append(lib.chili())
        ms.append(me)
    stem = tube([(0, 0, 0), (.001, 0, .012), (.004, 0, .024)], [.0035, .0018, .0014], 6)
    sm = mesh('辣椒把', stem[0], stem[1])
    sm.materials.append(lib.plain('辣椒把', lib.lin(126, 116, 66)))
    for i in range(n):
        u = (i + rng.random()) / n
        w = .035 + .04 * math.sin(math.pi * min(1, u * 1.1)) ** .7
        a = rng.uniform(math.pi, 2 * math.pi) if rng.random() < .8 else rng.uniform(0, 6.28)
        p = (x + w * .55 * math.cos(a), -.034 + w * .42 * math.sin(a), z - u * L)
        out = rng.uniform(.25, .75)
        r = (out * math.sin(a) * -1 + rng.normal(0, .15), -out * math.cos(a) + rng.normal(0, .15), a + rng.normal(0, .4))
        s = rng.uniform(.8, 1.2)
        put('辣椒', ms[rng.integers(7)], None, col, parent, p, r, (s, s, s))
        put('辣椒把', sm, None, col, parent, p, r, (s, s, s))
    P, F, U = tube([(x, .004, z + .13), (x + .002, -.02, z + .05), (x, -.03, z - L * .5), (x, -.03, z - L)], .003, 6)
    put('辣椒绳', mesh('辣椒绳', P, F), lib.plain('麻绳', lib.lin(150, 124, 88)), col, parent)


def broom(col, parent, x, y=-.10, lean=.13):
    """高粱苗扎的扫帚，靠在墙上"""
    rng = np.random.default_rng(4)
    g = Merge()
    H = 1.02
    for i in range(720):
        a, q = rng.uniform(0, 2 * np.pi), math.sqrt(rng.random())
        r0, r1 = .017 * q, rng.uniform(.6, 1.05) * q
        top = H - rng.uniform(0, .05) if i < 90 else rng.uniform(.46, .6)
        t = np.linspace(0, 1, 9)
        zz = top + (rng.uniform(0, .06) - top) * t
        flare = smooth(.52, 0, zz) ** 1.15
        X = np.cos(a) * (r0 + flare * r1 * .19) + .006 * np.sin(t * 7 + i) * flare
        Y = np.sin(a) * (r0 + flare * r1 * .065)
        P, F, U = tube(np.stack([X, Y, zz], -1), .0021 * (1 - .55 * t) + .0003, 4, False)
        g.add(P, F, tag=rng.random())
    for zz in (.95, .72, .54, .50, .46):                               # 一道道绳箍
        a = np.linspace(0, 2 * np.pi * 3, 60)
        r = .021 + (.012 if zz < .5 else 0)
        P, F, U = tube(np.stack([r * np.cos(a), r * np.sin(a) * .95, zz + a * .0006], -1), .0022, 5)
        g.add(P, F, tag=0)
    put('扫帚', g.mesh('扫帚'), lib.fiber('高粱苗', lib.lin(128, 92, 52), lib.lin(196, 158, 98)), col, parent, (x, y - .06, .005), (-lean, .06, .1))


def jar(col, parent, x, y=-.20, s=1.0):
    """小黑釉坛子，口上扣个碗"""
    prof = [(0, .0), (.085, 0), (.095, .01), (.135, .10), (.15, .19), (.135, .27), (.085, .32), (.072, .335), (.082, .352), (.078, .362), (.064, .355), (.062, .33), (.10, .27)]
    P, F, U, A, Z = lathe(prof, 160, 120, .003, 4)
    put('小黑釉坛子', mesh('坛子', P * s, F, U, attrs={'glaze': smooth(.05, .065, Z + .012 * noise(P, 9, 2))}), lib.glazed_jar('黑釉坛'), col, parent, (x, y, 0))
    prof = [(0, .062), (.03, .062), (.034, .05), (.07, .03), (.092, 0), (.088, -.001), (.066, .025), (.03, .045), (0, .045)]
    P, F, U, A, Z = lathe(prof, 70, 80, .0015, 6)
    put('扣着的碗', mesh('碗', P * s, F, U), lib.plain('粗白瓷', lib.lin(206, 200, 184), .25, Specular_IOR_Level=.6), col, parent, (x + .003, y, .352 * s), (.04, .03, 0))


def crock(col, parent, x, y=-.34):
    """大瓦缸：灰褐粗陶，口上盖一块旧布，拿绳扎着"""
    prof = [(0, 0), (.17, 0), (.18, .01), (.24, .16), (.285, .36), (.28, .52), (.245, .60), (.235, .62), (.255, .64), (.25, .655), (.22, .64), (.22, .60), (.25, .5)]
    P, F, U, A, Z = lathe(prof, 240, 180, .006, 9, fine=.0012)
    P[..., :2] *= (1 + .0035 * np.sin(Z * 95 + 4 * noise(P, 3, 2)))[..., None]
    put('大瓦缸', mesh('瓦缸', P, F, U, attrs={'glaze': smooth(.12, .16, Z + .04 * noise(P, 5, 2))}), lib.glazed_jar('瓦缸', lib.lin(74, 60, 49), lib.lin(122, 101, 82), .5), col, parent, (x, y, 0))
    n, k = 220, 60
    A, T = np.meshgrid(np.linspace(0, 2 * np.pi, n, endpoint=False), np.linspace(0, 1, k), indexing='ij')
    q = np.stack([np.cos(A), np.sin(A), A * 0], -1)
    drop = np.clip((T - .62) / .38, 0, 1)
    R = np.minimum(T / .62, 1) * .262
    fold = drop * (.012 * np.sin(A * 17 + 3 * noise(q, 2, 1)) + .010 * noise(q, 6, 2))
    R = R + fold + .010 * drop - .016 * np.exp(-((drop - .33) / .09) ** 2)
    L = .13 + .035 * noise(q, 1.6, 5)
    Zc = .664 - .012 * (1 - np.minimum(T / .62, 1)) - drop * L + .004 * noise(np.stack([R * np.cos(A), R * np.sin(A), T * 0], -1), 14, 3) * (1 - drop)
    P = np.stack([R * np.cos(A), R * np.sin(A), Zc], -1)
    put('缸盖布', mesh('缸盖布', P, grid_faces(n, k, wrap_u=True)), lib.rag('旧粗布', lib.lin(196, 178, 146)), col, parent, (x, y, .003))
    a = np.linspace(0, 2 * np.pi, 80)
    P, F, U = tube(np.stack([.259 * np.cos(a), .259 * np.sin(a), .621 + .003 * np.sin(a * 3)], -1), .0035, 6)
    put('缸口绳', mesh('缸口绳', P, F), lib.plain('麻绳', lib.lin(150, 124, 88)), col, parent, (x, y, 0))


def log_mat():
    m = lib.M('劈柴')
    p, q = m.pos(), m.jitter(m.obj(), 5)
    b = m.ramp(m.noise(m.map(q, (5, 60, 60)), 1.0, 6, .7), (.3, lib.lin(62, 48, 38)), (.55, lib.lin(110, 90, 72)), (.75, lib.lin(146, 126, 104)))
    w = m.mix(m.rand(), lib.lin(150, 112, 72), lib.lin(196, 158, 110))
    w = m.mix(m.math('MULTIPLY', m.step(m.noise(m.map(q, (3, 90, 90)), 1.0, 5, .6), .5, .7), .6), w, lib.lin(92, 66, 44))
    s = m.sep(m.obj())
    r = m.math('SQRT', m.math('ADD', m.math('MULTIPLY', s[1], s[1]), m.math('MULTIPLY', s[2], s[2])))
    ring = m.math('SINE', m.math('ADD', m.math('MULTIPLY', r, 1500), m.math('MULTIPLY', m.noise(q, 30, 3), 6)))
    e = m.mix(m.math('MULTIPLY', m.step(ring, -.2, .9), .35), lib.lin(162, 126, 84), lib.lin(92, 62, 40))
    e = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 12, 6, .7), .45, .7), .55), e, lib.lin(120, 104, 86))
    c = m.mix(m.attr('split'), b, w)
    c = m.mix(m.attr('end'), c, e)
    h = m.noise(m.map(q, (6, 90, 90)), 1.0, 6, .7)
    return m.done(m.bsdf(c, .9, m.bump(h, .004), **{'Specular_IOR_Level': .2}))


def log_mesh(i, rng, L, r):
    """一根柴：圆的或者劈开的半块、三角块；沿 x 放，端头朝 ±x"""
    kind = i % 4
    n, k = 64, 26
    a = np.linspace(0, 2 * np.pi, n + 1)
    rad = np.ones_like(a)
    flat = np.zeros_like(a)
    for nrm, d in {0: [], 1: [(1.2, .12)], 2: [(.9, .05), (2.9, .10)], 3: []}[kind]:
        c = np.cos(a - nrm)
        lim = np.where(c > .02, d / np.maximum(c, .02), 9)
        flat = np.maximum(flat, (lim < rad).astype(float))
        rad = np.minimum(rad, lim)
    t = np.linspace(-L / 2, L / 2, k)
    A, T = np.meshgrid(a, t, indexing='ij')
    q = np.stack([T * 1.2, np.cos(A) * .05, np.sin(A) * .05], -1) + i * 3.3
    R = rad[:, None] * r * (1 + .10 * fbm(q, 9, 4, i)) + .0016 * noise(q * [1, 8, 8], 16, i)
    ben = .012 * np.sin(T * 6 + i)
    P = np.stack([T, R * np.cos(A) + ben, R * np.sin(A)], -1)
    P[..., 0] += np.where(np.abs(T) > L / 2 - .001, .006 * noise(q, 60, 3), 0)
    g = Merge()
    g.add(P, grid_faces(n + 1, k))
    sp = [np.repeat(flat, k)]
    en = [np.zeros((n + 1) * k)]
    for j, sgn in ((0, -1), (-1, 1)):
        E = np.stack([P[:, j].mean(0) * (1 - s) + P[:, j] * s for s in (0, .35, .7, 1)], 1)
        E[..., 0] += .0015 * noise(E, 200, 4)
        g.add(E, grid_faces(n + 1, 4, flip=sgn > 0))
        sp.append(np.ones((n + 1) * 4))
        en.append(np.ones((n + 1) * 4))
    me = mesh(f'柴{i}', np.concatenate(g.V), np.concatenate(g.F), attrs={'split': np.concatenate(sp), 'end': np.concatenate(en)})
    return me


def woodpile(col, parent, x0, x1, depth, height):
    """码起来的劈柴，柴头朝外；一根根落下去、挤在一起"""
    rng = np.random.default_rng(11)
    mat = log_mat()
    ms = []
    for i in range(12):
        r = (.024, .033, .042, .029, .05, .037)[i % 6]
        me = log_mesh(i, rng, depth, r)
        me.materials.append(mat)
        ms.append((me, r))
    placed = []
    for _ in range(400):
        me, r = ms[rng.integers(12)]
        xs = rng.uniform(x0 + r, x1 - r, 60)
        best = (9, 0)
        for x in xs:
            z = r
            for px, pz, pr in placed:
                d = (r + pr) * .93
                if abs(x - px) < d:
                    z = max(z, pz + math.sqrt(d * d - (x - px) ** 2))
            best = min(best, (z, x))
        if best[0] + r > height:
            break
        z, x = best
        placed.append((x, z, r))
        put('劈柴', me, None, col, parent, (x, -depth / 2 - .015 + rng.normal(0, .018), z),
            (0, rng.normal(0, .02), math.pi / 2 + rng.normal(0, .025)), (1, 1, 1))
    for i in range(9):                                                   # 顶上随手扔的树枝
        t = np.linspace(0, 1, 12)
        L = rng.uniform(.4, .8)
        P, F, U = tube(np.stack([L * (t - .5), .03 * np.sin(t * 5 + i), .02 * np.sin(t * 7 + 2 * i)], -1), .011 * (1 - .6 * t) + .002, 8)
        put('树枝', mesh('树枝', P, F, U), mat, col, parent, ((x0 + x1) / 2 + rng.normal(0, .05), -depth / 2 + rng.normal(0, .06), height + rng.uniform(-.02, .05)),
            (rng.normal(0, .12), rng.normal(0, .12), rng.uniform(0, 3.1)))


def ladder(col, parent, x, base, top_z, width=.38, rungs=6):
    """木梯子，斜靠在墙上。base: 梯脚离墙多远"""
    mat = lib.wood('梯子木', lib.lin(126, 98, 68), lib.lin(52, 38, 28), 1.1, .8)
    L = math.hypot(base - .04, top_z)
    ang = math.atan2(base - .04, top_z)
    from core.shapes import frame
    f = frame('梯子', col, (x, -base, 0), 0)
    f.parent = parent
    f.rotation_euler = (-ang, 0, .03)
    for s in (-1, 1):
        t = np.linspace(0, 1, 30)
        r = .024 - .005 * t
        P, F, U = tube(np.stack([s * (width / 2 - .02 * t) + .006 * np.sin(t * 6 + s), .005 * np.sin(t * 9), L * t], -1), r, 14)
        P = P + .0015 * np.stack([noise(P * [1, 1, .1], 60, k) for k in range(3)], -1)
        put('梯梁', mesh('梯梁', P, F, U), mat, col, f)
    for i in range(rungs):
        z = .22 + i * (L - .4) / (rungs - 1)
        rbox('梯蹬', (width + .05, .032, .036), mat, col, f, (.004 * (i % 2), 0, z), (0, (i % 3 - 1) * .02, 0), res=.012, r=.010, seed=i, rough=.0015, chips=3)


def cob_mesh(i, detail=1.0):
    """玉米棒子：一行行的籽粒"""
    rows, per = 14, 34
    n, k = int(rows * 7 * detail), int(per * 6 * detail)
    A, T = np.meshgrid(np.linspace(0, 2 * np.pi, n, endpoint=False), np.linspace(0, 1, k), indexing='ij')
    env = .0225 * np.clip(1 - (np.clip(T - .55, 0, 1) / .47) ** 2.4, 0, 1) ** .55 * np.minimum(1, (T / .05 + .5))
    a = np.abs(np.sin(A * rows / 2 + .25 * np.sin(T * 5 + i)))
    b = np.abs(np.sin(T * per * np.pi / 1 * .5 + (np.floor(A * rows / (2 * np.pi)) % 2) * .8))
    ker = np.minimum(a ** .45, b ** .45)
    R = np.maximum(env * (.86 + .15 * ker), 0)
    P = np.stack([R * np.cos(A), R * np.sin(A), T * .175], -1)
    return mesh(f'玉米{i}', P, grid_faces(n, k, wrap_u=True), attrs={'gap': smooth(.5, .15, ker)})


def husk(rng, L=.2, w=.028, curl=1.2):
    """一片干苞叶 / 干叶子"""
    t, u = np.meshgrid(np.linspace(0, 1, 22), np.linspace(-1, 1, 7), indexing='ij')
    hw = w * np.sin(np.pi * np.clip(t * .93 + .07, 0, 1)) ** .7
    ang = curl * t ** 1.3
    s = np.cumsum(np.cos(ang), 0) * L / 22
    c = np.cumsum(np.sin(ang), 0) * L / 22
    P = np.stack([hw * u, c + .35 * hw * u ** 2 + .003 * np.sin(t * 20 + u * 3), s], -1)
    P += .004 * np.stack([noise(P + rng.uniform(0, 9), 25, k) for k in range(3)], -1)
    return P, grid_faces(22, 7)


def corn_basket(col, parent, x, y, R=.22, H=.30):
    """荆条编的筐，装着玉米棒子，带着翻开的苞叶"""
    rng = np.random.default_rng(21)
    g = Merge()
    ns, rows = 26, 30
    rad = lambda z: R * (.74 + .26 * (z / H) ** .7)
    for i in range(ns):
        a = i / ns * 2 * np.pi
        z = np.linspace(0, H, 14)
        P, F, U = tube(np.stack([rad(z) * np.cos(a), rad(z) * np.sin(a), z], -1), .0036, 6)
        g.add(P, F, tag=rng.random() * .5)
    for j in range(rows):
        z = (j + .5) / rows * H
        a = np.linspace(0, 2 * np.pi, ns * 6 + 1)
        r = rad(z) + .0055 * np.cos(a * ns / 2 + np.pi * j) * 1.0
        P, F, U = tube(np.stack([r * np.cos(a), r * np.sin(a), z + .0015 * np.sin(a * 5 + j)], -1), .0052, 6, False)
        g.add(P, F, tag=rng.random())
    for q in (0, 1, 2):                                                   # 拧的筐沿
        a = np.linspace(0, 2 * np.pi, 160)
        p = a * 13 + q * 2.1
        r = R + .010 * np.cos(p)
        P, F, U = tube(np.stack([r * np.cos(a), r * np.sin(a), H + .006 + .010 * np.sin(p)], -1), .0065, 6, False)
        g.add(P, F, tag=.3 + .25 * q)
    a, r = np.meshgrid(np.linspace(0, 2 * np.pi, 40), np.linspace(0, 1, 3), indexing='ij')
    g.add(np.stack([r * R * .76 * np.cos(a), r * R * .76 * np.sin(a), r * 0 + .006], -1), grid_faces(40, 3), tag=0)
    put('荆条筐', g.mesh('荆条筐'), lib.fiber('荆条', lib.lin(84, 58, 38), lib.lin(150, 112, 74), .7, .3), col, parent, (x, y, 0), (0, 0, .4))
    cobs = corn_meshes()
    hk = husk_mat()
    for i in range(34):
        lay = i // 12
        rr = R * .70 * math.sqrt(rng.random())
        a = rng.uniform(0, 6.28)
        cob(col, parent, (x + rr * math.cos(a), y + rr * math.sin(a), H * .62 + lay * .042 - rr * .16),
            (rng.uniform(1.15, 1.75), 0, rng.uniform(0, 6.28)), cobs, hk, rng, i % 3 == 0)


def corn_meshes():
    ms = [cob_mesh(i) for i in range(3)]
    for m in ms:
        m.materials.append(lib.corn())
    return ms


def husk_mat():
    return lib.fiber('干苞叶', lib.lin(172, 144, 92), lib.lin(222, 202, 154), .75, .25, through=.3)


def cob(col, parent, loc, rot, cobs, hk, rng, leaves=False):
    M = euler(*rot)
    s = rng.uniform(.88, 1.12)
    off = M @ np.array([0, 0, -.087 * s])
    p = tuple(np.array(loc) + off)
    put('玉米棒子', cobs[rng.integers(3)], None, col, parent, p, rot, (s, s, s))
    if leaves:
        g = Merge()
        for k in range(rng.integers(3, 7)):
            P, F = husk(rng, rng.uniform(.14, .22), rng.uniform(.018, .03), rng.uniform(1.0, 2.6))
            a = rng.uniform(0, 6.28)
            P = P + [0, .016, 0]
            g.add(P, F, tag=rng.random(), M=(euler(0, 0, a), (0, 0, .004)))
        put('苞叶', g.mesh('苞叶'), hk, col, parent, p, rot)


def stalks(col, parent, x, y, rot=0.0):
    """一堆玉米秸：带节的秆子、干叶子，边上散着几个没剥的棒子"""
    rng = np.random.default_rng(31)
    g, lv = Merge(), Merge()
    for i in range(46):
        L = rng.uniform(.75, 1.25)
        t = np.linspace(0, 1, 40)
        r = .0105 * (1 - .45 * t) * (1 + .22 * np.exp(-(((t * 7) % 1 - .5) / .07) ** 2))
        lay = i / 46
        px, pz = rng.normal(0, .15) * (1.25 - lay), .015 + .24 * lay * rng.uniform(.4, 1)
        path = np.stack([L * (t - .5), .035 * np.sin(t * 3 + i), .02 * np.sin(t * 4 + i * 2)], -1)
        M = (euler(0, rng.normal(0, .05), rng.normal(0, .16) + (np.pi if i % 2 else 0)), (rng.normal(0, .07), px, pz))
        P, F, U = tube(path, r, 8)
        g.add(P, F, tag=rng.random(), M=M)
        for k in range(rng.integers(3, 6)):
            u = rng.uniform(.15, .95)
            q = np.array([np.interp(u, t, path[:, c]) for c in range(3)])
            P, F = husk(rng, rng.uniform(.25, .5), rng.uniform(.012, .024), rng.uniform(.8, 2.8))
            P = P @ euler(rng.uniform(.9, 1.7), rng.uniform(-1, 1), rng.uniform(0, 6.28)).T + q
            P = P @ M[0].T + np.array(M[1])
            P[:, :, 2] = np.maximum(P[:, :, 2], .004 + .004 * rng.random())
            lv.add(P, F, tag=rng.random())
    put('玉米秸', g.mesh('玉米秸'), lib.fiber('秸秆', lib.lin(158, 126, 74), lib.lin(208, 180, 122), .6, .3), col, parent, (x, y, 0), (0, 0, rot))
    hk = husk_mat()
    put('秸叶', lv.mesh('秸叶'), hk, col, parent, (x, y, 0), (0, 0, rot))
    cobs = corn_meshes()
    for i in range(5):
        a = rng.uniform(-.55, .55)
        cob(col, parent, (x + a * math.cos(rot) + .3 * math.sin(rot), y + a * math.sin(rot) - .3 * math.cos(rot) * (1 if i % 2 else .8), .024),
            (math.pi / 2, 0, rng.uniform(0, 6.28)), cobs, hk, rng, True)
