"""西北屋的里屋：砖炕、拉线灯、三张挂历、水缸、做蜡烛的家什、豆绿漆的大衣柜和碗柜。"""
import math

import numpy as np

from core.shapes import Merge, euler, lathe, put, rbox, tube
from core.util import collection, fbm, grid_faces, mesh, noise, smooth
from materials import indoor, lib
from rooms import appliances as ap
from rooms import bedding as bd
from rooms import candles
from rooms.furniture import board, bracket
from rooms.shell import sub
from rooms.west import D, L, PT, PX, TOP, W
from vehicles.parts import bend, pipe, rod, spin

X0, X1 = PX + PT / 2, W['size']['w']


def kang(col, f):
    K = W['kang']
    d, h = K['depth'], K['height']
    X, Z = np.meshgrid(np.linspace(X0, X1, 90), np.linspace(0, h - .04, 26), indexing='ij')
    q = np.stack([X, X * 0, Z], -1)
    put('炕脸', mesh('炕脸', np.stack([X, -d + .035 - .010 * fbm(q, 1.8, 4, 5) - .004 * noise(q, 9, 2), Z], -1), grid_faces(90, 26)), indoor.old_wash('炕脸灰', .15), col, f)
    edge = lib.wood('里屋炕沿', L(146, 92, 52), L(72, 40, 22), .7, .28, gloss=.55)
    rbox('炕沿', (X1 - X0 - .03, .105, .070), edge, col, f, ((X0 + X1) / 2, -d + .055, h - .032), res=.018, r=.022, seed=3, rough=.0008, chips=4, big=.004)
    bd.mat(col, f, X0, X1, -d + .10, 0, h - .004, '里屋炕席')
    z = h + .012
    x, y = X1 - .60, -.36
    rng = np.random.default_rng(12)
    for i, (c, s) in enumerate((('蓝', 6), ('粉', 7), ('绿', 8), ('枣红', 9), ('大红', 10))):
        t = .16 - .005 * i
        bd.quilt(col, f, (x + rng.normal(0, .012), y + rng.normal(0, .008), z + t / 2), (.60, 1.02, t), c, 30 + s, -math.pi / 2 + rng.normal(0, .02))
        z += t * .90
    m = indoor.cotton('喜字枕头', L(170, 26, 34), 'painted/xi.png', .17)
    for s in (-1, 1):
        bd.pillow(col, f, (x + s * .255, y - .03, z + .050), (.27, .47, .135), m, 50 + s, -math.pi / 2 + s * .03)


def light(col, f):
    """炕头墙上的拉线开关，明线顺着墙、顶棚走到灯头"""
    S, B = W['pullSwitch'], W['bulb']
    y, z, e = -S['z'], S['y'], S['cordEnd']
    x = X0 + .016
    wh = lib.bsdf_simple('白胶木', L(214, 204, 178), .35)
    board('木台', .105, .016, .105, lib.wood('开关木台', L(120, 82, 50), L(60, 38, 24)), col, f, (x + .006, y, z), 1, (0, 0, math.pi / 2), r=.004)
    spin('拉线开关', [(0, .034), (.020, .033), (.030, .026), (.035, .012), (.036, 0), (0, 0)], wh, col, f, (x + .013, y, z), 'x', 50, 40)
    P, F, U = tube(np.stack([np.full(80, x + .034), y + .003 * np.sin(np.linspace(0, 7, 80)), np.linspace(z - .028, e + .04, 80)], -1), .0017, 7)
    put('灯绳', mesh('灯绳', P, F), lib.fiber('灯绳', L(196, 182, 150), L(222, 210, 184), .9, .1), col, f)
    spin('灯绳坠', [(0, .046), (.004, .045), (.008, .034), (.011, .015), (.008, .002), (0, 0)], lib.wood('灯绳坠', L(150, 100, 56), L(80, 48, 26), gloss=.3), col, f, (x + .034, y, e), 'z', 24, 24)
    wire = lib.fiber('明线', L(128, 112, 88), L(168, 152, 124), .8, .1)
    g = Merge()
    zt = TOP - .022
    for s in (-1, 1):
        o = s * .0032
        path = np.array([[x + .010, y + o, z + .03], [x + .006, y + o, z + .3], [x + .006, y + o, zt - .03], [x + .02, y + o, zt - .006], [B['x'] - .3, -B['z'] + .06 + o, zt - .006], [B['x'], -B['z'] + o, zt - .006]])
        P, F, U = tube(np.concatenate([np.linspace(a, b, 24) for a, b in zip(path[:-1], path[1:])]), .0024, 7)
        g.add(P, F, U)
    put('明线', g.mesh('明线'), wire, col, f)
    for q in (.2, .45, .7):
        rbox('瓷夹板', (.034, .013, .013), wh, col, f, (x + .008, y, z + q), (0, 0, math.pi / 2), res=.006, r=.003)
    return ap.bulb(col, f, B['x'], -B['z'], TOP - .02, B['drop'])


