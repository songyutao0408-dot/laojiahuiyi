"""北屋：真砖一块块砌的外墙、水泥勒脚、抹石灰的连通台阶、木板门、窗、春联，加上西北屋外屋的空壳。

布局数字都来自 layout.py。Blender 里外墙面在 y = 4，朝 -y（南）。
"""
import math

import bpy
import numpy as np

from core.util import (LAYOUT, box, collection, fbm, grid_faces, grid_normals, mesh, noise, obj, rounded_box,
                       smooth, yard)
from buildings.doors import paper, plank_door
from core.shapes import Bricks, frame, rbox
from materials import lib

H = LAYOUT['NORTH_HOUSE']
FACE = yard(0, 0, H['rect']['z1'])[1]      # 外墙面 y
FLOOR = H['floor']
BL, BW, BH, JOINT = .24, .115, .053, .010  # 砖长、宽、厚、灰缝
ROW = BH + JOINT


def openings():
    """(x0, x1, z0, z1, 种类)"""
    out = []
    for r in H['rooms']:
        d = r['door']
        out.append((d['x'] - d['width'] / 2, d['x'] + d['width'] / 2, FLOOR, FLOOR + d['height'], 'door'))
        for w in r['windows']:
            out.append((w['x'] - w['width'] / 2, w['x'] + w['width'] / 2, FLOOR + w['sill'],
                        FLOOR + w['sill'] + w['height'], 'window'))
    return out


LINTEL_H, LINTEL_EX = 2 * ROW, .22


def brick_meshes(mat, n=14, size=(BL, BW, BH), chips=2, res=.0075, tag='砖', rough=.0018):
    out = []
    for i in range(n):
        P, F, U = rounded_box(size, res, r=.0020 + .0012 * (i % 3), seed=i + 1, rough=rough,
                              chips=chips if i % 3 else chips + 2, chip_size=.02, big=.0012)
        me = mesh(f'{tag}{i}', P, F, U)
        me.materials.append(mat)
        out.append(me)
    return out


