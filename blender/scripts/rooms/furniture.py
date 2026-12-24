"""木家具：翘头条几、柜桌、椅子、圆桌、脸盆架、缝纫机。都朝局部 -y（正面朝南），原点在地上、背面中点。"""
import math

import numpy as np

from core.shapes import Merge, euler, lathe, put, rbox, tube
from core.util import fbm, grid_faces, mesh, noise, rounded_box, smooth
from materials import indoor, lib
from rooms.shell import sub
from vehicles.parts import bend, pipe, rod, sheet, spin

L = lib.lin


def extrude(poly, depth, bevel=.002, rings=10):
    """把一个（星形的）轮廓拉出厚度，朝 -y。poly: (n,2) 的 (x,z)，逆时针"""
    p = np.asarray(poly, float)
    c = (p.max(0) + p.min(0)) / 2
    d = np.roll(p, -1, 0) - np.roll(p, 1, 0)
    n = np.stack([d[:, 1], -d[:, 0]], 1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    q = p - n * bevel
    R = [(c + (q - c) * t, 0) for t in np.linspace(.001, 1, rings)]
    R += [(p - n * bevel * (1 - math.sin(a)), bevel * (1 - math.cos(a))) for a in np.linspace(.4, math.pi / 2, 4)]
    R += [(p, depth - bevel), (q, depth), (c + (q - c) * .001, depth)]
    P = np.stack([np.c_[r[:, 0], np.full(len(p), y), r[:, 1]] for r, y in R], 1)
    U = np.stack([P[..., 0], P[..., 2]], -1)
    return P, grid_faces(len(p), len(R), wrap_u=True, flip=False), U


def board(name, w, d, h, mat, col, f, loc, seed=0, rot=(0, 0, 0), r=.004, chips=3, res=.02):
    return rbox(name, (w, d, h), mat, col, f, loc, rot, res=res, r=r, seed=seed, rough=.0006, chips=chips, chip_size=.014, big=.0012)


def bracket(name, w, h, mat, col, f, loc, s=1, t=.022, seed=0):
    """云纹牙子：顶上平、外侧直，里边弯两弯下来"""
    u = np.linspace(0, 1, 40)
    curve = np.c_[w * (1 - u) ** .9 + .010 * np.sin(u * 15) * (1 - u), -h * u ** .8 - .006 * np.sin(u * 13)]
    p = np.r_[[[0, 0]], curve]
    p[:, 0] *= s
    if s > 0:
        p = p[::-1]
    P, F, U = extrude(p, t, .003)
    return put(name, mesh(name, P, F, U), mat, col, f, loc)


def altar(col, f, w, d, h):
    """翘头长条几"""
    m = lib.wood('条几木', L(84, 50, 32), L(26, 15, 11), 1.2, .48, gloss=.18)
    t = .038
    n = 220
    x = np.linspace(-w / 2, w / 2, n)
    k = smooth(w / 2 - .115, w / 2 - .02, np.abs(x))
    zt = h + .058 * k ** 1.6
    prof = [(-d, 0), (-d - .004, -.006), (-d - .003, -t * .5), (-d + .008, -t), (-.0, -t), (0, 0), (-d, 0)]
    fine = []
    for (a, b), (c, e) in zip(prof[:-1], prof[1:]):
        fine += [(a + (c - a) * q, b + (e - b) * q) for q in np.linspace(0, 1, 14 if abs(c - a) > .1 else 4)[:-1]]
    fine.append(fine[0])
    fine = np.array(fine)
    A = np.broadcast_to(x[:, None], (n, len(fine)))
    P = np.stack([A + .006 * np.sign(A) * k[:, None], np.broadcast_to(fine[:, 0], A.shape), zt[:, None] + fine[:, 1]], -1)
    P = P + .0012 * fbm(P, 9, 4, 3)[..., None]
    put('条几面', mesh('条几面', P, grid_faces(n, len(fine)), np.stack([P[..., 1] + P[..., 2], P[..., 0]], -1)), m, col, f)
    for s in (-1, 1):                                                    # 翘头：两头卷起来的小卷
        a = np.linspace(-2.2, 2.3, 30)
        r = .021
        P, F, U = tube(np.array([[s * (w / 2 - .003), -d - .003, h + .052], [s * (w / 2 - .003), .0, h + .052]]), r, 28)
        put('翘头', mesh('翘头', P, F, U), m, col, f)
        board('堵头', .030, d - .03, .085, m, col, f, (s * (w / 2 - .016), -d / 2, h - .022), 7)
    lh = h - t
    for sx in (-1, 1):
        x0 = sx * (w / 2 - .15)
        for y in (-.045, -d + .045):
            board('条几腿', .052, .052, lh, m, col, f, (x0, y, lh / 2), 3 + sx, chips=5)
            board('腿脚', .062, .062, .03, m, col, f, (x0, y, .015), 5)
        board('腿枨', .034, d - .12, .034, m, col, f, (x0, -d / 2, .22), 6)
        bracket('外牙子', .085, .17, m, col, f, (x0 + sx * .024, -d + .03, lh), sx)
        bracket('里牙子', .12, .10, m, col, f, (x0 - sx * .024, -d + .03, lh - .05), -sx)
    board('牙板', w - .34, .022, .062, m, col, f, (0, -d + .04, lh - .03), 8)
    board('牙板后', w - .34, .022, .062, m, col, f, (0, -.045, lh - .03), 9)


def panel_door(col, f, x, z, w, h, y, m, seed, dark=None):
    """带芯板的柜门：四边框 + 中间陷进去的板"""
    s = .045
    for sx in (-1, 1):
        board('门边', s, .022, h, m, col, f, (x + sx * (w - s) / 2, y, z), seed + sx, chips=2)
    for sz in (-1, 1):
        rbox('门边', (w - 2 * s, .022, s), m, col, f, (x, y, z + sz * (h - s) / 2), res=.02, r=.003, seed=seed + 3 + sz, rough=.0006)
    board('芯板', w - 2 * s + .006, .010, h - 2 * s + .006, m, col, f, (x, y + .004, z), seed + 7, chips=0, r=.002)


def cabinet(col, f, w, d, h):
    """两开门的柜桌"""
    m = lib.wood('柜桌木', L(78, 44, 30), L(24, 13, 10), 1.2, .45, gloss=.2)
    brass = lib.bsdf_simple('黄铜拉手', L(150, 108, 52), .32, 1.0)
    board('柜桌面', w, d, .034, m, col, f, (0, -d / 2, h - .017), 1, r=.007, chips=10, res=.014)
    board('面下线', w - .035, d - .035, .016, m, col, f, (0, -d / 2, h - .042), 2, r=.006)
    b, z0, z1 = w - .075, .115, h - .05
    for sx in (-1, 1):
        board('柜侧', .026, d - .075, z1 - z0, m, col, f, (sx * (b / 2 - .013), -d / 2, (z0 + z1) / 2), 4 + sx)
        board('柜立边', .042, .034, z1, m, col, f, (sx * (b / 2 - .021), -d + .05, z1 / 2), 6 + sx, chips=4)
        board('柜后腿', .042, .034, z1, m, col, f, (sx * (b / 2 - .021), -.04, z1 / 2), 8 + sx)
        bracket('柜脚牙子', .11, .062, m, col, f, (sx * (b / 2 - .042), -d + .036, z0 - .002), -sx, .02)
    board('柜背', b, .012, z1 - z0, m, col, f, (0, -.035, (z0 + z1) / 2), 9, chips=0)
    board('柜底', b - .02, d - .08, .02, m, col, f, (0, -d / 2, z0 + .012), 10, chips=0)
    for z, hh in ((z1 - .016, .034), (z0 + .012, .030)):
        rbox('柜横档', (b - .08, .032, hh), m, col, f, (0, -d + .05, z), res=.02, r=.003, seed=11, rough=.0006)
    dw, dh = (b - .084) / 2 - .003, z1 - z0 - .066
    for sx in (-1, 1):
        panel_door(col, f, sx * (dw / 2 + .0015), (z0 + z1) / 2 - .003, dw, dh, -d + .043, m, 20 + 10 * sx)
        x = sx * .026
        spin('拉手座', [(0, .003), (.009, .0025), (.010, 0), (0, 0)], brass, col, f, (x, -d + .031, z0 + dh * .66), 'y', 24, 14)
        pipe('铜拉手', [(x, -d + .028, z0 + dh * .66 + .035), (x, -d + .010, z0 + dh * .66 + .025), (x, -d + .006, z0 + dh * .66), (x, -d + .010, z0 + dh * .66 - .025), (x, -d + .028, z0 + dh * .66 - .035)], .0036, brass, col, f, 10, 40)
        for q in (.12, .88):
            rod('铜合页', (sx * (b / 2 - .042), -d + .031, z0 + .03 + dh * q - .02), (sx * (b / 2 - .042), -d + .031, z0 + .03 + dh * q + .02), .0042, brass, col, f)


def chair(col, f, w, d, seat, back, seed=0):
    m = lib.wood(f'椅子木{seed}', L(112, 44, 32), L(42, 16, 13), 1.1, .42, gloss=.25)
    board('椅面', w, d, .026, m, col, f, (0, -d / 2, seat - .013), seed + 1, r=.008, chips=8, res=.014)
    for sx in (-1, 1):
        x = sx * (w / 2 - .028)
        board('椅前腿', .034, .034, seat - .026, m, col, f, (x, -d + .035, (seat - .026) / 2), seed + 2 + sx)
        t = np.linspace(0, 1, 30)
        z = t * back
        y = -.022 + .055 * np.clip((z - seat) / (back - seat), 0, 1) ** 1.3
        P = np.stack([np.stack([np.full(30, x + a), y + b, z], -1) for a, b in ((-.016, -.016), (.016, -.016), (.016, .016), (-.016, .016), (-.016, -.016))], 1)
        put('椅后腿', mesh('椅后腿', P, grid_faces(30, 5, flip=True), np.stack([np.broadcast_to([0, .03, .06, .09, .12], (30, 5)), np.broadcast_to(z[:, None], (30, 5))], -1), smooth_shade=False), m, col, f)
        board('椅侧枨', .018, d - .08, .024, m, col, f, (x, -d / 2, .17), seed + 5)
        board('椅侧牙', .018, d - .08, .045, m, col, f, (x, -d / 2, seat - .05), seed + 6)
    for y, z in ((-d + .035, .23), (-.022, .23), (-d + .035, seat - .05), (-.022, seat - .05)):
        rbox('椅枨', (w - .09, .018, .026 if z < .3 else .045), m, col, f, (0, y, z), res=.02, r=.003, seed=seed + 7, rough=.0005)
    n = 60
    x = np.linspace(-w / 2 + .014, w / 2 - .014, n)                        # 靠背帽头：中间高两边低
    for z0, hh, arch in ((back - .075, .075, .022), (seat + .075, .034, 0)):
        yb = -.022 + .055 * ((z0 + hh / 2 - seat) / (back - seat)) ** 1.3
        c = arch * (1 - (2 * x / w) ** 2)
        P = np.stack([np.c_[x, np.full(n, yb + b), z0 + (hh + c if top else c * .3)] for b, top in ((-.012, 0), (-.012, 1), (.012, 1), (.012, 0), (-.012, 0))], 1)
        put('椅背横', mesh('椅背横', P, grid_faces(n, 5), np.stack([np.broadcast_to([0, .07, .09, .16, .18], (n, 5)), np.broadcast_to(x[:, None], (n, 5))], -1), smooth_shade=False), m, col, f)
    for i in range(4):
        xx = (i - 1.5) * (w - .09) / 4.2
        a, b = seat + .10, back - .062
        ya, yb = (-.022 + .055 * ((q - seat) / (back - seat)) ** 1.3 for q in (a, b))
        rbox('椅棂', (.016, .012, b - a), m, col, f, (xx, (ya + yb) / 2, (a + b) / 2), (-math.atan2(yb - ya, b - a), 0, 0), res=.02, r=.003, seed=seed + 9 + i, rough=.0004)


def round_table(col, f, r, h):
    top = indoor.worn_top()
    P, F, U, A, Z = lathe([(0, 0), (r * .6, .0003), (r - .012, 0), (r - .004, -.002), (r - .002, -.012), (r - .004, -.022), (0, -.024)], 120, 140, .001, 3, fine=.0004)
    put('圆桌面', mesh('圆桌面', P, F, U), top, col, f, (0, 0, h))
    spin('桌边包条', [(r - .003, .001), (r + .003, .0005), (r + .005, -.004), (r + .005, -.020), (r + .003, -.025), (r - .004, -.026)], lib.chrome('桌边包条', .8), col, f, (0, 0, h), 'z', 140, 40)
    rust = lib.painted_rust('圆桌腿', L(150, 142, 126), keep=.42, dust=.3, local=True)
    for s in (-1, 1):
        for q in (-1, 1):
            pipe('桌腿', [(q * .25, s * .20, h - .032), (q * .25, s * .14, h - .10), (q * .255, -s * .16, .10), (q * .26, -s * .20, .006)], .0115, rust, col, f, 14, 60)
        rod('桌腿横', (-.25, s * .19, h - .036), (.25, s * .19, h - .036), .011, rust, col, f)
        rod('桌腿横', (-.257, -s * .15, .16), (.257, -s * .15, .16), .010, rust, col, f)
    for q in (-1, 1):
        spin('铰轴', [(0, .008), (.010, .006), (.012, 0), (.010, -.006), (0, -.008)], rust, col, f, (q * .264, .0, .40), 'x', 20, 14)


def towel(col, f, loc, w, drop, m):
    """搭着的毛巾"""
    n, k = 60, 90
    T, V = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, k), indexing='ij')
    s = V * drop
    r = .012
    z = np.where(np.abs(s) < r * 1.57, r * np.cos(np.clip(s / r, -1.57, 1.57)), -(np.abs(s) - r * 1.57) * np.where(V > 0, .82, 1.0))
    y = np.where(np.abs(s) < r * 1.57, r * np.sin(np.clip(s / r, -1.57, 1.57)), np.sign(s) * r)
    fold = .010 * np.sin(T * 7 + 1.2 * np.sin(V * 2)) * np.clip(-z / .1, 0, 1)
    P = np.stack([T * w / 2 * (1 - .10 * np.clip(-z / .3, 0, 1)), y * 1.0 + fold * np.sign(s + 1e-6), z], -1)
    U = np.stack([T * w / 2, s], -1)
    put('毛巾', mesh('毛巾', P, grid_faces(n, k), U), m, col, f, loc)