def calendars(col, f):
    tin, nail = lib.chrome('挂历夹条', .3), lib.painted_rust('挂历钉子', L(80, 66, 54), keep=.3, local=True)
    for i, (p, img) in enumerate(zip(W['posters'], ('cal-1-red-sweater', 'cal-2-swimsuit', 'cal-3-plaid-shirt'))):
        w, h = p['w'], p['h']
        g = sub('挂历', col, f, (X0 + .020, -p['z'], p['y']), 90 + (.8, -1.0, .6)[i])
        U, V = np.meshgrid(np.linspace(0, 1, 60), np.linspace(0, 1, 90), indexing='ij')
        q = np.stack([U, V, U * 0 + i * 3], -1)
        for k in (0, 1):                                                   # 底下还压着没翻的几张
            curl = .050 * (1 - V) ** 3 * (.5 + .5 * np.abs(U * 2 - 1) ** 2) * (1 - .45 * k) + .012 * smooth(.78, 1, np.abs(U * 2 - 1)) * (1 - V)
            Y = -.006 + .004 * k - curl - .004 * (fbm(q, 2.4, 3, i) + .5) * (V < .97)
            P = np.stack([(U - .5) * (w - .004 * k), Y, (V - .5) * h - .004 * k * (1 - V)], -1)
            put('挂历', mesh('挂历', P, grid_faces(60, 90), np.stack([U, V], -1)), indoor.calendar(f'挂历{i}', f'../assets/west-room-inner/calendars/{img}.jpg') if k == 0 else lib.plain('挂历底页', L(214, 200, 168)), col, g)
        rbox('挂历夹条', (w + .008, .009, .016), tin, col, g, (0, -.006, h / 2 + .003), res=.01, r=.003)
        a = h / 2 + .10
        for s in (-1, 1):
            rod('挂绳', (s * .055, -.006, h / 2 + .010), (0, -.010, a), .0011, lib.fiber('挂绳', L(150, 128, 92), L(190, 168, 130)), col, g, 5)
        rod('挂历钉', (0, .010, a + .001), (0, -.018, a + .005), .0018, nail, col, g, 8)


