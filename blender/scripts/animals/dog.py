"""大黄：大个子土狗，土黄短毛，胸口肚子嘴巴爪子发白，黑鼻头，竖耳朵，尾巴往上卷。坐着抬头看父亲。"""
import numpy as np

from animals.clay import Clay, fur, sample
from core.shapes import put, tube
from core.util import grid_faces, mesh
from materials import beast
from materials.lib import lin

PITCH = 26                              # 头往上抬多少度
EYE = None
HC = np.array([0, -.120, .625])         # 头绕哪儿转


def head(P):
    """头自己的坐标（平视）→ 抬起头"""
    t = np.radians(-PITCH)
    M = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    return np.asarray(P, float) @ M.T + HC


def ball(name, c, r, mat, col, f, aim=None):
    a, t = np.meshgrid(np.linspace(0, 2 * np.pi, 32, endpoint=False), np.linspace(0, np.pi, 18), indexing='ij')
    P = np.stack([np.sin(t) * np.cos(a), -np.cos(t), np.sin(t) * np.sin(a)], -1) * np.asarray(r)
    o = put(name, mesh(name, P, grid_faces(32, 18, True)[:, ::-1]), mat, col, f, tuple(c))
    if aim is not None:
        from mathutils import Vector
        o.rotation_mode = 'QUATERNION'
        o.rotation_quaternion = Vector((0, -1, 0)).rotation_difference(Vector(tuple(aim)))
    return o


def clay():
    c = Clay(.035)
    # 身子：坐着，脊梁斜着往下
    c.blob((0, .150, .165), (.098, .125, .118), 38, flow=(0, .7, -.7))                    # 屁股
    c.blob((0, .040, .275), (.092, .118, .150), 30, flow=(0, .6, -.8))                    # 腰腹
    c.blob((0, -.048, .400), (.098, .108, .150), 14, flow=(0, .35, -.9))                  # 胸腔
    c.blob((0, -.105, .375), (.066, .062, .105), 4, flow=(0, .1, -1))                     # 前胸
    c.bone([(0, -.020, .495), (0, -.075, .590), HC + [0, .012, .008]], [.080, .068, .062], .04, flow=(0, .35, -.95))   # 脖子
    # 前腿
    c.bone([(.070, -.062, .400), (.078, -.050, .275), (.072, -.075, .130), (.070, -.086, .060)], [.052, .036, .024, .0225], .03, both=True)
    c.bone([(.070, -.092, .030), (.070, -.120, .022)], [.028, .024], .018, tag=2, both=True)
    for x in (-.017, 0, .017):
        c.bone([(.070 + x, -.118, .020), (.070 + x * 1.15, -.142 + abs(x) * .4, .013)], [.0125, .0105], .006, tag=2, both=True)
    # 后腿：大腿贴着身子，脚平放在地上
    c.blob((.098, .085, .165), (.048, .100, .115), 30, both=True, k=.03, flow=(0, -.3, -.9))
    c.bone([(.112, .020, .118), (.110, .120, .070), (.108, .150, .048)], [.040, .028, .024], .025, both=True)
    c.bone([(.108, .150, .040), (.112, .060, .026), (.112, .000, .024)], [.026, .022, .024], .02, tag=2, both=True)
    for x in (-.017, 0, .017):
        c.bone([(.112 + x, -.002, .020), (.112 + x * 1.15, -.028 + abs(x) * .4, .013)], [.0125, .0105], .006, tag=2, both=True)
    # 尾巴：从屁股后头绕出来往上卷
    a = np.linspace(0, 1, 13)
    th = -1.9 + a * 5.0
    T = np.stack([.035 * a, .285 + .070 * np.cos(th) * (1 - .30 * a) - .02 + .02 * a, .165 + .078 * np.sin(th) * (1 - .25 * a)], -1)
    T = np.r_[[(0, .215, .105)], T]
    c.bone(T, np.r_[.030, np.interp(a, [0, .5, 1], [.030, .034, .014])], .02, tag=3)
    # 头：脑袋、额头、颧骨、嘴筒子、下巴
    H = lambda *p: tuple(head(p))
    c.blob(H(0, -.012, .030), (.0600, .066, .0560), -PITCH, k=.02, tag=1, flow=(0, .95, -.1))
    c.blob(H(.030, -.040, .012), (.030, .040, .034), -PITCH, both=True, k=.022, tag=1, flow=(.3, .9, -.2))
    c.bone([H(0, -.060, .008), H(0, -.105, -.004), H(0, -.140, -.006)], [.0385, .0290, .0235], .025, tag=4, flow=(0, .9, 0))
    c.bone([H(0, -.050, -.024), H(0, -.095, -.027), H(0, -.126, -.026)], [.026, .0185, .0135], .010, tag=4, flow=(0, .9, 0))
    c.blob(H(.013, -.128, -.012), (.0135, .024, .0140), -PITCH, both=True, k=.008, tag=4, flow=(0, .9, -.2))
    c.blob(H(.0255, -.050, .042), (.014, .018, .009), -PITCH - 10, both=True, k=.012, tag=1, flow=(0, 1, .2))      # 眉骨
    # 耳朵：竖着的三角
    for i, u in enumerate(np.linspace(0, 1, 20)):
        w = .0285 * (1 - u) ** .85 + .003
        for s in (1, -1):
            p = np.array([s * (.0385 + .013 * u), .008 + .004 * u - .010 * np.sin(u * 3), .062 + .078 * u])
            c.bone([head(p - [w * .8, .006 * (1 - u), 0]), head(p + [w * .8, .012 * (1 - u), 0])], [.0062 - .0025 * u] * 2, .010, tag=5, flow=(0, .2, 1))
    c.cut([H(.046, -.004, .075), H(.050, -.004, .110)], [.0085, .004], .008, both=True)
    # 嘴缝、眼窝
    c.cut([H(.0255, -.055, -.022), H(.0245, -.080, -.0185), H(.015, -.130, -.0180), H(0, -.152, -.018)], [.0025, .0030, .0028, .0025], .006, both=True)
    global EYE
    d = np.array(head((.62, -.76, .10))) - HC                                     # 眼睛：从脑袋里往斜前方找到皮面，再陷进去一点
    o = head((.006, -.020, .022))
    r = np.linspace(.02, .09, 300)[:, None]
    p = o + d * r[np.argmax(c.dist(o + d * r) > 0)]
    EYE = p - c.grad(p[None])[0] * .0062
    c.cut([p + d * .001] * 2, [.0088] * 2, .007, both=True)
    return c


