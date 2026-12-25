"""大黄：大个子土狗，土黄短毛，胸口肚子嘴巴爪子发白，黑鼻头，竖耳朵，尾巴往上卷。坐着抬头看父亲。"""
import numpy as np

from animals.clay import Clay, fur, sample
from core.shapes import put, tube
from core.util import grid_faces, mesh
from materials import beast
from materials.lib import lin

PITCH = 26                              # 头往上抬多少度
EYE = LIP = NOSE = None
HC = np.array([0, -.120, .595])         # 头绕哪儿转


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
    c.bone([(0, -.022, .485), (0, -.075, .565), HC + [0, .012, .008]], [.080, .068, .062], .04, flow=(0, .35, -.95))   # 脖子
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
    # 头：脑袋宽、额头和鼻梁之间有道坎；嘴筒子不长、粗、前头是钝的（别做成又细又尖的锥子，那是狐狸）
    H = lambda *p: tuple(head(p))
    c.blob(H(0, -.010, .029), (.0670, .067, .0575), -PITCH, k=.02, tag=1, flow=(0, .95, -.1))
    c.blob(H(.037, -.030, .002), (.033, .042, .037), -PITCH, both=True, k=.022, tag=1, flow=(.3, .9, -.2))
    c.bone([H(0, -.055, -.004), H(0, -.090, -.008), H(0, -.121, -.010)], [.0400, .0345, .0300], .016, tag=4, flow=(0, .9, 0))
    c.bone([H(0, -.045, -.034), H(0, -.085, -.035), H(0, -.111, -.031)], [.0330, .0265, .0215], .010, tag=4, flow=(0, .9, 0))
    c.blob(H(0, -.122, .002), (.0210, .026, .0165), -PITCH, k=.012, tag=4, flow=(0, .9, 0))                          # 鼻梁一直通到鼻头
    c.blob(H(.0150, -.110, -.015), (.0175, .032, .0185), -PITCH, both=True, k=.010, tag=4, flow=(0, .9, -.2))       # 上嘴唇
    c.blob(H(.0270, -.052, .043), (.016, .017, .010), -PITCH - 10, both=True, k=.012, tag=1, flow=(0, 1, .2))      # 眉骨
    # 耳朵：竖着的三角
    for i, u in enumerate(np.linspace(0, 1, 20)):
        w = .0290 * (1 - u) ** .75 + .005
        for s in (1, -1):
            p = np.array([s * (.0450 + .012 * u), .008 - .004 * u - .008 * np.sin(u * 3), .058 + .060 * u])
            c.bone([head(p - [w * .8, .006 * (1 - u), 0]), head(p + [w * .8, .012 * (1 - u), 0])], [.0062 - .0025 * u] * 2, .010, tag=5, flow=(0, .2, 1))
    c.cut([H(.050, -.006, .072), H(.054, -.008, .098)], [.0085, .004], .008, both=True)
    global EYE, LIP, NOSE
    r = np.linspace(.015, .10, 400)[:, None]

    def skin(o, d):                                                               # 从里头往外找皮面
        o, d = head(o), np.array(head(d)) - HC
        q = o + d / np.linalg.norm(d) * r
        return q[np.argmax(c.dist(q) > 0)]
    a = np.linspace(-128, 128, 41)                                                # 嘴缝：绕着嘴筒子一圈，嘴角在眼睛底下、略往上翘
    LIP = np.array([skin((0, -.090, -.0255 - .0035 * np.sin(np.radians(min(abs(x), 90))) ** 2 + .011 * (max(abs(x) - 80, 0) / 48) ** 1.5), (np.sin(np.radians(x)), -np.cos(np.radians(x)), 0)) for x in a])
    LIP[1:-1] = (LIP[:-2] + 2 * LIP[1:-1] + LIP[2:]) / 4
    c.cut(LIP, [.0030] * len(LIP), .006)
    NOSE = skin((0, -.080, .0060), (0, -1, 0)) - (np.array(head((0, -1, 0))) - HC) * .0050
    # 眼睛：从脑袋里往斜前方找到皮面，再陷进去一点；上下眼皮盖成杏核形
    p = skin((.006, -.022, .024), (.66, -.72, .15))
    n = c.grad(p[None])[0]
    EYE = p - n * .0092
    c.cut([p + n * .001] * 2, [.0098] * 2, .006, both=True)
    up = np.array(head((.10, .25, 1))) - HC
    up -= n * (up @ n)
    up /= np.linalg.norm(up)
    sd = np.cross(up, n)
    for h, r0 in ((.0072, .0026), (-.0066, .0022)):
        b = np.linspace(0, np.pi, 11)
        x, y = np.cos(b) * .0112, np.sin(b) * h
        L = EYE + x[:, None] * sd + y[:, None] * up + np.sqrt(np.maximum(.0128 ** 2 - x ** 2 - y ** 2, 1e-8))[:, None] * n
        c.bone(L, [r0] * 11, .003, tag=1, both=True, flow=(0, 1, .2))
    return c


