"""做蜡烛的家什：两台灌凉水的铁皮槽子、煤球炉上化蜡的铝锅、浇蜡的小壶、地上的蜡滴子。"""
import math

import numpy as np

from core.shapes import Merge, put, rbox, tube
from core.util import fbm, grid_faces, mesh, noise, smooth
from materials import indoor, lib
from rooms.furniture import board
from rooms.shell import sub
from vehicles.parts import bend, pipe, rod, spin

L = lib.lin


def machine(col, f, ln, dp, fresh, seed):
    """一台：上宽下窄的长槽子，顶上一块浇蜡的铁板，三排刚顶上来的白蜡烛头。原点在地上、背面中点"""
    rng = np.random.default_rng(seed)
    m, iron = indoor.waxed_brass(f'蜡糊的铜皮{seed}'), lib.painted_rust('蜡机铁架', L(58, 50, 44), keep=.35, dust=.5, local=True)
    z0, z1 = .27, .74
    yc = -dp / 2
    n = 260
    a = np.linspace(0, 1, n, endpoint=False) * 4                             # 绕一圈的长方形，带小圆角
    k, t = a.astype(int), a % 1
    s = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]], float)
    B = s[k] + (s[k + 1] - s[k]) * t[:, None]
    rows = []
    for z in np.linspace(z0, z1, 40):
        w = .5 * np.interp(z, [z0, z1], [ln - .10, ln])
        d = .5 * np.interp(z, [z0, z1], [dp * .52, dp])
        q = np.stack([B[:, 0] * w, yc + B[:, 1] * d, np.full(n, z - z0)], -1)
        bulge = .006 * np.sin((z - z0) / (z1 - z0) * np.pi) + .004 * fbm(q + seed, 5, 3, seed)
        q[:, :2] += B * bulge[:, None] * (np.abs(B) > .999)
        rows.append(q)
    put('蜡槽子', mesh('蜡槽子', np.stack(rows, 1), grid_faces(n, 40, wrap_u=True)), m, col, f, (0, 0, z0))
    rbox('槽底', (ln - .11, dp * .5, .01), iron, col, f, (0, yc, z0 + .004), res=.04, r=.002)
    for z, g in ((z1 - .004, .012), (z0 + .012, .004), ((z0 + z1) / 2, .006)):                  # 角铁箍
        d = np.interp(z, [z0, z1], [dp * .52, dp])
        w = np.interp(z, [z0, z1], [ln - .10, ln])
        for sy in (-1, 1):
            rbox('箍', (w + .026, .010, .026), m, col, f, (0, yc + sy * (d / 2 + g), z), res=.012, r=.003, seed=seed, rough=.001)
        for sx in (-1, 1):
            rbox('箍', (.010, d + .02, .026), m, col, f, (sx * (w / 2 + g), yc, z), res=.012, r=.003, seed=seed + 1, rough=.001)
    top = z1 + .012
    X, Y = np.meshgrid(np.linspace(-ln / 2 + .004, ln / 2 - .004, 170), np.linspace(-dp / 2 + .004, dp / 2 - .004, 70), indexing='ij')
    q = np.stack([X, Y, X * 0 + seed], -1)
    if fresh:                                                               # 刚浇的一层黄蜡
        e = smooth(0, .03, np.minimum(ln / 2 - np.abs(X), dp / 2 - np.abs(Y)))
        Z = .004 + .007 * e + .0014 * fbm(q, 14, 3, 1)
        mt = indoor.wax('刚浇的黄蜡', L(226, 176, 52), .5)
    else:
        Z = .0016 * fbm(q, 12, 4, 2)
        mt = m
    put('浇蜡板', mesh('浇蜡板', np.stack([X, Y, Z], -1), grid_faces(170, 70)), mt, col, f, (0, yc, top - .012 + (.0 if fresh else .006)))
    for sy in (-1, 1):
        rbox('板沿', (ln, .006, .030), m, col, f, (0, yc + sy * (dp / 2 - .002), top), res=.012, r=.002, seed=9, rough=.0008)
    for sx in (-1, 1):
        rbox('板沿', (.006, dp, .030), m, col, f, (sx * (ln / 2 - .002), yc, top), res=.012, r=.002, seed=8, rough=.0008)
    white, wick, ring_ = indoor.wax('白蜡', L(232, 226, 208), .6), lib.fiber('蜡芯', L(196, 184, 158), L(226, 218, 196)), lib.bsdf_simple('模子口', L(96, 74, 40), .4, .8)
    G, K, R = Merge(), Merge(), Merge()
    nx = int((ln - .08) / .050)
    for j in range(3):
        for i in range(nx + 1):
            x, y = -ln / 2 + .04 + i * (ln - .08) / nx, yc + (j - 1) * dp * .29
            h = max(.0, rng.normal(.052, .012)) if rng.random() < .93 else .004
            t = np.linspace(0, 1, 9)
            P, F, U = tube(np.stack([x + rng.normal(0, .0015) * t, y + rng.normal(0, .0015) * t, top - .010 + t * (h + .010)], -1), .0098 - .0012 * t ** 6, 14)
            G.add(P, F, U)
            P, F, U = tube(np.array([[x, y, top + h - .002], [x + rng.normal(0, .001), y, top + h + .010], [x + rng.normal(0, .004), y + rng.normal(0, .004), top + h + .018]]), .0009, 5)
            K.add(P, F, U)
            a = np.linspace(0, 2 * np.pi, 18)
            P, F, U = tube(np.stack([x + .0125 * np.cos(a), y + .0125 * np.sin(a), a * 0 + top - .003], -1), .0022, 6, False)
            R.add(P, F, U)
    put('蜡烛头', G.mesh('蜡烛头'), white, col, f)
    put('蜡芯', K.mesh('蜡芯'), wick, col, f)
    put('模子口', R.mesh('模子口'), ring_, col, f)
    D = Merge()                                                             # 沿着边淌下来的蜡泪
    for _ in range(95):
        side = rng.choice(4, p=[.44, .12, .32, .12])
        u, L_ = rng.uniform(-.48, .48), rng.uniform(.04, .34) * rng.random() ** .5 + .03
        zz = np.linspace(z1 + .010, z1 + .010 - L_, 16)
        w = np.interp(zz, [z0, z1], [ln - .10, ln]) / 2 + .016
        d = np.interp(zz, [z0, z1], [dp * .52, dp]) / 2 + .016
        wob = .004 * np.sin(zz * 60 + u * 40)
        x, y = [(u * ln + wob, yc - d), (w, yc + u * dp + wob), (u * ln + wob, yc + d), (-w, yc + u * dp + wob)][side]
        r = rng.uniform(.0028, .0062) * (.7 + .5 * np.linspace(0, 1, 16) ** 6)
        P, F, U = tube(np.stack(np.broadcast_arrays(x, y, zz), -1), r, 8)
        D.add(P, F, U)
    put('蜡泪', D.mesh('蜡泪'), indoor.wax(f'蜡泪{seed}', L(222, 194, 118), .5), col, f)
    for sx in (-1, 1):                                                       # 矮铁架
        for sy in (-1, 1):
            rbox('蜡机腿', (.026, .026, z0 + .01), iron, col, f, (sx * (ln / 2 - .09), yc + sy * dp * .24, (z0 + .01) / 2), res=.02, r=.003, seed=3, rough=.001)
        rbox('蜡机枨', (.020, dp * .46, .020), iron, col, f, (sx * (ln / 2 - .09), yc, .10), res=.02, r=.003)
    rod('放水嘴', (ln / 2 - .06, yc - dp * .26, z0 + .035), (ln / 2 - .06, yc - dp * .26 - .055, z0 + .030), .009, m, col, f)


