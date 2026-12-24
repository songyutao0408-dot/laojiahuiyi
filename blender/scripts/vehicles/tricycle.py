"""时风三马车（九十年代老款）：蓝漆掉得斑驳，栏板上白漆大字“时”“风”，单缸柴油机坐在座位底下。"""
import math

import numpy as np

from core.shapes import Merge, euler, frame, lathe, put, rbox, tube
from core.util import LAYOUT, collection, fbm, grid_faces, mesh, noise, rounded_box, smooth, yard
from materials import lib
from vehicles.parts import bend, pipe, rod, sheet, spin, truck_wheel

BLUE = lib.lin(50, 98, 138)            # 晒了些年头，发乌发灰
BY0, BY1, BW, BZ, BH = -.06, 1.60, 1.24, .70, .385        # 车厢：前后 y、宽、底高、栏板高


def build():
    T = LAYOUT['YARD_ITEMS']['tricycle']
    col = collection('三马车')
    x, y, _ = yard(T['x'], 0, T['z'])
    f = frame('三马车', col, (x, y, .005), T['rot'])
    paint = lib.painted_rust('三马车蓝漆', BLUE, keep=.74, dust=.95)
    side = lib.painted_rust('三马车栏板', BLUE, keep=.79, dust=.9, decal='painted/shifeng.png')
    under = lib.painted_rust('三马车大梁', lib.lin(42, 40, 38), keep=.55, dust=.8)
    iron = lib.painted_rust('三马车铁件', lib.lin(66, 56, 48), keep=.3, dust=.7)
    chrome = lib.chrome('三马车镀铬', .55)
    bed(col, f, paint, side, under, iron)
    chassis(col, f, under, iron)
    engine(col, f, under, iron)
    front(col, f, paint, under, iron, chrome)


