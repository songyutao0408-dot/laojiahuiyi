"""东北屋：当仓库用。一溜石灰大缸装着粮食，每口贴一张红纸；南窗下一张木床；墙角蛛网、墙上壁虎。"""
import math

import numpy as np

from core.shapes import Merge, eulers, lathe, put, rbox, scatter, tube
from core.util import LAYOUT, collection, fbm, grid_faces, mesh, noise, rounded_box, smooth
from materials import indoor, lib
from rooms import appliances as ap
from rooms import bedding as bd
from rooms import shell as sh
from rooms.furniture import board

H, E = LAYOUT['NORTH_HOUSE'], LAYOUT['EAST_ROOM']
FL, D, W, TOP = H['floor'], E['size']['d'], E['size']['w'], E['size']['h']
OX = E['origin']['x']
VR, VH = E['vat']['r'], E['vat']['h']
L = lib.lin
OUT = [(0, 0), (.285, 0), (.300, .012), (.345, .16), (.395, .42), (.418, .66), (.412, .83), (.405, .872), (VR - .004, .888), (VR, .905), (VR, .932), (VR - .010, VH)]
IN = [(.385, VH), (.372, .930), (.368, .86), (.375, .66), (.350, .42), (.30, .16), (0, .10)]


def hole(o):
    c = W - (o['x'] - OX)
    z = o.get('sill', 0)
    return c - o['width'] / 2, c + o['width'] / 2, z, z + o['height']


def shell(col, f):
    r = H['rooms'][1]
    wash, da = indoor.old_wash('屋里旧大白', FL), indoor.dado('水泥墙裙', FL)
    sh.wall('东屋北墙', col, sh.sub('东屋北墙', col, f, (0, 0, 0)), W, TOP, wash, da, seed=11)
    sh.wall('东屋西墙', col, sh.sub('东屋西墙', col, f, (0, -D, 0), 90), D, TOP, wash, da, seed=12)
    sh.wall('东屋东墙', col, sh.sub('东屋东墙', col, f, (W, 0, 0), -90), D, TOP, wash, da, seed=13)
    d, w = hole(r['door']), hole(r['windows'][0])
    s = sh.sub('东屋南墙', col, f, (W, -D, 0), 180)
    sh.wall('东屋南墙', col, s, W, TOP, wash, da, [d, w], seed=14, gaps=[d[:2]])
    sh.reveal(col, s, *w, .105, lib.limewash('窗洞抹灰'), lib.cement('屋里窗台'))
    sh.ceiling('东屋顶棚', col, f, 0, W, -D, 0, TOP, indoor.old_wash('顶棚白灰', FL), 5)
    dx = r['door']['x'] - OX
    sh.floor(col, f, 0, W, -D - .02, 0, [((dx, -D), (dx, -2.2), .45), ((dx, -2.2), (1.4, -1.5), .4), ((dx, -2.2), (4.2, -1.5), .4)], seed=9)


def lid(col, f, z, seed, R=VR + .03):
    """圆木盖：几块板拼的，底下两道带，上头一个把手"""
    m = lib.wood('粮缸木盖', L(150, 116, 78), L(72, 50, 32), 1.2, .72)
    rng = np.random.default_rng(seed)
    e = np.r_[-R + .004, np.sort(rng.uniform(-.03, .03, 5)) + np.linspace(-R, R, 7)[1:-1], R - .004]
    e.sort()
    t = .022
    for i, (a, b) in enumerate(zip(e[:-1] + .0015, e[1:] - .0015)):
        x = np.linspace(a, b, 14)
        Y = np.sqrt(np.maximum(R * R - x * x, 1e-5))
        k = 44
        lp = np.concatenate([np.stack([np.linspace(-1, 1, k), np.full(k, t / 2)], -1), np.stack([np.linspace(1, -1, k), np.full(k, -t / 2)], -1)])
        P = np.stack([np.broadcast_to(x[:, None], (14, 2 * k)), Y[:, None] * lp[:, 0], np.broadcast_to(lp[:, 1], (14, 2 * k))], -1).copy()
        ed = np.minimum(np.minimum(x - a, b - x)[:, None], Y[:, None] * (1 - np.abs(lp[:, 0])))
        P[..., 2] *= 1 - .35 * np.exp(-ed / .003)
        P[..., 2] += .0022 * fbm(P * [3, .6, 1] + i * 3, 6, 4, seed + i) + rng.normal(0, .0012)
        c0, c1 = P[:1] * [1, 1, .0], P[-1:] * [1, 1, .0]
        P = np.concatenate([c0, P, c1])
        put('缸盖板', mesh('缸盖板', P.transpose(1, 0, 2), grid_faces(2 * k, 16, wrap_u=True, flip=True)), m, col, f, (0, 0, z + t / 2))
    for y in (-.17, .17):
        rbox('缸盖带', (2 * math.sqrt(R * R - y * y) - .10, .036, .020), m, col, f, (0, y, z + t + .009), res=.016, r=.004, seed=seed + 7, rough=.001, chips=4)
    rbox('缸盖把', (.15, .030, .034), m, col, f, (0, 0, z + t + .016), res=.012, r=.009, seed=seed, rough=.001, chips=2)