def paint(c, X, N, rng):
    """毛色：背上土黄（略深），肚子、前胸、嘴、爪子发白"""
    i, fl, w = c.owner(X)
    tag = np.array([p[6] for p in c.prims])[i]
    t = np.radians(PITCH)
    q = (X - HC) @ np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]]).T
    Y, D, Wt = np.array(lin(186, 122, 58)[:3]), np.array(lin(134, 80, 36)[:3]), np.array(lin(228, 206, 172)[:3])
    e = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1)
    nz = rng.normal(size=len(X)) * .10
    white = e(-N[:, 1] * .75 - .35 * N[:, 2] + nz, .30, .75) * (X[:, 2] < .60) * (np.abs(X[:, 0]) < .07) * (X[:, 1] < .06)          # 前胸
    white = np.maximum(white, e(-N[:, 2] + nz, .35, .8) * (tag == 0))                      # 肚子
    white = np.maximum(white, (tag == 2) * e(.075 - X[:, 2] + nz * .1, 0, .03))
    hd = X[:, 2] > .575
    mu = e(-q[:, 1] + nz * .1, .070, .100) * e(.018 - q[:, 2] + nz * .1, -.004, .010)
    ck = e(-q[:, 2] + nz * .1, .012, .030)
    br = np.exp(-(((np.abs(q[:, 0]) - .024) / .008) ** 2 + ((q[:, 2] - .050) / .006) ** 2)) * (q[:, 1] < -.04) * .6
    white = np.where(hd, np.maximum.reduce([mu, ck, br]), white)
    white = np.where(tag == 3, e(-N[:, 1] * 0 + (np.linalg.norm(X[:, 1:] - [.285, .165], axis=1) < .062) * 1.0 + nz, .4, .9) * .8, white)
    dark = e(N[:, 2] + nz, .2, 1) * .45 * ((tag == 0) | (tag == 3) | (tag == 1)) + (tag == 5) * .55 + rng.random(len(X)) * .22
    C = Y * (1 - dark[:, None]) + D * dark[:, None]
    C = C * (1 - white[:, None]) + Wt * white[:, None]
    dk = np.exp(-(np.linalg.norm(np.abs(X * [1, 0, 0]) + X * [0, 1, 1] - EYE, axis=1) / .0145) ** 4)          # 眼圈
    C = C * (1 - .8 * dk[:, None])
    return C * (.86 + .28 * rng.random((len(X), 1))), tag, fl, white, q


