"""压水井：砖垒的井台抹着水泥面，铸铁泵身墨绿漆掉得斑驳，一米来长的压杆，镀锌铁桶接着水，葫芦瓢扣在台上。"""
import math

import numpy as np

from core.shapes import Bricks, frame, lathe, put, rbox, tube
from core.util import LAYOUT, collection, fbm, grid_faces, mesh, noise, smooth, yard
from materials import lib


def build():
    W = LAYOUT['WELL']
    col = collection('压水井')
    p = W['platform']
    x, y, _ = yard(W['x'], 0, W['z'])
    f = frame('井台', col, (x, y, 0), 0)
    w, d, h = p['width'], p['depth'], p['height']
    B = Bricks(lib.old_brick('井台砖', tone=(.72, .68, .64, 1)), lib.mortar('井台灰缝'), decay=(.4, .4), tag='井砖', seed=61)
    for i, (ox, oy, a, L) in enumerate(((-w / 2, -d / 2, 0, w), (w / 2, -d / 2, 90, d), (w / 2, d / 2, 180, w), (-w / 2, d / 2, -90, d))):
        q = frame('井台面', col, (ox, oy, .008), a)
        q.parent = f
        B.wall(col, q, L, h - .066, toothed=(i % 2, i % 2))
    wet = lib.M('湿水泥')
    p0 = wet.pos()
    s = wet.sep(p0)
    r = wet.math('SQRT', wet.math('ADD', wet.math('POWER', wet.math('SUBTRACT', s[0], x), 2), wet.math('POWER', wet.math('SUBTRACT', s[1], y - .22), 2)))
    k = wet.step(wet.math('ADD', r, wet.math('MULTIPLY', wet.noise(p0, 6, 6, .65), .35)), .62, .38)
    c = wet.mix(.55, wet.hsv(wet.tex('polyhaven/dirty_concrete_diff.jpg', p0, 1.1), s=.6, v=1.0), lib.lin(206, 194, 172), 'MULTIPLY')
    c = wet.mix(wet.math('MULTIPLY', wet.step(wet.noise(p0, 9, 7, .7), .5, .7), .5), c, lib.lin(92, 98, 62))       # 青苔
    c = wet.mix(wet.math('MULTIPLY', k, .62), c, lib.lin(38, 34, 28))
    ro = wet.math('SUBTRACT', .9, wet.math('MULTIPLY', k, .74))
    b = wet.bump(wet.math('ADD', wet.tex('polyhaven/dirty_concrete_disp.jpg', p0, .8, color=False), wet.noise(p0, 40, 7, .7)), .004)
    cem = wet.done(wet.bsdf(c, ro, b, **{'Specular_IOR_Level': .5}))
    rbox('井台面', (w + .05, d + .05, .062), cem, col, f, (0, 0, h - .031), res=.008, r=.016, seed=2, rough=.004, chips=16, chip_size=.05, big=.004)

    iron = lib.painted_rust('井泵漆', lib.lin(40, 74, 54), keep=.62)
    rust = lib.painted_rust('井泵铁', lib.lin(70, 50, 40), keep=.15)
    shiny = lib.plain('磨亮的铁', lib.lin(150, 142, 132), .3, Metallic=.9)

    def turn(name, prof, mat, loc=(0, 0, 0), rot=(0, 0, 0), sides=80, n=140):
        P, F, U, A, Z = lathe(prof, n, sides, .0012, 3, fine=.0006)
        return put(name, mesh(name, P, F, U), mat, col, f, loc, rot)
    z = h
    turn('泵身', [(0, z - .004), (.118, z - .004), (.122, z + .006), (.120, z + .016), (.075, z + .020), (.062, z + .035), (.058, z + .10), (.057, z + .30),
                 (.062, z + .325), (.074, z + .335), (.075, z + .35), (.072, z + .36), (.074, z + .46), (.078, z + .56), (.092, z + .60), (.096, z + .615), (.092, z + .622), (.082, z + .612), (.070, z + .56), (.066, z + .45), (0, z + .44)], iron)
    for i in range(4):                                                      # 底法兰四颗螺栓
        a = math.pi / 4 + i * math.pi / 2
        o = rbox('螺栓', (.022, .022, .014), rust, col, f, (.099 * math.cos(a), .099 * math.sin(a), z + .024), (0, 0, a * 1.7), res=.004, r=.003)
        P, F, U = tube([(0, 0, 0), (0, 0, .022)], .0055, 10)
        put('螺杆', mesh('螺杆', P, F), rust, col, f, (.099 * math.cos(a), .099 * math.sin(a), z + .022))
    # 出水嘴：朝南，往下弯
    t = np.linspace(0, 1, 40)
    path = np.stack([t * 0, -.05 - .165 * np.minimum(t * 1.35, 1) - .0 * t, z + .455 + .012 * np.sin(t * 3) - .085 * np.clip(t - .55, 0, 1) ** 1.3 * 2.4], -1)
    path[:, 1] = -.05 - .15 * np.sin(np.clip(t, 0, 1) * math.pi / 2) ** .9
    P, F, U = tube(path, .027 + .004 * np.exp(-((t - 1) / .06) ** 2) + .006 * np.exp(-(t / .1) ** 2), 26, False)
    put('出水嘴', mesh('出水嘴', P, F, U), iron, col, f)
    P2, F, U = tube(path[4:], .022, 20, False)
    put('嘴里', mesh('嘴里', P2, F, U), lib.plain('铁里子', lib.lin(40, 30, 24)), col, f)
    # 压杆：支架在东边，杆子往东翘
    for s_ in (-1, 1):
        rbox('杆架', (.030, .010, .20), iron, col, f, (.093, s_ * .017, z + .655), (0, .12, 0), res=.008, r=.003, seed=5, rough=.0008)
    piv = frame('压杆', col, (.105, 0, z + .735), 0)
    piv.parent = f
    piv.rotation_euler = (0, -.50, 0)
    P, F, U = tube([(0, -.032, 0), (0, .032, 0)], .0075, 12)
    put('杆销', mesh('杆销', P, F), rust, col, piv)
    u = np.linspace(-.105, .90, 60)
    P, F, U = tube(np.stack([u, u * 0, .03 * np.sin((u + .105) * 2.6)], -1), np.interp(u, [-.105, 0, .5, .9], [.012, .016, .0125, .0125]), 14)
    put('压杆', mesh('压杆', P, F, U), rust, col, piv)
    u = np.linspace(.70, .91, 20)
    P, F, U = tube(np.stack([u, u * 0, .03 * np.sin((u + .105) * 2.6)], -1), .0139 + .002 * np.exp(-((u - .905) / .01) ** 2), 14)
    put('握把', mesh('握把', P, F, U), shiny, col, piv)
    P, F, U = tube([(.012, 0, z + .50), (.012, 0, z + .735 - .038)], .007, 10)       # 拉杆
    put('活塞杆', mesh('活塞杆', P, F), shiny, col, f)
    bucket(col, f, iron)
    ladle(col, f, z)