def striped_towel(name='毛巾布'):
    m = lib.M(name)
    s = m.sep(m.uv())
    v = m.math('ABSOLUTE', s[1])
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(m.uv(), 9, 5), .4, .7), .4), L(224, 214, 192), L(186, 166, 132))
    for a, b, k in ((.215, .245, L(178, 48, 56)), (.255, .262, L(178, 48, 56)), (.20, .206, L(178, 48, 56))):
        c = m.mix(m.math('MULTIPLY', m.step(v, a - .001, a + .001), m.step(v, b + .001, b - .001)), c, k)
    return m.done(m.bsdf(c, .95, m.bump(m.noise(m.uv(), 420, 2), .003), **{'Sheen_Weight': .5}))


def washstand(col, f):
    """绿漆铁管脸盆架，搭着毛巾，上头一只洋瓷脸盆，下圈再放一只"""
    g = lib.painted_rust('脸盆架绿漆', L(52, 108, 78), keep=.66, dust=.3, local=True)
    R = .185
    legs = [(math.radians(a), a) for a in (150, 30, 270)]
    for a, q in legs:
        c, s = math.cos(a), math.sin(a)
        if s > 0:                                                         # 靠墙两根伸上去
            pipe('盆架腿', [(c * .235, s * .235, .004), (c * .205, s * .205, .30), (c * (R + .012), s * (R + .012), .76), (c * (R + .005), s * (R + .005), 1.30), (c * (R - .01), s * (R - .01), 1.42)], .009, g, col, f, 14, 100)
        else:
            pipe('盆架腿', [(c * .235, s * .235, .004), (c * .205, s * .205, .30), (c * (R + .012), s * (R + .012), .74), (c * (R + .045), s * (R + .045), .79), (c * (R + .03), s * (R + .03), .815)], .009, g, col, f, 14, 80)
    t = np.linspace(0, 2 * np.pi, 90)
    for z, r in ((.70, R), (.27, R + .012)):
        P, F, U = tube(np.stack([r * np.cos(t), r * np.sin(t), t * 0 + z], -1), .0062, 12, False)
        put('盆圈', mesh('盆圈', P, F, U), g, col, f)
    y = (R + .004) * math.sin(math.radians(30))
    x = (R + .004) * math.cos(math.radians(30))
    for z in (1.40, 1.24):
        rod('毛巾杆', (-x, y - .002, z), (x, y - .002, z), .006, g, col, f)
    towel(col, f, (-.03, y - .002, 1.405), .24, .30, striped_towel())
    basin(col, f, (0, 0, .598), True)
    basin(col, f, (0, 0, .165), False, 1.02)
    rbox('肥皂盒', (.095, .065, .024), lib.bsdf_simple('肥皂盒', L(196, 92, 96), .35), col, f, (.0, y - .040, 1.253), res=.01, r=.009)
    rbox('肥皂', (.062, .040, .020), lib.bsdf_simple('肥皂', L(206, 176, 112), .5, 0, **{'Subsurface_Weight': .3}), col, f, (.0, y - .040, 1.272), res=.006, r=.008, seed=3, rough=.001)


