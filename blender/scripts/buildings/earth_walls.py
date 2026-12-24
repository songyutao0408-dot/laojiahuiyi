"""夯土院墙：一版版夯起来的层次、雨水冲的沟、墙根碱掉一圈、墙头长草；加上破铁门。"""
import math

import numpy as np

from core.shapes import Merge, euler, frame, put, rbox, tube
from core.util import LAYOUT, collection, fbm, grid_faces, mesh, noise, obj, sample, smooth
from materials import lib


def wall(col, q, mat, seed, res=.014):
    r = q['rect']
    x0, x1, y0, y1 = r['x0'], r['x1'], -r['z1'], -r['z0']
    along_x = x1 - x0 > y1 - y0
    L, W = (x1 - x0, y1 - y0) if along_x else (y1 - y0, x1 - x0)
    H = q['height']
    # 断面：一侧墙根 → 墙头 → 另一侧墙根
    nh, nt = int(H / res), int(W / res)
    side = np.linspace(-.06, 1, nh)
    c = np.linspace(-1, 1, nt)[1:-1]
    S = np.r_[np.full(nh, -1.), c, np.full(nh, 1.)]
    Z = np.r_[side, np.ones(nt - 2), side[::-1]]
    ns = int(L / res)
    e = np.linspace(0, 1, 14) ** 1.6 * .12
    s = np.r_[e, np.linspace(.12, L - .12, ns)[1:-1], L - e[::-1]]
    A, S2 = np.meshgrid(s, S, indexing='ij')
    Z2 = np.broadcast_to(Z, A.shape) * H
    end = np.minimum(A, L - A)
    close = (1 - (1 - np.clip(end / .10, 0, 1)) ** 3.2) ** (1 / 3.2)              # 两头收圆
    top = np.broadcast_to((np.abs(S) < 1) | (Z >= 1), A.shape)
    q3 = np.stack([A, S2 * W / 2, Z2], -1) + seed * 13.1
    crown = .055 * fbm(np.stack([A, A * 0, A * 0], -1) + seed, 1.1, 5, 3) - .05 * np.abs(S2) ** 4 * (Z2 > H * .9)
    zz = Z2 + crown * smooth(H * .72, H, Z2) + .018 * fbm(q3, 6, 4, 8) * top
    # 每一版约 20 cm，版缝往里凹
    lay = Z2 / .205 + .10 * noise(q3 * [1, .3, 0], .8, 4)
    f = np.abs(lay - np.round(lay))
    seam = np.exp(-(f / .055) ** 2) * smooth(-.35, .25, fbm(q3 * [.5, 1, 1], 2.2, 3, 6))
    half = W / 2 * (1 - .10 * Z2 / H)                                       # 下宽上窄
    out = .020 * fbm(q3, .9, 4, 1) + .010 * fbm(q3, 5, 5, 2) + .0035 * noise(q3, 45, 3) - .013 * seam
    # 雨水沟：从墙头往下，越往下越浅
    gx = np.stack([A + .03 * noise(q3 * [0, 0, 1], 3, 2), S2 * 3, A * 0], -1) + seed * 3.7
    g = np.abs(noise(gx, 2.6, 12) + .4 * noise(gx, 7.0, 13))
    gully = np.exp(-(g / .085) ** 2) * smooth(H * (.35 + .25 * noise(gx, 1.3, 5)), H, Z2)
    out -= .040 * gully
    # 墙根碱得凹进去，底下堆着掉下来的土
    root = np.exp(-((Z2 - .24) / .15) ** 2) * smooth(-.5, .3, fbm(q3 * [1, 1, 0], 1.4, 4, 9))
    out -= .055 * root
    out += .075 * np.exp(-np.maximum(Z2, 0) / .055) * (.7 + .5 * noise(q3 * [1, 1, 0], 4, 7))
    # 掉块
    out += .016 * (sample('polyhaven/excavated_soil_wall_disp.jpg', (A + S2 * 2) / 1.3, Z2 / 1.3) - .5) + .010 * (sample('polyhaven/brown_mud_dry_disp.jpg', (A + S2) / .9, Z2 / .9) - .5)
    ch = smooth(.28, .40, fbm(q3, 1.9, 6, 21, .62))
    out -= .022 * ch
    zz = zz - .03 * gully * top
    P = np.stack([A, S2 * half * close + np.sign(S2) * out * close, zz], -1)
    P[..., 0] += np.where(A < L / 2, -1, 1) * (1 - np.clip(end / .10, 0, 1)) * out * .7
    deep = np.clip(.55 * seam + .75 * gully + .45 * root, 0, 1)
    if along_x:
        P = P + [x0, (y0 + y1) / 2, 0]
    else:
        P = np.stack([-P[..., 1] + (x0 + x1) / 2, P[..., 0] + y0, P[..., 2]], -1)
    obj('土墙_' + q['id'], mesh('土墙', P, grid_faces(len(s), len(S), flip=False), attrs={'deep': deep}), mat, col)
    mid = len(S) // 2
    return P[:, nh - 2:nh + nt, :]                                          # 墙头那一条，种草用


