"""厨房里头：洋灰墙掉了几块皮露着砖、熏黑的灶台角，大铁锅、灶膛里的火，风箱，窗下的木架子和一屋子家什。

坐标架：原点在屋里西北角地上，局部 x 往东、y 往北（所以屋里都是负 y）、z 往上。
"""
import math

import bpy
import numpy as np

from core.shapes import BW, Bricks, Merge, lathe, put, rbox, tube
from core.util import LAYOUT, collection, fbm, grid_faces, mesh, noise, rounded_box, smooth, yard
from materials import hearth, indoor, lib
from rooms import appliances as ap
from rooms import furniture as fu
from rooms import shell as sh
from rooms.furniture import board
from vehicles.parts import bend, pipe, rod, spin
from yard import kitchen_things as T

K = LAYOUT['KITCHEN']
R, FL = K['rect'], K['floor']
X0, Z0 = R['x0'] + K['wall'], R['z0'] + K['wall']           # 屋里西北角（院子坐标）
W, D = R['x1'] - R['x0'] - 2 * K['wall'], R['z1'] - R['z0'] - 2 * K['wall']
TOP = K['height'] - .12 - FL
L = lib.lin


def at(x, z):
    """院子坐标 → 屋里"""
    return x - X0, -(z - Z0)


# ---------------------------------------------------------------- 墙、顶、地
def wall(name, col, f, ln, mat, bricks, holes=(), peel=(), seed=0):
    X, Z = np.linspace(0, ln, int(ln / .013)), np.linspace(0, TOP, int(TOP / .013))
    X, Z = (np.unique(np.r_[a, [v for h in holes for v in h[q:q + 2]]].clip(0, m).round(4)) for a, q, m in ((X, 0, ln), (Z, 2, TOP)))
    A, B = np.meshgrid(X, Z, indexing='ij')
    q = np.stack([A, A * 0 + seed * 5.1, B], -1)
    d = np.full_like(A, -9.)
    for a, b, c, e in peel:
        d = np.maximum(d, np.minimum(np.minimum(A - a, b - A), np.minimum(B - c, e - B)))
    d = d + .13 * fbm(q, 3.6, 6, seed + 3, .6) + .012 * noise(q, 45, seed)
    gone, coat = smooth(-.004, .006, d), smooth(-.075, -.066, d + .035 * noise(q, 7, seed + 8))
    e = np.minimum(np.minimum(A, ln - A), np.minimum(B, TOP - B))
    Y = -.026 - .008 * (fbm(q, 1.3, 4, seed) + .5 * noise(q, 7, seed + 1)) * smooth(0, .15, e) - .003 * (B < 1.0)
    Y = Y + coat * .005 + gone * .030 - .003 * np.exp(-np.abs(d + .07) / .012)
    P = np.stack([A, Y, B], -1)
    F = grid_faces(len(X), len(Z))
    c = P.reshape(-1, 3)[F].mean(1)
    keep = (gone.ravel()[F] < .97).any(1)
    for a, b, z0, z1 in holes:
        keep &= ~((c[:, 0] > a) & (c[:, 0] < b) & (c[:, 2] > z0) & (c[:, 2] < z1))
    put(name, mesh(name, P, F[keep], attrs={'peel': coat.ravel()}), mat, col, f)
    for a, b, c, e in peel:
        a, b, c, e = max(a - .16, 0), min(b + .16, ln), max(c - .16, 0), min(e + .16, TOP)
        bricks.wall(col, sh.sub('露的砖', col, f, (a, -.010, c)), b - a, e - c)


def shell(col, f):
    m, cem = hearth.cement_wall(), lib.cement('厨房窗台')
    B = Bricks(lib.old_brick('厨房里砖', pale=.2, extra=hearth.soot_brick, tone=(.86, .76, .66, 1)), lib.mortar('厨房里灰缝', extra=hearth.soot_brick), decay=(.3, .2), tag='厨里砖', seed=33)
    fr = {'n': (sh.sub('厨北墙', col, f, (0, 0, 0)), W, lambda v: v - X0), 'e': (sh.sub('厨东墙', col, f, (W, 0, 0), -90), D, lambda v: v - Z0),
          's': (sh.sub('厨南墙', col, f, (W, -D, 0), 180), W, lambda v: X0 + W - v), 'w': (sh.sub('厨西墙', col, f, (0, -D, 0), 90), D, lambda v: Z0 + D - v)}
    peel = {k: [] for k in fr}
    for p in K['inside']['peel']:
        g = fr[p['wall']][2]
        a, b = sorted((g(p['a0']), g(p['a1'])))
        peel[p['wall']].append((a, b, p['y0'], p['y1']))
    d, w = K['door'], K['windows'][0]
    ho = [(o['z'] - Z0 - o['width'] / 2, o['z'] - Z0 + o['width'] / 2, o.get('sill', 0), o.get('sill', 0) + o['height']) for o in (d, w)]
    for i, k in enumerate('nesw'):
        wall('厨房' + k, col, fr[k][0], fr[k][1], m, B, ho if k == 'e' else (), peel[k], 20 + i)
    a, b, c, e = ho[1]
    sh.reveal(col, fr['e'][0], a + .022, b - .022, c + .006, e - .020, .165, m, cem)
    sh.ceiling('厨房顶', col, f, 0, W, -D, 0, TOP, hearth.cement_wall('厨房熏黑的顶', ceiling=True), 8)
    for i, y in enumerate(np.linspace(-.55, -D + .45, 5)):                        # 顶板底下托着几根旧檩条
        n = 60
        t = np.linspace(0, 1, n)
        P, F, U = tube(np.stack([t * W, y + .02 * np.sin(t * 4 + i), TOP - .050 + .008 * np.sin(t * 5 + 2 * i)], -1), .046 + .006 * np.sin(t * 7 + i), 22)
        P = P + .003 * np.stack([P[:, 0] * 0, noise(P * [.2, 1, 1], 40, i), noise(P * [.2, 1, 1], 40, i + 5)], -1)
        put('檩条', mesh('檩条', P, F, U), lib.wood('熏黑的檩条', L(78, 56, 38), L(24, 18, 14), 1.1, .7), col, f)
    X, Y = np.meshgrid(np.linspace(0, W, 150), np.linspace(-D, 0, 260), indexing='ij')
    q = np.stack([X, Y, X * 0], -1)
    Z = .006 + .010 * fbm(q, 1.4, 5, 2) + .003 * noise(q, 14, 3) - .012 * np.exp(-((X - W) ** 2 + (Y + 1.0) ** 2) / .5)
    put('厨房土地', mesh('厨房土地', np.stack([X, Y, Z], -1), grid_faces(150, 260)), lib.ground('厨房土地'), col, f)
    return fr


