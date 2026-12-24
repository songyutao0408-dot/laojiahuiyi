"""厨房外观：旧砖墙上残留着泥灰皮、往外挑的水泥顶板、砖烟囱、木板门、糊塑料布的小窗，墙根堆着东西。"""
import math

import numpy as np

from buildings.doors import plank_door
from core.shapes import BW, JOINT, ROW, Bricks, frame, put, rbox, skin
from core.util import LAYOUT, box, collection, fbm, grid_faces, mesh, noise, yard
from materials import lib
from yard import kitchen_things as T

K = LAYOUT['KITCHEN']
R = K['rect']
X0, X1 = R['x0'], R['x1']
Y0, Y1 = -R['z1'], -R['z0']            # Blender y：南、北
TOP = K['height'] - .12                # 顶板底下
FL = K['floor']
LIN = 2 * ROW                          # 木过梁高


def east(z):
    """东墙局部 x（从南往北）"""
    return R['z1'] - z


def regions(side):
    out = []
    for q in K['outside']['plaster'][side]:
        if side == 'e':
            a, b, L = east(q['z1']), east(q['z0']), Y1 - Y0
        elif side == 's':
            a, b, L = q['x0'] - X0, q['x1'] - X0, X1 - X0
        else:
            a, b, L = X1 - q['x1'], X1 - q['x0'], X1 - X0
        out.append((a - 1 if a < .01 else a, b + 1 if b > L - .01 else b, q['y0'], q['y1'] + 1 if q['y1'] > 2.2 else q['y1']))
    return out


def walls(col):
    B = Bricks(lib.old_brick('厨房砖', pale=.12, extra=lib.kitchen_soot, tone=(.80, .70, .60, 1)), lib.mortar('厨房灰缝', extra=lib.kitchen_soot), decay=(.42, .2), tag='厨砖', seed=21)
    inner = lib.plain('厨房内墙', lib.lin(112, 102, 90))
    d, w = K['door'], K['windows'][0]
    dx, wx = east(d['z']), east(w['z'])
    dh = (dx - d['width'] / 2, dx + d['width'] / 2, -.01, FL + d['height'])
    wh = (wx - w['width'] / 2, wx + w['width'] / 2, FL + w['sill'], FL + w['sill'] + w['height'])
    L, D = Y1 - Y0, X1 - X0
    e, s = frame('厨房东墙', col, (X1, Y0), 90), frame('厨房南墙', col, (X0, Y0), 0)
    n, wf = frame('厨房北墙', col, (X1, Y1), 180), frame('厨房西墙', col, (X0, Y1), -90)
    lint = [(h[0] - .16, h[1] + .16, h[3], h[3] + LIN) for h in (dh, wh)]
    sill = (wh[0] - .05, wh[1] + .05, wh[2] - .063, wh[2])
    B.wall(col, e, L, TOP, [dh, wh, sill, *lint], toothed=(0, 0))
    B.wall(col, s, D, TOP, toothed=(1, 1))
    B.wall(col, n, D, TOP, toothed=(1, 1))
    B.wall(col, wf, L, TOP, toothed=(0, 0), mortar_res=.03)
    for f, l, h in ((e, L, [dh, wh]), (s, D, []), (n, D, []), (wf, L, [])):
        B.core(col, f, l, TOP, h, K['wall'], inner)
    beam = lib.wood('厨房过梁', lib.lin(112, 84, 58), lib.lin(40, 30, 24), 1.2, .85)
    for i, (a, b, c, z) in enumerate(lint):
        rbox('木过梁', (b - a, .13, z - c - .004), beam, col, e, ((a + b) / 2, .062, (c + z) / 2), res=.012, r=.006, seed=i + 3, rough=.0018, chips=6, big=.004)
    x = sill[0]                                                    # 窗台：一皮挑出来的砖
    while x < sill[1] - .05:
        B.one(col, e, (x + BW / 2, .075, wh[2] - .03), (0, 0, math.pi / 2 + B.rng.normal(0, .012)))
        x += BW + JOINT
    # 残留的泥灰皮
    mud = lib.mud_plaster(extra=lib.kitchen_soot)
    kw = dict(res=.0065, wrap=.013)
    skin('东墙泥皮', col, e, L, TOP, regions('e'), mud, seed=1, holes=[(dh[0], dh[1], 0, dh[3]), (wh[0] - .01, wh[1] + .01, sill[2] - .01, wh[3])], **kw)
    skin('南墙泥皮', col, s, D, TOP, regions('s'), mud, seed=2, **kw)
    skin('北墙泥皮', col, n, D, TOP, regions('n'), mud, seed=3, **kw)
    return B, e, dh, wh