def bed(col, f, paint, side, under, iron):
    L = BY1 - BY0
    # 两边栏板：压出来的几道棱
    def prof(v):
        r = np.zeros_like(v)
        for c, w in ((.10, .05), (.255, .035), (.745, .035), (.90, .05)):
            r = r + smooth(c - w, c - w * .4, v) * smooth(c + w, c + w * .4, v)
        return r
    for s in (-1, 1):
        def fn(U, V, s=s):
            y = (BY1 - .02 - U * (L - .04)) if s < 0 else (BY0 + .02 + U * (L - .04))
            q = np.stack([y, V * 0 + s, V], -1)
            dent = .006 * fbm(q, 1.7, 3, 3) - .010 * np.exp(-((noise(q, 2.4, 5) - .6) / .16) ** 2)
            return s * (BW / 2 + .010 * prof(V) + dent), y, BZ + V * BH
        sheet('栏板', fn, 260, 90, side, col, f, .003, one_side=True)
        rbox('栏板上沿', (.034, L, .030), paint, col, f, (s * (BW / 2 + .004), (BY0 + BY1) / 2, BZ + BH + .006), res=.012, r=.006, seed=3, rough=.001, chips=6, big=.003)
        rbox('栏板下沿', (.030, L, .034), paint, col, f, (s * (BW / 2 + .004), (BY0 + BY1) / 2, BZ - .008), res=.012, r=.006, seed=4, rough=.001, chips=6, big=.002)
        for q in (BY0 + .02, BY1 - .02):
            rbox('栏板立边', (.030, .036, BH + .02), paint, col, f, (s * (BW / 2 + .004), q, BZ + BH / 2), res=.012, r=.005, seed=5, rough=.0008)
        for q in np.linspace(BY0 + .22, BY1 - .22, 4):                          # 底下的合页
            rbox('合页', (.018, .085, .032), iron, col, f, (s * (BW / 2 + .024), q, BZ - .010), res=.008, r=.004, rough=.0006)
            rod('合页轴', (s * (BW / 2 + .032), q - .05, BZ + .008), (s * (BW / 2 + .032), q + .05, BZ + .008), .008, iron, col, f)
        for q in (BY0 + .07, BY1 - .07):                                       # 栏板搭扣
            rbox('搭扣', (.014, .026, .10), iron, col, f, (s * (BW / 2 + .026), q, BZ + BH - .07), (0, 0, .06), res=.006, r=.003, rough=.0006)
    # 后栏板
    def tail(U, V):
        x = (U - .5) * (BW - .03)
        q = np.stack([x, V, V * 0], -1)
        return x, BY1 + .010 * prof(V) + .006 * fbm(q, 2, 3, 8), BZ + V * BH
    sheet('后栏板', tail, 120, 60, paint, col, f, -.003)
    rbox('后栏上沿', (BW, .034, .030), paint, col, f, (0, BY1 + .004, BZ + BH + .006), res=.012, r=.006, seed=6, rough=.001, chips=6)
    # 前头高挡板：圆角铁管框，里面几道横棱
    top = 1.42
    h = top - BZ
    def head(U, V):
        x = (U - .5) * (BW - .05)
        lim = np.clip((np.abs(x) - (BW / 2 - .20)) / .175, 0, 1)
        zmax = h - .17 * (1 - np.sqrt(1 - lim ** 2 * .98))
        z = V * zmax
        rib = np.abs(np.sin(z / h * np.pi * 5)) ** 6
        q = np.stack([x, z, V * 0], -1)
        return x, BY0 - .004 - .012 * rib + .006 * fbm(q, 2, 3, 9), BZ + z
    sheet('高挡板', head, 160, 130, paint, col, f, .003)
    w = BW / 2 - .02
    pts = [(-w, BY0, BZ - .02), (-w, BY0, top - .27), (-w, BY0, top - .19), (-w + .05, BY0, top - .055), (-w + .19, BY0, top), (-w + .27, BY0, top), (0, BY0, top), (w - .27, BY0, top), (w - .19, BY0, top), (w - .05, BY0, top - .055), (w, BY0, top - .19), (w, BY0, top - .27), (w, BY0, BZ - .02)]
    pipe('挡板框', pts, .017, paint, col, f, 16, 160)
    # 车厢底：铁皮上落满土，扔着麦秸、一条麻袋、一根绳
    def floor(U, V):
        x, y_ = (U - .5) * (BW - .02), BY0 + .01 + V * (L - .02)
        q = np.stack([x, y_, V * 0], -1)
        return x, y_, BZ + .004 + .004 * np.abs(np.sin(x * 26)) ** 8 + .005 * fbm(q, 2, 4, 2)
    sheet('车厢底', floor, 120, 160, lib.painted_rust('车厢底', BLUE, keep=.42, dust=1.2), col, f, -.004)
    rng = np.random.default_rng(6)
    g = Merge()
    for i in range(420):
        x, y_ = rng.uniform(-.55, .55), BY0 + .08 + (L - .16) * rng.random() ** 1.6
        l = rng.uniform(.05, .22)
        t = np.linspace(0, 1, 5)
        P, F, U = tube(np.stack([l * (t - .5), .12 * l * np.sin(t * 3), t * 0], -1), .0016, 4, False)
        g.add(P, F, tag=rng.random(), M=(euler(0, rng.normal(0, .06), rng.uniform(0, 6.28)), (x, y_, BZ + .012 + .008 * rng.random())))
    put('车里麦秸', g.mesh('车里麦秸'), lib.fiber('车里麦秸', lib.lin(168, 132, 74), lib.lin(222, 192, 128), .55, .35), col, f)
    sack(col, f, (.18, 1.22, BZ + .01), .4)


def sack(col, f, loc, rot):
    """一条叠着的旧麻袋"""
    for k, (w, l, dx, dy) in enumerate(((.52, .66, 0, 0), (.50, .40, .02, .06))):
        n = 110
        U, V = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing='ij')
        e = np.maximum(np.abs(U) ** 6, np.abs(V) ** 6)
        q = np.stack([U * w, V * l, U * 0 + k], -1)
        z = (.026 + .022 * k + .016 * fbm(q, 4, 4, 4 + k)) * (1 - e) ** .5 + .024 * k * (1 - e * .4) + .009 * np.exp(-(np.abs(noise(q, 5, 9 + k)) / .1) ** 1)
        P = np.stack([U * w / 2 + .012 * noise(q, 6, 2) + dx, V * l / 2 + .012 * noise(q, 6, 3) + dy, np.maximum(z, .002)], -1)
        put('麻袋', mesh('麻袋', P, grid_faces(n, n)), lib.rag('麻袋', lib.lin(158, 126, 82)), col, f, loc, (0, 0, rot))


