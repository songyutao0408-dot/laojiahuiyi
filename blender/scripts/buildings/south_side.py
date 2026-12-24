"""院子南半边的砖活：影背墙（瓷砖画）、茅厕、猪圈。"""
import math

import numpy as np

from core.shapes import BW, JOINT, ROW, Bricks, Merge, euler, frame, loft_rect, put, rbox, tube
from core.util import LAYOUT, collection, fbm, grid_faces, mesh, noise, obj, sample, smooth
from materials import lib


def screen_wall():
    S = LAYOUT['SCREEN_WALL']
    r, H = S['rect'], S['height']
    col = collection('影背墙')
    B = Bricks(lib.old_brick('影背墙砖', pale=.2), lib.mortar('影背墙灰缝'), decay=(.25, .08), tag='影背砖', seed=41)
    W, T = r['z1'] - r['z0'], r['x1'] - r['x0']
    f = frame('影背墙', col, (r['x0'], -r['z0'], 0), -90)                       # 正面朝西，局部 x 往南
    body = H - .10
    mw, mh = 2.2, 1.6
    a, z0 = (W - mw) / 2, 9 * ROW + .002                                       # 画的左下角
    hole = (a - .006, a + mw + .006, z0 - .006, z0 + mh + .006)
    B.wall(col, f, W, body, [hole])
    back = frame('影背墙背', col, (W, T, 0), 180)
    back.parent = f
    B.wall(col, back, W, body)
    B.core(col, f, W, body, [], T - .06, B.mortar, y0=.06, inset=.012)
    # 墙脚：宽出去一圈砖
    g = .065
    p = frame('影背墙脚', col, (-g, -g, 0), 0)
    p.parent = f
    ph = 5 * ROW
    B.wall(col, p, W + 2 * g, ph, toothed=(1, 1))
    pb = frame('脚背', col, (W + g, T + g, 0), 180)
    pb.parent = f
    B.wall(col, pb, W + 2 * g, ph, toothed=(1, 1))
    for x, y, an in ((W + g, -g, 90), (-g, T + g, -90)):
        q = frame('脚侧', col, (x, y, 0), an)
        q.parent = f
        B.wall(col, q, T + 2 * g, ph, toothed=(0, 0))
    cem = lib.cement('影背墙水泥')
    for y, d in ((-g / 2 + .004, g + .012), (T + g / 2 - .004, g + .012)):       # 墙脚上抹的斜水泥
        rbox('脚面', (W + 2 * g, d, .022), cem, col, f, (W / 2, y, ph + .006), ((-.16 if y > 0 else .16), 0, 0), res=.014, r=.008, seed=int(y * 100) + 9, rough=.003, chips=16, chip_size=.04)
    for x in (-g / 2, W + g / 2):
        rbox('脚面', (g + .012, T, .022), cem, col, f, (x, T / 2, ph + .004), res=.014, r=.008, seed=3, rough=.003, chips=5)
    # 压顶：两层，往外挑
    rbox('压顶', (W + .12, T + .12, .055), cem, col, f, (W / 2, T / 2, body + .024), res=.014, r=.010, seed=5, rough=.0035, chips=22, chip_size=.045, big=.004)
    rbox('压顶上', (W + .02, T - .02, .05), cem, col, f, (W / 2, T / 2, body + .074), res=.014, r=.018, seed=6, rough=.0035, chips=12, chip_size=.045, big=.004)
    # 瓷砖：11 × 8 块，一块块贴，微微不平，掉了角
    tile, gr = lib.tile_picture(), lib.grout()
    rng = np.random.default_rng(88)
    s, jt = .2, .0032
    nx, nz = 300, 220
    U, V = np.meshgrid(np.linspace(-.006, mw + .006, nx), np.linspace(-.006, mh + .006, nz), indexing='ij')
    P = np.stack([a + U, .0045 + .0012 * noise(np.stack([U, V, V * 0], -1), 60, 2), z0 + V], -1)
    put('瓷砖缝', mesh('瓷砖缝', P, grid_faces(nx, nz)), gr, col, f)
    broken = {(0, 0): 1, (10, 1): 2, (4, 7): 3, (9, 7): 1}
    for i in range(11):
        for j in range(8):
            n = 26
            e = np.linspace(-1, 1, n)
            e = np.sign(e) * (1 - (1 - np.abs(e)) ** 1.8)
            X, Z = np.meshgrid(e, e, indexing='ij')
            hw = s / 2 - jt / 2
            d = np.minimum(1 - np.abs(X), 1 - np.abs(Z)) * hw
            y = .0058 * (1 - np.sqrt(np.clip(1 - np.clip(1 - d / .003, 0, 1) ** 2, 0, 1)))
            P = np.stack([X * hw, y, Z * hw], -1)
            uv = np.stack([(i + .5 + X * .5 * .985) / 11, (j + .5 + Z * .5 * .985) / 8], -1)
            F = grid_faces(n, n)
            if (i, j) in broken:                                             # 磕掉一角，露出灰
                k = broken[(i, j)]
                cx, cz = P[..., 0].ravel()[F].mean(1), P[..., 2].ravel()[F].mean(1)
                u, v = cx * (-1 if k % 2 else 1), cz * (-1 if k < 3 else 1)
                q = np.stack([cx, cx * 0, cz], -1)
                F = F[~(u + v > hw * 1.35 + .02 * noise(q, 40, k))]
            put('瓷砖', mesh('瓷砖', P, F, uv), tile, col, f, (a + (i + .5) * s, .0 + rng.normal(0, .0005), z0 + (j + .5) * s),
                (rng.normal(0, .0028), rng.normal(0, .0016), rng.normal(0, .0028)))