# ---------------------------------------------------------------- 灶台
S = K['stove']
SX, SY, SH = S['x1'] - X0, S['z1'] - Z0, S['height']             # 东西长、南北深、高
WX, WY, WR = SX - .56, -(SY - S['wokFromSouth']), .375           # 锅心、锅口半径
MW, M0, M1 = .27, .27, .53                                        # 灶膛口：宽、底、顶


def panel(name, col, f, ln, mat, holes, seed, soot=None, left=True, right=False):
    """灶台的一面：泥抹的、坑坑洼洼，角是圆的"""
    r, a = .06, .293 * .06
    X = np.linspace(a if left else 0, ln - (a if right else 0), int(ln / .008))
    Z = np.linspace(-.01, SH - .05, int(SH / .008))
    A, B = np.meshgrid(X, Z, indexing='ij')
    q = np.stack([A, A * 0 + seed * 3.3, B], -1)
    ins = 0
    for on, s in ((left, A), (right, ln - A)):
        if on:
            ins = ins + np.where(s < r, r - np.sqrt(np.maximum(r * r - (r - s) ** 2, 0)), 0)
    cr = smooth(.030, .010, np.abs(fbm(q + .05 * np.stack([noise(q, 8, 3), 0 * A, noise(q, 8, 4)], -1), 3.0, 3, seed + 9))) * smooth(-.05, .2, fbm(q, 1.6, 3, seed + 4))
    e = smooth(0, .06, np.minimum(X, ln - X))[:, None]
    chip = .020 * smooth(.30, .55, fbm(q, 4.2, 5, seed + 2))
    Y = ins + e * (.014 * fbm(q, 2.6, 5, seed) + .004 * noise(q, 22, seed)) + .006 * cr + chip * e - .012 * smooth(.14, 0, B)
    P = np.stack([A, Y, B], -1)
    F = grid_faces(*A.shape)
    c = P.reshape(-1, 3)[F].mean(1)
    keep = np.ones(len(F), bool)
    s_ = np.zeros_like(A)
    for x0, x1, z0, z1, arch in holes:
        k = z1 - arch * ((c[:, 0] - (x0 + x1) / 2) / ((x1 - x0) / 2)) ** 2
        wob = .006 * noise(np.stack([c[:, 0], c[:, 0] * 0, c[:, 2]], -1), 16, 3)
        keep &= ~((c[:, 0] > x0 + wob) & (c[:, 0] < x1 + wob) & (c[:, 2] > z0 + wob) & (c[:, 2] < k + wob))
    if soot:
        x, z = soot
        up = np.clip(B - z, 0, None)
        s_ = np.exp(-(((A - x) / (.23 + .40 * up)) ** 2) ** 1.4) * smooth(z - .34, z - .08, B)
        s_ = np.maximum(s_, .9 * smooth(.11, .0, np.maximum(np.abs(A - x) - MW / 2, np.maximum(M0 - B, B - M1))))
    put(name, mesh(name, P, F[keep], attrs={'soot': np.ravel(s_), 'crack': np.ravel(cr)}), mat, col, f)