def tuft(rng, n, h, dry):
    g = Merge()
    for i in range(n):
        L = h * rng.uniform(.45, 1.1)
        t = np.linspace(0, 1, 8)
        a = rng.uniform(0, 6.28)
        lean = rng.uniform(.1, .75) * L
        w = rng.uniform(.0014, .0032) * (1 - t ** 1.6) + .0002
        d, sd = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        b = rng.normal(0, .018, 2)
        c = b + np.outer(t ** 1.9 * lean, d)
        P = np.stack([np.c_[c + sd * w[:, None], L * t * (1 - .28 * t * lean / L)], np.c_[c, L * t * (1 - .28 * t * lean / L) - w * .5], np.c_[c - sd * w[:, None], L * t * (1 - .28 * t * lean / L)]], 1)
        U = np.stack(np.meshgrid(t, [0, .5, 1], indexing='ij')[::-1], -1)
        g.add(P, grid_faces(8, 3), U, tag=rng.random())
        if rng.random() < .16:                                                # 狗尾草的穗
            e = P[-1, 1]
            q = np.linspace(0, 1, 7)
            path = e + np.stack([q * .035 * d[0], q * .035 * d[1], .015 * q - .02 * q ** 2], -1)
            V, F, W = tube(path, .0035 * np.sin(np.pi * (q * .85 + .1)) + .0004, 6)
            g.add(V, F, np.full((len(V), 2), .9), tag=.1)
    return g


def grass(col, strips):
    rng = np.random.default_rng(77)
    mats = [lib.grass('枯墙头草', lib.lin(168, 146, 92), lib.lin(196, 172, 116)), lib.grass()]
    ms = []
    for i in range(12):
        me = tuft(rng, rng.integers(26, 60), rng.uniform(.16, .36), i % 2).mesh(f'草{i}')
        me.materials.append(mats[0 if i % 3 else 1])
        ms.append(me)
    for P in strips:
        L = np.linalg.norm(P[-1, 0] - P[0, 0])
        for _ in range(int(L * 15)):
            i, j = rng.integers(6, P.shape[0] - 6), rng.integers(2, P.shape[1] - 2)
            p = P[i, j]
            if noise(p[None], .9, 5)[0] < -.28 + .5 * (rng.random() - .5):
                continue
            s = rng.uniform(.6, 1.25)
            obj('墙头草', ms[rng.integers(12)], None, col, (p[0], p[1], p[2] - .012), (rng.normal(0, .12), rng.normal(0, .12), rng.uniform(0, 6.28)), (s, s, s))


