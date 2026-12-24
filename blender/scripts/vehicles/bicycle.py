"""九十年代的二八自行车：黑漆描金线，镀铬车圈车把，全包链盒，弹簧皮座，支着车梯子。"""
import math

import numpy as np

from core.shapes import Merge, frame, lathe, put, rbox, tube
from core.util import LAYOUT, collection, grid_faces, mesh, noise, smooth, yard
from materials import lib
from vehicles.parts import pipe, rod, sheet, spin

R = .352                                       # 外胎半径
REAR, FRONT = np.array([0, .53, R + .022]), np.array([0, -.62, R])
BB = np.array([0, .06, .295])                   # 中轴


def wheel(col, f, c, rubber, chrome, steel, rear):
    g = frame('车圈', col, c)
    g.parent = f
    a = np.linspace(0, 2 * np.pi, 361)
    # 外胎：细花纹
    n, k = 720, 20
    A, B = np.meshgrid(np.linspace(0, 2 * np.pi, n, endpoint=False), np.linspace(0, 2 * np.pi, k + 1), indexing='ij')
    r = .0185 + .0012 * (np.sin(A * 180 + 3 * np.abs(np.sin(B))) > 0) * smooth(.4, .8, np.cos(B))
    P = np.stack([r * np.sin(B), (R - .0185 + r * np.cos(B)) * np.cos(A), (R - .0185 + r * np.cos(B)) * np.sin(A)], -1)
    put('外胎', mesh('外胎', P, grid_faces(n, k + 1, wrap_u=True)), rubber, col, g)
    # 钢圈：断面是浅槽
    rr = R - .034
    prof = [(-.0155, .006), (-.0165, 0), (-.012, -.006), (0, -.0085), (.012, -.006), (.0165, 0), (.0155, .006), (0, .002), (-.0155, .006)]
    P = np.stack([np.stack([np.full(361, x), (rr + d) * np.cos(a), (rr + d) * np.sin(a)], -1) for x, d in prof], 1)
    put('钢圈', mesh('钢圈', P, grid_faces(361, len(prof))), chrome, col, g)
    w = .032 if not rear else .036
    spin('花鼓', [(0, w + .014), (.008, w + .014), (.009, w + .003), (.022, w), (.023, w - .003), (.012, w - .008), (.010, 0), (.012, -w + .008), (.023, -w + .003), (.022, -w), (.009, -w - .003), (.008, -w - .014), (0, -w - .014)], chrome, col, g, (0, 0, 0), sides=40, n=90)
    s = Merge()
    N = 40 if rear else 32
    for i in range(N):                                                        # 辐条，交叉着编
        sd = 1 if i % 2 else -1
        t = 2 * np.pi * i / N
        o = 1.15 * (1 if (i // 2) % 2 else -1)
        p0 = np.array([sd * (w - .001), .020 * math.cos(t + o), .020 * math.sin(t + o)])
        p1 = np.array([sd * .002, (rr - .006) * math.cos(t), (rr - .006) * math.sin(t)])
        V, F, U = tube(np.stack([p0, p1]), .0011, 5)
        s.add(V, F)
        V, F, U = tube(np.stack([p1 + (p0 - p1) * .045, p1]), .0021, 6)
        s.add(V, F)
    put('辐条', s.mesh('辐条'), steel, col, g)
    rod('车轴', c + [-.075, 0, 0], c + [.075, 0, 0], .0048, steel, col, f)
    for sd in (-1, 1):
        rbox('轴螺母', (.009, .016, .016), steel, col, f, c + np.array([sd * .066, 0, 0]), res=.004, r=.002)


def build():
    B = LAYOUT['YARD_ITEMS']['bicycle']
    col = collection('二八自行车')
    x, y, _ = yard(B['x'], 0, B['z'])
    f = frame('自行车', col, (x, y, .004), B['rot'])
    f.rotation_euler[1] = .0
    black = lib.painted_rust('自行车黑漆', lib.lin(20, 19, 20), keep=.90, dust=.5, gloss=.2)
    gold = lib.bsdf_simple('描金线', lib.lin(196, 154, 72), .4, .3)
    chrome, steel, rubber = lib.chrome('自行车镀铬', .45), lib.chrome('辐条钢', .7), lib.rubber('自行车胎')
    wheel(col, f, REAR, rubber, chrome, steel, True)
    wheel(col, f, FRONT, rubber, chrome, steel, False)
    # 车架
    seat, head_t, head_b = np.array([0, .235, .835]), np.array([0, -.415, .855]), np.array([0, -.455, .715])
    rod('立管', BB, seat, .0145, black, col, f, 20)
    rod('上管', seat - [0, .004, .03], head_t - [0, 0, .02], .0128, black, col, f, 20)
    rod('下管', BB, head_b + [0, .004, .02], .0145, black, col, f, 20)
    rod('头管', head_b, head_t, .018, black, col, f, 22)
    for a, b in ((seat - [0, .004, .03], 0), (head_t - [0, 0, .02], 0), (head_b + [0, .004, .02], 0)):       # 接头
        spin('接头', [(0, .022), (.018, .020), (.0195, 0), (.018, -.020), (0, -.022)], black, col, f, a, 'z', 24, 24)
    spin('五通', [(0, .038), (.021, .036), (.022, 0), (.021, -.036), (0, -.038)], black, col, f, BB, sides=40, n=40)
    for s in (-1, 1):
        rod('后下叉', BB + [s * .030, .02, 0], REAR + [s * .058, -.012, 0], .0088, black, col, f, 14)
        rod('后上叉', seat + [s * .014, .012, -.045], REAR + [s * .058, 0, .012], .0068, black, col, f, 14)
        # 前叉：下头往前弯
        pipe('前叉', [(s * .012, -.460, .695), (s * .050, -.478, .665), (s * .053, -.515, .54), (s * .054, -.565, .42), (s * .056, FRONT[1], FRONT[2])], .0092, black, col, f, 14, 60)
        rbox('勾爪', (.006, .034, .028), black, col, f, REAR + np.array([s * .058, 0, 0]), res=.006, r=.003)
    rbox('叉肩', (.075, .040, .022), chrome, col, f, (0, -.464, .700), (-.27, 0, 0), res=.008, r=.007)
    # 金线
    for a, b, r in ((seat - [0, .06, .031], head_t + [0, .07, -.0215], .0131), (BB + (head_b - BB) * .16, BB + (head_b - BB) * .86, .0149), (BB + (seat - BB) * .3, BB + (seat - BB) * .84, .0149)):
        for s in (-1, 1):
            o = np.array([s * r, 0, 0])
            rod('金线', a + o, b + o, .0010, gold, col, f, 6)
    for s in (-1, 1):
        spin('车标', [(0, .0015), (.012, .001), (.014, 0), (0, 0)], gold, col, f, (0, -.4545, .79), 'y', 24, 12)
    # 前后泥瓦
    def guard(c, a0, a1):
        def fn(U, V):
            a = math.radians(a0) + V * math.radians(a1 - a0)
            x = (U - .5) * 2
            r = R + .020 - .013 * np.abs(x) ** 2.2
            return x * .030, c[1] + r * np.cos(a), c[2] + r * np.sin(a)
        return fn
    sheet('后泥瓦', guard(REAR, -8, 176), 18, 150, black, col, f, .0012)
    sheet('前泥瓦', guard(FRONT, 25, 178), 18, 130, black, col, f, .0012)
    for c, aa in ((REAR, (8, 48)), (FRONT, (120, 165))):                       # 泥瓦撑子
        for a in aa:
            q = math.radians(a)
            for s in (-1, 1):
                rod('泥瓦撑', c + [s * .062, 0, 0], c + np.array([s * .029, (R + .010) * math.cos(q), (R + .010) * math.sin(q)]), .0021, steel, col, f, 7)
    crank(col, f, black, gold, chrome, steel, rubber)
    top(col, f, chrome, steel, rubber, head_t, seat)
    rack(col, f, black, steel, chrome)


def crank(col, f, black, gold, chrome, steel, rubber):
    """全包链盒：前头大圆、后头小圆，一整个鼓盒子"""
    c0, c1, r0, r1 = BB[1:], REAR[1:], .108, .050
    d = np.linalg.norm(c1 - c0)
    e = (c1 - c0) / d
    n = np.array([-e[1], e[0]])
    al = math.acos((r0 - r1) / d)
    t0, t1 = np.linspace(al, 2 * np.pi - al, 90), np.linspace(-al, al, 60)
    out = np.r_[c0 + r0 * (np.cos(t0)[:, None] * e + np.sin(t0)[:, None] * n), c1 + r1 * (np.cos(t1)[:, None] * e + np.sin(t1)[:, None] * n)]
    out = np.r_[out, out[:1]]
    mid = np.r_[np.repeat(c0[None], 90, 0), np.repeat(c1[None], 60, 0), c0[None]]
    x0 = -.052
    rings = []
    for k, dx in ((.0, .017), (.80, .017), (.86, .0195), (.90, .017), (.97, .015), (1.0, .009), (1.0, -.009), (.97, -.015), (.0, -.015)):
        q = mid + (out - mid) * k
        rings.append(np.c_[np.full(len(q), x0 - dx), q])
    P = np.stack(rings, 1)
    put('链盒', mesh('链盒', P, grid_faces(len(out), len(rings))), black, col, f)
    for k, r in ((.86, .0011), (.76, .0008)):
        q = mid + (out - mid) * k
        V, F, U = tube(np.c_[np.full(len(q), x0 - (.0197 if k > .8 else .0172)), q], r, 5, False)
        put('链盒金线', mesh('链盒金线', V, F), gold, col, f)
    ang = math.radians(-62)
    for s, a in ((-1, ang), (1, ang + math.pi)):
        x = s * (.078 if s < 0 else .062)
        tip = np.array([x + s * .012, BB[1] + .170 * math.cos(a), BB[2] + .170 * math.sin(a)])
        rod('曲柄', (x, BB[1], BB[2]), tip, .0085, chrome, col, f, 12)
        spin('曲柄头', [(0, .012), (.014, .012), (.016, 0), (.014, -.012), (0, -.012)], chrome, col, f, (x, BB[1], BB[2]), sides=24, n=24)
        rod('脚蹬轴', tip, tip + [s * .085, 0, 0], .005, steel, col, f)
        for q in (-.026, .026):
            rbox('脚蹬', (.076, .017, .021), rubber, col, f, tip + np.array([s * .050, q, 0]), (.25, 0, 0), res=.006, r=.004)
        for u in (.016, .084):
            rbox('脚蹬片', (.0025, .066, .018), steel, col, f, tip + np.array([s * u, 0, 0]), (.25, 0, 0), res=.008, r=.001)
    # 车梯子：两条腿支在后轴两边，撑到地上
    for s in (-1, 1):
        pipe('车梯子', [REAR + [s * .068, 0, .0], (s * .095, REAR[1] - .015, .18), (s * .130, REAR[1] - .02, .012), (s * .128, REAR[1] + .035, .002)], .0068, black, col, f, 12, 40)
    rod('梯子横撑', (-.105, REAR[1] - .017, .14), (.105, REAR[1] - .017, .14), .0055, black, col, f)


def top(col, f, chrome, steel, rubber, head_t, seat):
    # 车把：两头往后弯的平把，带连杆闸
    st = head_t + np.array([0, .012, 0])
    rod('把立管', st, st + [0, .026, .135], .0112, chrome, col, f, 18)
    c = st + np.array([0, .026, .135])
    rod('把立头', c, c + [0, -.055, .004], .012, chrome, col, f, 16)
    h = c + np.array([0, -.055, .004])
    pts = [h + np.array(q) for q in ((-.275, .185, .030), (-.255, .09, .035), (-.215, .02, .030), (-.13, -.005, .012), (0, 0, 0), (.13, -.005, .012), (.215, .02, .030), (.255, .09, .035), (.275, .185, .030))]
    pipe('车把', pts, .0110, chrome, col, f, 16, 140)
    grip = lib.rubber('自行车把套')
    for s in (-1, 1):
        rod('把套', h + [s * .276, .19, .030], h + [s * .260, .10, .035], .0165, grip, col, f, 18)
        pipe('闸把', [h + np.array(q) for q in ((s * .10, .008, -.016), (s * .20, .032, .002), (s * .238, .10, .006), (s * .250, .17, .002))], .0050, chrome, col, f, 10, 50)
    pipe('前闸杆', [h + [.0, .010, -.018], (0, -.470, .80), (0, -.505, .735)], .0045, chrome, col, f, 10, 30)
    for s in (-1, 1):
        rod('闸叉', (0, -.505, .735), (s * .030, -.545, .665), .0035, chrome, col, f)
        rbox('闸皮', (.010, .036, .012), grip, col, f, (s * .020, -.550, .660), (.6, 0, 0), res=.006, r=.002)
    # 车铃
    b = h + np.array([-.085, .002, .026])
    spin('车铃', [(0, .034), (.012, .032), (.023, .022), (.027, .006), (.0275, 0), (.026, 0), (.022, .018), (0, .028)], chrome, col, f, b, 'z', 50, 50)
    spin('铃座', [(0, 0), (.024, 0), (.024, -.006), (0, -.006)], chrome, col, f, b, 'z', 30, 16)
    rbox('铃舌', (.034, .010, .003), chrome, col, f, b + np.array([.038, .012, -.003]), (0, .2, .4), res=.006, r=.0012)
    # 前灯架
    rbox('灯架', (.022, .003, .045), steel, col, f, (0, -.481, .79), (-.2, 0, 0), res=.008, r=.001)
    # 鞍座：黑皮面，底下弹簧
    p = seat + np.array([0, .018, .10])
    rod('鞍管', seat - [0, 0, .02], p, .0115, chrome, col, f, 16)
    U, V = np.meshgrid(np.linspace(-1, 1, 70), np.linspace(0, 1, 90), indexing='ij')
    w = np.interp(V, [0, .12, .35, .6, .85, .97, 1], [.014, .023, .031, .070, .106, .094, .058])
    yy = -.165 + V * .285 + .014 * (1 - np.abs(U) ** 2) * smooth(.85, 1, V)
    a = np.abs(U)
    X = np.sign(U) * w * np.sin(np.clip(a * 1.15, 0, 1) * np.pi / 2)
    Z = .050 - .010 * np.sin(V * np.pi) + .010 * smooth(.6, 1, V) - np.interp(V, [0, .1, .4, .8, 1], [.016, .024, .034, .040, .026]) * smooth(.55, 1.0, a) - .010 * a ** 2 - .007 * smooth(.09, 0, V) - .012 * smooth(.95, 1, V)
    s = put('鞍座', mesh('鞍座', np.stack([X, yy, Z], -1), grid_faces(70, 90, flip=True)), lib.leather('自行车座'), col, f, p + [0, 0, .035])
    for sx in (-1, 1):
        for r, (cx, cy, n_) in ((.017, (sx * .062, .078, 4.5)),):
            t = np.linspace(0, 1, 140)
            P, F, U2 = tube(np.stack([cx + r * np.cos(t * n_ * 6.283), cy + r * np.sin(t * n_ * 6.283), .070 * t], -1), .0024, 7)
            put('座簧', mesh('座簧', P, F), steel, col, f, p + [0, 0, -.022])
        pipe('座弓', [p + [sx * .062, .078, -.024], p + [sx * .030, .02, -.012], p + [sx * .022, -.08, .02], p + [sx * .010, -.145, .048]], .0030, steel, col, f, 8, 40)
    rbox('鞍夹', (.048, .040, .028), steel, col, f, p + np.array([0, 0, -.010]), res=.008, r=.007)


def rack(col, f, black, steel, chrome):
    """后货架：几根横梁，带弹簧夹子"""
    z, y0, y1 = R * 2 + .075, .30, .80
    for s in (-1, 1):
        rod('货架边', (s * .072, y0, z), (s * .072, y1, z), .0048, chrome, col, f)
        rod('货架腿', (s * .072, y1 - .07, z), REAR + [s * .066, .008, .0], .0042, chrome, col, f)
        rod('货架腿', (s * .072, y0 + .20, z), REAR + [s * .066, -.004, .0], .0042, chrome, col, f)
        rod('货架前撑', (s * .072, y0, z), (s * .016, .232, .775), .0042, chrome, col, f)
        rod('夹子', (s * .034, y0 + .16, z + .016), (s * .034, y1 - .04, z + .016), .0036, chrome, col, f)
    for q in np.linspace(y0, y1, 5):
        rod('货架横', (-.072, q, z), (.072, q, z), .0042, chrome, col, f)
    for q in (y0 + .16, y1 - .04):
        rod('夹子横', (-.034, q, z + .016), (.034, q, z + .016), .0036, chrome, col, f)
    t = np.linspace(0, 1, 160)
    for s in (-1, 1):
        P, F, U = tube(np.stack([s * .034 + .009 * np.cos(t * 60), y0 + .13 + t * .05, z + .012 + .009 * np.sin(t * 60)], -1), .0014, 5)
        put('夹子簧', mesh('夹子簧', P, F), steel, col, f)
    spin('尾灯', [(0, .010), (.016, .008), (.020, .002), (.021, 0), (0, 0)], lib.bsdf_simple('尾灯', lib.lin(150, 14, 14), .12), col, f, (0, REAR[1] + R + .024, REAR[2] + .19), 'z', 30, 24).rotation_euler[0] = -math.pi / 2