def stove(col, f):
    m = hearth.stove_mud()
    front = sh.sub('灶台正面', col, f, (SX, -SY, 0), 90)                      # 朝东：局部 x 从南往北
    c = S['wokFromSouth']
    panel('灶台正面', col, front, SY, m, [(c - MW / 2, c + MW / 2, M0, M1, .05), (c - .10, c + .10, .03, .19, .02)], 1, (c, M1))
    panel('灶台南面', col, sh.sub('灶台南面', col, f, (0, -SY, 0)), SX, m, [], 2, None, False, True)
    # 灶面：厚边，锅口挖空
    ov, th, res = .025, .062, .0095
    U, V = np.linspace(0, SX + ov + th, int((SX + ov + th) / res)), np.linspace(-(SY + ov + th), 0, int((SY + ov + th) / res))
    A, B = np.meshgrid(U, V, indexing='ij')
    du, dv = np.clip(A - SX - ov, 0, None), np.clip(-B - SY - ov, 0, None)
    X, Y = np.minimum(A, SX + ov), np.maximum(B, -(SY + ov))
    q = np.stack([X, Y, du + dv], -1)
    e = np.minimum(SX + ov - X, Y + SY + ov)
    rr = .018
    Z = SH - np.maximum(du, dv) - np.where(e < rr, rr - np.sqrt(np.maximum(rr * rr - (rr - e) ** 2, 0)), 0) * ((du + dv) < 1e-6) + .006 * fbm(q, 3, 5, 4) * smooth(0, .05, e)
    n = .008 * fbm(q, 5, 5, 6) - .016 * smooth(.25, .5, fbm(q, 5.5, 4, 8))
    X, Y = X + n * (du > 0), Y - n * (dv > 0)
    d = np.hypot(X - WX, Y - WY)
    Z = Z + .010 * np.exp(-((d - WR - .035) / .022) ** 2)                          # 锅沿外头抹的一圈泥
    cr = smooth(.030, .010, np.abs(fbm(q, 2.6, 4, 15))) * smooth(-.05, .2, fbm(q, 1.6, 3, 5))
    so = np.clip(.95 * np.exp(-(np.clip(d - WR, 0, None) / .16) ** 1.5) + .9 * np.exp(-((Y - WY) / .22) ** 2) * smooth(SX - .12, SX + .02, X) + .85 * smooth(.62, .1, X), 0, 1)
    F = grid_faces(*A.shape)
    P = np.stack([X, Y, Z - .004 * cr], -1)
    cc = P.reshape(-1, 3)[F].mean(1)
    keep = np.hypot(cc[:, 0] - WX, cc[:, 1] - WY) > WR - .012
    put('灶面', mesh('灶面', P, F[keep], attrs={'soot': so.ravel(), 'crack': cr.ravel()}), m, col, f)
    # 灶膛、灰膛
    black = lib.plain('灶膛', L(26, 20, 17))
    for z0, z1, w, dep, mat in ((M0 - .01, M1 + .03, MW + .10, .62, black), (.02, .20, .20 + .06, .45, black)):
        for sx, sy, sz, lo in ((dep, .02, z1 - z0, (-dep / 2, -w / 2, (z0 + z1) / 2)), (dep, .02, z1 - z0, (-dep / 2, w / 2, (z0 + z1) / 2)), (dep, w, .02, (-dep / 2, 0, z0)), (dep, w, .02, (-dep / 2, 0, z1)), (.02, w, z1 - z0, (-dep, 0, (z0 + z1) / 2))):
            rbox('灶膛', (sx, sy, sz), mat, col, f, (SX - .012 + lo[0], WY + lo[1], lo[2]), res=.03, r=.004, rough=.004, seed=3)
    wok(col, f)
    fire(col, f)
    # 灶前一摊灰
    A, T_ = np.meshgrid(np.linspace(-1.45, 1.45, 70), np.linspace(0, 1, 40), indexing='ij')
    k = np.stack([np.cos(A), np.sin(A), A * 0], -1)
    Rr = .30 * (.8 + .5 * noise(k, 2, 4))
    q = np.stack([T_ * Rr * np.cos(A), T_ * Rr * np.sin(A), A * 0], -1)
    put('灶前的灰', mesh('灶前的灰', np.stack([SX - .09 + q[..., 0], WY + q[..., 1] * 1.1, .012 + .050 * (1 - T_) ** 1.2 + .008 * fbm(q, 9, 5, 3) * (1 - T_) + .004 * (1 - T_)], -1), grid_faces(70, 40)), hearth.ash(), col, f)
    # 烟囱：抹了泥，从灶台一直通到顶
    c = K['chimney']
    x, y = at(c['x'], c['z'])
    x1, y0 = x + c['size'] / 2, y - c['size'] / 2
    mt = hearth.cement_wall('烟囱泥')
    rbox('屋里烟囱', (x1 + .02, -y0 + .02, TOP - SH + .03), mt, col, f, ((x1 - .02) / 2, (y0 + .02) / 2, (TOP + SH) / 2), res=.014, r=.030, seed=9, rough=.004, chips=26, chip_size=.05, big=.012)


def wok(col, f):
    m = hearth.iron_wok()
    r = WR
    spin('大铁锅', [(0, -.150), (.10, -.142), (.20, -.112), (.29, -.062), (r - .012, .002), (r, .012), (r + .016, .015), (r + .018, .011), (r + .004, .004), (r - .004, -.006), (.29, -.075), (0, -.162)], m, col, f, (WX, WY, SH + .006), 'z', 200, 180, .0015)
    for s in (-1, 1):                                                               # 两个铁耳朵
        p = [(-.055, r - .006, .010), (-.050, r + .018, .034), (-.030, r + .034, .052), (.030, r + .034, .052), (.050, r + .018, .034), (.055, r - .006, .010)]
        pipe('锅耳', [(x, s * y, z) for x, y, z in p], .0075, m, col, f, 12, 60, loc=(WX, WY, SH + .006))
    A, Q = np.meshgrid(np.linspace(0, 6.2832, 90), np.linspace(0, 1, 16), indexing='ij')
    put('锅里的水', mesh('锅里的水', np.stack([WX + .235 * Q * np.cos(A), WY + .235 * Q * np.sin(A), Q * 0 + SH - .088], -1), grid_faces(90, 16)), lib.water('锅里的水'), col, f)