def wall():
    col = collection('北屋_砖墙')
    rng = np.random.default_rng(7)
    mat = lib.old_brick()
    st = brick_meshes(mat, 16)
    hd = brick_meshes(mat, 10, (BW, BW, BH), chips=1, tag='丁砖')
    bad = brick_meshes(mat, 8, chips=9, tag='酥砖', rough=.0055)      # 碱酥了的砖，面上一层层掉
    x0, x1 = H['rect']['x0'], H['rect']['x1']
    top = H['height'] + H['parapet']
    ops = openings()
    blocks = list(ops)
    for a, b, z0, z1, k in ops:                                   # 过梁占的地方
        blocks.append((a - LINTEL_EX, b + LINTEL_EX, z1, z1 + LINTEL_H, 'lintel'))
        if k == 'window':
            blocks.append((a - .06, b + .06, z0 - BW - JOINT, z0, 'sill'))
    row = 0
    z = .002
    while z + BH < top:
        header = row % 2 == 1                                     # 一顺一丁
        L = BW if header else BL
        x = x0 - (L / 2 if row % 4 == 2 else (.0625 if header else 0))
        cut = BW + JOINT if row % 2 else 0                        # 墙角和山墙咬槎
        segs = [(x0 + cut, x1 - cut)]
        for a, b, z0, z1, _ in blocks:
            if z + BH > z0 + .012 and z < z1 - .012:
                segs = [s for p, q in segs for s in ((p, min(q, a)), (max(p, b), q)) if s[1] - s[0] > .02]
        while x < x1:
            for p, q in segs:
                a, b = max(x, p), min(x + L, q)
                if b - a > .022:
                    w = b - a
                    if w < BW * 1.15:
                        me, base = hd[rng.integers(len(hd))], BW
                    else:
                        me, base = st[rng.integers(len(st))], BL
                    rot = rng.random() < (.2 if z < 1.4 else .05) and w > BW * 1.15
                    if rot:
                        me = bad[rng.integers(len(bad))]
                    o = obj('砖', me, None, col,
                            ((a + b) / 2, FACE + BW / 2 + rng.normal(0, .0016) + (rng.uniform(.002, .009) if rot else 0), z + BH / 2 + rng.normal(0, .0009)),
                            (rng.normal(0, .004), rng.normal(0, .004), rng.normal(0, .005)))
                    o.scale = (w / base * (1 if rng.random() < .5 else -1), 1, 1)
            x += L + JOINT
        row += 1
        z = .002 + row * ROW

    # 灰缝：砖面往里 7 mm 的一整面，带起伏
    nx, nz = int((x1 - x0) / .016), int(top / .016)
    X, Z = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(0, top, nz), indexing='ij')
    P = np.stack([X, np.full_like(X, FACE), Z], -1)
    P[..., 1] += .0056 + .0042 * fbm(P, 7, 5, 3) + .0014 * noise(P, 60, 4)
    F = grid_faces(nx, nz)
    cx, cz = X.ravel()[F].mean(1), Z.ravel()[F].mean(1)
    keep = np.ones(len(F), bool)
    for a, b, z0, z1, _ in ops:
        keep &= ~((cx > a) & (cx < b) & (cz > z0) & (cz < z1))
    obj('灰缝', mesh('灰缝', P, F[keep]), lib.mortar(), col)

    # 墙心：挡光，分段绕开门窗
    core = lib.plain('墙心', lib.lin(120, 100, 84))
    xs = sorted({x0, x1, *[v for o in ops for v in o[:2]]})
    y0, y1 = FACE + .06, FACE + H['wall']
    for a, b in zip(xs, xs[1:]):
        op = [o for o in ops if o[0] <= a + 1e-6 and o[1] >= b - 1e-6]
        if op:
            box('墙心', a, b, y0, y1, 0, op[0][2], core, col)
            box('墙心', a, b, y0, y1, op[0][3], top, core, col)
        else:
            box('墙心', a, b, y0, y1, 0, top, core, col)

    # 过梁、窗台
    cem = lib.cement('水泥过梁')
    for i, (a, b, z0, z1, k) in enumerate(ops):
        w = b - a + 2 * LINTEL_EX - .01
        P, F, U = rounded_box((w, .2, LINTEL_H - .008), .014, r=.006, seed=40 + i, rough=.002, chips=5, chip_size=.03, big=.003)
        obj('过梁', mesh('过梁', P, F, U), cem, col, ((a + b) / 2, FACE + .1 - .006, z1 + LINTEL_H / 2))
        if k == 'window':                                         # 立砌的砖窗台，往外挑 2.5 cm
            n = int((b - a + .12) / ROW)
            for j in range(n):
                obj('窗台砖', st[rng.integers(len(st))], None, col,
                    (a - .06 + (j + .5) * (b - a + .12) / n, FACE + .095, z0 - BW / 2 - .004 + rng.normal(0, .001)),
                    (math.pi / 2 - math.radians(3), 0, math.pi / 2))
    return col


def plinth():
    """外墙根的水泥勒脚：35 cm 高，上沿不齐，掉了几块。"""
    col = collection('北屋_勒脚')
    x0, x1, h = H['rect']['x0'], H['rect']['x1'], H['plinth']
    st = H['steps']
    mat = lib.cement('水泥勒脚')
    for a, b in ((x0, st['x0']), (st['x1'], x1)):
        nx, nz = int((b - a) / .007), 64
        X, T = np.meshgrid(np.linspace(a, b, nx), np.linspace(0, 1, nz), indexing='ij')
        edge = h + .012 * fbm(np.stack([X, X * 0, X * 0], -1), 5, 4, 9)
        prof = np.minimum(T / .9, 1)
        Z = prof * edge
        out = .02 * np.sqrt(np.clip(1 - np.clip((T - .82) / .18, 0, 1) ** 2, 0, 1))
        P = np.stack([X, FACE - out, Z], -1)
        P[..., 1] += .003 * fbm(P, 7, 5, 2) + .0012 * noise(P, 70, 1)
        chip = smooth(.3, .42, fbm(P, 5, 4, 77))
        P[..., 1] += chip * .03
        obj('勒脚', mesh('勒脚', P, grid_faces(nx, nz)), mat, col)