def toilet(B):
    """茅厕：红砖围墙半人多高，没有顶，门朝西。"""
    Q = LAYOUT['TOILET']
    r, H, t = Q['rect'], Q['height'], Q['wall']
    col = collection('茅厕')
    body = 20 * ROW
    d = Q['door']
    a, b = d['z'] - d['width'] / 2 - r['z0'], d['z'] + d['width'] / 2 - r['z0']
    L, W = r['z1'] - r['z0'], r['x1'] - r['x0']
    w = frame('茅厕西墙', col, (r['x0'], -r['z0'], 0), -90)
    n = frame('茅厕北墙', col, (r['x1'], -r['z0'], 0), 180)
    B.free_wall(col, w, L, body, t, [(a, b, -.01, body + .1)], toothed=(0, None))
    B.free_wall(col, n, W, body, t, toothed=(None, 1))
    cem = lib.roof_slab('矮墙压顶', .5)
    cap = lambda f, x0, x1, s: rbox('压顶', (x1 - x0, t + .05, .045), cem, col, f, ((x0 + x1) / 2, t / 2, body + .02), res=.013, r=.014, seed=s, rough=.005, chips=int((x1 - x0) * 9), chip_size=.045, big=.006)
    cap(w, -.02, a + .015, 1)
    cap(w, b - .015, L, 2)
    cap(n, 0, W - t - .03, 3)
    # 里头：两块青石板搭在坑上
    st = lib.bluestone('茅厕青石')
    for i, x in enumerate((-.24, .24)):
        rbox('踏脚石', (.27, .8, .08), st, col, None, (6.35 + x, -7.7, .03), res=.014, r=.014, seed=i + 2, rough=.004, chips=8, chip_size=.03)
    rbox('坑', (.24, .7, .02), lib.plain('坑', lib.lin(20, 16, 13)), col, None, (6.35, -7.7, .012), res=.05, r=.002)