def paint(c, X, N, rng):
    """毛色：背上土黄（略深），肚子、前胸、嘴、爪子发白"""
    i, fl, w = c.owner(X)
    tag = np.array([p[6] for p in c.prims])[i]
    t = np.radians(PITCH)
    q = (X - HC) @ np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]]).T
    Y, D, Wt = np.array(lin(178, 132, 78)[:3]), np.array(lin(126, 86, 48)[:3]), np.array(lin(220, 200, 168)[:3])
    e = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1)
    nz = rng.normal(size=len(X)) * .10
    white = e(-N[:, 1] * .75 - .35 * N[:, 2] + nz, .30, .75) * e(.545 - X[:, 2] + nz * .25, 0, .10) * (np.abs(X[:, 0]) < .07) * (X[:, 1] < .06)          # 前胸
    white = np.maximum(white, e(-N[:, 2] + nz, .35, .8) * (tag == 0))                      # 肚子
    white = np.maximum(white, (tag == 2) * e(.075 - X[:, 2] + nz * .1, 0, .03))
    hd = e(X[:, 2] + nz * .1, .525, .570)
    mu = e(-q[:, 1] + nz * .02, .066, .122) * e(-q[:, 2] + nz * .02, -.008, .024) * .80                         # 嘴巴下半边发白，鼻梁还是黄的
    ck = e(-q[:, 2] + nz * .03, .026, .056) * .85
    white = white * (1 - hd) + np.maximum(mu, ck) * hd
    white = np.where(tag == 3, e(-N[:, 1] * 0 + (np.linalg.norm(X[:, 1:] - [.285, .165], axis=1) < .062) * 1.0 + nz, .4, .9) * .8, white)
    dark = e(N[:, 2] + nz, .2, 1) * .45 * ((tag == 0) | (tag == 3) | (tag == 1)) + (tag == 5) * .55 + rng.random(len(X)) * .22
    dark += e(-q[:, 1], .070, .135) * e(q[:, 2], -.004, .012) * .45 * (tag == 4)              # 鼻梁往鼻头去越来越深
    C = Y * (1 - dark[:, None]) + D * dark[:, None]
    C = C * (1 - white[:, None]) + Wt * white[:, None]
    dk = np.exp(-(np.linalg.norm(np.abs(X * [1, 0, 0]) + X * [0, 1, 1] - EYE, axis=1) / .0145) ** 4)          # 眼圈
    lp = np.exp(-(np.linalg.norm(X[:, None] - LIP[None, ::2], axis=2).min(1) / .0045) ** 2) if len(X) < 4e5 else 0       # 嘴唇边
    C = C * (1 - .8 * dk[:, None]) * (1 - .75 * np.reshape(lp, (-1, 1)))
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
    P, N = sample(V, F, n, rng, lambda X: np.where(X[:, 2] > .52, 1.9, 1.0))
    N = c.grad(P)
    C, tag, fl, white, q = paint(c, P, N, rng)
    hd = P[:, 2] > .555
    L = np.full(n, .021)
    L = np.where(tag == 3, .036, L)
    L = np.where((tag == 0) & (np.abs(P[:, 0]) < .08) & (P[:, 2] > .30) & (P[:, 2] < .57), .030, L)                    # 脖子、胸口长一点
    L = np.where(tag == 2, .010, L)
    L = np.where(np.isin(tag, (1, 5)), .0125, L)
    L = np.where(tag == 4, .0065, L)
    L = np.where(hd & (np.linalg.norm(np.abs(P * [1, 0, 0]) + P * [0, 1, 1] - EYE, axis=1) < .022), .0045, L)
    keep = ~(hd & (np.linalg.norm(np.abs(P * [1, 0, 0]) + P * [0, 1, 1] - EYE, axis=1) < .0128)) & (np.linalg.norm((P - NOSE) / [.0168, .012, .0135], axis=1) > 1) & (np.linalg.norm(P[:, None] - LIP[None], axis=2).min(1) > .0016)
    fl = np.where((tag == 3)[:, None], fl, fl)
    j = np.nonzero(keep)[0]
    fur('大黄的毛', P[j], N[j], fl[j], L[j] * (.7 + .6 * rng.random(len(j))), np.where(tag[j] == 3, .42, .20), beast.fur('大黄毛'), col, f, rng, C[j], np.where(np.isin(tag[j], (1, 4, 5)), .00012, .00018), droop=.4, k=4)
    # 眼睛、鼻头、胡子、爪子尖
    t = np.radians(-PITCH)
    R = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    for s in (1, -1):
        ball('狗眼', EYE * [s, 1, 1], .0120, beast.eyeball('狗眼珠', R=.0120), col, f, R @ np.array([s * .50, -.85, .12]))
    k = Clay(.008)
    nq = (NOSE - HC) @ R                                                             # 鼻头在头自己坐标里的位置
    H = lambda x, y, z: head(nq + [x, y, z])
    k.blob(H(0, .0010, .0010), (.0165, .0110, .0118), -PITCH)
    k.blob(H(.0085, .0020, -.0028), (.0088, .0110, .0084), -PITCH, both=True)
    k.cut([H(.0075, -.0100, -.0010), H(.0140, -.0080, -.0035)], [.0032, .0018], .003, both=True)
    k.cut([H(0, -.0120, -.0030), H(0, -.0100, -.0140)], [.0011, .0011], .002)
    put('狗鼻头', mesh('狗鼻头', *k.mesh(.0008)), beast.nose(), col, f)
    put('狗嘴唇', mesh('狗嘴唇', *tube(LIP * [.965, 1, 1] + [0, .0012, 0], np.interp(np.arange(len(LIP)), [0, 4, 36, 40], [.0004, .0013, .0013, .0004]), 8)), beast.nose('狗嘴唇料', (26, 21, 20), .35), col, f)
    X = []
    for s in (1, -1):
        for y in np.linspace(-.090, -.122, 4):
            for z in (-.016, -.007):
                o = head((s * .031, y, z))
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