def steps(fine=(-4.5, .6)):
    """三级连通台阶：里头是砖，外面抹石灰；石灰棱角磨圆、掉皮的地方陷下去，露出真的砖。"""
    col = collection('北屋_台阶')
    s = H['steps']
    n, rise, run, x0, x1 = s['count'], s['rise'], s['run'], s['x0'], s['x1']
    # 断面：从地面往上走；每个点 (y, z)，棱角倒圆
    pts = []
    for i in range(n):
        yf, z0, z1 = FACE - run * (n - i), rise * i, rise * (i + 1)
        r = .016
        pts += [(yf, z0 - (.05 if i == 0 else 0) + (0 if i == 0 else .006)), (yf, z1 - r)]
        pts += [(yf + r - r * math.cos(t), z1 - r + r * math.sin(t)) for t in np.linspace(.25, math.pi / 2, 5)]
        pts += [(yf + run - (0 if i == n - 1 else .006), z1)]
    pts = np.array(pts)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    mat = lib.lime()

    def shell(a, b, res):
        nt = int(d[-1] / res)
        t = np.linspace(0, d[-1], nt)
        Y, Z = np.interp(t, d, pts[:, 0]), np.interp(t, d, pts[:, 1])
        nx = int((b - a) / res)
        X = np.linspace(a, b, nx)
        P = np.stack([np.repeat(X[:, None], nt, 1), np.repeat(Y[None], nx, 0), np.repeat(Z[None], nx, 0)], -1)
        N = grid_normals(P)
        # 手抹的不平整 + 门口踩出来的浅窝
        N = N * np.sign(N[..., 2].mean() or 1)
        relief = .0055 * fbm(P, 2.6, 4, 5) + .0022 * fbm(P, 17, 4, 6) + .0007 * noise(P, 110, 7)
        door = H['rooms'][0]['door']['x']
        path = np.exp(-((P[..., 0] - door) / .42) ** 2)
        nose = np.zeros_like(relief)
        for i in range(n):
            yf, zt = FACE - run * (n - i), rise * (i + 1)
            nose = np.maximum(nose, np.exp(-(((P[..., 1] - yf) ** 2 + (P[..., 2] - zt) ** 2) / .055 ** 2)))
        wear = path * (.35 + .65 * nose) * (N[..., 2] > .2)
        # 掉皮：棱上最容易掉
        q = P * np.array([1, 1.5, 1.5])
        k = fbm(q, 2.3, 6, 31, .55) + .34 * nose - .10 + .10 * path * nose
        chip = smooth(.235, .275, k)
        depth = .0165 + .004 * noise(P, 25, 8)
        P = P + N * (relief - chip * depth - wear * .007)[..., None]
        me = mesh('台阶石灰', P, grid_faces(nx, nt, flip=True), attrs={'chip': chip, 'wear': wear})
        obj('台阶石灰', me, mat, col)
        return X, P

    shell(fine[0], fine[1], .0062)
    shell(fine[1], x1, .009)

    # 掉皮底下的砖
    rng = np.random.default_rng(12)
    bricks = brick_meshes(lib.old_brick('台阶里的砖', stain=False), 10, tag='台阶砖')
    under = .0095
    for i in range(n):
        yf, zt = FACE - run * (n - i) + under, rise * (i + 1) - under
        for c in range(2):
            for r in range(3):
                off = (BL / 2 if (c + r) % 2 else 0)
                for j in range(int((x1 - x0) / (BL + JOINT)) + 1):
                    x = x0 + off + (j + .5) * (BL + JOINT)
                    if x > x1 - .02 or (r > 0 and c > 0):
                        continue
                    y = yf + BW / 2 + r * (BW - .008)
                    if y + BW / 2 > FACE + .1:
                        continue
                    obj('台阶砖', bricks[rng.integers(len(bricks))], None, col,
                        (x, y, zt - BH / 2 - c * ROW), (0, 0, rng.normal(0, .008)))
        box('台阶心', x0 + .01, x1 - .01, yf + .012, FACE + .05, 0 if i == 0 else rise * i - .02, zt - .014, lib.plain('台阶灰泥', lib.lin(150, 130, 106)), col)
    # 东西两头的侧面
    cem = lib.lime('台阶侧面')
    for x, sgn in ((x0, -1), (x1, 1)):
        for i in range(n):
            P, F, U = rounded_box((.012, run * (n - i), rise), .02, r=.004, seed=i, rough=.002)
            obj('台阶侧', mesh('台阶侧', P, F, U), cem, col, (x + sgn * .003, FACE - run * (n - i) / 2, rise * (i + .5)))