def seed_shape(kind):
    """一粒粮食"""
    a, t = np.meshgrid(np.linspace(0, 2 * np.pi, 8, endpoint=False), np.linspace(0, 1, 6), indexing='ij')
    s = np.sin(np.pi * np.clip(t, .02, .98)) ** .6
    if kind == 'wheat':
        P = np.stack([(t - .5) * .0068, s * .0017 * np.cos(a), s * .0016 * np.sin(a) - .0005 * (np.sin(a) > .9) * s], -1)
    elif kind == 'corn':
        w = np.interp(t, [0, .25, .8, 1], [.0014, .0030, .0043, .0030])
        P = np.stack([(t - .5) * .0098, w * np.cos(a), .0021 * np.interp(t, [0, .3, .85, 1], [.5, 1, .9, .4]) * np.sin(a)], -1)
    else:
        P = np.stack([(t - .5) * .0050, s * .0019 * np.cos(a), s * .0019 * np.sin(a)], -1)
    return P, grid_faces(8, 6, wrap_u=True)


GRAIN = {'wheat': (L(176, 124, 62), L(214, 168, 100), 26000), 'corn': (L(214, 134, 22), L(240, 188, 66), 13500), 'mungbean': (L(52, 74, 28), L(104, 124, 54), 30000)}


def heap(X, Y, seed, z0):
    r = np.hypot(X, Y)
    q = np.stack([X, Y, X * 0 + seed], -1)
    return z0 + .050 * (1 - (r / .37) ** 2) + .020 * noise(q, 4, seed) + .004 * noise(q, 18, seed)


def filling(col, f, kind, seed):
    z0 = VH - .13
    A, T = np.meshgrid(np.linspace(0, 2 * np.pi, 90), np.linspace(0, 1, 50), indexing='ij')
    X, Y = T * .374 * np.cos(A), T * .374 * np.sin(A)
    base = mesh('粮食面', np.stack([X, Y, heap(X, Y, seed, z0) - (.0025 if kind in GRAIN else 0)], -1), grid_faces(90, 50))
    rng = np.random.default_rng(seed)
    if kind in GRAIN:
        a, b, n = GRAIN[kind]
        put('粮食底', base, lib.plain('粮食底_' + kind, tuple(x * .35 for x in a[:3]) + (1,)), col, f)
        r, t = .370 * np.sqrt(rng.random(n)), rng.uniform(0, 6.283, n)
        x, y = r * np.cos(t), r * np.sin(t)
        P = np.stack([x, y, heap(x, y, seed, z0) + rng.uniform(-.001, .0022, n)], -1)
        put('粮食粒', scatter('粮食粒', seed_shape(kind), P, eulers(np.stack([rng.uniform(0, 6.28, n), rng.normal(0, .35, n), rng.uniform(0, 6.28, n)], -1)), rng.uniform(.82, 1.15, n)), indoor.grain('粮食_' + kind, a, b), col, f)
    elif kind == 'cotton':
        m = indoor.fluff()
        g = Merge()
        A, T = np.meshgrid(np.linspace(0, 2 * np.pi, 64, endpoint=False), np.linspace(.001, np.pi - .001, 40), indexing='ij')
        U = np.stack([np.sin(T) * np.cos(A), np.sin(T) * np.sin(A), np.cos(T)], -1)
        for i in range(150):
            rr, a = .33 * math.sqrt(rng.random()), rng.uniform(0, 6.28)
            s = rng.uniform(.040, .075)
            P = U * s * (1 + .55 * fbm(U + i * 3.1, 1.7, 5, i) + .10 * np.abs(noise(U + i * 1.7, 6, i)) + .05 * noise(U + i, 13, i))[..., None]
            g.add(P + [rr * math.cos(a), rr * math.sin(a), VH - .07 + .17 * (1 - (rr / .36) ** 2) - rng.uniform(0, .05)], grid_faces(64, 40, wrap_u=True), tag=rng.random())
        put('棉花', g.mesh('棉花'), m, col, f)
    else:
        a, b, s = {'sesame': (L(206, 184, 140), L(234, 220, 184), .0032), 'rapeseed': (L(28, 18, 14), L(70, 42, 28), .0024)}[kind]
        put('粮食面', base, indoor.grain('粮食_' + kind, a, b, .45, s), col, f)


