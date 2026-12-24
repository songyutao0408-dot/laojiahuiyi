"""西北屋：外屋（堂屋）和里屋。尺寸位置都来自 layout.py 的 WEST_ROOM。"""
import math

import numpy as np

from core.shapes import put, rbox, tube
from core.util import LAYOUT, collection, grid_faces, mesh, noise, smooth
from materials import indoor, lib
from rooms import appliances as ap
from rooms import bedding as bd
from rooms import furniture as fu
from rooms import shell as sh

H, W = LAYOUT['NORTH_HOUSE'], LAYOUT['WEST_ROOM']
FL = H['floor']
D, TOP, PX, PT = W['size']['d'], W['size']['h'], W['partition']['x'], W['partition']['thickness']
OX = W['origin']['x']
L = lib.lin


def hole(o, right):
    """南墙上的洞 → 墙自己的坐标（从东头往西量）"""
    c = right - (o['x'] - OX)
    z = o.get('sill', 0)
    return c - o['width'] / 2, c + o['width'] / 2, z, z + o['height']


def shell(col, f):
    r = H['rooms'][0]
    wash, soot = indoor.old_wash('屋里旧大白', FL), indoor.old_wash('熏黑的墙', FL, .96)
    da, lime_, cem = indoor.dado('水泥墙裙', FL), lib.limewash('窗洞抹灰'), lib.cement('屋里窗台')
    x1, x2, x3 = PX - PT / 2, PX + PT / 2, W['size']['w']
    I = W['innerDoor']
    a, b = I['z'] - I['width'] / 2, I['z'] + I['width'] / 2
    win_o, win_i = r['windows']
    # 外屋四面
    sh.wall('外屋北墙', col, sh.sub('外屋北墙', col, f, (0, 0, 0)), x1, TOP, wash, da, seed=1)
    sh.wall('外屋西墙', col, sh.sub('外屋西墙', col, f, (0, -D, 0), 90), D, TOP, wash, da, seed=2)
    sh.wall('隔墙西面', col, sh.sub('隔墙西面', col, f, (x1, 0, 0), -90), D, TOP, wash, da, [(a, b, 0, I['height'])], seed=3, gaps=[(a, b)])
    d, w = hole(r['door'], x1), hole(win_o, x1)
    s = sh.sub('外屋南墙', col, f, (x1, -D, 0), 180)
    sh.wall('外屋南墙', col, s, x1, TOP, wash, da, [d, w], seed=4, gaps=[d[:2]])
    sh.reveal(col, s, *w, .105, lime_, cem)
    # 里屋四面
    sh.wall('里屋北墙', col, sh.sub('里屋北墙', col, f, (x2, 0, 0)), x3 - x2, TOP, wash, da, seed=5)
    sh.wall('里屋东墙', col, sh.sub('里屋东墙', col, f, (x3, 0, 0), -90), D, TOP, wash, da, seed=6)
    sh.wall('隔墙东面', col, sh.sub('隔墙东面', col, f, (x2, -D, 0), 90), D, TOP, wash, da, [(D - b, D - a, 0, I['height'])], seed=7, gaps=[(D - b, D - a)])
    w = hole(win_i, x3)
    s = sh.sub('里屋南墙', col, f, (x3, -D, 0), 180)
    sh.wall('里屋南墙', col, s, x3 - x2, TOP, soot, da, [w], seed=8)
    sh.reveal(col, s, *w, .105, soot, cem)
    # 门洞里侧
    for z, q in ((a, -1), (b, 1)):
        rbox('门洞侧', (PT + .012, .02, I['height']), lime_, col, f, (PX, -z - q * .008, I['height'] / 2), res=.05, r=.006, seed=6, rough=.002, chips=5, chip_size=.03)
    rbox('门洞顶', (PT + .012, I['width'], .02), lime_, col, f, (PX, -I['z'], I['height'] + .008), res=.05, r=.006, seed=7, rough=.002)
    top = indoor.old_wash('顶棚白灰', FL)
    sh.ceiling('外屋顶棚', col, f, 0, x1, -D, 0, TOP, top, 1)
    sh.ceiling('里屋顶棚', col, f, x2, x3, -D, 0, TOP, top, 2)
    dx = r['door']['x'] - OX
    kw = W['outer']['kang']['width']
    sh.floor(col, f, kw - .1, x3, -D - .02, 0, [((dx, -D), (dx - .3, -1.6), .45), ((dx, -D + .6), (PX, -I['z']), .38), ((PX, -I['z']), (x3 - .9, -2.4), .35), ((dx - .3, -1.6), (kw + .3, -2.0), .35)],
             skip=lambda x, y: abs(x - PX) < PT / 2 - .06 and not (-b - .05 < y < -a + .05) or (x > x2 and y > -W['kang']['depth'] + .15))