def stove(col, f):
    """煤球炉：铁皮筒子、耐火泥炉口，上头坐着化蜡的铝锅。原点在地上正中"""
    iron = lib.painted_rust('煤球炉', L(56, 52, 48), keep=.35, dust=.6, local=True)
    clay = lib.plain('炉口泥', L(120, 92, 68))
    spin('炉身', [(0, .05), (.135, .05), (.140, .055), (.140, .08), (.137, .085), (.137, .38), (.141, .385), (.141, .405), (.136, .41), (.125, .412)], iron, col, f, (0, 0, 0), 'z', 90, 90, .001)
    spin('炉口', [(.138, .408), (.130, .420), (.100, .424), (.074, .415), (.066, .38), (.066, .20)], clay, col, f, (0, 0, 0), 'z', 70, 60, .002)
    coal = lib.M('蜂窝煤')
    r = coal.math('ADD', coal.noise(coal.obj(), 20, 5, .7), 0)
    e = coal.bsdf(coal.mix(coal.step(r, .4, .65), L(40, 30, 28), L(150, 116, 100)), .95, None)
    e.node.inputs['Emission Color'].default_value = L(255, 74, 14)
    e.node.inputs['Emission Strength'].default_value = .3
    coal = coal.done(e)
    spin('煤', [(0, .372), (.066, .372)], coal, col, f, (0, 0, 0), 'z', 40, 10)
    for i in range(3):
        a = i * 2.094 + .5
        rbox('炉脚', (.022, .022, .055), iron, col, f, (.11 * math.cos(a), .11 * math.sin(a), .027), (0, 0, a), res=.01, r=.003)
        rbox('支锅铁', (.050, .012, .018), iron, col, f, (.092 * math.cos(a), .092 * math.sin(a), .431), (0, 0, a), res=.01, r=.003)
    rbox('炉门', (.088, .010, .062), iron, col, f, (-.02, -.141, .12), res=.01, r=.003, seed=4, rough=.001)
    pipe('炉提手', [(-.142, 0, .33), (-.185, 0, .30), (-.185, 0, .22), (-.142, 0, .20)], .005, iron, col, f)
    alu = lib.galvanized('旧铝锅')
    z = .441
    spin('铝锅', [(0, 0), (.108, 0), (.120, .006), (.126, .020), (.127, .105), (.133, .108), (.133, .112), (.126, .112), (.123, .106), (.122, .022), (.112, .010), (0, .008)], alu, col, f, (0, 0, z), 'z', 100, 100, .0008)
    for s in (-1, 1):
        pipe('锅耳', [(s * .126, -.035, .088), (s * .158, -.026, .092), (s * .158, .026, .092), (s * .126, .035, .088)], .0048, alu, col, f, 10, 40, loc=(0, 0, z))
    A, T = np.meshgrid(np.linspace(0, 2 * np.pi, 70), np.linspace(0, 1, 20), indexing='ij')
    put('化开的蜡', mesh('化开的蜡', np.stack([T * .1235 * np.cos(A), T * .1235 * np.sin(A), T * 0 + z + .074], -1), grid_faces(70, 20)),
        lib.bsdf_simple('化开的蜡', L(206, 160, 60), .06, 0, **{'Subsurface_Weight': .5, 'Subsurface_Radius': (.02, .012, .004), 'Coat_Weight': .5}), col, f)