def flames(col, f, x, y, z, n=9, h=.17, spread=.085, seed=1):
    rng = np.random.default_rng(seed)
    m = hearth.flame()
    for i in range(n):
        H, w = h * rng.uniform(.55, 1.15), rng.uniform(.030, .055)
        U, V = np.meshgrid(np.linspace(0, 1, 26), np.linspace(0, 1, 40), indexing='ij')
        wd = w * np.sin(np.pi * np.clip(V * .92 + .08, 0, 1)) ** .55 * (1 - V) ** .55 * 1.5
        sw = .030 * V ** 1.4 * np.sin(V * 5 + i * 1.7)
        P = np.stack([(U * 2 - 1) * wd + sw, .35 * wd * (U * 2 - 1) ** 2 + .02 * V * np.cos(i * 2.2 + V * 4), H * V], -1)
        put('火苗', mesh('火苗', P, grid_faces(26, 40), np.stack([U, V], -1)), m, col, f, (x + rng.normal(0, spread * .7), y + rng.normal(0, spread * .7), z), (0, 0, math.pi / 2 + rng.normal(0, .8)))


def fire(col, f):
    """灶膛里的炭火、三根柴、火苗，和它照出来的光"""
    rng = np.random.default_rng(8)
    x, y, z = SX - .17, WY, M0
    em, lm = hearth.ember(), T.log_mat()
    A, Q = np.meshgrid(np.linspace(0, 6.2832, 20, endpoint=False), np.linspace(.01, 3.13, 12), indexing='ij')
    u = np.stack([np.sin(Q) * np.cos(A), np.sin(Q) * np.sin(A), np.cos(Q)], -1)
    ms = []
    for i in range(6):
        me = mesh(f'炭{i}', u * .021 * (1 + .55 * fbm(u + i * 3, 1.8, 4, i))[..., None], grid_faces(20, 12, wrap_u=True))
        me.materials.append(em)
        ms.append(me)
    for i in range(120):
        px, py = rng.uniform(-.34, .10), rng.uniform(-.13, .13)
        put('炭', ms[i % 6], None, col, f, (x + px, y + py, z + .012 + .040 * rng.random() * (1 - (py / .15) ** 2)), tuple(rng.uniform(0, 6.28, 3)), (rng.uniform(.6, 1.35),) * 3)
    for i, (a, dy, dz, r) in enumerate(((.10, -.05, .05, .021), (-.12, .055, .055, .024), (.01, .0, .095, .018))):    # 插着的三根柴，一头伸在外面
        me = T.log_mesh(i + 1, rng, .56, r)
        me.materials.append(lm)
        put('灶里的柴', me, None, col, f, (SX - .02 + .03 * i, y + dy, z + dz), (rng.uniform(0, 3), -.08 - .05 * i, a))
    flames(col, f, x - .02, y, z + .04)
    for n, loc, e, rad, colr in (('灶火光', (x + .02, y, z + .13), .55, .05, (1, .42, .12)), ('灶口光', (SX + .06, y, z + .12), .22, .07, (1, .45, .15))):
        l = bpy.data.lights.new(n, 'POINT')
        l.energy, l.shadow_soft_size, l.color = e, rad, colr
        o = bpy.data.objects.new(n, l)
        o.location = loc
        o.parent = f
        col.objects.link(o)