def bucket(col, f, iron):
    W = LAYOUT['WELL']
    bx, by = W['bucket']['x'] - W['x'], -(W['bucket']['z'] - W['z'])
    z = W['platform']['height'] + .002
    m = lib.galvanized()
    H, r0, r1 = .265, .098, .142
    prof = [(0, .012), (r0 - .004, .012), (r0, .002), (r0 + .002, 0), (r0 + .003, .01), (r0 + .012, .08), (r0 + .013, .084), (r0 + .013, .09), (r1 - .014, H * .72), (r1 - .011, H * .725), (r1 - .012, H * .75),
            (r1 - .002, H - .008), (r1 + .004, H - .003), (r1 + .003, H + .003), (r1 - .003, H), (r1 - .006, H - .012), (r0 + .008, .06), (r0 - .002, .016), (0, .016)]
    P, F, U, A, Z = lathe(prof, 200, 120, .0016, 8, fine=.0002)
    P[..., :2] *= (1 - .05 * np.exp(-(((A - 4.4) / .25) ** 2 + ((Z - .15) / .05) ** 2)))[..., None]              # 磕瘪一块
    put('铁桶', mesh('铁桶', P, F, U), m, col, f, (bx, by, z))
    a, r = np.meshgrid(np.linspace(0, 2 * np.pi, 80), np.linspace(0, 1, 30), indexing='ij')
    R = r0 + .026
    rip = .0018 * np.sin(r * 26) * np.exp(-r * 2.4)
    put('桶里的水', mesh('桶里的水', np.stack([r * R * np.cos(a), r * R * np.sin(a), rip], -1), grid_faces(80, 30)), lib.water('桶里的水'), col, f, (bx, by, z + .148))
    for s in (-1, 1):                                                       # 桶耳朵
        rbox('桶耳', (.004, .034, .05), m, col, f, (bx + s * (r1 + .003), by, z + H - .02), res=.006, r=.0016)
    t = np.linspace(0, math.pi, 50)                                          # 桶梁倒在一边
    pts = np.stack([(r1 + .010) * np.cos(t), -(r1 + .012) * np.sin(t) * .97, .012 * np.sin(t) - .006 + 0 * t], -1)
    P, F, U = tube(pts, .0032, 8)
    put('桶梁', mesh('桶梁', P, F), m, col, f, (bx, by, z + H + .002))


def ladle(col, f, z):
    """葫芦劈开做的瓢，扣着"""
    n, k = 70, 60
    T, A = np.meshgrid(np.linspace(0, 1, k), np.linspace(0, math.pi, n), indexing='ij')
    L = .30
    x = T * L
    r = np.where(x < .17, .078 * np.sqrt(np.clip(1 - ((x - .078) / .079) ** 2, 0, 1)), 0)
    neck = .017 + .006 * np.cos((x - .16) * 22)
    r = np.maximum(r, np.where(x > .13, neck * np.sqrt(np.clip((L - x) / .012, 0, 1)), 0))
    kern = np.hanning(9) / np.hanning(9).sum()
    r = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 4, 'edge'), kern, 'valid'), 0, r)
    P = np.stack([x, r * np.cos(A), r * np.sin(A) + .012 * np.clip((x - .15) / .15, 0, 1) ** 2], -1)
    P += .002 * noise(P, 25, 3)[..., None]
    put('葫芦瓢', mesh('葫芦瓢', P, grid_faces(k, n)), lib.gourd(), col, f, (-.40, -.10, z + .003), (0, 0, -.9))