def ladle(col, f, kind, seed, rot):
    """舀粮食的葫芦瓢，半埋在粮食里"""
    t, u = np.meshgrid(np.linspace(0, 1, 70), np.linspace(-1, 1, 40), indexing='ij')
    x = -.13 + .30 * t
    w = .082 * np.sqrt(np.clip(1 - ((x + .045) / .086) ** 2, 0, 1)) * (x < .02) + np.where(x >= .02, .050 * np.exp(-(x - .02) / .045) + .013, 0)
    w = np.where(x < .02, np.maximum(w, .001), w) * np.minimum(1, (1 - t) / .03 + .25)
    a = np.pi / 2 * u
    P = np.stack([x, w * np.sin(a), -w * np.cos(a) * .92], -1)
    q = P + [0, 0, .004]
    q[..., 1] *= .955
    q[..., 2] *= .95
    g = Merge()
    g.add(P, grid_faces(70, 40), tag=0)
    g.add(q, grid_faces(70, 40, flip=True), tag=1)
    r = sh.sub('瓢', col, f, (.06, -.05, VH - .045), rot)
    o = put('葫芦瓢', g.mesh('葫芦瓢'), lib.gourd(), col, r, (0, 0, 0), (.10, -.12, 0))
    a, b, _ = GRAIN[kind]
    rng = np.random.default_rng(seed)
    n = 900
    rr, tt = .070 * np.sqrt(rng.random(n)), rng.uniform(0, 6.283, n)
    T = np.stack([-.045 + rr * np.cos(tt), rr * np.sin(tt), -.010 + .012 * (1 - (rr / .07) ** 2) + rng.uniform(-.004, .002, n)], -1)
    put('瓢里粮食', scatter('瓢里粮食', seed_shape(kind), T, eulers(rng.uniform(0, 6.28, (n, 3)))), indoor.grain('粮食_' + kind, a, b), col, r, (0, 0, 0), (.10, -.12, 0))


def label(col, f, i, n, ang):
    """缸身上贴的红纸，顺着缸面弯"""
    w, h = .165, .165 * (2 if n == 2 else 2.72)
    r = np.interp
    U, V = np.meshgrid(np.linspace(0, 1, 30), np.linspace(0, 1, 60), indexing='ij')
    z = .60 + (V - .5) * h + .004 * (U - .5)
    R = np.interp(z, [p[1] for p in OUT[1:]], [p[0] for p in OUT[1:]])
    q = np.stack([U, V, U * 0 + i * 2.3], -1)
    e = np.minimum(np.minimum(U, 1 - U) * w, np.minimum(V, 1 - V) * h)
    R = R + .010 + .0025 * fbm(q, 5, 4, i) + .016 * np.exp(-np.hypot((U - (i % 2)) * w, (V - (0 if i % 3 else 1)) * h) / .022) + .002 * np.exp(-e / .006)
    a = ang + (U - .5) * w / .41
    put('粮缸红纸', mesh('粮缸红纸', np.stack([R * np.cos(a), R * np.sin(a), z], -1), grid_faces(30, 60), np.stack([U, V], -1)), lib.paper(f'粮缸红纸{i}', f'painted/grain_{i}.png'), col, f)


def sack(col, f, z):
    """叠了两折压在盖子上的麻袋，边搭下来"""
    m = lib.rag('麻袋', L(168, 136, 92), .30)
    for k, (w, d, ox, oy) in enumerate(((.92, .56, .02, .03), (.60, .50, -.05, .0))):
        X, Y = np.meshgrid(np.linspace(-w / 2, w / 2, 130), np.linspace(-d / 2, d / 2, 90), indexing='ij')
        q = np.stack([X, Y, X * 0 + k * 4], -1)
        r = np.hypot(X + ox, Y + oy)
        o = np.clip(r - .455, 0, None)
        e = np.minimum(w / 2 - np.abs(X), d / 2 - np.abs(Y))
        Z = z + .030 + .024 * k * smooth(0, .03, e) + .010 * fbm(q, 4, 4, 3) + .010 * np.exp(-np.abs(noise(q, 4, 8)) / .1) - 1.05 * o - .018 * np.exp(-e / .02) * (1 - k * .4)
        s = np.where(r > .455, (.455 + .25 * o) / np.maximum(r, .01), 1)
        put('麻袋', mesh('麻袋', np.stack([(X + ox) * s, (Y + oy) * s, Z], -1), grid_faces(130, 90)), m, col, f, (0, 0, 0), (0, 0, .35 + .25 * k))