# ---------------------------------------------------------------- 风箱
def bellows(col, f):
    """顺着灶台南侧放着的风箱：本色旧木头，盖板两头挑出来，四角包铁皮，东头两根拉杆连着竖把手"""
    b = K['bellows']
    ln, w, h = b['x1'] - b['x0'], b['width'], b['height']
    x, _ = at((b['x0'] + b['x1']) / 2, 0)
    g = sh.sub('风箱', col, f, (x, -SY - .045 - w / 2, 0))
    m = lib.wood('风箱旧木', L(156, 122, 78), L(70, 48, 30), 1.15, .62, gloss=.12)
    dk = lib.wood('风箱深木', L(112, 78, 48), L(46, 31, 21), 1.1, .5, gloss=.2)
    iron = lib.painted_rust('风箱铁皮', L(74, 62, 54), keep=.2, dust=.5, local=True)
    t, z0 = .022, .045
    for s in (-1, 1):
        z = z0
        for i, q in enumerate((.20, .165, h - z0 - .365 - .028)):                   # 两边各三块板
            board('风箱帮', ln - .01, t, q - .003, m, col, g, (0, s * (w / 2 - t / 2), z + q / 2), i + (s > 0) * 3, r=.003, chips=5, res=.014)
            z += q
    for s in (-1, 1):
        board('风箱头', t, w - 2 * t - .002, h - z0 - .03, m, col, g, (s * (ln / 2 - t / 2 - .008), 0, (h + z0 - .03) / 2), 8 + s, r=.003, chips=3, res=.014)
        board('风箱脚', .05, w + .03, z0, dk, col, g, (s * (ln / 2 - .08), 0, z0 / 2), 11 + s, r=.006, chips=5)
    for i, s in enumerate((-1, 1)):                                                  # 盖：两块板，两头挑出来
        board('风箱盖', ln + .07, w / 2 + .008, .024, m, col, g, (.006, s * (w / 4 + .005), h - .012), 14 + i, r=.005, chips=7, res=.014)
    for q in (-.30, .02, .32):
        board('风箱盖带', .036, w + .012, .016, dk, col, g, (q, 0, h + .007), 17, r=.004, chips=4)
    for sx in (-1, 1):                                                               # 四角铁皮
        for sy in (-1, 1):
            for z in (z0 + .05, h - .075):
                rbox('包角', (.075, .0025, .070), iron, col, g, (sx * (ln / 2 - .040), sy * (w / 2 + .001), z), (0, .01 * sx, 0), res=.008, r=.001, seed=int(z * 90) + sx, rough=.0009)
                rbox('包角', (.0025, .050, .070), iron, col, g, (sx * (ln / 2 - .003 + .0), sy * (w / 2 - .024), z), res=.008, r=.001, seed=int(z * 70) + sy, rough=.0009)
                for q in (-.024, .024):
                    spin('泡钉', [(0, .003), (.004, .002), (.0055, 0), (0, 0)], iron, col, g, (sx * (ln / 2 - .040) + q, sy * (w / 2 + .002), z), 'y' if sy < 0 else 'y', 14, 8)
    ex = ln / 2 - .008
    for s in (-1, 1):                                                                # 东头两条竖导木
        board('导木', .026, .030, .36, dk, col, g, (ex + .013, s * .048, .36), 20 + s, r=.004, chips=4)
    for z in (.44, .28):
        rod('拉杆', (ex - .02, 0, z), (ex + .20, 0, z), .0125, dk, col, g, 18)
        spin('杆眼', [(.0155, .002), (.021, .002), (.021, 0), (.0155, 0)], lib.plain('杆眼', L(24, 18, 14)), col, g, (ex + .002, 0, z), 'x', 30, 10)
    P, F, U = tube(np.stack([np.full(60, ex + .20), np.zeros(60), np.linspace(.205, .515, 60)], -1), .0165 + .004 * np.cos(np.linspace(-1, 1, 60) * 6) * .5, 20)
    put('风箱把手', mesh('风箱把手', P, F, U), lib.wood('磨亮的把手', L(150, 104, 62), L(76, 48, 30), .7, .32, gloss=.5), col, g)
    rbox('进风口', (.006, .085, .070), lib.plain('进风口黑', L(14, 11, 9)), col, g, (ex + .001, 0, .115), res=.02, r=.002)
    board('风口舌头', .006, .092, .076, dk, col, g, (ex + .010, 0, .120), 23, (0, -.16, 0), r=.002, chips=2)
    rod('风嘴', (ln / 2 - .16, w / 2, .16), (ln / 2 - .16, w / 2 + .10, .20), .022, iron, col, g, 20)         # 通灶膛的风嘴


# ---------------------------------------------------------------- 家什
def white_bowl(col, f, loc, r=.075):
    m = lib.bsdf_simple('粗瓷碗', L(216, 212, 198), .16)
    spin('粗瓷碗', [(0, .010), (r * .42, .012), (r * .8, .036), (r * .97, .066), (r, .070), (r * .985, .068), (r * .84, .032), (r * .5, .006), (r * .44, 0), (r * .38, 0), (0, .004)], m, col, f, loc, 'z', 60, 60, .0005)
    spin('碗边', [(r * .985, .060), (r * 1.005, .064), (r * 1.005, .069), (r * .99, .0705)], lib.bsdf_simple('蓝边碗', L(42, 72, 150), .2), col, f, loc, 'z', 60, 8)


def mug(col, f, loc, rot):
    g = sh.sub('洋瓷缸子', col, f, loc, rot)
    m = indoor.enamel('洋瓷缸子', L(232, 228, 216), chip=1.1)
    blue = indoor.enamel('缸子蓝边', L(36, 52, 116), chip=.8)
    spin('洋瓷缸子', [(0, .003), (.040, .003), (.0425, .008), (.043, .085), (.0418, .086), (.0405, .010), (0, .006)][:4] + [(.0435, .088), (.0415, .088), (.0405, .012), (0, .007)], m, col, g, (0, 0, 0), 'z', 80, 80)
    spin('缸子沿', [(.0425, .083), (.0452, .085), (.0455, .0885), (.0435, .0905), (.0412, .088)], blue, col, g, (0, 0, 0), 'z', 80, 16)
    pipe('缸子把', [(.042, 0, .072), (.066, 0, .074), (.072, 0, .048), (.062, 0, .024), (.042, 0, .022)], .0042, blue, col, g, 12, 50)
    k = lib.M('缸子红花')
    U, V = np.meshgrid(np.linspace(0, 1, 30), np.linspace(0, 1, 30), indexing='ij')
    a = -math.pi / 2 + (U - .5) * 1.25
    c, al = indoor.picture(k, 'painted/peony.png', k.uv())
    k = k.done(k.n('ShaderNodeMixShader', {0: al, 1: k.n('ShaderNodeBsdfTransparent').outputs[0], 2: k.bsdf(c, .14)}).outputs[0])
    put('缸子红花', mesh('缸子红花', np.stack([.0434 * np.cos(a), .0434 * np.sin(a), .018 + V * .056], -1), grid_faces(30, 30), np.stack([U, V], -1)), k, col, g)