def plank(name, w, h, t, seed, mat, col, loc, rot=(0, 0, 0), res=.012, chips=2, horizontal=False, parent=None):
    size = (h, t, w) if horizontal else (w, t, h)
    P, F, U = rounded_box(size, res, r=.003, seed=seed, rough=.0008, chips=chips, chip_size=.012, big=.0016)
    # 顺着木纹的细沟
    long = 0 if horizontal else 2
    q = P.copy()
    q[:, long] *= .06
    P = P + np.array([0, 1, 0]) * (.0009 * noise(q + seed * 3.1, 160, seed))[:, None]
    o = obj(name, mesh(name, P, F, U), mat, col, loc, rot)
    if parent:
        o.parent = parent
    return o


def door(i, angles, fu):
    """两间屋的门都一样：老式木板门，向屋里开着。"""
    r = H['rooms'][i]
    col = collection(r['name'] + '_门')
    d = r['door']
    f = frame(r['name'] + '门口', col, (d['x'], FACE, 0))
    plank_door(col, f, d['width'], d['height'], FLOOR, H['wall'] + .01, angles, fu, seed=200 + i * 100)


def couplets(i, tag):
    """上联贴在右边（东），下联贴在左边"""
    r = H['rooms'][i]
    col = collection(r['name'] + '_春联')
    d = r['door']
    f = frame(r['name'] + '春联', col, (d['x'], FACE, 0))
    z1, h, w, hw = FLOOR + d['height'], 1.45, .17, d['width'] / 2
    zc = z1 - .02 - h / 2
    s = i * 10
    paper(tag + '上联', f'painted/{tag}_right.png', w, h, col, f, (hw + .125, 0, zc), (0, .006, 0), seed=1 + s, curl=.05)
    paper(tag + '下联', f'painted/{tag}_left.png', w, h, col, f, (-hw - .125, 0, zc - .012), (0, -.008, 0), seed=2 + s, curl=.05)
    paper(tag + '横批', f'painted/{tag}_top.png', .68, .18, col, f, (.01, -.002, z1 + LINTEL_H + .115), (0, .01, 0), seed=3 + s, curl=.035)