def basin(col, f, loc, water=False, s=1.0, rim=''):
    """白搪瓷大红口沿的脸盆，盆底一对金鱼"""
    R, r, h = .19 * s, .115 * s, .115 * s
    inn = [(r, .0), (r + .022, .006), (r + .045, .030), (R - .016, .085), (R - .006, h - .004), (R + .004, h)]
    outp = [(R + .004, h), (R + .014, h - .001), (R + .017, h - .005), (R + .013, h - .009), (R, h - .010), (R - .010, .080), (r + .050, .026), (r + .026, .001), (r, -.004)]
    for name, pr, img in (('盆里', inn, f'painted/basin_in{rim}.png'), ('盆外', outp, f'painted/basin_out{rim}.png')):
        P, F, U, A, Z = lathe(pr, 90, 160, 0, 1, fine=0)
        v = (Z - Z.min()) / (Z.max() - Z.min())
        put('洋瓷盆', mesh('洋瓷盆' + name, P, F, np.stack([A / (2 * np.pi), .985 * v + .01], -1)), indoor.enamel('洋瓷' + name + rim + str(int(s * 100)), None, img, chip=.6), col, f, loc)
    n = 60
    A, T = np.meshgrid(np.linspace(0, 2 * np.pi, 100), np.linspace(0, 1, n), indexing='ij')
    for z, flip, img in ((.0004, False, 'painted/basin_fish.png'), (-.004, True, None)):
        P = np.stack([T * (r + .002) * np.cos(A), T * (r + .002) * np.sin(A), T * 0 + z], -1)
        put('盆底', mesh('盆底', P, grid_faces(100, n, flip=flip)), indoor.enamel(f'盆底{flip}{s}', L(236, 232, 222), img, axis=2 * r + .004, chip=.4), col, f, loc)
    if water:
        rw = R - .024
        w = lib.M('盆里清水')
        g = w.n('ShaderNodeBsdfGlossy', {0: (1, 1, 1, 1), 'Roughness': .01, 'Normal': w.bump(w.noise(w.pos(), 16, 2), .002, .3)}).outputs[0]
        w.done(w.n('ShaderNodeMixShader', {0: w.math('ADD', w.n('ShaderNodeFresnel', {0: 1.33}).outputs[0], .02), 1: w.n('ShaderNodeBsdfTransparent', {0: L(224, 232, 228)}).outputs[0], 2: g}).outputs[0])
        P = np.stack([T * rw * np.cos(A), T * rw * np.sin(A), T * 0], -1)
        put('盆里清水', mesh('盆里清水', P, grid_faces(100, n)), w.m, col, f, (loc[0], loc[1], loc[2] + .062))