def vat(col, f):
    """西南角的水缸：有水，缸口半盖一块木盖"""
    V = W['vat']
    h, r, b, c = V['height'], V['rimRadius'], V['bellyRadius'], V['baseRadius']
    g = sub('里屋水缸', col, f, (X0 + b + .05, -D + b + .06, 0))
    pr = [(0, 0), (c - .01, 0), (c, .008), (c + .05, h * .22), (b - .008, h * .50), (b, h * .66), (b - .02, h * .84), (r - .008, h - .055), (r + .002, h - .046), (r + .018, h - .030), (r + .018, h - .008), (r + .004, h), (r - .018, h - .004), (r - .026, h - .05), (b - .035, h * .80), (b - .03, h * .60), (c + .03, h * .2), (0, .03)]
    P, F, U, A, Z = lathe(pr, 220, 170, .005, 21, fine=.0012)
    gl = np.clip((Z - .10 - .05 * noise(np.stack([np.cos(A) * 2, np.sin(A) * 2, A * 0], -1), 1.5, 4)) / .04, 0, 1)
    put('里屋水缸', mesh('里屋水缸', P, F, U, attrs={'glaze': gl}), lib.glazed_jar('里屋水缸'), col, g)
    A, T = np.meshgrid(np.linspace(0, 2 * np.pi, 80), np.linspace(0, 1, 20), indexing='ij')
    put('里屋缸水', mesh('里屋缸水', np.stack([T * (r - .004) * np.cos(A), T * (r - .004) * np.sin(A), T * 0 + h - .11], -1), grid_faces(80, 20)), lib.water('里屋缸水'), col, g)
    wd = lib.wood('缸盖', L(146, 114, 76), L(72, 50, 32), 1.2, .7)
    R = r + .045
    for i, x in enumerate(np.linspace(-R + .055, .02, 4)):                 # 半边盖着
        ln = 2 * math.sqrt(max(R ** 2 - (abs(x) - .01) ** 2, .01))
        rbox('缸盖板', (.092, ln - .01, .018), wd, col, g, (x, 0, h + .012), (0, 0, .0), res=.014, r=.004, seed=i + 3, rough=.001, chips=5)
    for y in (-.12, .12):
        rbox('缸盖带', (.35, .040, .022), wd, col, g, (-.12, y, h + .032), res=.016, r=.004, seed=8, rough=.001, chips=3)


def candle_corner(col, f):
    C, V = W['candles'], W['vat']
    x = X0 + 2 * V['bellyRadius'] + .13 + C['length'] / 2
    for i in range(2):
        candles.machine(col, sub('蜡机', col, f, (x + i * (C['length'] + .05), -D + .04, 0), 180), C['length'], C['depth'], i == 1, 3 + i)
    # 胶皮水管：从墙上的钉子搭下来，接到槽子上
    rub = lib.leather('胶皮水管', L(120, 62, 40))
    y = -D + .03
    p = [(x - .60, y + .02, 1.02), (x - .52, y + .03, 1.30), (x - .30, y + .045, 1.42), (x - .06, y + .05, 1.40), (x + .12, y + .08, 1.16), (x + .20, y + .12, .92), (x + .22, y + .14, .74)]
    pipe('胶皮水管', p, .0135, rub, col, f, 16, 160)
    rod('水管钉子', (x - .30, y - .04, 1.405), (x - .30, y + .075, 1.412), .004, lib.chrome('水管钉子', 1.0), col, f)
    spin('水管嘴', [(.016, .0), (.018, .002), (.024, .05), (.020, .055), (.014, .05)], indoor.waxed_brass('水管嘴'), col, f, (x + .22, y + .14, .73), 'z', 30, 30)
    s = (X1 - .19, -D + .24)
    candles.stove(col, sub('煤球炉', col, f, (*s, 0), 160))
    candles.pourer(col, f, (x + .35, -D + .56, 0), 200)
    candles.drips(col, f, [(x + .1, -D + .50, .09), (x + .62, -D + .60, .06), (x + .9, -D + .55, .11), (x - .25, -D + .47, .05), (x + .45, -D + .72, .035)])