def chassis(col, f, under, iron):
    for s in (-1, 1):
        rbox('大梁', (.05, 2.38, .085), under, col, f, (s * .30, .36, .565), res=.03, r=.006, seed=2, rough=.001, big=.002)
        t = np.linspace(-1, 1, 30)                                            # 弓子板
        for k in range(4):
            l = .42 - .085 * k
            P = np.stack([np.stack([np.full(30, s * .40 + dx), .90 + t * l, .40 + .075 * (t * l / .42) ** 2 - k * .009 + dz], -1) for dx, dz in ((-.022, 0), (.022, 0), (.022, -.0075), (-.022, -.0075), (-.022, 0))], 1)
            put('弓子板', mesh('弓子板', P, grid_faces(30, 5), smooth_shade=False), iron, col, f)
        for q in (.48, 1.32):
            rod('弓子吊', (s * .40, q, .47), (s * .36, q, .56), .014, iron, col, f)
        for a in (-.03, .03):
            rod('骑马螺丝', (s * .40, .90 + a, .34), (s * .40, .90 + a, .43), .006, iron, col, f)
        truck_wheel(col, f, (s * .545, .90, .335), out=s)
        def flap(U, V, s=s):                                                  # 挡泥皮
            return s * .545 + (U - .5) * .17, 1.36 + .05 * V ** 2 + .012 * np.sin(U * 4), .68 - V * .42
        sheet('挡泥皮', flap, 20, 40, lib.rubber('挡泥皮'), col, f, .005)
        rbox('踏脚梁', (.03, .62, .03), under, col, f, (s * .46, -.62, .405), res=.02, r=.004)
    for q in (-.72, -.12, .42, 1.0, 1.5):
        rbox('横梁', (.62 if q < 0 else 1.14, .05, .06), under, col, f, (0, q, .60 if q > 0 else .55), res=.03, r=.005, seed=int(q * 10) + 9, rough=.001)
    rod('后桥', (-.50, .90, .335), (.50, .90, .335), .034, under, col, f, 20)
    spin('牙包', [(0, .11), (.06, .105), (.115, .06), (.13, 0), (.115, -.06), (.06, -.105), (0, -.11)], under, col, f, (.06, .90, .335), sides=50, n=50)
    rod('传动轴', (.06, .80, .35), (.06, .05, .46), .02, iron, col, f)
    rod('拉杆', (-.24, .82, .30), (-.24, -.55, .40), .007, iron, col, f)