def gate():
    """双开破铁门：下半截铁皮加两道筋，上半截尖头铁栏杆。向院里半开。"""
    G = LAYOUT['GATE']
    col = collection('大门')
    w = (G['z1'] - G['z0'])
    f = frame('大门', col, (G['x'], -(G['z0'] + G['z1']) / 2, 0), -90)      # 正面朝西
    paint = lib.painted_rust('大门漆', keep=.62)
    bar = lib.painted_rust('大门栏杆', lib.lin(36, 58, 46), keep=.5)
    rust = lib.painted_rust('锈铁', lib.lin(70, 46, 34), keep=.1)
    H, W = G['height'], w / 2 - .055
    for k, (sg, ang) in enumerate(((1, 58), (-1, 40))):
        # 门轴：埋在土墙里的一根角铁
        rbox('门轴铁', (.05, .05, H + .1), rust, col, f, (-sg * (w / 2 - .018), .02, H / 2), res=.03, r=.004, seed=k, rough=.0012)
        p = frame('门扇', col, (-sg * (w / 2 - .055), 0, .05), sg * ang)
        p.parent = f
        X = lambda u: sg * u
        for i, u in enumerate((.02, W - .02)):
            rbox('门边', (.04, .034, H - .22), bar, col, p, (X(u), 0, (H - .22) / 2), res=.015, r=.004, seed=i + 4 * k, rough=.0008)
        for i, z in enumerate((.02, .98, H - .30)):
            rbox('门横', (W - .08, .032, .04), bar, col, p, (X(W / 2), 0, z), res=.015, r=.004, seed=i + 9 + 4 * k, rough=.0008)
        # 铁皮：年头久了坑坑洼洼，底边锈穿
        nx, nz = 150, 150
        U, V = np.meshgrid(np.linspace(.03, W - .03, nx), np.linspace(.03, .97, nz), indexing='ij')
        P0 = np.stack([X(U), U * 0 + k * 3, V], -1)
        Y = -.012 + .010 * fbm(P0, 2.3, 3, 4) + .006 * np.exp(-((noise(P0, 3.3, 8) - .55) / .15) ** 2)
        F = grid_faces(nx, nz)
        cx, cz = U.ravel()[F].mean(1), V.ravel()[F].mean(1)
        hole = fbm(np.stack([cx, cx * 0 + k, cz], -1), 9, 4, 6) + .55 * np.exp(-(cz - .03) / .035) > .62
        put('门板铁皮', mesh('铁皮', np.stack([X(U), Y, V], -1), F[~hole]), paint, col, p)
        for z in (.34, .67):                                                # 两道筋（朝院里那面）
            rbox('加强筋', (W - .07, .022, .034), bar, col, p, (X(W / 2), .010, z), res=.012, r=.004, seed=int(z * 100), rough=.0008)
        n = 8
        for i in range(n):
            u = .02 + (W - .04) * (i + 1) / (n + 1)
            top = H - .10 + .012 * math.sin(i * 2.1)
            bend = .010 * math.sin(i * 3.3 + k)
            P, F, U2 = tube([(X(u), 0, .98), (X(u) + bend, bend, 1.35), (X(u), 0, top)], .0075, 10)
            put('栏杆', mesh('栏杆', P, F, U2), bar, col, p)
            P, F, U2 = tube([(X(u), 0, top - .005), (X(u), 0, top + .012), (X(u), 0, top + .03), (X(u), 0, top + .095)], [.008, .014, .0155, .0006], 8)
            put('枪尖', mesh('枪尖', P, F, U2), bar, col, p)
        a = np.linspace(0, 2 * np.pi, 40)
        for sy in (-1, 1):
            rbox('门环座', (.06, .008, .06), rust, col, p, (X(W - .10), sy * .022, 1.0), res=.006, r=.003, rough=.0006)
            P, F, U2 = tube(np.stack([.042 * np.sin(a), a * 0, .042 * np.cos(a) - .036], -1), .0055, 8, False)
            put('门环', mesh('门环', P, F, U2), rust, col, p, (X(W - .10), sy * .036, 1.0), (sy * -.1, 0, 0))
        for z in (.25, 1.35):
            P, F, U2 = tube([(0, 0, -.05), (0, 0, .05)], .017, 14)
            put('合页', mesh('合页', P, F, U2), rust, col, p, (X(-.004), .012, z))


def build():
    col = collection('土墙')
    mat = lib.rammed_earth()
    strips = [wall(col, q, mat, i + 1) for i, q in enumerate(LAYOUT['EARTH_WALLS'])]
    grass(collection('墙头草'), strips)
    gate()