def big_kang(col, f):
    """外屋西边南北通长的大木头炕"""
    K, N = W['outer']['kang'], W['outer']['net']
    w, h = K['width'], K['height']
    dark = lib.wood('炕身木板', L(98, 62, 38), L(36, 21, 14), 1.1, .5, gloss=.15)
    rng = np.random.default_rng(3)
    ws = rng.uniform(.8, 1.25, 24)
    ws = ws / ws.sum() * (D - .02)
    y = -D + .01
    for i, q in enumerate(ws):
        rbox('炕板', (.028, q - .004, h - .10), dark, col, f, (w - .034 + rng.normal(0, .0015), y + q / 2, (h - .10) / 2 + .02), res=.018, r=.003, seed=300 + i % 11, rough=.0008, chips=3, chip_size=.014)
        y += q
    for z in (.05, h - .12):
        rbox('炕横木', (.030, D - .03, .055), dark, col, f, (w - .012, -D / 2, z), res=.03, r=.004, seed=int(z * 100), rough=.0008, chips=8)
    rbox('炕里头', (.02, D - .02, h - .06), lib.bsdf_simple('暗处', L(22, 16, 12), .9), col, f, (w - .065, -D / 2, (h - .06) / 2), res=.3, r=.002, rough=0)
    edge = lib.wood('磨亮的炕沿', L(140, 86, 48), L(70, 38, 21), .7, .30, gloss=.5)
    rbox('炕沿', (.095, D - .02, .085), edge, col, f, (w - .045, -D / 2, h - .036), res=.02, r=.020, seed=7, rough=.0008, chips=5, big=.004)
    bd.mat(col, f, .0, w - .085, -D, 0, h - .004)
    y = -1.12
    z = h + .012
    for i, (c, s) in enumerate((('蓝', 1), ('绿', 2), ('枣红', 3), ('粉', 4), ('大红', 5))):       # 五床被子靠西墙摞着
        t = .165 - .006 * i
        bd.quilt(col, f, (.36 + rng.normal(0, .010), y + rng.normal(0, .015), z + t / 2), (.62, 1.02, t), c, 20 + s, rng.normal(0, .022))
        z += t * .90
    p1, p2 = indoor.cotton('枕巾白', L(214, 200, 176)), indoor.cotton('枕头蓝布', L(112, 132, 158))
    for i in range(4):
        bd.pillow(col, f, (w - .28 + rng.normal(0, .01), -.72 - i * 1.02 + rng.normal(0, .03), h + .075), (.29, .56, .15), (p1, p2)[i % 2], 40 + i, rng.normal(0, .06))
    bd.net(col, f, 0, w - .035, -D + .01, -.01, h + .01, N['top'], (-N['open'][1], -N['open'][0]))