def window(op, inner=False):
    """木框玻璃窗：下部两扇小格窗，上部亮子；枣红旧漆，掉得斑斑驳驳。"""
    col = collection('北屋_窗')
    x0, x1, z0, z1, _ = op
    mat = bpy.data.materials.get('窗漆') or lib.wood('窗漆', lib.lin(134, 104, 74), lib.lin(56, 42, 32), 1, .6,
                                                    paint=lib.lin(104, 34, 26))
    glass = bpy.data.materials.get('旧玻璃') or lib.dusty_glass()
    y = FACE + .11
    w, h = x1 - x0, z1 - z0
    seed = int(abs(x0) * 100)
    t = z0 + h * .7                                                # 亮子的横档
    f = .05
    for x in (x0 + f / 2, x1 - f / 2):
        plank('窗框', f, h, .07, seed, mat, col, (x, y, z0 + h / 2), res=.02)
    for z in (z0 + f / 2, z1 - f / 2, t):
        plank('窗框', f, w - 2 * f, .066, seed + 1, mat, col, ((x0 + x1) / 2, y, z), horizontal=True, res=.02)
    mid = (x0 + x1) / 2
    s = .036
    for a, b in ((x0 + f, mid), (mid, x1 - f)):
        for x in (a + s / 2 + .002, b - s / 2 - .002):
            plank('窗扇', s, t - z0 - 2 * f + .02, .032, seed + 2, mat, col, (x, y - .008, (z0 + t) / 2 + .001), res=.02)
        for z in (z0 + f + s / 2, t - f / 2 - s / 2):
            plank('窗扇', s, b - a - 2 * s, .032, seed + 3, mat, col, ((a + b) / 2, y - .008, z), horizontal=True, res=.02)
        plank('窗棂', .02, t - z0 - 2 * f, .022, seed + 4, mat, col, ((a + b) / 2, y - .008, (z0 + t) / 2), res=.02)
        for k in (1, 2):
            plank('窗棂', .02, b - a - 2 * s, .02, seed + 5, mat, col,
                  ((a + b) / 2, y - .008, z0 + f + (t - z0 - f) * k / 3), horizontal=True, res=.02)
        plank('窗棂', .022, z1 - t - f, .03, seed + 6, mat, col, ((a + b) / 2, y, (t + z1) / 2), res=.02)
    plank('窗棂', .026, z1 - t - f, .034, seed + 7, mat, col, (mid, y, (t + z1) / 2), res=.02)
    P, F, U = rounded_box((w - 2 * f, .003, h - 2 * f), .1, r=.001, rough=0)
    obj('玻璃', mesh('玻璃', P, F, U, False), glass, col, (mid, y + .006, z0 + h / 2))