def pigpen(B):
    G = LAYOUT['PIGPEN']
    r, t = G['rect'], G['wall']
    col = collection('猪圈')
    body = 15 * ROW
    L, W = r['z1'] - r['z0'], r['x1'] - r['x0']
    g = G['gate']
    a, b = g['z'] - g['width'] / 2 - r['z0'], g['z'] + g['width'] / 2 - r['z0']
    w = frame('猪圈西墙', col, (r['x0'], -r['z0'], 0), -90)
    n = frame('猪圈北墙', col, (r['x1'], -r['z0'], 0), 180)
    B.free_wall(col, w, L, body, t, [(a, b, -.01, body + .1)], toothed=(0, None))
    B.free_wall(col, n, W, body, t, toothed=(None, 1))
    cem = lib.roof_slab('矮墙压顶', .5)
    cap = lambda f, x0, x1, s: rbox('压顶', (x1 - x0, t + .05, .05), cem, col, f, ((x0 + x1) / 2, t / 2, body + .022), res=.013, r=.016, seed=s, rough=.005, chips=int((x1 - x0) * 9), chip_size=.045, big=.007)
    cap(w, -.02, a + .015, 11)
    cap(w, b - .015, L - .01, 12)
    cap(n, 0, W - t - .03, 13)
    # 小木栅门，关着
    wd = lib.wood('栅门木', lib.lin(130, 104, 76), lib.lin(50, 38, 30), 1.2, .85, grime=(0, .5))
    m = (a + b) / 2
    wdt = b - a - .03
    rng = np.random.default_rng(6)
    for i in range(6):
        rbox('栅条', (.052 + rng.uniform(-.006, .008), .02, .86 + rng.uniform(-.05, .04)), wd, col, w, (m - wdt / 2 + .03 + i * (wdt - .06) / 5, .085, .49), (0, rng.normal(0, .012), 0), res=.011, r=.004, seed=i, rough=.0014, chips=5)
    for z in (.26, .74):
        rbox('横木', (wdt, .024, .058), wd, col, w, (m, .108, z), (0, rng.normal(0, .01), 0), res=.011, r=.004, seed=int(z * 50), rough=.0014, chips=5)
    rbox('斜木', (.66, .02, .05), wd, col, w, (m, .13, .5), (0, .72, 0), res=.011, r=.004, seed=44, rough=.0014, chips=4)
    wire = lib.plain('铁丝', lib.lin(84, 62, 50), .6, Metallic=.6)
    for z in (.28, .72):
        an = np.linspace(0, 2 * np.pi * 3, 60)
        P, F, U = tube(np.stack([.028 * np.cos(an), .034 * np.sin(an), an * .0011], -1), .0018, 5)
        put('铁丝', mesh('铁丝', P, F), wire, col, w, (a + .006, .10, z))
    shed(col, G, r)
    mud(col, r, t)
    trough(col, G)
    straw(col, G, r)