def north_wall(col, f):
    """靠北墙：翘头条几、柜桌、两把椅子，电视、座钟、暖水壶、茶具"""
    K = W['outer']['desk']
    a, c, s = K['altar'], K['cabinet'], K['chairs']
    g = sh.sub('条几', col, f, (K['x'], -.018, 0))
    fu.altar(col, g, a['w'], a['d'], a['h'])
    fu.cabinet(col, sh.sub('柜桌', col, f, (K['x'], -c['z0'], 0)), c['w'], c['d'], c['h'])
    for i, sx in enumerate((-1, 1)):
        fu.chair(col, sh.sub('椅子', col, f, (K['x'] + sx * s['dx'], -.44 - .02 * i, 0), (2.5, -4)[i]), s['w'], s['d'], s['seat'], s['back'], 40 + 20 * i)
    ap.tv(col, sh.sub('电视', col, f, (K['x'] + .08, -c['z0'] - c['d'] + .13, c['h']), -4))
    ap.clock(col, sh.sub('座钟', col, g, (-.46, -.13, a['h']), 4))
    ap.thermos(col, g, (.235, -.10, a['h']), L(166, 34, 34), 1, 8)
    ap.thermos(col, g, (.365, -.10, a['h']), L(46, 112, 76), 2, -12)
    ap.tea_tin(col, g, (-.20, -.12, a['h']))
    ap.tea_set(col, g, (.55, -.225, a['h']))


def curtain(col, f):
    """门洞上的白布小红花门帘，挂在外屋这边一根细竹竿上"""
    I, dr = W['innerDoor'], W['curtain']['drop']
    x, yc, w, z = PX - PT / 2 - .035, -I['z'], I['width'] + .10, I['height'] + .02
    bam = lib.wood('门帘竹竿', L(184, 152, 92), L(112, 82, 46), .8, .45, gloss=.15)
    bd.pole('门帘竿', (x, yc - w / 2 - .09, z), (x, yc + w / 2 + .09, z), .0095, col, f, bam)
    iron = lib.painted_rust('钉子', L(70, 58, 48), keep=.3, local=True)
    for s in (-1, 1):
        q = yc + s * (w / 2 + .05)
        t = np.linspace(0, 1, 30)
        P, F, U = tube(np.stack([x + .035 - .048 * np.sin(t * 2.2) - .0 * t, t * 0 + q, z + .012 - .028 * np.sin(t * 3.0) * (t > .3)], -1), .0022, 7)
        put('钉子钩', mesh('钉子钩', P, F), iron, col, f)
    n, k = 260, 90
    T, V = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, k), indexing='ij')
    amp = .010 + .014 * V
    fold = amp * np.sin(T * 62 + 1.7 * np.sin(T * 8) + .5 * np.sin(V * 2)) + .010 * V * np.sin(T * 9 + 1)
    loop = smooth(.05, .0, V)
    P = np.stack([x + fold * (1 - .7 * loop) - .010 * loop, yc + (T - .5) * w * (1 - .035 * V), z + .010 - V * (dr + .01) - .006 * np.sin(T * 5) * V], -1)
    put('门帘', mesh('门帘', P, grid_faces(n, k), np.stack([T * w * 1.35, -V * dr], -1)), indoor.curtain(), col, f)


def outer():
    col = collection('西北屋_外屋')
    f = sh.room_frame('西北屋', col, W, FL)
    shell(collection('西北屋_墙地'), f)
    big_kang(col, f)
    north_wall(col, f)
    O = W['outer']
    T = O['table']
    fu.round_table(col, sh.sub('圆桌', col, f, (T['x'], -T['z'], 0), 24), T['r'], T['h'])
    S = O['washstand']
    fu.washstand(col, sh.sub('脸盆架', col, f, (S['x'], -S['z'], 0), 225 + 0))
    s = O['sewing']
    fu.sewing(col, sh.sub('缝纫机', col, f, (PX - PT / 2 - .02, -s['z'], 0), -90), s['len'], s['depth'])
    curtain(col, f)
    b = ap.bulb(col, f, (PX - PT / 2) / 2, -D / 2, TOP, W['bulb']['drop'])
    return f


def build():
    f = outer()
    try:
        from rooms import west_inner
    except ImportError:
        return
    west_inner.build(f)