def pourer(col, f, loc, rot):
    """浇蜡的铁皮小壶"""
    g = sub('蜡壶', col, f, loc, rot)
    m = indoor.waxed_brass('蜡壶皮')
    spin('蜡壶', [(0, .002), (.056, .002), (.060, 0), (.061, .005), (.050, .10), (.048, .125), (.052, .130), (.051, .127), (.046, .122), (.047, .10), (.056, .008), (0, .006)], m, col, g, (0, 0, 0), 'z', 70, 70, .001)
    P, F, U = tube(bend([(.050, 0, .035), (.090, 0, .070), (.118, 0, .118), (.136, 0, .128)], 40), np.linspace(.014, .006, 40), 16, False)
    put('蜡壶嘴', mesh('蜡壶嘴', P, F), m, col, g)
    pipe('蜡壶把', [(-.049, 0, .108), (-.092, 0, .112), (-.100, 0, .070), (-.090, 0, .030), (-.057, 0, .030)], .0048, m, col, g)


def drips(col, f, spots):
    """地上几滩蜡"""
    for i, (x, y, r) in enumerate(spots):
        A, T = np.meshgrid(np.linspace(0, 2 * np.pi, 90), np.linspace(0, 1, 22), indexing='ij')
        c = np.stack([np.cos(A), np.sin(A), A * 0 + i * 3.7], -1)
        R = r * (.72 + .5 * noise(c, 1.4, i) + .16 * noise(c, 4, i + 9))
        put('蜡滩', mesh('蜡滩', np.stack([x + T * R * np.cos(A), y + T * R * np.sin(A), .0062 * np.sqrt(np.clip(1 - T ** 3, 0, 1)) - .001], -1), grid_faces(90, 22)), indoor.wax(f'蜡滩{i}', L(226, 206, 146), .4), col, f)