def interior_west():
    """西北屋外屋的壳子和从门口瞥得见的东西。完整陈设到第 7 步再做。"""
    col = collection('西北屋_外屋')
    R, W = H['rooms'][0], LAYOUT['WEST_ROOM']
    ox, oy, _ = yard(W['origin']['x'], 0, W['origin']['z'])
    X = lambda x: ox + x
    Y = lambda z: oy - z
    D, top = W['size']['d'], FLOOR + W['size']['h']
    px = W['partition']['x'] - W['partition']['thickness'] / 2
    wash = lib.limewash('旧大白', FLOOR + W['dado'])
    y0, y1 = Y(D), Y(0)
    box('北墙', X(-.18), X(px + .24), y1, y1 + .18, 0, top, wash, col)
    box('西墙', X(-.18), X(0), y0, y1, 0, top, wash, col)
    box('隔墙', X(px), X(px + .24), y0, y1, 0, top, wash, col)
    box('顶棚', X(-.18), X(px + .24), y0 - .18, y1 + .18, top, top + .15, lib.limewash('顶棚白灰'), col)
    # 南墙里面
    for a, b in ((X(0), -6.4), (-5.2, -4.2), (-3.3, X(px))):
        box('南墙里', a, b, y0 - .004, y0 + .004, FLOOR, top, wash, col)
    # 旧砖地
    rng = np.random.default_rng(5)
    mats = lib.old_brick('旧砖地', stain=False)
    br = brick_meshes(mats, 8, tag='地砖', res=.012)
    box('地底', X(-.1), X(px), y0 - .24, y1, 0, FLOOR - .006, lib.plain('地缝土', lib.lin(120, 100, 78)), col)
    ny = int((D + .1) / (BW + .008))
    for j in range(ny):
        for i in range(int(px / (BL + .008)) + 2):
            x = (i + (.5 if j % 2 else 0)) * (BL + .008)
            if x < px:
                obj('地砖', br[rng.integers(len(br))], None, col, (X(x), y0 - .02 + (j + .5) * (BW + .008), FLOOR - BH / 2 + rng.normal(0, .001)))
    # 大木头炕
    K = W['outer']['kang']
    dark = lib.wood('炕身木板', lib.lin(92, 58, 36), lib.lin(34, 20, 13), 1, .5, gloss=.15)
    kx, kh = X(K['width']), FLOOR + K['height']
    n = 26
    for i in range(n):
        plank('炕板', D / n - .003, K['height'] - .06, .03, 300 + i % 9, dark, col, (kx - .03, y0 + (i + .5) * D / n, FLOOR + (K['height'] - .06) / 2),
              (0, 0, math.pi / 2), res=.03, chips=0)
    plank('炕沿', .09, D, .11, 330, dark, col, (kx - .045, (y0 + y1) / 2, kh - .03), (0, 0, math.pi / 2), horizontal=True, res=.03)
    box('炕面', X(0), kx - .08, y0, y1, FLOOR, kh - .01, lib.plain('炕席', lib.lin(176, 146, 92)), col)
    cols = [(150, 24, 30), (112, 20, 34), (34, 92, 60), (196, 96, 112), (48, 74, 128)]
    for j, zz in enumerate((1.1, 2.6)):
        for i, c in enumerate(cols):
            P, F, U = rounded_box((.6, .95, .135), .03, r=.06, seed=60 + i + j * 7, rough=.0, big=.02)
            obj('棉被', mesh('棉被', P, F, U), lib.cloth(f'缎子{j}{i}', lib.lin(*c), True), col, (X(.33), Y(zz), kh + .07 + i * .125))
    pil = lib.cloth('枕头', lib.lin(206, 190, 168))
    for i in range(4):
        P, F, U = rounded_box((.26, .5, .15), .03, r=.07, seed=80 + i, rough=0, big=.02)
        obj('枕头', mesh('枕头', P, F, U), pil, col, (kx - .26, Y(.6 + i * 1.05), kh + .08))
    # 白纱蚊帐：朝外一面中间撩开
    net = W['outer']['net']
    gauze = lib.cloth('白纱', lib.lin(226, 220, 204), thin=.45)
    bam = lib.wood('竹竿', lib.lin(176, 146, 88), lib.lin(110, 82, 46), .6, .5)
    nt = FLOOR + net['top']
    for a, b, tie in ((0.05, net['open'][0], 1), (net['open'][1], D - .05, -1)):
        nu, nv = 140, 60
        U_, V_ = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing='ij')
        zz = a + (b - a) * U_
        end = a if tie > 0 else b
        g = np.exp(-((V_ - .42) / .25) ** 2) * .72 + (V_ < .42) * (.72 - np.exp(-((V_ - .42) / .25) ** 2) * .72) * .9
        zz = zz + (end - zz) * g
        xx = kx - .02 + .022 * np.sin(U_ * 70 + 2 * np.sin(V_ * 3)) * (1 - .3 * g)
        P = np.stack([X(0) * 0 + xx, Y(zz), kh + (nt - kh) * V_], -1)
        obj('蚊帐', mesh('蚊帐', P, grid_faces(nu, nv)), gauze, col)
    for zz in (.05, D - .05):
        plank('蚊帐竿', .03, nt - FLOOR, .03, 350, bam, col, (kx - .02, Y(zz), (nt + FLOOR) / 2), res=.03, chips=0)
    plank('蚊帐横竿', .03, D - .1, .03, 351, bam, col, (kx - .02, (y0 + y1) / 2, nt), (0, 0, math.pi / 2), horizontal=True, res=.03, chips=0)


def shell():
    """看不见细节的部分：屋顶、东北屋，只管挡光。"""
    col = collection('北屋_其余')
    m = lib.plain('屋顶灰', lib.lin(120, 112, 100))
    r = H['rect']
    yb = yard(0, 0, r['z0'])[1]
    box('屋顶', r['x0'] + .05, r['x1'] - .05, FACE + .05, yb - .05, H['height'] - .12, H['height'] - .06, m, col)
    box('东屋地', 1.5, r['x1'] - .06, FACE + .1, yb - .06, 0, FLOOR, m, col)
    # 里屋和东屋的隔断，免得窗户透出天光
    box('里屋后', -1.5, r['x1'] - .06, FACE + 2.6, FACE + 2.65, 0, H['height'], lib.limewash('里屋白灰'), col)