def window(col, e, wh):
    a, b, c, z = wh
    m = lib.wood('厨房窗木', lib.lin(128, 100, 70), lib.lin(50, 36, 26), 1.1, .8)
    w, h = b - a, z - c
    f = frame('厨房窗', col, ((a + b) / 2, .07, c), 0)
    f.parent = e
    for i, x in enumerate((-w / 2 + .024, w / 2 - .024)):
        rbox('窗框', (.048, .06, h), m, col, f, (x, 0, h / 2), res=.012, r=.004, seed=i, chips=5)
    for i, q in enumerate((.022, h - .022)):
        rbox('窗框', (w - .096, .06, .044), m, col, f, (0, 0, q), res=.012, r=.004, seed=i + 3, chips=4)
    rbox('窗棂', (.026, .036, h - .088), m, col, f, (0, -.002, h / 2), res=.01, r=.004, seed=7, chips=4)
    rbox('窗棂', (w - .096, .034, .026), m, col, f, (0, -.003, h * .5), res=.01, r=.004, seed=8, chips=4)
    U, V = np.meshgrid(np.linspace(-w / 2 + .03, w / 2 - .03, 160), np.linspace(.03, h - .03, 140), indexing='ij')
    P = np.stack([U, V * 0, V], -1)
    q = P + .05 * np.stack([noise(P, 6, 1), P[..., 0] * 0, noise(P, 6, 2)], -1)
    wr = 0
    for k, (an, sc, amp) in enumerate(((.5, 5, .006), (-.9, 7, .0045), (1.5, 9, .003), (.1, 13, .002))):    # 几个方向的褶
        ca, sa = math.cos(an), math.sin(an)
        r1 = np.stack([(q[..., 0] * ca + q[..., 2] * sa), q[..., 0] * 0, .35 * (-q[..., 0] * sa + q[..., 2] * ca)], -1)
        wr = wr + amp * np.exp(-np.abs(noise(r1, sc, 3 + k)) / .12) * (.5 + .5 * noise(P, 4, k + 9))
    P[..., 1] = .024 + .012 * fbm(P, 3, 4, 5) - wr
    put('塑料布', mesh('塑料布', P, grid_faces(160, 140)), lib.plastic_sheet(), col, f)