def engine(col, f, under, iron):
    """单缸柴油机，横躺在座位底下；左边大飞轮，右边黑散热器，排气管竖着"""
    green = lib.painted_rust('柴油机', lib.lin(58, 70, 62), keep=.6, dust=.8)
    black = lib.painted_rust('散热器', lib.lin(28, 27, 26), keep=.8, dust=.7)
    yc = -.36
    rbox('机体', (.34, .30, .26), green, col, f, (0, yc, .56), res=.02, r=.018, seed=1, rough=.0012, big=.002)
    rbox('水箱', (.27, .24, .12), green, col, f, (0, yc, .725), res=.02, r=.014, seed=2, rough=.0012)
    rbox('缸头', (.20, .10, .20), iron, col, f, (.02, yc - .19, .56), res=.02, r=.010, seed=3, rough=.0014)
    for i in range(6):
        rbox('缸头筋', (.215, .008, .215), iron, col, f, (.02, yc - .155 - i * .017, .56), res=.03, r=.003, rough=.0006)
    # 飞轮（左边 +x）
    spin('飞轮', [(0, .02), (.03, .02), (.034, .012), (.06, .006), (.13, .004), (.142, .024), (.168, .026), (.172, .020), (.172, -.030), (.166, -.036), (0, -.036)], iron, col, f, (.245, yc + .02, .55), sides=90, n=90)
    for i in range(3):                                                        # 三角带
        a = np.linspace(0, 1, 160)
        p0, p1, r0, r1 = np.array([yc + .02, .55]), np.array([.16, .47]), .10, .085
        th = np.arctan2(p1[1] - p0[1], p1[0] - p0[0])
        n1 = np.linspace(th + np.pi / 2, th + 3 * np.pi / 2, 40)
        n2 = np.linspace(th - np.pi / 2, th + np.pi / 2, 40)
        loop = np.r_[p0 + r0 * np.c_[np.cos(n1), np.sin(n1)], p1 + r1 * np.c_[np.cos(n2), np.sin(n2)]]
        loop = np.r_[loop, loop[:1]]
        P, F, U = tube(np.c_[np.full(len(loop), .285 + i * .016), loop], .0065, 6, False)
        put('三角带', mesh('三角带', P, F), lib.rubber('三角带'), col, f)
    spin('皮带轮', [(0, .03), (.078, .03), (.08, .026), (.08, -.026), (.078, -.03), (0, -.03)], iron, col, f, (.30, .16, .47), sides=60, n=40)
    # 散热器（右边 -x）：一片片铁片
    rbox('散热器框', (.09, .36, .035), black, col, f, (-.40, yc, .765), res=.02, r=.007, rough=.001)
    rbox('散热器框', (.09, .36, .035), black, col, f, (-.40, yc, .455), res=.02, r=.007, rough=.001)
    for q in (-.17, .17):
        rbox('散热器边', (.085, .018, .30), black, col, f, (-.40, yc + q, .61), res=.02, r=.004, rough=.001)
    g = Merge()
    for i in range(34):
        P, F, U = rounded_box((.072, .325, .0026), .06, r=.001, seed=i, rough=0, big=.0008)
        g.add(P, F, M=(np.eye(3), (-.40, yc, .478 + i * .0082)))
    put('散热片', g.mesh('散热片'), black, col, f)
    rbox('散热器底', (.03, .32, .29), lib.plain('暗处', lib.lin(20, 18, 17)), col, f, (-.37, yc, .61), res=.1, r=.002, rough=0)
    pipe('水管', [(-.36, yc - .10, .72), (-.26, yc - .12, .76), (-.15, yc - .06, .75)], .018, lib.rubber('胶皮管'), col, f)
    # 排气管：从缸头出来，竖着上去
    ex = lib.painted_rust('排气管', lib.lin(74, 48, 36), keep=.2, dust=.4)
    pipe('排气管', [(.10, yc - .22, .60), (.24, yc - .20, .62), (.42, yc - .02, .66), (.43, yc + .10, .80), (.43, yc + .11, 1.05), (.43, yc + .11, 1.34)], .021, ex, col, f, 18, 100)
    spin('消音器', [(0, 0), (.028, .002), (.044, .02), (.046, .05), (.046, .26), (.044, .30), (.026, .32), (0, .325)], ex, col, f, (.43, yc + .11, .86), 'z', 40, 60)
    rod('油管', (.12, yc - .24, .66), (.10, yc + .10, .80), .0045, lib.chrome('油管', .9), col, f)
    # 油箱和座
    seat = lib.painted_rust('座箱', lib.lin(166, 62, 36), keep=.62, dust=.7)
    rbox('座箱', (.66, .42, .055), seat, col, f, (0, yc + .02, .82), res=.02, r=.010, seed=8, rough=.001, big=.002)
    for sx in (-1, 1):
        rbox('座腿', (.026, .026, .26), under, col, f, (sx * .30, yc + .19, .69), res=.02, r=.004)
        rbox('座腿', (.026, .026, .26), under, col, f, (sx * .30, yc - .16, .69), res=.02, r=.004)
    cushion(col, f, (0, yc + .01, .845), .68, .40, .095, 11)
    b = cushion(col, f, (0, BY0 - .055, 1.10), .66, .28, .07, 12)                    # 靠背
    b.rotation_euler = (math.radians(96), 0, 0)


def cushion(col, f, loc, w, d, h, seed):
    """黑皮座：鼓鼓的，缝线处凹进去，坐塌了"""
    P, F, U = rounded_box((w, d, h), .008, r=h * .42, seed=seed, rough=.0006, big=.004)
    t = smooth(-h / 2, h / 2, P[:, 2])
    sag = .018 * np.exp(-(P[:, 0] / (w * .26)) ** 2 - (P[:, 1] / (d * .4)) ** 2)
    seam = sum(np.exp(-((P[:, 0] - k * w / 4) / .007) ** 2) for k in (-1, 0, 1)) * .008
    wr = .004 * np.exp(-np.abs(noise(P * [1, 2.2, 0], 7, seed)) / .10)
    P[:, 2] += t * (h * .22 * (1 - (2 * P[:, 0] / w) ** 4) * (1 - (2 * P[:, 1] / d) ** 4) - sag - seam - wr)
    return put('黑皮座', mesh('黑皮座', P, F, U), lib.leather('三马车座'), col, f, loc)