def wardrobe(col, f):
    c = W['cabinets']['wardrobe']
    w, d, h = c['w'], c['d'], c['h']
    g = sub('大衣柜', col, f, (X1 - .035, -(c['z0'] + w / 2), 0), -90)
    m = indoor.green_lacquer()
    brass = lib.bsdf_simple('衣柜铜件', L(166, 124, 62), .3, 1.0)
    z0, z1 = .11, h - .05
    for s in (-1, 1):
        board('衣柜侧板', .024, d - .03, z1 - z0 + .02, m, col, g, (s * (w / 2 - .022), -d / 2, (z0 + z1) / 2), 1 + s, chips=2, res=.05)
        board('衣柜立边', .034, .026, z1 - .0, m, col, g, (s * (w / 2 - .022), -d + .016, z1 / 2), 3 + s, chips=3)
        board('衣柜后脚', .05, .05, z0, m, col, g, (s * (w / 2 - .04), -.05, z0 / 2), 5)
        bracket('衣柜牙板', .17, .065, m, col, g, (s * (w / 2 - .038), -d + .004, z0 + .004), -s, .02)
    rbox('衣柜顶', (w + .03, d + .02, .024), m, col, g, (0, -d / 2 - .004, h - .012), res=.03, r=.009, seed=3, rough=.0005, chips=5)
    rbox('衣柜线脚', (w + .008, d, .022), m, col, g, (0, -d / 2 - .001, h - .036), res=.03, r=.010, seed=4, rough=.0004)
    board('衣柜底', w - .05, d - .04, .03, m, col, g, (0, -d / 2 + .008, z0 + .012), 5, res=.05)
    board('衣柜背', w - .05, .01, z1 - z0, m, col, g, (0, -.012, (z0 + z1) / 2), 6, chips=0, res=.1)
    dw, split, b0 = w - .082, h - .54, z0 + .032
    H1, H2 = z1 - split - .012, split - b0 - .004
    small = indoor.green_lacquer('豆绿漆画', 'painted/magpie.png', (-.10, -.20, .40, .40))
    for nm, zz, hh, mt in (('小门', split + .006 + H1 / 2, H1, small), ('大门', b0 + H2 / 2, H2, m)):
        rbox('衣柜' + nm, (dw, .020, hh), mt, col, g, (0, -d + .008, zz), res=.03, r=.005, seed=7, rough=.0003, chips=3, chip_size=.012, big=.001)
        for q in (.16, .84):
            rod('铜合页', (dw / 2 + .003, -d + .000, zz - hh / 2 + hh * q - .026), (dw / 2 + .003, -d + .000, zz - hh / 2 + hh * q + .026), .0050, brass, col, g)
        k = (-dw / 2 + .035, -d - .003, zz if nm == '小门' else zz + hh * .12)
        spin('锁眼', [(0, .002), (.008, .002), (.010, 0), (0, 0)], brass, col, g, k, 'y', 30, 14)
        rbox('锁孔', (.0028, .002, .010), lib.bsdf_simple('锁孔黑', L(10, 9, 8), .6), col, g, (k[0], k[1] - .002, k[2]), res=.004, r=.0009)