def build(f, col, n=95000, cell=.0046):
    rng = np.random.default_rng(11)
    c = clay()
    V, F = c.mesh(cell)
    N = c.grad(V)
    C, *_ = paint(c, V, N, rng)
    me = mesh('大黄身子', V, F)
    a = me.color_attributes.new('皮色', 'FLOAT_COLOR', 'POINT')
    a.data.foreach_set('color', np.c_[C * .62, np.ones(len(V))].astype('float32').ravel())
    put('大黄身子', me, beast.hide('大黄皮', rough=.8), col, f)
    P, N = sample(V, F, n, rng, lambda X: np.where(X[:, 2] > .55, 1.9, 1.0))
    N = c.grad(P)
    C, tag, fl, white, q = paint(c, P, N, rng)
    hd = P[:, 2] > .585
    L = np.full(n, .021)
    L = np.where(tag == 3, .036, L)
    L = np.where((tag == 0) & (np.abs(P[:, 0]) < .08) & (P[:, 2] > .30) & (P[:, 2] < .60), .030, L)                    # 脖子、胸口长一点
    L = np.where(tag == 2, .010, L)
    L = np.where(np.isin(tag, (1, 5)), .0125, L)
    L = np.where(tag == 4, .0065, L)
    L = np.where(hd & (np.linalg.norm(np.abs(P * [1, 0, 0]) + P * [0, 1, 1] - EYE, axis=1) < .022), .0045, L)
    keep = ~(hd & (np.linalg.norm(np.abs(P * [1, 0, 0]) + P * [0, 1, 1] - EYE, axis=1) < .0118)) & ~(q[:, 1] < -.150)
    fl = np.where((tag == 3)[:, None], fl, fl)
    j = np.nonzero(keep)[0]
    fur('大黄的毛', P[j], N[j], fl[j], L[j] * (.7 + .6 * rng.random(len(j))), np.where(tag[j] == 3, .42, .20), beast.fur('大黄毛'), col, f, rng, C[j], np.where(np.isin(tag[j], (1, 4, 5)), .00012, .00018), droop=.4, k=4)
    # 眼睛、鼻头、胡子、爪子尖
    t = np.radians(-PITCH)
    R = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    for s in (1, -1):
        ball('狗眼', EYE * [s, 1, 1], .0108, beast.eyeball('狗眼珠', R=.0108), col, f, R @ np.array([s * .50, -.85, .12]))
    k = Clay(.008)
    k.blob(head((0, -.1580, .0030)), (.0150, .0105, .0110), -PITCH)
    k.blob(head((.0080, -.1560, -.0010)), (.0080, .0100, .0080), -PITCH, both=True)
    k.cut([head((.0062, -.1640, .0010)), head((.0110, -.1640, -.0010))], [.0028, .0016], .003, both=True)
    k.cut([head((0, -.1700, -.0010)), head((0, -.1690, -.0120))], [.0010, .0010], .002)
    put('狗鼻头', mesh('狗鼻头', *k.mesh(.0008)), beast.nose(), col, f)
    X = []
    for s in (1, -1):
        for y in np.linspace(-.105, -.140, 4):
            for z in (-.012, -.004):
                o = head((s * .024, y, z))
                d = R @ np.array([s * .75, -.25 + rng.normal() * .1, -.18 + rng.normal() * .15])
                v = np.linspace(0, 1, 7)[:, None]
                X.append(o + d * v * .042 + np.array([0, 0, -1]) * v ** 2 * .008)
    from characters.hair import curves
    curves('狗胡子', np.array(X), np.full(len(X), .00022), np.full(len(X), .00005), beast.nose('狗胡子料', (40, 34, 30), 0), col, f)
    for s in (1, -1):
        for x0, y0 in ((.070, -.142), (.112, -.028)):
            for x in (-.0195, 0, .0195):
                v = np.linspace(0, 1, 6)
                C_ = np.stack([np.full(6, s * (x0 + x)), y0 + abs(x) * .4 - .006 - v * .011, .013 - .010 * v ** 2], -1)
                put('狗爪', mesh('狗爪', *tube(C_, np.linspace(.0034, .0012, 6), 8)), beast.nose('狗爪料', (38, 32, 28), .2), col, f)
