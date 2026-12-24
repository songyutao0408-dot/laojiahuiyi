"""桌上的东西：黑白电视、座钟、暖水壶、茶具、灯泡、拉线开关、闹钟。朝局部 -y。"""
import math

import numpy as np

from core.shapes import Merge, lathe, loft_rect, put, rbox, tube
from core.util import grid_faces, mesh, noise, rounded_box, smooth
from materials import indoor, lib
from rooms.furniture import board, extrude
from rooms.shell import sub
from vehicles.parts import bend, pipe, rod, spin

L = lib.lin


def squircle(a, w, h, n):
    """圆角方框：角度 a 处的 (x, z)"""
    c, s = np.cos(a), np.sin(a)
    r = (np.abs(c / (w / 2)) ** n + np.abs(s / (h / 2)) ** n) ** (-1 / n)
    return r * c, r * s


def rings(name, spec, mat, col, f, loc, n=240, sub_=6):
    """一圈圈圆角方框连成的面。spec: [(w, h, n, y)]，y 往里为正"""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    a = a + .0
    S = np.array(spec, float)
    T = np.linspace(0, len(S) - 1, (len(S) - 1) * sub_ + 1)
    out = []
    for t in T:
        w, h, k, y = (np.interp(t, range(len(S)), S[:, i]) for i in range(4))
        x, z = squircle(a, max(w, 1e-4), max(h, 1e-4), k)
        out.append(np.c_[x, np.full(n, y), z])
    P = np.stack(out, 1)
    return put(name, mesh(name, P, grid_faces(n, len(T), wrap_u=True, flip=True), np.stack([P[..., 0], P[..., 2]], -1)), mat, col, f, loc)


def tv(col, f):
    """14 寸黑白电视：棕灰壳子，圆角灰绿屏幕，右边一溜旋钮。原点在底面中心前沿"""
    W, H, D = .47, .365, .27
    c = lib.painted_rust('电视壳', L(112, 100, 88), keep=.97, dust=.5, gloss=.15, local=True)
    dk = lib.bsdf_simple('电视黑框', L(24, 26, 28), .3)
    si = lib.bsdf_simple('电视银板', L(150, 148, 142), .32, .85)
    zc = H / 2 + .014
    rings('电视壳', [(W - .030, H - .030, 14, .010), (W - .012, H - .012, 16, .002), (W - .004, H - .004, 18, .0), (W, H, 18, .006), (W, H, 18, .03), (W - .004, H - .004, 18, D * .78), (W - .03, H - .03, 14, D * .86), (W * .72, H * .70, 6, D * .92), (W * .50, H * .52, 5, D * 1.22), (W * .46, H * .46, 5, D * 1.25), (.001, .001, 5, D * 1.25)], c, col, f, (0, 0, zc), 300)
    rings('电视面', [(W - .030, H - .030, 14, .010), (.001, .001, 14, .011)], dk, col, f, (0, 0, zc), 300, 3)
    sx, sw, sh = -.062, .305, .245
    rings('屏框', [(sw + .032, sh + .036, 9, .009), (sw + .030, sh + .034, 9, .001), (sw + .012, sh + .014, 7, .006), (sw + .002, sh + .002, 6, .017)], dk, col, f, (sx, 0, zc), 260)
    s = [(sw * t, sh * t, 2 + 4 * t, .016 - .018 * (1 - t ** 2)) for t in np.linspace(1, .002, 24)]
    o = rings('电视屏幕', s, indoor.screen(), col, f, (sx, 0, zc), 200, 1)
    px, pw = .165, .092
    board('控制面板', pw, .008, sh + .036, si, col, f, (px, .008, zc), 1, chips=0, r=.003)
    rbox('红灯', (.014, .004, .008), lib.bsdf_simple('红指示灯', L(190, 24, 20), .15), col, f, (px - .032, .003, zc + .118), res=.004, r=.0015)
    for i in range(4):
        spin('电视按钮', [(0, .010), (.0045, .0095), (.0055, .007), (.0058, 0), (0, 0)], dk, col, f, (px - .032, .004, zc + .092 - .024 * i), 'y', 24, 20)
    for z in (zc + .088, zc + .032):                                       # 两个大旋钮
        spin('旋钮盘', [(0, .004), (.0225, .0035), (.024, .001), (.024, 0), (0, 0)], dk, col, f, (px + .013, .004, z), 'y', 50, 24)
        g = 20
        P, F, U, A, Z = lathe([(0, .020), (.011, .020), (.0135, .017), (.0145, .004), (0, .004)], 30, 100, 0, fine=0)
        P[..., :2] *= (1 + .05 * np.sign(np.sin(A * g)) * (Z < .018))[..., None]
        put('旋钮', mesh('旋钮', P.reshape(-1, 3)[:, [0, 2, 1]] * [1, -1, 1], F, U), lib.chrome('旋钮', .1), col, f, (px + .013, .004, z))
        rbox('旋钮指针', (.004, .006, .021), dk, col, f, (px + .013, -.016, z), (0, .5 if z > zc + .05 else -.8, 0), res=.004, r=.001)
        for q in range(12):
            a = q * math.pi / 6
            rbox('刻度', (.0012, .001, .004), lib.bsdf_simple('刻度白', L(220, 218, 208), .5) if q == 0 and z > zc + .05 else __import__('bpy').data.materials['刻度白'], col, f, (px + .013 + .0195 * math.sin(a), -.0003, z + .0195 * math.cos(a)), (0, a, 0), res=.004, r=.0003, rough=0)
    rbox('刻度窗', (.062, .003, .014), dk, col, f, (px + .002, .003, zc - .006), res=.01, r=.001)
    g = Merge()
    for i in range(17):
        P, F, U = rounded_box((.078, .005, .0034), .02, r=.0014, seed=i, rough=0)
        g.add(P, F, M=(np.eye(3), (px, .002, zc - .026 - i * .0066)))
    put('喇叭格栅', g.mesh('喇叭格栅'), si, col, f)
    rbox('格栅底', (.080, .002, .118), dk, col, f, (px, .0045, zc - .079), res=.03, r=.0008, rough=0)
    for x in (-W / 2 + .05, W / 2 - .05):
        for y in (.03, D * .75):
            spin('电视脚', [(0, .016), (.012, .016), (.011, 0), (0, 0)], dk, col, f, (x, y, 0), 'z', 20, 14)
    rbox('电视提手槽', (.16, .03, .004), dk, col, f, (0, D * .45, zc + H / 2 + .0005), res=.02, r=.0015)
    return o