def crockery(col, g, w, d, zs):
    """碗、一摞摞盘子、茶杯"""
    m = lib.M('家常白瓷')
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(m.obj(), 24, 5, .7), .5, .75), .25), L(230, 228, 218), L(180, 168, 140))
    m = m.done(m.bsdf(c, .13, None, **{'Specular_IOR_Level': .6, 'Coat_Weight': .3}))
    red, blue = lib.bsdf_simple('红边', L(176, 32, 34), .2), lib.bsdf_simple('蓝边碗', L(42, 72, 150), .2)
    rng = np.random.default_rng(4)

    def bowl(x, y, z, r, rim):
        spin('碗', [(0, .008), (r * .42, .010), (r * .8, .030), (r * .97, .058), (r, .062), (r * .985, .060), (r * .84, .028), (r * .5, .004), (r * .44, 0), (r * .38, .0), (0, .003)], m, col, g, (x, y, z), 'z', 50, 50, .0003)
        spin('碗边', [(r * .985, .054), (r * 1.004, .057), (r * 1.004, .061), (r * .99, .0625)], rim, col, g, (x, y, z), 'z', 50, 8)

    def plate(x, y, z, r, rim):
        spin('盘子', [(0, .004), (r * .62, .005), (r * .96, .018), (r, .020), (r * .96, .015), (r * .60, .001), (0, .0)], m, col, g, (x, y, z), 'z', 50, 40, .0003)
        spin('盘边', [(r * .93, .0168), (r * 1.003, .0195), (r * 1.003, .0205), (r * .95, .0190)], rim, col, g, (x, y, z), 'z', 50, 8)

    def cup(x, y, z):
        spin('杯子', [(0, .004), (.022, .004), (.030, .020), (.034, .066), (.036, .070), (.034, .070), (.028, .018), (.020, .0), (0, .0)], m, col, g, (x, y, z), 'z', 40, 40, .0002)
        a = rng.uniform(-1, 1)
        pipe('杯把', [(.032 * math.cos(a), .032 * math.sin(a), .058), (.052 * math.cos(a), .052 * math.sin(a), .052), (.050 * math.cos(a), .050 * math.sin(a), .026), (.030 * math.cos(a), .030 * math.sin(a), .020)], .0032, m, col, g, 8, 30, loc=(x, y, z))
    y = -d * .55
    for k, z in enumerate(zs):
        x = -w / 2 + .11
        for t in (('bowl', 3), ('bowl', 4), ('plate', 7), ('cup', 2), ('cup', 2), ('bowl', 2)) if k else (('plate', 9), ('bowl', 2), ('plate', 5), ('bowl', 4), ('cup', 1), ('cup', 1)):
            rim = red if rng.random() < .5 else blue
            xx = x + rng.normal(0, .004)
            for i in range(t[1]):
                if t[0] == 'bowl':
                    bowl(xx + rng.normal(0, .0015), y + rng.normal(0, .002), z + i * .020, .060, rim)
                elif t[0] == 'plate':
                    plate(xx + rng.normal(0, .002), y + rng.normal(0, .002), z + i * .0085, .084, rim)
                elif i == 0:
                    cup(xx, y - .06, z)
                else:
                    cup(xx + .01, y + .07, z)
            x += .172 if t[0] == 'plate' else .150


