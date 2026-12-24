"""裸露的黄土地：近处细网格真起伏，散着碎土粒、麦秸、泡桐落叶。"""
import math
import os

import numpy as np

from core.util import LAYOUT, collection, fbm, grid_faces, mesh, noise, obj, rounded_box, sample, smooth, yard
from materials import lib

HOUSE = LAYOUT['NORTH_HOUSE']
VAT = yard(LAYOUT['WATER_VAT']['x'], 0, LAYOUT['WATER_VAT']['z'])
TREE = yard(LAYOUT['TREES'][0]['x'], 0, LAYOUT['TREES'][0]['z'])


def height(X, Y):
    P = np.stack([X, Y, np.zeros_like(X)], -1)
    h = .018 * fbm(P, .55, 3, 1) + .009 * fbm(P, 2.2, 4, 2) + .0035 * fbm(P, 9, 4, 3)
    st = HOUSE['steps']
    front = -HOUSE['rect']['z1'] - st['count'] * st['run']
    d = np.where((X > st['x0']) & (X < st['x1']), front - Y, 9)
    h = h + .022 * np.exp(-np.abs(d) / .09) * (.6 + .6 * fbm(P, 3, 3, 8))              # 台阶根积的土
    dv = np.hypot(X - VAT[0], Y - VAT[1])
    h = h + .018 * np.exp(-((dv - .30) / .10) ** 2)                                    # 水缸坐进土里
    dt = np.hypot(X - TREE[0], Y - TREE[1])
    h = h + .06 * np.exp(-np.maximum(dt - .3, 0) / .22) * (1 + .5 * noise(P, 3, 4))    # 树根拱起来的土
    door = HOUSE['rooms'][0]['door']['x']
    h = h - .012 * np.exp(-((X - door) / .5) ** 2) * smooth(front - 2.5, front - .3, Y)  # 门前踩实的窝
    G = LAYOUT['GARDEN']['rect']                                                       # 菜地：两条垄，土翻松了
    k = smooth(G['x0'] - .1, G['x0'] + .15, X) * smooth(-G['z1'] - .1, -G['z1'] + .15, Y) * smooth(-G['z0'] + .1, -G['z0'] - .15, Y)
    h = h + k * (.085 * (np.exp(-((X - 5.52) / .17) ** 2) + np.exp(-((X - 6.58) / .17) ** 2)) - .02 + .030 * fbm(P, 11, 4, 12))
    I = LAYOUT['YARD_ITEMS']['impatiens']                                              # 指甲桃脚下
    h = h + np.exp(-(np.hypot(X - I['x'], Y + I['z']) / (I['r'] + .06)) ** 4) * (.035 + .025 * fbm(P, 14, 4, 13))
    return h


def patch(name, x0, x1, y0, y1, res, mat, col, drop=None):
    nx, ny = int((x1 - x0) / res), int((y1 - y0) / res)
    X, Y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny), indexing='ij')
    P0 = np.stack([X, Y, X * 0], -1)
    loose = smooth(.02, .34, fbm(P0, 1.3, 5, 21)) * .9
    door = HOUSE['rooms'][0]['door']['x']
    loose = loose * (1 - .8 * np.exp(-((X - door) / .6) ** 2))
    dv = np.hypot(X - VAT[0] - .1, Y - VAT[1] + .2)
    wet = smooth(.75, .35, dv + .22 * fbm(P0, 4, 4, 5))
    W = LAYOUT['WELL']                                                                 # 井台周围常年是湿的，水往南淌
    dw = np.hypot(X - W['x'], (Y + W['z'] + .35) * .85) + .5 * fbm(P0, 1.6, 5, 15)
    wet = np.maximum(wet, smooth(W['wetRadius'] * 1.15, W['wetRadius'] * .7, dw))
    I, G = LAYOUT['YARD_ITEMS']['impatiens'], LAYOUT['GARDEN']['rect']
    wet = np.maximum(wet, .8 * smooth(.45, .3, np.hypot(X - I['x'], Y + I['z']) + .1 * fbm(P0, 6, 3, 6)))
    bed = smooth(G['x0'] - .1, G['x0'] + .15, X) * smooth(-G['z1'] - .1, -G['z1'] + .15, Y) * smooth(-G['z0'] + .1, -G['z0'] - .15, Y)
    wet = np.maximum(wet, .45 * bed)
    loose = np.maximum(loose, bed)
    Z = height(X, Y)
    if res < .03:
        Z = Z + .0055 * (sample('polyhaven/dirt_floor_disp.jpg', X / .95, Y / .95) - .5)
        Z = Z + loose * .016 * (sample('polyhaven/brown_mud_dry_disp.jpg', X / 1.5, Y / 1.5) - .5)
    f = grid_faces(nx, ny)
    if drop:
        cx, cy = X.ravel()[f].mean(1), Y.ravel()[f].mean(1)
        f = f[~((cx > drop[0]) & (cx < drop[1]) & (cy > drop[2]) & (cy < drop[3]))]
    me = mesh(name, np.stack([X, Y, Z], -1), f, attrs={'loose': loose, 'wet': wet})
    return obj(name, me, mat, col)