def clock(col, f, hm=(17, 6)):
    """老座钟：横放的橙黄木壳，中间拱顶，两边立柱镶人字纹"""
    w = lib.wood('座钟木', L(188, 98, 42), L(116, 54, 22), .6, .32, gloss=.45, scale=(.2, .5))
    ch = lib.chrome('座钟圈', .1)
    d = .115
    t = np.linspace(0, 1, 40)
    bw, h0, h1 = .235, .175, .212
    arch = np.c_[bw / 2 * np.cos(t * np.pi), h0 + (h1 - h0) * np.sin(t * np.pi) ** .8]
    poly = np.r_[[[-bw / 2, .012], [0, .012], [bw / 2, .012]], arch]
    poly = np.r_[[np.array([x, .012]) for x in np.linspace(-bw / 2, bw / 2, 20)], [np.array([bw / 2, z]) for z in np.linspace(.03, h0 - .01, 14)], arch, [np.array([-bw / 2, z]) for z in np.linspace(h0 - .01, .03, 14)]]
    P, F, U = extrude(poly, d, .006)
    put('钟身', mesh('钟身', P, F, U[..., ::-1]), w, col, f, (0, -d, 0))
    inlay = lib.M('镶条')
    s = inlay.sep(inlay.obj())
    z = inlay.math('FRACT', inlay.math('MULTIPLY', inlay.math('ADD', s[2], inlay.math('ABSOLUTE', inlay.math('MULTIPLY', s[0], 1.2))), 55))
    inlay = inlay.done(inlay.bsdf(inlay.mix(inlay.step(z, .45, .55), L(222, 176, 104), L(134, 74, 36)), .32, None, **{'Coat_Weight': .4}))
    for sx in (-1, 1):
        rbox('钟柱', (.050, d - .012, h0 - .016), w, col, f, (sx * (bw / 2 + .024), -d / 2, .012 + (h0 - .016) / 2), res=.006, r=.010, seed=2, rough=.0002)
        rbox('镶条', (.013, .003, h0 - .035), inlay, col, f, (sx * (bw / 2 + .024), -d + .006, .012 + (h0 - .016) / 2), res=.006, r=.001, rough=0)
        rbox('钟脚', (.062, d - .02, .014), w, col, f, (sx * (bw / 2 + .018), -d / 2, .007), res=.01, r=.004)
    c = sub('钟面', col, f, (0, -d - .001, .105))
    R = .074
    A, T = np.meshgrid(np.linspace(0, 2 * np.pi, 90), np.linspace(0, 1, 10), indexing='ij')
    put('表盘', mesh('表盘', np.stack([T * R * np.cos(A), T * 0, T * R * np.sin(A)], -1), grid_faces(90, 10, flip=True)), indoor.dial(), col, c)
    spin('钟圈', [(R - .001, .001), (R - .001, .012), (R + .003, .014), (R + .007, .010), (R + .009, 0), (R - .001, 0)], ch, col, c, (0, 0, 0), 'y', 120, 40)
    P, F, U, A, Z = lathe([(0, .022), (R * .5, .019), (R - .002, .011)], 20, 80, 0, fine=0)
    put('表蒙子', mesh('表蒙子', P.reshape(-1, 3)[:, [0, 2, 1]] * [1, -1, 1], F), indoor.glass_cover(), col, c)
    bk = lib.bsdf_simple('表针', L(16, 15, 15), .3)
    H, m_ = hm
    for ang, ln, wd, y in (((H % 12 + m_ / 60) * 30, .040, .0052, -.004), (m_ * 6, .060, .0040, -.006)):
        a = math.radians(ang)
        u = np.array([math.sin(a), 0, math.cos(a)])
        v = np.array([math.cos(a), 0, -math.sin(a)])
        p = [-.012, 0, ln * .62, ln]
        wv = [wd * .45, wd * .5, wd, .0003]
        P = np.array([[u * q + v * e * k + np.array([0, y, 0]) for k in (-1, 1)] for q, e in zip(p, wv)])
        put('表针', mesh('表针', P, grid_faces(4, 2), smooth_shade=False), bk, col, c)
    spin('针轴', [(0, .009), (.004, .008), (.005, 0), (0, 0)], ch, col, c, (0, 0, 0), 'y', 20, 12)