def alu_pot(col, f, loc, r=.135, h=.135):
    m = lib.galvanized('旧铝锅')
    spin('铝锅', [(0, 0), (r - .012, 0), (r - .002, .008), (r, .020), (r, h - .004), (r + .006, h), (r + .006, h + .004), (r - .003, h + .004), (r - .003, .02), (0, .006)], m, col, f, loc, 'z', 110, 110, .0008)
    spin('铝锅盖', [(r + .009, h + .003), (r + .008, h + .009), (r - .012, h + .014), (r * .5, h + .030), (.022, h + .036), (0, h + .036)], m, col, f, loc, 'z', 100, 70, .0006)
    spin('锅盖钮', [(.007, h + .034), (.007, h + .046), (.018, h + .052), (.019, h + .060), (.012, h + .066), (0, h + .067)], lib.bsdf_simple('黑胶木', L(22, 20, 20), .35), col, f, loc, 'z', 40, 40)
    for s in (-1, 1):
        pipe('锅耳', [(s * (r - .002), -.032, h - .028), (s * (r + .030), -.026, h - .024), (s * (r + .030), .026, h - .024), (s * (r - .002), .032, h - .028)], .0045, m, col, f, 10, 40, loc=loc)


def shelf(col, f):
    """窗下两层的旧木架子，摆着盆、暖壶、缸子、坛子、铝锅、碗"""
    q = K['shelf']
    ln, d, h = q['z1'] - q['z0'], q['depth'], q['height']
    x, y = at(q['x1'], (q['z0'] + q['z1']) / 2)
    g = sh.sub('木架子', col, f, (x - .025, y, 0), -90)                               # 局部 -y 朝屋里（西），x 从北往南
    m = lib.wood('木架子', L(128, 98, 64), L(54, 38, 26), 1.2, .75)
    for sx in (-1, 1):
        for y_ in (-.03, -d + .03):
            board('架子腿', .045, .042, h - .03, m, col, g, (sx * (ln / 2 - .035), y_, (h - .03) / 2), 3 + sx, r=.005, chips=6)
        board('架子侧枨', .026, d - .06, .045, m, col, g, (sx * (ln / 2 - .035), -d / 2, .20), 7, chips=3)
    for z, sd in ((h - .015, 0), (.24, 5)):
        for i in range(3):
            board('架子板', ln + (.03 if sd == 0 else -.03), d / 3 - .003, .026, m, col, g, (.004 * (i - 1), -d / 6 - i * d / 3, z), sd + i, (0, .004 * (i - 1), 0), r=.004, chips=7, res=.014)
    board('架子前枨', ln - .11, .024, .05, m, col, g, (0, -d + .03, h - .055), 9, chips=5)
    z = h - .001
    fu.basin(col, g, (-.29, -.21, z + .004), rim='_blue', s=.92)
    ap.thermos(col, g, (.02, -.13, z), L(166, 34, 32), 21, 20)
    mug(col, g, (.075, -.295, z), 15)
    jar = sh.sub('小釉坛', col, g, (.31, -.19, z))
    jar.scale = (.50, .50, .46)
    prof = [(0, 0), (.17, 0), (.18, .01), (.25, .14), (.285, .33), (.27, .47), (.225, .55), (.215, .575), (.24, .592), (.235, .605), (.20, .59)]
    P, F, U, A, Z = lathe(prof, 170, 130, .004, 4, fine=.0008)
    put('小釉坛', mesh('小釉坛', P, F, U, attrs={'glaze': smooth(.06, .09, Z + .03 * noise(P, 6, 2))}), lib.glazed_jar('小釉坛', L(44, 27, 17), L(104, 62, 32), .14), col, jar)
    cap(col, jar, .24, .598, .17)
    lo = .24 + .014
    alu_pot(col, g, (-.17, -.21, lo))
    white_bowl(col, g, (.16, -.20, lo))
    white_bowl(col, g, (.162, -.203, lo + .022))


def cap(col, f, r, z, drop, seed=5, name='盖口布'):
    """坛子口上蒙的布，拿绳扎着"""
    n, k = 200, 60
    A, Q = np.meshgrid(np.linspace(0, 2 * np.pi, n, endpoint=False), np.linspace(0, 1, k), indexing='ij')
    q = np.stack([np.cos(A), np.sin(A), A * 0 + seed], -1)
    d = np.clip((Q - .6) / .4, 0, 1)
    Rr = np.minimum(Q / .6, 1) * (r + .008) + d * (.014 * np.sin(A * 15 + 3 * noise(q, 2, 1)) + .012 * noise(q, 6, 2) + .014) - .024 * np.exp(-((d - .30) / .09) ** 2)
    Z = z + .014 - .012 * (1 - np.minimum(Q / .6, 1)) - d * (drop + .04 * noise(q, 1.6, seed)) + .004 * noise(np.stack([Rr * np.cos(A), Rr * np.sin(A), Q * 0], -1), 14, 3) * (1 - d)
    put(name, mesh(name, np.stack([Rr * np.cos(A), Rr * np.sin(A), Z], -1), grid_faces(n, k, wrap_u=True)), lib.rag('蒙缸的白布', L(206, 194, 168)), col, f)
    a = np.linspace(0, 2 * np.pi, 80)
    P, F, U = tube(np.stack([(r - .002) * np.cos(a), (r - .002) * np.sin(a), z - .3 * drop + .010 + .003 * np.sin(a * 3)], -1), .004, 6)
    put('扎口绳', mesh('扎口绳', P, F), lib.plain('麻绳', L(150, 124, 88)), col, f)