def front(col, f, paint, under, iron, chrome):
    fy, R = -1.36, .315
    truck_wheel(col, f, (0, fy, R), R, .125, out=-1)
    # 前叉：往后斜，两根带弹簧
    top = np.array([0, -1.02, 1.02])
    for s in (-1, 1):
        a, b = np.array([s * .098, fy, R]), np.array([s * .098, -1.10, .84])
        rod('前叉', a, b, .017, iron, col, f, 16)
        rod('前叉筒', a * .55 + b * .45, b, .025, under, col, f, 18)
        t = np.linspace(0, 1, 160)
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, [1, 0, 0])
        c = a + np.outer(.14 + t * .22, b - a)
        P, F, U = tube(c + .027 * (np.cos(t * 50)[:, None] * [1, 0, 0] + np.sin(t * 50)[:, None] * u), .0042, 7)
        put('减震弹簧', mesh('减震弹簧', P, F), iron, col, f)
        rbox('前轴头', (.03, .05, .05), iron, col, f, a, res=.01, r=.008)
    rod('前轴', (-.12, fy, R), (.12, fy, R), .012, iron, col, f)
    rbox('三角台', (.27, .07, .03), under, col, f, (0, -1.115, .82), (.3, 0, 0), res=.012, r=.008)
    # 前挡泥瓦
    def fender(U, V):
        a = np.interp(V, [0, 1], [math.radians(196), math.radians(38)])
        w = .105
        x = (U - .5) * 2
        r = R + .055 - .030 * np.abs(x) ** 2.6 - .012 * np.abs(x)
        return x * w, fy + r * np.cos(a), R + r * np.sin(a)
    sheet('前挡泥瓦', fender, 40, 120, paint, col, f, .003)
    # 前脸：一整块蓝铁皮，两边往后包，往后斜着上去
    def face(U, V):
        x = (U - .5) * 2
        w = np.interp(V, [0, .35, .8, 1], [.40, .42, .36, .31])
        z = .44 + V * .72
        y = -1.185 + .215 * V ** 1.15 + .30 * np.abs(x) ** 3.2 * (1 - .25 * V)
        cut = np.exp(-(x / .30) ** 4) * smooth(.52, .30, V) * .08          # 给前轮让出来
        q = np.stack([x, V, x * 0], -1)
        return x * w, y + cut + .005 * fbm(q, 2, 3, 4), z
    sheet('前脸', face, 150, 130, paint, col, f, -.003)
    e = np.linspace(0, 1, 50)
    for V_ in (0, 1):                                                        # 卷边
        p = np.stack(np.broadcast_arrays(*face(e, np.full(50, float(V_)))), -1)
        P, F, U = tube(p, .009, 10)
        put('前脸卷边', mesh('前脸卷边', P, F, U), paint, col, f)
    for U_ in (0, 1):
        p = np.stack(np.broadcast_arrays(*face(np.full(50, float(U_)), e)), -1)
        P, F, U = tube(p, .008, 10)
        put('前脸卷边', mesh('前脸卷边', P, F, U), paint, col, f)
    # 仪表台
    def dash(U, V):
        x = (U - .5) * 2
        y0 = -.97 + .225 * np.abs(x) ** 3.2
        return x * np.interp(V, [0, 1], [.31, .27]), y0 + V * (.17 - .20 * np.abs(x) ** 3.2), 1.16 - .035 * V ** 2
    sheet('仪表台', dash, 60, 24, paint, col, f, .003)
    # 大灯
    lx, ly, lz = 0, -1.118, .885
    tilt = -.26
    g = frame('大灯', col, (lx, ly, lz))
    g.parent = f
    g.rotation_euler = (tilt * -1 * .4, 0, 0)
    spin('灯壳', [(0, -.085), (.045, -.08), (.075, -.05), (.090, 0), (.092, .012), (.086, .012)], paint, col, g, (0, 0, 0), 'y', 80, 60)
    spin('灯圈', [(.080, .006), (.094, .004), (.099, .012), (.095, .021), (.083, .020), (.080, .012)], chrome, col, g, (0, 0, 0), 'y', 80, 50)
    spin('灯玻璃', [(0, .032), (.04, .028), (.07, .018), (.083, .010)], lib.lamp_glass(), col, g, (0, 0, 0), 'y', 80, 40)
    for s in (-1, 1):                                                        # 转向灯
        spin('转向灯', [(0, .026), (.018, .023), (.027, .010), (.028, 0), (0, 0)], lib.bsdf_simple('转向灯', lib.lin(196, 92, 20), .15), col, f, (s * .235, -1.075, .93), 'y', 40, 30)
    # 车把：摩托车式
    hz = 1.235
    pts = [(-.40, -.67, hz + .015), (-.27, -.73, hz + .03), (-.13, -.90, hz), (0, -.95, hz - .03), (.13, -.90, hz), (.27, -.73, hz + .03), (.40, -.67, hz + .015)]
    pipe('车把', pts, .0125, chrome, col, f, 16, 120)
    rod('把立', (0, -1.05, .84), (0, -.945, hz - .02), .021, under, col, f, 18)
    rub = lib.rubber('把套')
    for s in (-1, 1):
        rod('把套', (s * .40, -.670, hz + .015), (s * .295, -.716, hz + .027), .018, rub, col, f, 18)
        pipe('闸把', [(s * .27, -.755, hz + .02), (s * .32, -.765, hz + .012), (s * .40, -.725, hz - .002)], .0055, chrome, col, f, 10, 30)
        pipe('闸线', [(s * .27, -.755, hz + .02), (s * .20, -.92, hz + .06), (s * .10, -1.02, hz - .06), (s * .08, -1.05, .95)], .0036, rub, col, f, 8, 60)
        # 后视镜
        pipe('镜杆', [(s * .21, -.80, hz + .02), (s * .25, -.84, hz + .14), (s * .33, -.86, hz + .25)], .0055, chrome, col, f, 10, 40)
        k = frame('后视镜', col, (s * .355, -.862, hz + .285))
        k.parent = f
        k.rotation_euler = (.12, 0, s * -.12)
        rbox('镜壳', (.125, .026, .095), lib.painted_rust('镜壳', lib.lin(26, 25, 24), keep=.95, dust=.6), col, k, (0, 0, 0), res=.006, r=.012, seed=4, rough=.0004)
        rbox('镜面', (.108, .002, .080), lib.bsdf_simple('镜面', lib.lin(210, 214, 212), .06, metal=1), col, k, (0, .0135, 0), res=.02, r=.0009, rough=0)
    # 花纹钢板脚踏
    m = lib.painted_rust('花纹钢板', BLUE, keep=.35, dust=1.1)
    nx, ny = 300, 200
    U, V = np.meshgrid(np.linspace(-.40, .40, nx), np.linspace(-1.06, -.56, ny), indexing='ij')
    a, b = (U + V) / .030, (U - V) / .030
    ia, ib = np.floor(a), np.floor(b)
    fa, fb = a - ia - .5, b - ib - .5
    even = (ia + ib) % 2 == 0
    p = np.where(even, (fa / .42) ** 2 + (fb / .14) ** 2, (fa / .14) ** 2 + (fb / .42) ** 2)
    Z = .445 + .0032 * smooth(1.2, .5, p) + .004 * fbm(np.stack([U, V, U * 0], -1), 2, 3, 3)
    put('花纹钢板', mesh('花纹钢板', np.stack([U, V, Z], -1), grid_faces(nx, ny)), m, col, f)
    rbox('脚踏边', (.80, .018, .040), paint, col, f, (0, -.555, .432), res=.015, r=.004, rough=.0008)
    for s in (-1, 1):
        rbox('脚踏边', (.018, .50, .040), paint, col, f, (s * .405, -.81, .432), res=.015, r=.004, rough=.0008)
    for s, q in ((-1, .0), (1, .02)):                                         # 脚刹、离合
        pipe('踏板杆', [(s * .16, -.92, .45), (s * .17, -.90, .55), (s * .17, -.86, .60)], .007, iron, col, f, 10, 30)
        rbox('踏板', (.065, .045, .012), rub, col, f, (s * .17, -.855, .607), (.7, 0, 0), res=.008, r=.004)