def thermos(col, f, loc, color, seed, rot=0.0):
    """铁皮暖水壶：印花壳子，铝肩膀，软木塞，铁皮提手"""
    g = sub('暖水壶', col, f, loc, rot)
    shell = indoor.printed(f'暖壶壳{seed}', color, 'painted/peony.png', .62, .88, .070, .235)
    alu = lib.galvanized(f'暖壶铝{seed}')
    P, F, U, A, Z = lathe([(0, .004), (.052, .004), (.058, .010), (.060, .02), (.060, .265), (.058, .272)], 90, 100, .0008, seed, fine=.0001)
    put('暖壶壳', mesh('暖壶壳', P, F, np.stack([A / (2 * np.pi), Z], -1)), shell, col, g)
    spin('暖壶肩', [(.0605, .262), (.0615, .266), (.0600, .273), (.052, .290), (.034, .306), (.030, .314), (.030, .328), (.027, .331), (.024, .328)], alu, col, g, (0, 0, 0), 'z', 80, 60, fine=.0002)
    spin('暖壶底', [(.0605, .0), (.062, .004), (.0615, .014), (.0600, .017)], alu, col, g, (0, 0, 0), 'z', 80, 30)
    spin('暖壶盖', [(0, .374), (.024, .373), (.030, .368), (.032, .352), (.033, .322), (.031, .320), (0, .322)], alu, col, g, (0, 0, 0), 'z', 60, 50, fine=.0002)
    pipe('暖壶提手', [(0, .058, .245), (0, .090, .235), (0, .102, .19), (0, .098, .11), (0, .084, .075), (0, .060, .070)], .0062, alu, col, g, 12, 60)
    for z in (.245, .070):
        spin('提手箍', [(.0605, -.010), (.0625, -.009), (.0625, .009), (.0605, .010)], alu, col, g, (0, 0, z), 'z', 80, 14)