def shed(col, G, r):
    """矮棚子：两根木柱、一根横梁、石棉瓦，往院子这边低"""
    s = G['shed']
    wd = lib.wood('棚子木', lib.lin(118, 92, 66), lib.lin(46, 34, 26), 1.2, .88)
    y0, y1 = -r['z1'] + .26, -r['z0'] - .26
    xa = s['x0'] + .06
    for i, y in enumerate((y0 + .05, y1 - .05)):
        t = np.linspace(0, 1, 24)
        P, F, U = tube(np.stack([.018 * np.sin(t * 4 + i), .014 * np.sin(t * 5 + 2 * i), t * (s['low'] - .07)], -1), .043 - .008 * t, 18)
        P = P + .003 * np.stack([noise(P * [1, 1, .2], 30, k) for k in range(3)], -1)
        put('棚柱', mesh('棚柱', P, F, U), wd, col, None, (xa, y, 0))
    t = np.linspace(0, 1, 30)
    for x, z, rr in ((xa, s['low'] - .04, .042), (r['x1'] - .04, s['high'] - .05, .036), ((xa + r['x1']) / 2, (s['low'] + s['high']) / 2 - .045, .034)):
        P, F, U = tube(np.stack([x + .015 * np.sin(t * 5), -r['z1'] - .02 + (r['z1'] - r['z0'] + .04) * t, z + .012 * np.sin(t * 4 + 1)], -1), rr, 16)
        P = P + .003 * np.stack([noise(P * [1, .2, 1], 30, k) for k in range(3)], -1)
        put('棚梁', mesh('棚梁', P, F, U), wd, col, None)
    m = lib.asbestos()
    ax, bx = s['x0'] - .13, r['x1'] + .03
    slope = (s['high'] - s['low']) / (r['x1'] - s['x0'])
    ys = -r['z1'] - .02
    LL = r['z1'] - r['z0'] + .08
    n = 4
    sw = LL / n + .06
    rng = np.random.default_rng(14)
    for i in range(n):
        ny, nx = 150, 60
        V, U = np.meshgrid(np.linspace(0, sw, ny), np.linspace(0, 1, nx), indexing='ij')
        yy = ys + i * (LL / n) + V
        ph = 2 * np.pi * yy / .1225
        q = np.stack([U, yy, U * 0 + i], -1)
        x = ax + (bx - ax) * U + (.012 * fbm(q * [0, 1, 0], 9, 4, i) + rng.normal(0, .012)) * (U < .02)
        z = s['low'] + (x - s['x0']) * slope + .021 * np.cos(ph) + .006 + (i % 2) * .007 + .004 * fbm(q, 2, 3, 5)
        top = np.stack([x, yy, z + .006], -1)
        bot = np.stack([x, yy, z], -1)
        A = np.concatenate([top, bot[:, ::-1]], 1)
        A = np.concatenate([A, A[:, :1]], 1)
        # 缺一个角
        F = grid_faces(ny, A.shape[1])
        c = A.reshape(-1, 3)[F].mean(1)
        if i == 0:
            F = F[~((c[:, 0] - ax) + (c[:, 1] - ys) * .8 < .16 + .02 * noise(c, 30, 1))]
        put('石棉瓦', mesh('石棉瓦', A, F, attrs={'low': np.clip(-np.cos(np.concatenate([ph, ph, ph[:, :1]], 1)), 0, 1)}), m, col, None, rot=(0, 0, 0))
    B = Bricks(lib.old_brick('压瓦的砖', pale=.3), None, tag='压瓦砖', seed=2)
    f = frame('瓦上的砖', col, (0, 0, 0))
    for x, y, an in ((6.45, -4.0, .25), (6.6, -5.05, 1.35)):
        B.one(col, f, (x, y, s['low'] + (x - s['x0']) * slope + .062), (0, -math.atan(slope), an))


def mud_height(X, Y, seed=5):
    q = np.stack([X, Y, X * 0], -1)
    h = .030 * fbm(q, 2.3, 4, seed) + .014 * fbm(q, 9, 4, seed + 1)
    rng = np.random.default_rng(seed)
    for _ in range(210):                                                     # 蹄子印：两瓣
        x, y, a = rng.uniform(X.min(), min(X.max(), 6.3)), rng.uniform(Y.min(), Y.max()), rng.uniform(0, 6.28)
        k = (np.abs(X - x) < .07) & (np.abs(Y - y) < .07)
        if not k.any():
            continue
        u = (X[k] - x) * math.cos(a) + (Y[k] - y) * math.sin(a)
        v = -(X[k] - x) * math.sin(a) + (Y[k] - y) * math.cos(a)
        d = np.minimum((u / .034) ** 2 + ((v - .016) / .0135) ** 2, (u / .034) ** 2 + ((v + .016) / .0135) ** 2)
        h[k] += -.022 * np.exp(-d ** 1.5) + .009 * np.exp(-((np.sqrt((u / .05) ** 2 + (v / .044) ** 2) - 1) / .25) ** 2)
    return h