def other_faces():
    """东、西山墙和后墙：环绕着看的时候也是真砖。屋顶上女儿墙的里侧、屋面也做出来。"""
    col = collection('北屋_山墙屋顶')
    r = H['rect']
    top = H['height'] + H['parapet']
    B = Bricks(lib.old_brick('山墙砖'), lib.mortar('山墙灰缝'), seed=3)
    yb = -r['z0']
    D = yb - FACE
    e = frame('东山墙', col, (r['x1'], FACE, 0), 90)
    w = frame('西山墙', col, (r['x0'], yb, 0), -90)
    n = frame('后墙', col, (r['x1'], yb, 0), 180)
    B.wall(col, e, D, top, mortar_res=.03, toothed=(0, 0))
    B.wall(col, w, D, top, mortar_res=.03, toothed=(0, 0))
    B.wall(col, n, r['x1'] - r['x0'], top, mortar_res=.04, toothed=(1, 1))
    core = lib.plain('山墙心', lib.lin(120, 100, 84))
    for f, L in ((e, D), (w, D), (n, r['x1'] - r['x0'])):
        B.core(col, f, L, top - .01, [], H['wall'], core)
    # 女儿墙顶上一皮压顶、屋面抹的灰土
    cap = lib.roof_slab('女儿墙压顶')
    L = r['x1'] - r['x0']
    for f, l, m in ((frame('前檐', col, (r['x0'], FACE, 0), 0), L, 1), (n, L, 2), (e, D, 3), (w, D, 4)):
        rbox('压顶', (l + .05, .30, .05), cap, col, f, (l / 2, .125, top + .022), res=.03, r=.012, seed=m, rough=.004, chips=14, chip_size=.05, big=.006)
    rbox('屋面', (L - .4, D - .4, .1), cap, col, None, (0, (FACE + yb) / 2, H['height'] - .05), res=.05, r=.01, seed=9, rough=.004, big=.01)