def big_crock(col, f, x, y):
    """东北角的咸菜缸：酱色釉，淌着一道道"""
    g = sh.sub('咸菜缸', col, f, (x, y, 0))
    prof = [(0, 0), (.150, 0), (.162, .010), (.205, .15), (.245, .36), (.242, .50), (.215, .575), (.205, .592), (.226, .610), (.222, .624), (.190, .610), (.19, .57)]
    P, F, U, A, Z = lathe(prof, 230, 170, .005, 9, fine=.001)
    put('咸菜缸', mesh('咸菜缸', P, F, U, attrs={'glaze': smooth(.10, .14, Z + .05 * noise(P, 5, 2))}), lib.glazed_jar('酱釉缸', L(40, 24, 15), L(98, 58, 30), .13), col, g)
    cap(col, g, .226, .616, .15, 8)


def briquettes(col, f, x, y):
    """一摞蜂窝煤"""
    m = hearth.briquette()
    A, Q = np.meshgrid(np.linspace(0, 2 * np.pi, 260, endpoint=False), np.r_[np.linspace(0, .97, 70), .99, 1.0], indexing='ij')
    X, Y = .052 * Q * np.cos(A), .052 * Q * np.sin(A)
    h = np.zeros_like(X)
    for r, n in ((0, 1), (.021, 5), (.038, 10)):
        for i in range(n):
            a = i / n * 2 * np.pi
            h = np.maximum(h, smooth(.0062, .0048, np.hypot(X - r * np.cos(a), Y - r * np.sin(a))))
    top = np.stack([X, Y, .075 - .030 * h - .002 * (Q > .985)], -1)
    B, C = np.meshgrid(np.linspace(0, 2 * np.pi, 260, endpoint=False), np.linspace(1, 0, 24), indexing='ij')
    side = np.stack([.052 * np.cos(B), .052 * np.sin(B), .073 * C], -1) * (1 + .010 * noise(np.stack([np.cos(B), np.sin(B), C], -1), 8, 2))[..., None]
    V = np.concatenate([top.reshape(-1, 3), side.reshape(-1, 3)])
    F = np.concatenate([grid_faces(260, 72, wrap_u=True), grid_faces(260, 24, wrap_u=True) + 260 * 72])
    me = mesh('蜂窝煤', V, F, attrs={'hole': np.r_[h.ravel(), np.zeros(260 * 24)]})
    me.materials.append(m)
    rng = np.random.default_rng(4)
    for i in range(4):
        for j in range(3):
            for k in range((5, 6, 4, 2)[i] - (j == 2)):
                put('蜂窝煤', me, None, col, f, (x - .17 + i * .109 + rng.normal(0, .003), y + .11 - j * .109 + rng.normal(0, .003), .008 + k * .0755), (0, 0, rng.uniform(0, 6.28)))
    put('蜂窝煤', me, None, col, f, (x + .13, y - .23, .060), (1.52, .1, .7))


def flour(col, f, x, y):
    """一袋面粉：敦实地坐着，袋口拿绳扎了一道"""
    w, d, h = .40, .27, .56
    A, Q = np.meshgrid(np.linspace(0, 2 * np.pi, 220, endpoint=False), np.linspace(0, 1, 190), indexing='ij')
    s = np.r_[np.linspace(0, .10, 20), np.linspace(.10, 1, 171)[1:]]                   # 底 → 身子 → 扎口 → 散开的袋口
    t = np.interp(Q, np.linspace(0, 1, 190), s)
    bot, z = smooth(0, .10, t), np.clip((t - .10) / .90, 0, 1)
    r = np.interp(z, [0, .06, .22, .50, .70, .80, .865, .90, .94, 1.0], [.90, 1.0, 1.06, 1.03, .90, .66, .30, .25, .38, .50])
    k = 2.6 + 1.2 * smooth(.6, .1, z)                                                  # 越往下越方
    c, si = np.cos(A), np.sin(A)
    sq = (np.abs(c) ** k + np.abs(si) ** k) ** (-1 / k)
    ruff = smooth(.62, .88, z)
    sq = sq * (1 - ruff) + ruff * (1 + .13 * np.sin(A * 11 + 2.2 * np.sin(A * 3)) * smooth(.6, .85, z))
    R_ = r * bot ** .5 * sq
    q = np.stack([R_ * c * w / 2, R_ * si * d / 2, z * h], -1)
    wr = .016 * fbm(q, 4, 5, 2) - .011 * np.exp(-np.abs(noise(q * [1, 1, 2.0], 4.5, 7)) / .10) - .009 * np.exp(-np.abs(noise(q * [1.6, 1.6, .8], 7, 11)) / .09)
    wr = wr - .016 * np.exp(-((z - .40 + .06 * np.sin(A * 2)) / .025) ** 2)              # 坐下去压出来的一道褶
    R2 = R_ * (1 + wr * bot / .17)
    V = np.stack([R2 * c * w / 2 * (1 + .06 * smooth(.2, 0, z)), R2 * si * d / 2, z * h + .012 * fbm(q, 5, 3, 9) * ruff + .02 * ruff * np.sin(A * 2 + 1) * smooth(.9, 1, z)], -1)
    F, U = grid_faces(220, 190, wrap_u=True), None
    g = sh.sub('面粉袋', col, f, (x, y, .006), -72)
    put('面粉袋', mesh('面粉袋', V, F, U), hearth.flour_bag(w=w), col, g, (0, 0, 0), (-.05, .03, 0))
    b = np.linspace(0, 2 * np.pi, 80)
    P, F, U = tube(np.stack([.056 * np.cos(b), .040 * np.sin(b), h * .895 + .003 * np.sin(b * 3)], -1), .004, 6)
    put('袋口绳', mesh('袋口绳', P, F), lib.plain('麻绳', L(150, 124, 88)), col, g, (0, 0, 0), (-.05, .03, 0))