def mud(col, r, t):
    x0, x1, y0, y1 = r['x0'] + t - .03, r['x1'] + .05, -r['z1'] - .02, -r['z0'] - t + .03
    res = .007
    X, Y = np.meshgrid(np.linspace(x0, x1, int((x1 - x0) / res)), np.linspace(y0, y1, int((y1 - y0) / res)), indexing='ij')
    h = mud_height(X, Y) + .012 * (sample('polyhaven/brown_mud_02_disp.jpg', X / 1.2, Y / 1.2) - .5)
    lvl = -.013
    dry = smooth(6.0, 6.4, X)
    h = h + .035 * dry
    wet = smooth(.012, -.002, h - lvl) * (1 - dry)
    Z = np.maximum(h, lvl) + .045
    obj('猪圈烂泥', mesh('烂泥', np.stack([X, Y, Z], -1), grid_faces(*X.shape), attrs={'wet': wet}), lib.sty_mud(), col)


def trough(col, G):
    q = G['trough']
    L = q['z1'] - q['z0']
    prof = [(.02, 0), (0, .02), (-.004, .16), (0, .27), (.012, .285), (.048, .285), (.06, .27), (.07, .17), (.10, .115), (.17, .105)]
    P, F = loft_rect(prof, L, .36, .05, 200, 3, .0065)
    f = (q['x'], -(q['z0'] + q['z1']) / 2, .03)
    put('石食槽', mesh('石食槽', P, F), lib.bluestone(), col, None, f, (0, 0, .03))
    X, Y = np.meshgrid(np.linspace(-.112, .112, 60), np.linspace(-L / 2 + .068, L / 2 - .068, 120), indexing='ij')
    z = .186 + .003 * fbm(np.stack([X, Y, X * 0], -1), 14, 4, 3)
    m = lib.M('泔水')
    p = m.pos()
    c = m.mix(m.step(m.noise(p, 26, 6, .7), .45, .62), lib.lin(92, 74, 48), lib.lin(168, 146, 104))
    m = m.done(m.bsdf(c, .22, m.bump(m.noise(p, 60, 5, .7), .003), **{'Specular_IOR_Level': .5}))
    put('泔水', mesh('泔水', np.stack([X, Y, z], -1), grid_faces(60, 120)), m, col, None, f, (0, 0, .03))


def straw(col, G, r):
    """棚子底下铺的麦秸，泥地上也散着些"""
    rng = np.random.default_rng(15)
    g = Merge()
    x0, x1, y0, y1 = 6.02, r['x1'] - .02, -r['z1'] + .05, -r['z0'] - .30
    n = 5200
    for i in range(n):
        out = i > n * .92
        x = rng.uniform(5.45, 6.1) if out else x1 - (x1 - x0) * rng.random() ** .85
        y = rng.uniform(y0, y1)
        L = rng.uniform(.05, .20)
        t = np.linspace(0, 1, 5)
        k = rng.uniform(-.35, .35) * L
        path = np.stack([L * (t - .5), k * np.sin(t * np.pi), t * 0], -1)
        z = .058 if out else .075 + .085 * rng.random() * smooth(0, .35, np.array(x - x0))
        P, F, U = tube(path, .0017, 4, False)
        g.add(P, F, tag=rng.random(), M=(euler(0, rng.normal(0, .03 if out else .16), rng.uniform(0, 6.28)), (x, y, float(z))))
    put('麦秸铺', g.mesh('麦秸铺'), lib.fiber('麦秸铺', lib.lin(168, 132, 74), lib.lin(222, 192, 128), .55, .35), col, None)


def build():
    screen_wall()
    B = Bricks(lib.old_brick('矮墙砖', pale=.3), lib.mortar('矮墙灰缝'), decay=(.35, .2), tag='矮墙砖', seed=51)
    toilet(B)
    pigpen(B)