def vats(col, f):
    mats = indoor.lime_vat()
    ms = []
    for i in range(4):
        P, F, U, A, Z = lathe(OUT + IN, 230, 150, .006, 60 + i, fine=.002)
        n = np.stack([np.cos(A) * 2, np.sin(A) * 2, Z * 4], -1) + i * 7
        k = 1 + (.022 * fbm(n, 1.3, 5, i) + .008 * noise(n, 7, i)) * smooth(.12, .3, np.hypot(P[..., 0], P[..., 1]))
        P = P * np.stack([k, k, k * 0 + 1], -1)
        me = mesh(f'石灰缸{i}', P, F, U)
        me.materials.append(mats)
        ms.append(me)
    rng = np.random.default_rng(6)
    for i, v in enumerate(E['vats']):
        ang = 0 if i < 4 else (-math.pi / 4 if i == 4 else -math.pi / 2)
        g = sh.sub('粮缸', col, f, (v['x'], -v['z'], 0))
        put('石灰大缸', ms[i % 4], None, col, g, (0, 0, 0), (0, 0, rng.uniform(0, 6.28)))
        label(col, g, i, len(v['label']), ang + rng.normal(0, .06))
        if v['fill'] in ('lid', 'sack'):
            q = sh.sub('盖', col, g, (rng.normal(0, .006), rng.normal(0, .006), 0), rng.uniform(0, 360) if v['fill'] == 'lid' else 20)
            lid(col, q, VH - .002, i * 3 + 1)
            if v['fill'] == 'sack':
                sack(col, g, VH + .02)
        else:
            filling(col, g, v['fill'], i + 2)
            if v['fill'] in ('wheat', 'corn'):
                ladle(col, g, v['fill'], i, 40 if v['fill'] == 'corn' else -65)
    for k, n, seed in (('corn', 60, 1), ('wheat', 160, 2)):                       # 缸边地上撒的
        r = np.random.default_rng(seed)
        c = next(v for v in E['vats'] if v['fill'] == k)
        T = np.stack([c['x'] + .42 + np.abs(r.normal(0, .16, n)), -c['z'] + r.normal(0, .22, n), np.full(n, .0045)], -1)
        a, b, _ = GRAIN[k]
        put('撒的粮食', scatter('撒的粮食', seed_shape(k), T, eulers(np.stack([r.uniform(0, 6.28, n), r.normal(0, .1, n), r.uniform(0, 6.28, n)], -1))), indoor.grain('粮食_' + k, a, b), col, f)