def sideboard(col, f):
    c = W['cabinets']['sideboard']
    w, d, h = c['w'], c['d'], c['h']
    g = sub('碗柜', col, f, (X1 - .035, -(c['z0'] + w / 2), 0), -90)
    m = indoor.green_lacquer()
    brass = lib.bsdf_simple('碗柜铜件', L(166, 124, 62), .3, 1.0)
    rbox('碗柜面', (w + .012, d + .018, .024), m, col, g, (0, -d / 2 - .003, h - .012), res=.03, r=.009, seed=3, rough=.0005, chips=7)
    z0, z1, mid = .095, h - .024, .52
    for s in (-1, 1):
        board('碗柜侧', .022, d - .02, z1 - z0, m, col, g, (s * (w / 2 - .020), -d / 2, (z0 + z1) / 2), 2 + s, res=.05, chips=2)
        board('碗柜立边', .032, .024, z1, m, col, g, (s * (w / 2 - .020), -d + .014, z1 / 2), 5 + s)
        board('碗柜后脚', .045, .045, z0, m, col, g, (s * (w / 2 - .04), -.05, z0 / 2), 6)
        bracket('碗柜牙板', .16, .055, m, col, g, (s * (w / 2 - .034), -d + .004, z0 + .004), -s, .02)
    board('碗柜背', w - .04, .01, z1 - z0, m, col, g, (0, -.012, (z0 + z1) / 2), 7, chips=0, res=.1)
    for z, t in ((z0 + .012, .026), (mid, .026), (z1 - .014, .026)):
        board('碗柜横', w - .05, d - .03, .016, m, col, g, (0, -d / 2 + .010, z), 8, res=.05, chips=0)
        rbox('碗柜横档', (w - .066, .024, t), m, col, g, (0, -d + .014, z), res=.03, r=.004, seed=9, rough=.0004)
    zz = (mid + z1) / 2 + .006
    board('碗架板', w - .05, d - .07, .012, m, col, g, (0, -d / 2 + .02, zz), 10, res=.05, chips=0)
    gl = indoor.sheet_glass()
    a, b = mid + .014, z1 - .028
    for s in (-1, 1):                                                      # 两扇推拉玻璃，前后错开
        rbox('推拉玻璃', (w / 2 - .018, .004, b - a), gl, col, g, (s * (w / 4 - .012), -d + .012 + (.012 if s > 0 else 0), (a + b) / 2), res=.1, r=.001, rough=0)
        spin('玻璃抠手', [(.010, .0), (.012, .0012), (.012, .0), (.0, -.0006)], brass, col, g, (s * .06, -d + .009 + (.012 if s > 0 else 0), (a + b) / 2), 'y', 30, 14)
    crockery(col, g, w - .06, d, (mid + .009, zz + .007))
    dw, hh = (w - .072) / 2 - .002, mid - z0 - .042
    for s in (-1, 1):
        rbox('碗柜门', (dw, .018, hh), m, col, g, (s * (dw / 2 + .002), -d + .008, z0 + .026 + hh / 2), res=.03, r=.005, seed=12 + s, rough=.0003, chips=4, chip_size=.012, big=.001)
        spin('碗柜拉手', [(0, .020), (.009, .018), (.011, .012), (.006, .006), (.007, 0), (0, 0)], brass, col, g, (s * .032, -d - .001, z0 + hh * .78), 'y', 30, 24)
        for q in (.18, .82):
            rod('铜合页', (s * (dw + .004), -d - .001, z0 + .026 + hh * q - .02), (s * (dw + .004), -d - .001, z0 + .026 + hh * q + .02), .0045, brass, col, g)
    k = sub('闹钟', col, g, (.30, -.24, h), 14)                              # 金边圆闹钟
    R = .056
    spin('闹钟壳', [(0, -.050), (R * .8, -.048), (R, -.036), (R, -.004), (R + .004, .0), (R + .003, .006), (R - .004, .006), (R - .005, 0)], brass, col, k, (0, 0, R + .012), 'y', 80, 50)
    A, T = np.meshgrid(np.linspace(0, 2 * np.pi, 70), np.linspace(0, 1, 8), indexing='ij')
    e = lib.M('闹钟面')
    s_ = e.sep(e.obj())
    kk, aa = indoor.picture(e, 'painted/dial.png', e.n('ShaderNodeCombineXYZ', {0: e.math('ADD', e.math('DIVIDE', s_[0], 2 * R - .01), .5), 1: e.math('ADD', e.math('DIVIDE', s_[2], 2 * R - .01), .5)}).outputs[0])
    e = e.done(e.bsdf(e.mix(aa, L(226, 220, 204), kk), .4))
    put('闹钟面', mesh('闹钟面', np.stack([T * (R - .004) * np.cos(A), T * 0 - .001, T * (R - .004) * np.sin(A)], -1), grid_faces(70, 8, flip=True)), e, col, k, (0, 0, R + .012))
    bk = lib.bsdf_simple('闹钟针', L(16, 15, 15), .3)
    for a_, ln in ((153, .026), (36, .040)):
        a_ = math.radians(a_)
        rod('闹钟针', (0, -.004, R + .012), (ln * math.sin(a_), -.004, R + .012 + ln * math.cos(a_)), .0014, bk, col, k, 6)
    for s in (-1, 1):
        rod('闹钟脚', (s * .032, -.0, .022), (s * .042, .0, .0), .004, brass, col, k)


def build(f):
    col = collection('西北屋_里屋')
    kang(col, f)
    light(col, f)
    calendars(col, f)
    vat(col, f)
    candle_corner(col, f)
    wardrobe(col, f)
    sideboard(col, f)