def roof(col, B):
    slab = lib.roof_slab()
    ov = .17
    P = rbox('水泥顶板', (X1 - X0 + 2 * ov, Y1 - Y0 + 2 * ov, .12), slab, col, None, ((X0 + X1) / 2, (Y0 + Y1) / 2, TOP + .06), res=.022, r=.016, seed=5,
             rough=.006, chips=46, chip_size=.05, big=.012)
    f = frame('顶上的砖', col, (0, 0, K['height']), 0)
    rng = np.random.default_rng(9)
    for x, y, a in ((-5.0, -2.2, .3), (-5.02, -2.08, .22), (-5.1, .2, 1.3), (-6.4, 1.2, .1), (-4.75, 1.4, 1.1), (-6.9, -1.7, .8)):
        B.one(col, f, (x, y, .024 + (.0 if a != .22 else .0)), (rng.normal(0, .03), rng.normal(0, .03), a))
    # 烟囱
    c = K['chimney']
    cx, cy, s = c['x'], -c['z'], c['size']
    C = Bricks(lib.old_brick('烟囱砖', pale=.3, extra=lib.chimney_soot), lib.mortar('烟囱灰缝', extra=lib.chimney_soot), decay=(.3, .3), tag='烟囱砖', seed=5)
    h = c['top'] - K['height'] + .01
    base = frame('烟囱', col, (cx, cy, K['height'] - .01), 0)
    for i, (ox, oy, a) in enumerate(((-s / 2, -s / 2, 0), (s / 2, -s / 2, 90), (s / 2, s / 2, 180), (-s / 2, s / 2, -90))):
        for z0, hh, g in ((0, h - 2 * ROW, 0), (h - 2 * ROW, 2 * ROW, .03)):     # 顶上两皮往外挑
            r = math.radians(a)
            ex = (ox + (g if ox > 0 else -g), oy + (g if oy > 0 else -g))
            fr = frame('烟囱面', col, (ex[0], ex[1], z0), a)
            fr.parent = base
            C.wall(col, fr, s + 2 * g, hh, toothed=(i % 2, i % 2), rowdy=.003)
    black = lib.plain('烟道', lib.lin(18, 15, 13))
    for sx, sy, w, d in ((-1, 0, .1, s - .06), (1, 0, .1, s - .06), (0, -1, s - .06, .1), (0, 1, s - .06, .1)):
        rbox('烟道', (w, d, h - .02), black, col, base, (sx * (s / 2 - .085), sy * (s / 2 - .085), h / 2 - .012), res=.05, r=.004, rough=.003)
    rbox('烟囱根', (s + .1, s + .1, .05), slab, col, base, (0, 0, .018), res=.012, r=.018, seed=4, rough=.004, chips=8, chip_size=.04)


def things(col, e):
    o = K['outside']
    ex = lambda z: east(z)
    T.sieve(col, e, ex(o['sieve']['z']), o['sieve']['y'])
    T.chilies(col, e, ex(o['chili']['z']), o['chili']['y'] - .08)
    T.broom(col, e, ex(o['broom']['z']))
    T.jar(col, e, ex(o['jar']['z']))
    T.crock(col, e, ex(o['crock']['z']))
    p = o['woodpile']
    T.woodpile(col, e, .02, ex(p['z0']) + .02, p['depth'], p['height'])
    T.ladder(col, e, .30, .74, 2.02)
    b = o['cornBasket']
    T.corn_basket(col, e, ex(b['z']), -(b['x'] - X1))
    q = o['stalks']
    T.stalks(col, e, ex(q['z']) + .16, -(q['x'] - X1) - .22, -1.2)


def build():
    col = collection('厨房')
    B, e, dh, wh = walls(col)
    window(col, e, wh)
    roof(col, B)
    d = K['door']
    f = frame('厨房门口', col, (X1, -d['z'], 0), 90)
    board = lib.wood('厨房门板', lib.lin(136, 104, 70), lib.lin(44, 32, 24), 1.2, .8, grime=(FL + .05, FL + 1.0))
    fr = lib.wood('厨房门框', lib.lin(112, 84, 58), lib.lin(40, 30, 24), 1.2, .8, grime=(FL, FL + .6))
    plank_door(col, f, d['width'], d['height'], FL, K['wall'], (36,), (None,), board, fr, seed=500, side=lib.plain('厨房门洞', lib.lin(132, 116, 96)), single=True)
    rbox('门口水泥台阶', (1.12, .36, .09), lib.cement('厨房台阶'), col, f, (0, -.19, .02), res=.010, r=.012, seed=3, rough=.004, chips=12, chip_size=.05, big=.006)
    box('厨房地', X0 + .2, X1 - .1, Y0 + .2, Y1 - .2, -.05, FL - .035, lib.plain('厨房地面', lib.lin(104, 88, 70)), col)
    things(col, e)