def sewing(col, f, ln, dp):
    """脚踏缝纫机：木台板、抽屉、黑铁架子、踏板、大皮带轮，黑漆描金的机头。局部 x=0 是中点，人坐在 -y 这边"""
    H = .765
    wd = lib.wood('缝纫机台板', L(172, 110, 52), L(92, 52, 24), .7, .38, gloss=.3)
    iron = lib.painted_rust('缝纫机铁架', L(24, 23, 23), keep=.80, dust=.45, gloss=.1, local=True)
    ch = lib.chrome('缝纫机镀铬', .15)
    yc = -dp / 2
    board('缝纫机台板', ln, dp, .024, wd, col, f, (0, yc, H - .012), 1, r=.006, chips=8, res=.014)
    board('台板裙', ln * .60, dp - .06, .085, wd, col, f, (.05, yc, H - .066), 2)
    board('肚板', ln * .56, dp - .10, .07, wd, col, f, (.05, yc, H - .135), 3, r=.02)
    board('小抽屉', .19, dp - .10, .085, wd, col, f, (-ln / 2 + .115, yc, H - .068), 4)
    spin('抽屉拉手', [(0, .016), (.008, .014), (.009, .008), (.005, .004), (.006, 0), (0, 0)], ch, col, f, (-ln / 2 + .115, -dp + .049, H - .068), 'y', 24, 20)
    for s in (-1, 1):                                                       # 两边的铸铁架子：弯弯的
        x = s * .285 + .02
        for q in (-1, 1):
            pipe('铁架', [(x, yc + q * .165, H - .03), (x, yc + q * .150, .60), (x, yc + q * .105, .44), (x, yc + q * .125, .26), (x + s * .01, yc + q * .20, .07), (x + s * .012, yc + q * .225, .022)], .0115, iron, col, f, 12, 90)
            pipe('铁架花', [(x, yc + q * .148, .60), (x, yc + q * .06, .56), (x, yc + q * .035, .47), (x, yc + q * .085, .42)], .007, iron, col, f, 10, 50)
            pipe('铁架花', [(x, yc + q * .118, .27), (x, yc + q * .05, .32), (x, yc + q * .03, .25), (x, yc + q * .08, .19)], .007, iron, col, f, 10, 50)
            spin('铁脚', [(0, .018), (.012, .017), (.016, .008), (.018, 0), (0, 0)], iron, col, f, (x + s * .012, yc + q * .225, .002), 'z', 24, 20)
        rod('铁架横', (x, yc - .155, H - .035), (x, yc + .155, H - .035), .010, iron, col, f)
        rod('铁架横', (x, yc - .115, .30), (x, yc + .115, .30), .009, iron, col, f)
        rod('铁架横', (x, yc - .105, .44), (x, yc + .105, .44), .008, iron, col, f)
    for z, y in ((.47, yc + .10), (.30, yc + .11)):
        rbox('铁拉条', (.57, .008, .032), iron, col, f, (.02, y, z), res=.02, r=.003)
    rod('踏板轴', (-.27, yc, .115), (.31, yc, .115), .007, ch, col, f)
    g = Merge()                                                            # 踏板：一条条铁格子
    for i in range(11):
        P, F, U = rounded_box((.33, .008, .009), .03, r=.002, seed=i, rough=0)
        g.add(P, F, M=(np.eye(3), (0, -.105 + i * .021, 0)))
    for x in (-.165, .165, 0):
        P, F, U = rounded_box((.012, .235, .012), .03, r=.003, seed=3, rough=0)
        g.add(P, F, M=(np.eye(3), (x, 0, 0)))
    P, F, U, A, Z = lathe([(0, .006), (.05, .006), (.056, 0), (.05, -.004), (0, -.004)], 20, 40, 0)
    g.add(P * [1.4, .8, 1], F)
    put('踏板', g.mesh('踏板'), iron, col, f, (.01, yc, .118), (.16, 0, 0))
    wx, wy, wz, R = .245, yc + .055, .335, .155                               # 大皮带轮
    spin('大轮圈', [(R - .012, .010), (R - .002, .010), (R, .006), (R - .006, 0), (R, -.006), (R - .002, -.010), (R - .012, -.010), (R - .012, .010)], iron, col, f, (wx, wy, wz), 'x', 100, 50)
    for i in range(6):
        a = i * math.pi / 3
        t = np.linspace(0, 1, 20)
        P, F, U = tube(np.stack([t * 0 + wx, wy + (t * (R - .012)) * np.cos(a + .5 * np.sin(t * 3.1)), wz + t * (R - .012) * np.sin(a + .5 * np.sin(t * 3.1))], -1), .0055, 8)
        put('轮辐', mesh('轮辐', P, F), iron, col, f)
    spin('轮轴', [(0, .022), (.016, .020), (.017, 0), (.016, -.020), (0, -.022)], iron, col, f, (wx, wy, wz), 'x', 30, 20)
    rod('连杆', (wx - .02, wy + .03, wz - .035), (.17, yc - .05, .125), .0055, ch, col, f)
    machine(col, f, ln, yc, H, ch)
    belt = lib.leather('皮带', L(96, 60, 36))
    hx, hy, hz = MACHINE_WHEEL[0], yc, H + MACHINE_WHEEL[1]
    for s in (-1, 1):
        rod('皮带', (wx + .004, wy + s * (R - .004) * .98, wz + .02), (hx, hy + s * .034, hz - .006), .0028, belt, col, f, 8)