def tea_set(col, f, loc):
    """红漆茶盘、白瓷茶壶、四个扣着的茶杯"""
    g = sub('茶盘', col, f, loc)
    g.scale = (.86, .86, .86)
    tray = indoor.enamel('红漆茶盘', L(160, 26, 26), chip=.7, rough=.2)
    spin('茶盘', [(0, .004), (.13, .004), (.140, .008), (.150, .024), (.154, .026), (.153, .022), (.143, .003), (.13, .0), (0, .0)], tray, col, g, (0, 0, 0), 'z', 120, 70, .001)
    wh = lib.M('白瓷')
    c = wh.mix(wh.math('MULTIPLY', wh.step(wh.noise(wh.obj(), 20, 6, .7), .5, .75), .25), L(232, 230, 222), L(176, 156, 124))
    wh = wh.done(wh.bsdf(c, .12, None, **{'Specular_IOR_Level': .6, 'Subsurface_Weight': .1, 'Subsurface_Radius': (.01, .009, .007), 'Coat_Weight': .4}))
    blue = lib.bsdf_simple('蓝边', L(44, 70, 140), .15)
    t = (.0, .035, .005)
    spin('茶壶', [(0, .002), (.030, .002), (.034, .0), (.036, .005), (.050, .025), (.056, .050), (.050, .078), (.036, .094), (.031, .097), (.030, .092)], wh, col, g, t, 'z', 80, 80, .0004)
    spin('壶盖', [(.034, .096), (.033, .100), (.020, .108), (.008, .111), (.006, .114), (.009, .119), (.007, .125), (0, .126)], wh, col, g, t, 'z', 60, 50)
    p = bend([(.046, 0, .035), (.075, 0, .045), (.088, 0, .075), (.104, 0, .094)], 40)
    P, F, U = tube(p, np.linspace(.0135, .0060, 40), 18, False)
    put('壶嘴', mesh('壶嘴', P, F), wh, col, g, t)
    pipe('壶把', [(-.045, 0, .076), (-.078, 0, .082), (-.090, 0, .055), (-.074, 0, .028), (-.050, 0, .026)], .0052, wh, col, g, 12, 50, loc=t)
    spin('壶腰线', [(.0565, .046), (.0570, .049), (.0565, .052)], blue, col, g, t, 'z', 80, 10)
    for i, (x, y) in enumerate(((-.088, -.050), (-.030, -.088), (.036, -.086), (.092, -.044))):
        q = (x, y, .005)
        spin('茶杯', [(0, .050), (.013, .050), (.0145, .054), (.0155, .050), (.020, .046), (.027, .025), (.030, .002), (.0312, 0), (.0292, .001), (.026, .024), (.018, .044), (0, .046)], wh, col, g, q, 'z', 50, 60, .0003)
        spin('杯口蓝边', [(.0306, .0045), (.0310, .006), (.0300, .0075)], blue, col, g, q, 'z', 50, 8)


def tea_tin(col, f, loc):
    m = indoor.printed('茶叶筒', L(46, 96, 70), 'painted/peony.png', .60, .92, .025, .115, .28, .2)
    P, F, U, A, Z = lathe([(0, 0), (.040, 0), (.042, .003), (.042, .118), (.041, .120)], 60, 80, 0, fine=0)
    put('茶叶筒', mesh('茶叶筒', P, F, np.stack([A / (2 * np.pi), Z], -1)), m, col, f, loc)
    spin('茶叶筒盖', [(.0430, .116), (.0438, .118), (.0438, .146), (.042, .150), (.010, .151), (0, .151)], lib.painted_rust('茶叶筒盖', L(46, 96, 70), keep=.8, dust=.3, gloss=.2, local=True), col, f, loc, 'z', 80, 40)


def bulb(col, f, x, y, z, drop):
    """花线吊着的梨形白炽灯泡，黑胶木灯头。返回灯丝的位置（局部）"""
    bk = lib.bsdf_simple('黑胶木', L(22, 20, 20), .35)
    g = Merge()
    t = np.linspace(0, 1, 160)
    for k in (0, math.pi):                                                    # 两股拧着的花线
        a = t * drop / .018 * 6.283 + k
        P, F, U = tube(np.stack([x + .0019 * np.cos(a), y + .0019 * np.sin(a), z - .02 - t * (drop - .10)], -1), .0019, 7)
        g.add(P, F, U, tag=0 if k == 0 else .5)
    put('花线', g.mesh('花线'), lib.fiber('花线', L(120, 40, 36), L(206, 190, 150), .8, .1), col, f)
    spin('挂线盒', [(0, 0), (.030, 0), (.032, -.004), (.028, -.018), (.012, -.026), (.006, -.028), (0, -.028)], bk, col, f, (x, y, z), 'z', 40, 40)
    q = z - drop + .10
    spin('灯头', [(0, .0), (.007, 0), (.012, -.006), (.019, -.016), (.0205, -.030), (.0205, -.052), (.0225, -.056), (.0225, -.064), (.019, -.066), (0, -.066)], bk, col, f, (x, y, q), 'z', 50, 60)
    spin('灯泡铜头', [(.0135, -.060), (.0135, -.078), (.0125, -.080)], lib.bsdf_simple('灯头铜', L(176, 140, 80), .3, 1.0), col, f, (x, y, q), 'z', 40, 14)
    spin('灯泡', [(.0125, -.078), (.0145, -.092), (.024, -.112), (.030, -.135), (.026, -.156), (.013, -.168), (0, -.171)], indoor.bulb_glass(), col, f, (x, y, q), 'z', 60, 60)
    w = lib.bsdf_simple('灯丝', L(90, 84, 78), .4, .6)
    t = np.linspace(-1, 1, 40)
    P, F, U = tube(np.stack([x + .011 * t, y + t * 0, q - .132 + .004 * np.cos(t * 14)], -1), .0004, 5)
    put('灯丝', mesh('灯丝', P, F), w, col, f)
    for s in (-1, 1):
        rod('灯丝架', (x + s * .004, y, q - .085), (x + s * .011, y, q - .131), .0005, w, col, f, 5)
    return (x, y, q - .135)