def shrine():
    """天地神位：连通台阶最上一级、两屋中间墙根下。砖砌抹石灰，小青瓦檐，龛里红纸，前面香炉插三炷香。"""
    col = collection('天地神位')
    s = H['shrine']
    w, d, h = s['width'], s['depth'], s['height']
    f = frame('神位', col, (s['x'], FACE - .002, FLOOR))
    lm = lib.lime('神龛石灰', dirt=.8)
    y = -d / 2
    bz, nz1, nw = .30, .86, .34                                  # 座高、龛口顶、龛口宽
    # 砖胎外头抹的一层石灰：几块先摆好，再融成一整张皮，没有拼缝
    from core.shapes import Merge
    g = Merge()

    def block(size, loc, r, seed):
        P, F, _ = rounded_box(size, .02, r=r, seed=seed, rough=.001, big=.006)
        g.add(P + np.array(loc), F)
    block((w + .06, d + .04, bz + .02), (0, y - .01, bz / 2 - .01), .014, 1)
    sw = (w - nw) / 2
    for i, x in enumerate((-(nw + sw) / 2, (nw + sw) / 2)):
        block((sw, d, nz1 - bz + .08), (x, y, (bz + nz1) / 2), .010, 2 + i)
    block((w, d, h - nz1 - .15), (0, y, (nz1 + h - .15) / 2), .010, 5)
    block((nw + .04, .04, nz1 - bz + .08), (0, -.02, (bz + nz1) / 2), .004, 6)
    n = 16                                                       # 龛口两角的小券：一段厚圆弧，外半截埋在边墙里
    tt = np.linspace(-.05, math.pi / 2 + .05, n)
    for sg in (1, -1):
        cx, cz, r = -nw / 2 + .095, nz1 - .095, .095
        ring = [np.stack([sg * (cx - k * np.cos(tt)), np.full(n, yy), cz + k * np.sin(tt)], -1) for k, yy in ((r, -d + .002), (r * 1.62, -d + .002), (r * 1.62, -.02), (r, -.02))]
        V = np.stack(ring + ring[:1], 1)
        F = np.concatenate([grid_faces(n, 5), [[3, 2, 1, 0]], [[(n - 1) * 5 + q for q in (0, 1, 2, 3)]]])
        g.add(V, F if sg < 0 else F[:, ::-1])
    o = obj('神龛', g.mesh('神龛'), lm, col)
    o.parent = f
    md = o.modifiers.new('融合', 'REMESH')
    md.mode, md.voxel_size, md.use_smooth_shade = 'VOXEL', .0055, True
    md = o.modifiers.new('抹平', 'SMOOTH')
    md.factor, md.iterations = .5, 4
    paper('神位红纸', 'painted/shrine.png', .17, .43, col, f, (0, -.050, bz + .27), curl=.02, seed=9, joints=False)
    # 小青瓦檐：一垄垄仰合瓦
    tile = lib.bluestone('小青瓦')
    rz = h - .15
    for k in range(11):
        x = -w / 2 - .03 + (k + .5) * (w + .06) / 11
        for j in range(5):
            up = k % 2
            a = np.linspace(-1.15, 1.15, 9)
            L = np.linspace(0, .12, 5)
            A, T = np.meshgrid(a, L, indexing='ij')
            sgn = 1 if up else -1
            R = .037
            P0 = np.stack([R * np.sin(A), T, sgn * (R * np.cos(A) - R * .7)], -1)
            V = np.concatenate([P0.reshape(-1, 3), (P0 + [0, 0, -.010]).reshape(-1, 3)])
            F0 = grid_faces(9, 5)
            m = P0.reshape(-1, 3).shape[0]
            rim = [[q * 5, (q + 1) * 5, (q + 1) * 5 + m, q * 5 + m] for q in range(8)]
            F1 = np.concatenate([F0, F0[:, ::-1] + m, np.array(rim)])
            o = obj('瓦', mesh('瓦', V, F1), tile, col, (x + .002 * math.sin(k * 5 + j * 9), -d - .07 + j * .078, rz + .026 + j * .030 + (.024 if up else 0)),
                    (math.radians(12 + 2 * math.sin(k * 3 + j)), .05 * math.sin(k * 4 + j * 5), math.sin(k * 7 + j * 3) * .06))
            o.parent = f
    rbox('瓦脊', (w + .1, .07, .06), lm, col, f, (0, -.03, h + .03), res=.012, r=.018, seed=8, rough=.003, chips=5)
    rbox('檐板', (w + .05, .26, .03), lm, col, f, (0, -d + .06, rz + .005), rot=(math.radians(20), 0, 0), res=.012, r=.006, seed=11, rough=.002)
    # 香炉和三炷香
    from core.shapes import lathe, tube
    P, F, U, A, Z = lathe([(0, .008), (.03, .006), (.045, .015), (.055, .04), (.05, .062), (.056, .07), (.05, .072), (.046, .06), (0, .056)], 80, 48, .001)
    o = obj('香炉', mesh('香炉', P, F, U, attrs={'glaze': np.ones(P.shape[:2])}), lib.glazed_jar('香炉釉'), col, (0, -d + .10, bz + .002))
    o.parent = f
    inc, red = lib.plain('香', lib.lin(150, 96, 60)), lib.plain('香签', lib.lin(150, 34, 34))
    for i, (dx, L) in enumerate(((-.014, .17), (0, .2), (.014, .15))):
        P, F, U = tube([(0, 0, .05), (dx * .5, 0, .05 + L)], .0017, 6)
        for z0, z1, m in ((.05, .09, red), (.09, .05 + L, inc)):
            P, F, U = tube([(dx + dx * .5 * (z - .05) / L, 0, z) for z in (z0, z1)], .0017, 6)
            o = obj('香', mesh('香', P, F, U), m, col, (0, -d + .10, bz + .002))
            o.parent = f


def build():
    wall()
    plinth()
    steps()
    door(0, (62, 15), ('fu_1', 'fu_2'))
    door(1, (20, 58), ('fu_3', 'fu_4'))
    couplets(0, 'west')
    couplets(1, 'east')
    for op in openings():
        if op[4] == 'window':
            window(op)
    interior_west()
    shell()
    other_faces()
    shrine()