def crumbs(col, rng, area, n):
    """碎土粒和小石子"""
    ms = []
    mats = [lib.plain('土粒', lib.lin(176, 144, 104)), lib.plain('石子', lib.lin(140, 126, 110))]
    for i in range(9):
        P, F, U = rounded_box((1, .8, .6), .22, r=.3, seed=i, rough=0, big=.28)
        P = P * (1 + .12 * noise(P, 4, i))[:, None]
        me = mesh(f'土粒{i}', P, F, U)
        me.materials.append(mats[0 if i < 7 else 1])
        ms.append(me)
    x0, x1, y0, y1 = area
    x, y = rng.uniform(x0, x1, n * 3), rng.uniform(y0, y1, n * 3)
    k = fbm(np.stack([x, y, x * 0], -1), 1.3, 5, 21)
    ok = rng.random(n * 3) < smooth(-.25, .35, k)
    x, y = x[ok][:n], y[ok][:n]
    z = height(x, y)
    s = np.clip(rng.lognormal(-5.3, .55, len(x)), .002, .022)
    for a, b, c, q in zip(x, y, z, s):
        obj('土粒', ms[rng.integers(9)], None, col, (a, b, c + q * .1), tuple(rng.uniform(0, 6.28, 3)), (q, q, q))


def straw(col, rng, area, n):
    ms = []
    mat = lib.plain('麦秸', lib.lin(206, 176, 116), .6)
    for i in range(6):
        t = np.linspace(0, 1, 9)
        a = np.linspace(0, 2 * np.pi, 7)[:-1]
        T, A = np.meshgrid(t, a, indexing='ij')
        L = rng.uniform(.03, .11)
        r = .0011
        bend = rng.uniform(-.25, .25) * L
        P = np.stack([T * L, bend * np.sin(T * math.pi) + r * np.cos(A), r * np.sin(A)], -1)
        P = np.transpose(P, (1, 0, 2))
        me = mesh(f'麦秸{i}', P, grid_faces(6, 9, wrap_u=True))
        me.materials.append(mat)
        ms.append(me)
    x, y = rng.uniform(area[0], area[1], n), rng.uniform(area[2], area[3], n)
    z = height(x, y)
    for a, b, c in zip(x, y, z):
        obj('麦秸', ms[rng.integers(6)], None, col, (a, b, c + .003), (0, rng.normal(0, .06), rng.uniform(0, 6.28)))


def build(near=(-5.2, 1.6, -1.6, 3.35)):
    col = collection('地面')
    mat = lib.ground()
    x0, x1, y0, y1 = near
    patch('黄土地_近', x0, x1, y0, y1, .0075, mat, col)
    patch('黄土地_远', -14, 14, -14, 5, .06, mat, col, drop=(x0 + .03, x1 - .03, y0 + .03, y1 - .03))
    rng = np.random.default_rng(3)
    crumbs(col, rng, (x0, x1, y0, y1 - .25), 5200)
    straw(col, rng, (x0, x1, y0, y1 - .3), 260)


def build_yard(fine=None):
    """整个院子的地面：院里细、院外粗。"""
    col = collection('地面')
    mat = lib.ground()
    x0, x1, y0, y1 = -7.45, 7.45, -8.9, 3.95
    fine = fine or float(os.environ.get('GROUND', .012))           # 看草图时 GROUND=.03，快
    patch('黄土地_院里', x0, x1, y0, y1, fine, mat, col)
    rng = np.random.default_rng(3)
    crumbs(col, rng, (-7.0, 7.0, -8.5, 3.0), 15000)
    straw(col, rng, (-7.0, 7.0, -8.5, 3.0), 900)