def bed(col, f):
    """南窗下的旧木床：床头朝西，老粗布床单，床尾叠两床被"""
    b = E['bed']
    x0, x1, w, h = b['x0'], b['x0'] + b['length'], b['width'], b['height']
    y0, y1 = -D + .05, -D + .05 + w
    yc, m = (y0 + y1) / 2, lib.wood('旧床木', L(116, 72, 42), L(46, 28, 18), 1.1, .5, gloss=.2)
    for x, top in ((x0 + .03, .98), (x1 - .03, .70)):                                # 床头、床尾
        for y in (y0 + .03, y1 - .03):
            board('床腿', .058, .058, top, m, col, f, (x, y, top / 2), 1, res=.02, chips=4)
            board('床腿顶', .070, .070, .022, m, col, f, (x, y, top + .008), 2, r=.008)
        board('床头横', .034, w - .11, .075, m, col, f, (x, yc, top - .06), 3, chips=4)
        board('床头横', .034, w - .11, .060, m, col, f, (x, yc, h - .02), 4, chips=4)
        n = 9
        for i in range(n):
            y = y0 + .16 + i * (w - .32) / (n - 1)
            board('床头棂', .020, .040, top - h - .10, m, col, f, (x, y, (top + h) / 2 - .045), 5 + i % 3, chips=1)
    for y in (y0 + .025, y1 - .025):
        board('床帮', x1 - x0 - .10, .034, .13, m, col, f, ((x0 + x1) / 2, y, h - .085), 8, chips=8)
    for i in range(11):
        board('床板', .145, w - .09, .018, m, col, f, (x0 + .14 + i * .172, yc, h - .03), 9 + i % 4, chips=0, res=.05)
    P, F, U = rounded_box((x1 - x0 - .09, w - .02, .075), .03, r=.034, seed=5, rough=.0004, big=.012)
    put('褥子', mesh('褥子', P, F, U), indoor.cotton('褥子布', L(128, 142, 160)), col, f, ((x0 + x1) / 2, yc, h + .018))
    nx, ny = 190, 170
    X, V = np.meshgrid(np.linspace(x0 + .07, x1 - .07, nx), np.linspace(0, w + .24, ny), indexing='ij')
    over = np.clip(V - (w - .02), 0, None)                                             # 床单朝外搭下来
    q = np.stack([X, V, X * 0], -1)
    fold = .012 * smooth(0, .15, over) * np.sin(X * 21 + 2.4 * noise(q, 2, 1))
    k = smooth(0, .05, over)
    Z = h + .066 + .006 * fbm(q, 3, 5, 3) + .006 * np.exp(-np.abs(noise(q * [1, .6, 1], 3.4, 4)) / .07) * (1 - k) - np.clip(over - .012, 0, None) - .006 * k
    Y = y0 + .01 + np.minimum(V, w - .02) + .022 * k + fold
    put('粗布床单', mesh('粗布床单', np.stack([X, Y, Z], -1), grid_faces(nx, ny)), indoor.homespun(), col, f)
    z = h + .070
    for i, (c, s) in enumerate((('绿', 61), ('大红', 62))):
        bd.quilt(col, f, (x1 - .40, yc + .02 - .03 * i, z + .080), (.56, 1.05, .16), c, s, math.pi + .03 * i)
        z += .148
    bd.pillow(col, f, (x0 + .27, yc + .05, h + .135), (.28, .56, .14), indoor.cotton('枕巾白', L(214, 200, 176)), 63, .05)


def web(col, f, c, dx, dy, dz, s, seed):
    """墙角一张网：三面墙上拉着线，一圈圈横丝往下坠，断了几根，挂着灰"""
    rng = np.random.default_rng(seed)
    g = Merge()
    c = np.array(c, float)
    ax = [np.array(v, float) for v in ((dx, 0, 0), (0, dy, 0), (0, 0, dz))]
    an = []
    for i in range(3):                                                              # 拉线的点沿着三面墙走一圈
        a, b = ax[i], ax[(i + 1) % 3]
        for t in np.linspace(0, 1, 6)[:-1]:
            v = a * (1 - t) + b * t
            an.append(c + v * s * rng.uniform(.75, 1.15) / np.linalg.norm(v) * (.8 + .2 * abs(1 - 2 * t)))
    an = np.array(an)
    hub = c + sum(ax) * s * .30

    def th(a, b, sag, r=.00042):
        t = np.linspace(0, 1, 9)
        p = a + np.outer(t, b - a)
        p[:, 2] -= sag * 4 * t * (1 - t)
        P, F, U = tube(p, r, 4, False)
        g.add(P, F, tag=rng.random())
    for a in an:
        th(hub, a, .006 * rng.random(), .0005)
    for k in np.linspace(.10, .92, 15):
        for i in range(len(an)):
            if rng.random() < .16:
                continue
            j = (i + 1) % len(an)
            d = k + rng.normal(0, .012)
            th(hub + (an[i] - hub) * d, hub + (an[j] - hub) * (k + rng.normal(0, .012)), .012 * k * rng.random())
    for _ in range(26):                                                             # 垂下来的灰穗
        i = rng.integers(len(an))
        p = hub + (an[i] - hub) * rng.random()
        ln = rng.uniform(.02, .10)
        t = np.linspace(0, 1, 10)
        P, F, U = tube(p + np.stack([.004 * np.sin(t * 9 + i), .004 * np.cos(t * 7), -ln * t], -1), .0011 * (1 - .7 * t) * (1 + .5 * np.sin(t * 40)), 5)
        g.add(P, F, tag=0)
    put('蛛网', g.mesh('蛛网'), indoor.cobweb(), col, f)