MACHINE_WHEEL = (.262, .165)


def machine(col, f, ln, yc, H, ch):
    """机头：左边是针，右边是手轮"""
    k = indoor.sewing_black()
    c = sub('机头', col, f, (.035, yc, H), 0)
    rbox('机头底座', (.40, .175, .022), k, col, c, (0, 0, .012), res=.012, r=.008, seed=1, rough=0)
    # 立柱 → 横臂：一根弯过来、粗细变化的管子，压扁一点
    path = bend([(.135, 0, .02), (.135, 0, .06), (.130, 0, .125), (.098, 0, .180), (.03, 0, .198), (-.06, 0, .196), (-.135, 0, .188), (-.165, 0, .176)], 120)
    r = np.interp(np.linspace(0, 1, 120), [0, .08, .3, .45, .75, 1], [.052, .043, .036, .036, .028, .030])
    P, F, U = tube(path, r, 40)
    P[:, 1] *= .82
    put('机臂', mesh('机臂', P, F, U), k, col, c)
    rbox('机头鼻', (.050, .052, .135), k, col, c, (-.168, 0, .158), res=.006, r=.018, seed=2, rough=0)
    rbox('面板', (.004, .044, .112), ch, col, c, (-.195, 0, .162), res=.006, r=.0018)
    rod('针杆', (-.168, 0, .10), (-.168, 0, .055), .0036, ch, col, c)
    rod('压脚杆', (-.168, .013, .10), (-.168, .013, .036), .0032, ch, col, c)
    rod('针', (-.168, 0, .056), (-.168, 0, .024), .0009, ch, col, c, 6)
    rbox('压脚', (.016, .030, .004), ch, col, c, (-.168, 0, .030), res=.004, r=.0015)
    rbox('针板', (.10, .060, .002), ch, col, c, (-.150, 0, .0235), res=.01, r=.0008)
    spin('夹线盘', [(0, .012), (.004, .011), (.005, .006), (.013, .005), (.014, 0), (0, 0)], ch, col, c, (-.150, -.026, .150), 'y', 30, 24)
    rod('压杆螺丝', (-.168, .013, .22), (-.168, .013, .245), .0055, ch, col, c)
    spin('手轮', [(.0, .016), (.014, .016), (.018, .010), (.038, .006), (.050, .012), (.060, .012), (.063, .006), (.061, 0), (.063, -.006), (.060, -.012), (.050, -.012), (.038, -.005), (0, -.006)], ch, col, c, (MACHINE_WHEEL[0] - .035, 0, MACHINE_WHEEL[1]), 'x', 80, 70)
    rod('手轮轴', (.10, 0, .165), (.24, 0, .165), .014, k, col, c, 20)
    rod('线轴杆', (.045, .0, .225), (.045, .0, .285), .002, ch, col, c)
    red = lib.fiber('红线', L(150, 18, 26), L(200, 40, 46), .55, .4)
    spin('红线轴', [(0, .040), (.011, .040), (.0125, .036), (.0135, .020), (.0125, .004), (.011, 0), (0, 0)], red, col, c, (.045, 0, .236), 'z', 30, 30, fine=.0002)
    for z in (.232, .276):
        spin('线轴木', [(0, .004), (.013, .004), (.015, .002), (.013, 0), (0, 0)], lib.wood('线轴木', L(206, 172, 116), L(150, 112, 66)), col, c, (.045, 0, z), 'z', 30, 14)
    P, F, U = tube(bend([(.045, -.013, .255), (-.03, -.02, .236), (-.13, -.026, .20), (-.150, -.034, .155), (-.163, -.022, .10), (-.168, -.002, .040)], 50), .00045, 4)
    put('线', mesh('线', P, F), red, col, c)
    cl = lib.cloth('活计花布', L(120, 142, 168))                                 # 压着的一块布
    U_, V_ = np.meshgrid(np.linspace(-1, 1, 70), np.linspace(-1, 1, 50), indexing='ij')
    q = np.stack([U_, V_, U_ * 0], -1)
    x, y = -.215 + .14 * U_, -.03 + .13 * V_
    z = .0275 + .010 * np.abs(noise(q, 2.2, 4)) * (np.hypot(x + .168, y) > .03) - .02 * smooth(-.09, -.13, y) - .021 * smooth(-.21, -.25, x)
    put('活计', mesh('活计', np.stack([x, y, np.maximum(z, .003)], -1), grid_faces(70, 50)), cl, col, c)