def stool(col, f, x, y, rot=8):
    g = sh.sub('小板凳', col, f, (x, y, 0), rot)
    m = lib.wood('小板凳', L(134, 98, 62), L(58, 38, 26), 1.1, .55, gloss=.2)
    board('凳面', .34, .19, .028, m, col, g, (0, 0, .205), 3, r=.008, chips=8, res=.012)
    for sx in (-1, 1):
        for sy in (-1, 1):
            board('凳腿', .030, .028, .20, m, col, g, (sx * .125, sy * .060, .100), 4 + sx, (sy * .12, -sx * -.12, 0), r=.005, chips=3)
        board('凳枨', .018, .12, .022, m, col, g, (sx * .135, 0, .080), 6, r=.004)
    board('凳长枨', .25, .018, .022, m, col, g, (0, 0, .100), 7, r=.004)


def ladle(col, f, x, z):
    """北墙上挂的笊篱：铁丝编的勺头，长木把"""
    m, wd = lib.painted_rust('笊篱铁丝', L(96, 88, 80), keep=.5, dust=.2, local=True), lib.wood('笊篱把', L(122, 90, 58), L(56, 38, 26), 1.0, .5, gloss=.2)
    g = sh.sub('笊篱', col, f, (x, -.045, z))
    G = Merge()
    R_ = .070
    for ax in (0, 1):
        for i in range(17):
            c = -R_ + (i + .5) * R_ * 2 / 17
            h = math.sqrt(R_ ** 2 - c * c)
            s = np.linspace(-h, h, 26)
            zz = .034 * (1 - (s ** 2 + c ** 2) / R_ ** 2)
            q = np.stack([s, zz + .0006 * (ax * 2 - 1), np.full(26, c)], -1)
            P, F, U = tube(q if not ax else q[:, [2, 1, 0]], .0009, 5, False)
            G.add(P * [1, -1, 1], F)
    a = np.linspace(0, 2 * np.pi, 70)
    P, F, U = tube(np.stack([R_ * np.cos(a), a * 0, R_ * np.sin(a)], -1), .0034, 8, False)
    put('笊篱圈', mesh('笊篱圈', P, F), m, col, g, (0, 0, -.36))
    put('笊篱头', G.mesh('笊篱头'), m, col, g, (0, 0, -.36))
    rod('笊篱把', (0, .002, -.285), (0, .006, .02), .0085, wd, col, g, 14)
    rod('笊篱钉', (0, .05, .008), (0, -.02, .012), .003, m, col, g, 8)


def kindling(col, f):
    """灶前右手边地上的几根柴，和靠在灶台边的一小捆树枝"""
    rng = np.random.default_rng(3)
    lm = T.log_mat()
    x, y = SX + .42, -.38
    for i in range(7):
        me = T.log_mesh(i + 2, rng, rng.uniform(.34, .46), rng.uniform(.016, .027))
        me.materials.append(lm)
        put('地上的柴', me, None, col, f, (x + rng.normal(0, .05), y + (i % 4) * .055 - .08, .028 + .042 * (i // 4)), (rng.uniform(0, 6), rng.normal(0, .03), rng.normal(.15, .22)))
    for i in range(16):
        t = np.linspace(0, 1, 18)
        ln = rng.uniform(.55, .95)
        P, F, U = tube(np.stack([.02 * np.sin(t * 5 + i), .02 * np.sin(t * 7 + 2 * i), ln * t], -1), .010 * (1 - .65 * t) * rng.uniform(.7, 1.2) + .0015, 8)
        put('树枝', mesh('树枝', P, F, U), lm, col, f, (SX + .055 + rng.uniform(0, .06), -.05 - rng.uniform(0, .20), .0), (rng.normal(0, .05), -.10 + rng.normal(0, .05), rng.uniform(0, 6)))


def things(col, f, fr):
    shelf(col, f)
    c = K['crock']
    big_crock(col, f, *at(c['x'], c['z']))
    briquettes(col, f, *at(K['coal']['x'], K['coal']['z']))
    flour(col, f, *at(K['flourSack']['x'], K['flourSack']['z']))
    b = K['cornBasket']
    x, y = at(b['x'], b['z'])
    T.corn_basket(col, f, x, y, .20, .27)
    s = K['stool']
    stool(col, f, *at(s['x'], s['z']), 90)
    n, e = sh.sub('北墙挂的', col, fr['n'][0], (0, -.05, 0)), fr['e'][0]
    T.sieve(col, n, 1.62, 1.42, .25)
    ladle(col, n, 1.18, 1.62)
    T.chilies(col, e, K['windows'][0]['z'] - Z0 + .56, 1.78, .50, 70)
    kindling(col, f)
    ap.bulb(col, f, 1.45, -2.35, TOP - .02, .42)


def build():
    col = collection('厨房里头')
    f = sh.room_frame('厨房里头', col, {'origin': {'x': X0, 'z': Z0}}, FL)
    fr = shell(col, f)
    stove(col, f)
    bellows(col, f)
    things(col, f, fr)