def gecko(col, f, u, v, ang, seed, bendy=.5):
    """趴在墙上的壁虎。f 是墙的坐标架（-y 朝屋里）"""
    m = indoor.gecko()
    r = sh.sub('壁虎', col, f, (u, -.030, v))
    r.rotation_euler = (math.pi / 2, -math.radians(ang), 0)                          # 局部 xy 贴墙、z 朝屋里
    r.rotation_mode = 'XYZ'
    g = Merge()
    n, k = 90, 26
    t = np.linspace(0, 1, n)
    x = .058 - .125 * t                                                             # 鼻尖 → 尾巴尖
    y = .010 * bendy * np.sin((t - .15) * 6.5) * smooth(.1, .6, t) + .014 * bendy * smooth(.55, 1, t) * np.sin(t * 9)
    w = np.interp(t, [0, .02, .07, .13, .18, .23, .36, .48, .55, .60, .75, 1], [.0004, .0030, .0062, .0074, .0060, .0052, .0082, .0076, .0050, .0046, .0032, .0004])
    hh = np.interp(t, [0, .02, .07, .13, .2, .36, .5, .6, 1], [.0003, .0018, .0036, .0042, .0036, .0046, .0036, .0030, .0003])
    a = np.linspace(0, 2 * np.pi, k, endpoint=False)
    A, I = np.meshgrid(a, np.arange(n), indexing='ij')
    g.add(np.stack([x[I], y[I] + w[I] * np.cos(A), hh[I] * (np.sin(A) * .95 + .75)], -1), grid_faces(k, n, wrap_u=True), tag=0)
    yy = lambda q: np.interp(-q, -x, y)
    for i, (bx, s, fx, kx) in enumerate(((.022, 1, .034, .020), (.022, -1, .024, .012), (-.004, 1, -.014, .002), (-.004, -1, -.004, .008))):
        b0 = np.array([bx, yy(bx) + s * .005, .0032])
        kn = np.array([kx, yy(bx) + s * .015, .0046])
        ft = np.array([fx, yy(bx) + s * .0235, .0010])
        P, F, U = tube(np.array([b0, (b0 + kn) / 2 + [0, 0, .0008], kn, (kn + ft) / 2, ft]), [.0026, .0024, .0019, .0015, .0012], 10)
        g.add(P, F, tag=0)
        d0 = math.atan2(ft[1] - kn[1], ft[0] - kn[0])
        for q in np.linspace(-1.15, 1.15, 5):
            d = np.array([math.cos(d0 + q), math.sin(d0 + q), 0])
            P, F, U = tube(np.array([ft, ft + d * .0028, ft + d * .0045, ft + d * .0060]), [.0007, .0006, .0011, .0004], 7)
            g.add(P * [1, 1, .7], F, tag=0)
    put('壁虎', g.mesh('壁虎'), m, col, r)
    for s in (-1, 1):
        A, T = np.meshgrid(np.linspace(0, 6.283, 20), np.linspace(.01, 3.13, 12), indexing='ij')
        put('壁虎眼', mesh('壁虎眼', .0017 * np.stack([np.sin(T) * np.cos(A), np.sin(T) * np.sin(A), np.cos(T)], -1), grid_faces(20, 12)), lib.bsdf_simple('壁虎眼', L(20, 16, 10), .08), col, r, (.0505, yy(.0505) + s * .0050, .0056))


def geckos(col, f):
    fr = {'n': (sh.sub('壁虎北', col, f, (0, 0, 0)), lambda u: u), 'e': (sh.sub('壁虎东', col, f, (W, 0, 0), -90), lambda u: u), 's': (sh.sub('壁虎南', col, f, (W, -D, 0), 180), lambda u: W - u)}
    for i, q in enumerate(E['geckos']):
        w, g = fr[q['wall']]
        gecko(col, w, g(q['u']), q['v'], (118, 40, 205)[i], i, (.9, -.8, .6)[i])


def build():
    col = collection('东北屋')
    f = sh.room_frame('东北屋', col, E, FL)
    shell(col, f)
    vats(col, f)
    bed(col, f)
    for i, (x, y, z, dz, s) in enumerate(((.03, -.03, TOP - .03, -1, .42), (W - .03, -.03, TOP - .03, -1, .36), (.03, -D + .03, TOP - .03, -1, .33), (W - .03, -D + .03, TOP - .03, -1, .40), (.03, -.03, 1.12, 1, .30))):
        web(col, f, (x, y, z), 1 if x < 1 else -1, -1 if y > -1 else 1, dz, s, 70 + i)
    geckos(col, f)
    ap.bulb(col, f, W / 2, -D / 2, TOP - .02, .55)
