"""整个院子怎么拆成网页用的低模：每个部分一个函数，名字和 whole_yard.py 的 PARTS 一样。"""
import re

import bpy
import numpy as np

from core.util import LAYOUT
from web import greens, lowpoly
from web.pieces import Pieces

H, K = LAYOUT['NORTH_HOUSE'], LAYOUT['KITCHEN']
Y, FL = -H['rect']['z1'], H['floor']
S, N, E, W = (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)                            # 朝南、北、东、西的墙，往右是哪边
UP = (0, 0, 1)


def C(*names):
    return [o for n in names if n in bpy.data.collections for o in bpy.data.collections[n].objects]


def base(o):
    return re.sub(r'[\d_\-]+$', '', o.name.split('.')[0])


def pick(L, *k):
    return [o for o in L if o.type == 'MESH' and (base(o) in k or o.name.split('.')[0] in k)]


def box(L, x0=-99, x1=99, y0=-99, y1=99, z0=-99, z1=99):
    """按中心点的位置挑"""
    out = []
    for o in L:
        c = np.mean([np.array(o.matrix_world) @ np.r_[np.array(b), 1] for b in o.bound_box], axis=0) if o.type == 'MESH' else o.matrix_world.translation
        if x0 < c[0] < x1 and y0 < c[1] < y1 and z0 < c[2] < z1:
            out.append(o)
    return out


def units(L, root=(), join=(), skip=(), split=()):
    """一件件东西：同一个架子（空物体）下面的算一件；散着的按名字归堆。join 里写哪些名字并成一件；split 里的架子就算套在别的架子底下，也单独算一件"""
    G = {}
    where = {n: '·'.join(j[:1]) for j in join for n in j}
    for o in L:
        if o.type != 'MESH' or base(o) in skip:
            continue
        top, p = None, o.parent
        while p is not None:
            if base(p) not in root:
                top = p
                if base(p) in split:
                    break
            p = p.parent
        b = base(o)
        key = where.get(b) or where.get(base(top) if top else '') or (top.name if top else b)
        G.setdefault(key, []).append(o)
    return G


def count(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) if len(o.data.polygons) < 3000 else len(o.data.polygons) * 2 for o in objs) if dg else 0


def auto(P, name, objs, k=1.0, **kw):
    """面数按零件多少、原来多细估一个"""
    n = count(objs)
    if 'tris' not in kw and not kw.get('low'):
        kw['tris'] = int(min(max((len(objs) * 34 + 4.2 * n ** .5) * k, 60), n))
    P.prop(name, objs, **kw)


def every(P, tag, G, k=1.0, opt={}):
    for key, objs in G.items():
        o = dict(opt.get(base_key(key), {}))
        kk = o.pop('k', 1.0) * k
        P.solid = o.pop('solid', P.solid0)
        auto(P, f'{tag}_{key}', objs, kk, **o)
    P.solid = P.solid0


def base_key(k):
    return re.sub(r'[\d_\-]+$', '', k.split('.')[0])


def low_wall(P, name, objs, x0, x1, y0, y1, h, hole=None, texel=.003, sides='SNEW', **k):
    """独立的矮墙：几个面各拍一张。hole：沿着长的方向 (a, b) 是个门口"""
    along = x1 - x0 > y1 - y0
    kw = dict(front=.05, back=.08, **k)
    for s in sides:
        if s in 'SN':
            o, u, w = ((x0, y0, 0), S, x1 - x0) if s == 'S' else ((x1, y1, 0), N, x1 - x0)
        else:
            o, u, w = ((x1, y0, 0), E, y1 - y0) if s == 'E' else ((x0, y1, 0), W, y1 - y0)
        hs = []
        if hole and (s in 'SN') == along:
            a, b = hole
            hs = [{'S': (a - x0, b - x0, 0, h), 'N': (x1 - b, x1 - a, 0, h), 'E': (a - y0, b - y0, 0, h), 'W': (y1 - b, y1 - a, 0, h)}[s]]
        P.panel(f'{name}{s}', objs, o, u, UP, w, h, texel, holes=hs, **kw)
    if hole:
        a, b = hole
        if along:
            P.panel(f'{name}口左', objs, (a, y0, 0), E, UP, y1 - y0, h, texel, **kw)
            P.panel(f'{name}口右', objs, (b, y1, 0), W, UP, y1 - y0, h, texel, **kw)
        else:
            P.panel(f'{name}口左', objs, (x1, a, 0), N, UP, x1 - x0, h, texel, **kw)
            P.panel(f'{name}口右', objs, (x0, b, 0), S, UP, x1 - x0, h, texel, **kw)


# ------------------------------------------------------------------ 北屋外面
def door(P, tag, col, frames, leafs=('左门轴', '右门轴')):
    D = C(col)
    P.prop(f'{tag}门框', pick(D, '门框', '门框上', '门槛'), 700, 768)
    for o in [o for o in D if o.type == 'EMPTY' and base(o) in leafs]:
        kids = [c for c in o.children if c.type == 'MESH']
        if not kids or abs(o.matrix_world.translation.x - frames) > 1.2:
            continue
        P.prop(f'{tag}{base(o)[0]}扇', [c for c in kids if not base(c).startswith('倒福')], 2000, 900, fine={'门环': 260})
        for c in kids:
            if base(c).startswith('倒福'):
                P.sheet(f'{tag}福{base(o)[0]}', c, 5, .30, .30)


def house(P):
    from buildings import north_house as nh
    X0, X1 = H['rect']['x0'], H['rect']['x1']
    top = H['height'] + H['parapet']
    ops = nh.openings()
    brick = [o for o in C('北屋_砖墙') if not base(o).startswith('墙心')]
    holes = lambda a, b: [(p[0] - a, p[1] - a, p[2], p[3]) for p in ops if a < p[0] < b]
    P.panel('南墙', brick, (-4.5, Y, 0), S, UP, X1 + 4.5, top, .0025, holes=holes(-4.5, X1), front=.06, back=.1)
    P.panel('南墙西', brick, (X0, Y, 0), S, UP, 3.0, top, .004, holes=holes(X0, -4.5), front=.06, back=.1)
    for i, (a, b) in enumerate(((X0, H['steps']['x0']), (H['steps']['x1'], X1))):
        P.panel(f'勒脚{i}', C('北屋_勒脚'), (a, Y - .02, 0), S, UP, b - a, H['plinth'] + .02, .003, front=.05, back=.1, cut='镂空')
    jamb = brick + pick(bpy.data.objects, '门洞侧', '门洞顶')
    jamb = [o for o in jamb if o.matrix_world.translation.y > 3]
    for i, (x0, x1, z0, z1, k) in enumerate(ops):
        d = .26 if k == 'door' else .12
        sides = [o for o in jamb if base(o) == '灰缝' or (x0 - .3 < o.matrix_world.translation.x < x1 + .3 and z0 - .2 < o.matrix_world.translation.z < z1 + .3)]
        kw = dict(front=.1, back=.06)
        P.panel(f'洞左{i}', sides, (x0, Y, z0), E, UP, d, z1 - z0, .003, **kw)
        P.panel(f'洞右{i}', sides, (x1, Y + d, z0), W, UP, d, z1 - z0, .003, **kw)
        P.panel(f'洞上{i}', sides, (x0, Y + d, z1), S, W, x1 - x0, d, .004, **kw)
        if k == 'window':
            P.panel(f'洞下{i}', sides, (x0, Y, z0), S, E, x1 - x0, d, .004, **kw)
    st = C('北屋_台阶')
    shell = pick(st, '台阶石灰')
    P.prop('台阶', [o for o in st if base(o) != '台阶心'], 7000, 2030, out=.02, dist=.06, low=lambda: lowpoly.reduce('台阶_低', shell, 7000))
    door(P, '西北屋', '西北屋_门', -3.75)
    door(P, '东北屋', '东北屋_门', 3.75)
    for o in C('西北屋_春联', '东北屋_春联'):
        if o.type == 'MESH':
            L = np.array([v.co for v in o.data.vertices])
            P.sheet(o.name, o, 6, np.ptp(L[:, 0]) + .02, np.ptp(L[:, 2]) + .03)
    for i, p in enumerate(q for q in ops if q[4] == 'window'):
        P.prop(f'窗{i}', [o for o in C('北屋_窗') if p[0] < o.location.x < p[1] and not o.name.startswith('玻璃')], 1300, 900)
        P.prop(f'窗台{i}', [o for o in pick(C('北屋_砖墙'), '窗台砖') if p[0] - .1 < o.matrix_world.translation.x < p[1] + .1], 600, 400, out=.01)
    q = C('天地神位')
    P.prop('神龛', pick(q, '神龛', '瓦脊', '檐板', '瓦'), 3500, 1024)
    P.prop('神位红纸', pick(q, '神位红纸'), 60, 400)
    P.prop('香炉', pick(q, '香炉', '香'), 700, 256)
    P.region = 'far'                                                                   # 侧面、后面、屋顶：远处才看得见
    g = C('北屋_山墙屋顶')
    gb = [o for o in g if base(o) in ('砖', '灰缝')]
    kw = dict(front=.06, back=.1)
    P.panel('东山墙', gb, (X1, Y, 0), E, UP, 5, top, .0055, **kw)
    P.panel('西山墙', gb, (X0, Y + 5, 0), W, UP, 5, top, .0055, **kw)
    P.panel('后墙', gb, (X1, Y + 5, 0), N, UP, 15, top, .008, **kw)
    P.prop('压顶', pick(g, '压顶'), 900, 1024, texel=.006)
    P.panel('屋面', pick(g, '屋面'), (X0 + .2, Y + .2, 3.46), S, E, 14.6, 4.6, .009, front=.3, back=.3)
    P.plain('女儿墙里', pick(g + C('北屋_砖墙'), '墙心'), (.36, .22, .16))
    P.region = 'yard'


def walls(P):
    P.solid = True
    for o in C('土墙'):
        a, b = lowpoly.bounds([o])
        ax = int(b[1] - a[1] > b[0] - a[0])
        n = max(round((b[ax] - a[ax]) / 5), 1)
        for i in range(n):
            lo, hi = a.copy() - .1, b.copy() + .1
            if i:
                lo[ax] = a[ax] + (b[ax] - a[ax]) * i / n
            if i < n - 1:
                hi[ax] = a[ax] + (b[ax] - a[ax]) * (i + 1) / n
            nm = f'{o.name}{i}'
            P.prop(nm, [o], None, None, out=.035, dist=.09, texel=.0037, most=1600, low=lambda: lowpoly.reduce(nm + '低', [o], int(2600 * (hi - lo)[ax] / 5), clip=(lo, hi), double=False))
    P.solid = False
    greens.cards(P, '墙头草', C('墙头草'), view='十字', nu=1, nv=2, size=224, through=.3, sway=.8)
    g = C('大门')
    P.prop('门轴铁', pick(g, '门轴铁'), 60, 200)
    P.solid = True
    for i, f in enumerate(o for o in g if base(o) == '门扇'):
        P.prop(f'大门扇{i}', [o for o in f.children if o.type == 'MESH'], 2600, 1024, fine={'门环': 260})


def south(P):
    q = C('影背墙')
    b = [o for o in q if o.type == 'MESH']
    x0, x1, y0, y1 = -3.45, -3.15, -7.8, -5.2
    kw = dict(front=.05, back=.1)
    P.solid = True
    P.panel('影背墙画', b, (x0, y1, .32), W, UP, 2.6, 1.99, .0016, **kw)
    P.solid = False
    P.panel('影背墙后', b, (x1, y0, .32), E, UP, 2.6, 1.99, .003, **kw)
    P.panel('影背墙南', b, (x0, y0, .32), S, UP, .3, 1.99, .003, **kw)
    P.panel('影背墙北', b, (x1, y1, .32), N, UP, .3, 1.99, .003, **kw)
    low_wall(P, '影背墙脚', b, x0 - .065, x1 + .055, y0 - .065, y1 + .065, .32)
    P.prop('影背墙檐', pick(b, '压顶', '压顶上', '脚面'), 1400, 900)
    t = C('茅厕')
    m = [o for o in t if base(o) in ('砖', '灰缝')]
    P.solid = True
    low_wall(P, '茅厕西', m, 5.1, 5.34, -8.6, -5.6, 1.26, hole=(-6.65, -5.95), sides='WE')
    low_wall(P, '茅厕北', m, 5.34, 7.1, -5.84, -5.6, 1.26, sides='S')
    low_wall(P, '茅厕北', m, 5.1, 7.1, -5.84, -5.6, 1.26, sides='N')
    P.solid = False
    P.prop('茅厕压顶', pick(t, '压顶'), 600, 700)
    P.prop('踏脚石', pick(t, '踏脚石', '坑'), 260, 384)
    z = C('猪圈')
    m = [o for o in z if base(o) in ('砖', '灰缝')]
    P.solid = True
    low_wall(P, '猪圈西', m, 5.1, 5.34, -5.6, -3.3, .94, hole=(-4.5, -3.8), sides='WE')
    low_wall(P, '猪圈北', m, 5.1, 7.1, -3.54, -3.3, .94, sides='NS')
    P.prop('栅门', pick(z, '栅条', '横木', '斜木', '铁丝'), 700, 700)
    P.solid = False
    P.prop('猪圈压顶', pick(z, '压顶') + [o for o in box(m, z0=.95)], 900, 640)
    P.prop('棚架', pick(z, '棚柱', '棚梁'), 420, 512)
    P.prop('石棉瓦', pick(z, '石棉瓦'), 1800, 1024, texel=.003)
    P.solid = True
    P.prop('石食槽', pick(z, '石食槽', '泔水'), 900, 512)
    P.solid = False
    mud = pick(z, '猪圈烂泥', '麦秸铺')
    P.panel('猪圈地', mud, (5.33, -5.62, .05), S, E, 1.8, 2.1, .0025, front=.3, back=.2, step=.07, shape=greens.relief(mud, (0, 0, 1)))


def ground(P):
    from ground import yard_ground
    G = C('地面')
    T = pick(G, '土粒')
    big = sorted(T, key=lambda o: -o.scale[0])[:2600]
    keep = {o.name for o in big}
    near = [o for o in G if o.name not in keep]
    h = lambda q: yard_ground.height(q[:, 0], q[:, 1])
    kw = dict(front=.3, back=.4, shape=h)
    P.panel('地', near, (-4.6, -8.7, 0), S, E, 11.8, 12.72, .0036, step=.16, **kw)
    P.panel('地西', near, (-7.2, -8.7, 0), S, E, 2.6, 5.8, .0036, step=.16, **kw)
    P.panel('空当地', near, (-7.2, 1.95, 0), S, E, 2.6, 2.07, .005, step=.16, **kw)
    P.region = 'far'                                                                   # 大门底下：院里的地要伸出去，盖住墙根那道坎
    P.panel('门口地', near, (-7.36, -8.0, 0), S, E, .17, 3.0, .0036, step=.08, **kw)
    P.region = 'yard'
    P.leaves('土粒', big, 8, 48, through=0, sway=0)


def trees(P):
    from trees import paulownia
    T = [bpy.data.collections[q['name']] for q in paulownia.LAYOUT['TREES'][:2]]
    A = [o for c in T for o in c.objects]
    for i, c in enumerate(T):
        k = pick(c.objects, '树干')
        P.solid = True
        P.prop(f'树干{i}', k, 0, 1600 if i == 0 else 1200, out=.05, dist=.13, low=lambda: lowpoly.tube('树干_低', k[0], 32, 44), keep_uv=True)
        P.solid = False
        P.prop(f'枝{i}', pick(c.objects, '枝干'), 5000, 900, out=.02, dist=.05)
    greens.cards(P, '泡桐叶', pick(A, '叶'), nu=2, nv=3, size=256, sway=1)
    greens.cards(P, '落叶', pick(A, '落叶'), nu=4, nv=5, size=256, through=.2, sway=0)
    P.leaves('蒴果', pick(A, '蒴果'), 14, 48, through=0, sway=.6)


def vat(P):
    q = C('大水缸')
    P.solid = True
    P.prop('水缸', pick(q, '水缸'), 9000, 1024, out=.006, dist=.03)
    P.solid = False
    P.prop('缸水', pick(q, '水'), 60, 64)
    for n in ('缸盖半块', '靠着的半块'):
        P.prop(n, bpy.data.objects[n].children, 700, 768)


def pomegranate(P):
    q = C('石榴树')
    P.solid = True
    P.prop('石榴枝干', pick(q, '石榴枝干', '果柄'), 4500, 1024, out=.008, dist=.03)
    P.solid = False
    greens.cards(P, '石榴叶', pick(q, '石榴叶'), [pick(q, '石榴梢')], view='叶十字', nu=1, nv=2, size=256, sway=.8)
    P.leaves('石榴', pick(q, '石榴'), 380, 256, through=0, sway=.5)
    P.leaves('石榴籽', pick(q, '石榴籽'), 8, 32, through=.3, sway=.5)


def jujube(P):
    q = C('枣树')
    P.solid = True
    P.prop('枣树枝干', pick(q, '枣树枝干'), 8000, 1500, out=.012, dist=.04)
    P.solid = False
    greens.cards(P, '枣叶', pick(q, '枣叶'), [pick(q, '枣吊')], view='面', nu=1, nv=3, size=224, sway=1)
    P.leaves('枣', pick(q, '枣'), 44, 96, through=0, sway=.8)
    P.prop('竹竿', pick(q, '竹竿'), 700, 512, loose=True)
    s = C('秋千')
    P.prop('绳圈', pick(s, '绳圈'), 1600, 384, remesh=.0028, out=.006, dist=.02)
    P.prop('秋千绳', [o for o in s if o.type == 'MESH' and base(o) in ('秋千绳', '兜绳', '绳结')], 7000, 800, remesh=.0028, out=.006, dist=.02)      # 三股拧的先融成一根，不然减面会断成一截截
    P.prop('秋千板', pick(s, '秋千板'), 700, 512)


def well(P):
    q = C('压水井')
    P.solid = True
    P.prop('井台', pick(q, '砖', '灰缝', '井台面'), 2600, 1200, out=.015, dist=.05)
    P.prop('泵身', pick(q, '泵身', '螺栓', '螺杆', '出水嘴', '嘴里', '杆架'), 2600, 900)
    P.solid = False
    P.prop('压杆', pick(q, '杆销', '压杆', '握把', '活塞杆'), 500, 400)
    P.prop('铁桶', pick(q, '铁桶', '桶耳', '桶梁'), 1800, 640)
    P.prop('桶里的水', pick(q, '桶里的水'), 40, 64)
    P.prop('葫芦瓢', pick(q, '葫芦瓢'), 500, 256)


def garden(P):
    q = C('菜地')
    P.solid = True
    P.prop('竹架', pick(q, '竹竿', '绑绳'), 2600, 1024)
    P.solid = False
    P.prop('藤', pick(q, '丝瓜藤', '豆角藤'), 7000, 640, out=.004, dist=.012)
    P.prop('卷须', pick(q, '卷须'), 1800, 160, out=.003, dist=.01)
    greens.cards(P, '丝瓜叶', pick(q, '丝瓜叶'), nu=3, nv=3, size=256, sway=.6)
    greens.cards(P, '豆角叶', pick(q, '豆角叶'), nu=2, nv=2, size=192, sway=.6)
    greens.cards(P, '丝瓜花', pick(q, '丝瓜花'), nu=2, nv=2, size=128, sway=.6)
    greens.cards(P, '豆角花', pick(q, '豆角花'), nu=1, nv=1, size=96, sway=.6)
    P.prop('丝瓜', pick(q, '丝瓜', '瓜柄'), 17 * 130, 900, out=.006, dist=.02)
    P.leaves('豆角', pick(q, '豆角'), 30, 96, through=.1, sway=.5)


def backyard(P):
    P.solid = True
    P.prop('青石板', C('青石板'), 1600, 1024, out=.02, dist=.05)
    P.solid = False
    q = C('洋姜')
    P.leaves('洋姜杆', pick(q, '洋姜杆'), 90, 128, through=0, sway=.5)
    P.leaves('洋姜叶', pick(q, '洋姜叶'), 460, 400, through=.42, sway=.7)
    greens.cards(P, '洋姜花', pick(q, '洋姜花'), [pick(q, '洋姜花盘')], nu=2, nv=2, size=160, through=.35, sway=.7)
    q = C('指甲桃')
    greens.cards(P, '指甲桃花', pick(q, '指甲桃花'), nu=2, nv=2, size=128, through=.4, sway=.4)
    P.prop('指甲桃茎', pick(q, '指甲桃茎', '指甲桃苞'), 1600, 384, out=.004, dist=.012)
    P.prop('指甲桃叶', pick(q, '指甲桃叶'), 7000, 900, out=.003, dist=.01)


def outside(P):
    q = C('院外')
    P.region = 'far'
    g = pick(q, '大地')
    P.panel('野地', g, (-40, -40, 0), S, E, 80, 80, .05, front=2, back=2, step=1.6, shape=greens.relief(g, (0, 0, 1), up=3),
            ticks=[[40 + s * (a + d) for s in (-1, 1) for d in (0, .15)] for a in (7.2, 8.65)])               # 院墙一圈的地在 15 厘米里抬平，网格要跟上
    P.panel('野地远', g, (-400, -400, -.6), S, E, 800, 800, .8, front=3, back=3, step=100)
    P.prop('远处人家', pick(q, '远处的房', '远处房顶', '远处的窗', '远处院墙'), 1400, 1024, texel=.05, out=.05, dist=.2)
    greens.cards(P, '杨树', pick(q, '杨树叶'), [pick(q, '杨树干')], view='十字', nu=1, nv=1, size=1000, through=.3, sway=0, flat_=True, crop=.9995)
    w = [o for o in pick(q, '野草')]
    greens.cards(P, '野草', w, view='十字', nu=1, nv=2, size=160, through=.3, sway=.6)
    P.region = 'yard'


def cars(P):
    q = [o for o in C('三马车') if o.type == 'MESH']
    P.solid0 = True
    straw = pick(q, '车里麦秸')
    a, b = lowpoly.bounds(straw)
    P.panel('车里麦秸', straw, (a[0], a[1], a[2]), S, E, b[0] - a[0], b[1] - a[1], .002, front=b[2] - a[2] + .02, back=.02, step=.05, shape=greens.relief(straw, (0, 0, 1), miss=.006), cut='镂空')
    G = units([o for o in q if o not in straw], root=('三马车',), join=[
        ('车厢', '栏板', '栏板上沿', '栏板下沿', '栏板立边', '合页', '合页轴', '搭扣', '后栏板', '后栏上沿', '高挡板', '挡板框', '车厢底'),
        ('底盘', '大梁', '弓子板', '弓子吊', '骑马螺丝', '横梁', '后桥', '牙包', '传动轴', '拉杆', '挡泥皮', '踏脚梁'),
        ('机器', '机体', '水箱', '缸头', '缸头筋', '飞轮', '三角带', '皮带轮', '散热器框', '散热器边', '散热片', '散热器底', '水管', '排气管', '消音器', '油管', '座箱', '座腿'),
        ('车头', '前叉', '前叉筒', '减震弹簧', '前轴头', '前轴', '三角台', '前挡泥瓦', '前脸', '前脸卷边', '仪表台', '大灯', '转向灯', '车把', '把立', '把套', '闸把', '闸线', '镜杆', '后视镜'),
        ('踏板', '花纹钢板', '脚踏边', '踏板杆', '踏板')])
    every(P, '三马车', G, opt={'车厢': dict(tris=4200, most=1500, size=1500), '车头': dict(tris=5000, size=1200), '机器': dict(tris=3600, size=900), '底盘': dict(tris=1800, size=640), '车轮': dict(tris=1500, size=640), '踏板': dict(tris=500, size=512)})
    q = [o for o in C('二八自行车') if o.type == 'MESH']
    wheel = [o for o in q if base(o) in ('外胎', '钢圈', '花鼓', '辐条', '车轴', '轴螺母')]
    P.solid0 = P.solid = True
    P.prop('自行车轮', wheel, 5200, 900, out=.004, dist=.015)
    P.prop('自行车架', [o for o in q if o not in wheel], 6500, 1200, out=.004, dist=.015)
    P.solid0 = P.solid = False


# ------------------------------------------------------------------ 厨房
def kitchen(P):
    q = C('厨房')
    R = K['rect']
    x0, x1, y0, y1 = R['x0'], R['x1'], -R['z1'], -R['z0']
    top = K['height'] - .12
    low = box(q, z1=2.2)
    b = [o for o in low if base(o) in ('砖', '灰缝', '东墙泥皮', '南墙泥皮', '北墙泥皮', '木过梁')]
    d, w = K['door'], K['windows'][0]
    dh = (-d['z'] - d['width'] / 2 - y0, -d['z'] + d['width'] / 2 - y0, 0, K['floor'] + d['height'])
    z0 = K['floor'] + w['sill']
    wh = (-w['z'] - w['width'] / 2 - y0, -w['z'] + w['width'] / 2 - y0, z0, z0 + w['height'])
    kw = dict(front=.05, back=.1)
    P.panel('厨房东', b, (x1, y0, 0), E, UP, y1 - y0, top, .0027, holes=[dh, wh], **kw)
    P.panel('厨房南', b, (x0, y0, 0), S, UP, x1 - x0, top, .003, **kw)
    P.panel('厨房北', b, (x1, y1, 0), N, UP, x1 - x0, top, .004, **kw)
    P.region = 'far'
    P.panel('厨房西', b, (x0, y1, 0), W, UP, y1 - y0, top, .006, **kw)
    P.region = 'yard'
    jamb = b + pick(q, '门洞侧', '门洞顶')
    for i, (a, c, e, f) in enumerate((dh, wh)):
        dd = .26 if i == 0 else .06
        a, c = a + y0, c + y0
        kk = dict(front=.08, back=.06)
        P.panel(f'厨洞左{i}', jamb, (x1, a, e), N, UP, dd, f - e, .003, **kk)
        P.panel(f'厨洞右{i}', jamb, (x1 - dd, c, e), S, UP, dd, f - e, .003, **kk)
        P.panel(f'厨洞上{i}', jamb, (x1 - dd, a, f), E, S, c - a, dd, .004, **kk)
    P.prop('厨房顶板', pick(q, '水泥顶板'), 1400, 1300, texel=.004, out=.02, dist=.05)
    ch = box(q, -7.6, -6.6, 1.0, 2.0, 2.2)
    P.prop('烟囱', [o for o in ch if base(o) in ('砖', '灰缝', '烟道', '烟囱根')], 5000, 900, out=.02, dist=.05)
    P.prop('顶上的砖', [o for o in box(q, z0=2.28) if base(o) == '砖' and o not in ch], 200, 256)
    P.prop('厨房窗', pick(q, '窗框', '窗棂'), 420, 400)
    greens.gauze(P, '塑料布', pick(q, '塑料布'), E, UP, texel=.002, step=.05)
    P.prop('厨房门框', pick(q, '门框', '门框上', '门槛'), 420, 640)
    P.prop('门口水泥台阶', pick(q, '门口水泥台阶'), 260, 400)
    P.prop('筛子', pick(q, '圆筛子', '筛子绳'), 4200, 900)
    P.prop('辣椒', pick(q, '辣椒', '辣椒把', '辣椒绳'), 3000, 640, out=.005, dist=.02)
    P.prop('扫帚', pick(q, '扫帚'), 2200, 640, out=.008, dist=.03)
    P.solid = True
    P.prop('黑釉坛', pick(q, '小黑釉坛子', '扣着的碗'), 1500, 512)
    P.prop('大瓦缸', pick(q, '大瓦缸', '缸盖布', '缸口绳'), 2600, 900)
    P.prop('劈柴', pick(q, '劈柴', '树枝'), 3600, 1024, out=.01, dist=.04)
    P.prop('梯子', pick(q, '梯梁', '梯蹬'), 420, 512)
    P.prop('玉米筐', pick(q, '荆条筐', '玉米棒子', '苞叶'), 7000, 1024, out=.01, dist=.04)
    P.prop('玉米秸', pick(q, '玉米秸', '秸叶'), 7000, 1024, out=.008, dist=.03)
    P.solid = False


def hearth(P):
    P.region = 'kitchen'
    q = [o for o in C('厨房里头') if o.type == 'MESH']
    x0, x1, y0, y1, z0, z1 = -7.26, -4.74, -2.76, 1.76, K['floor'], 2.17
    kw = dict(front=.05, back=.2)
    d, w = K['door'], K['windows'][0]
    dh = (-d['z'] - d['width'] / 2, -d['z'] + d['width'] / 2, 0, d['height'])
    wh = (-w['z'] - w['width'] / 2, -w['z'] + w['width'] / 2, w['sill'], w['sill'] + w['height'])
    b = lambda n: pick(q, '厨房' + n, '砖', '灰缝')
    P.panel('厨里北', b('n'), (x0, y1, z0), S, UP, x1 - x0, z1 - z0, .0032, **kw)
    P.panel('厨里南', b('s'), (x1, y0, z0), N, UP, x1 - x0, z1 - z0, .0032, **kw)
    P.panel('厨里西', b('w'), (x0, y0, z0), E, UP, y1 - y0, z1 - z0, .0032, **kw)
    P.panel('厨里东', b('e'), (x1, y1, z0), W, UP, y1 - y0, z1 - z0, .0032, holes=[(y1 - h[1], y1 - h[0], h[2], h[3]) for h in (dh, wh)], **kw)
    P.panel('厨里地', pick(q, '厨房土地', '灶前的灰'), (x0, y0, z0 + .005), S, E, x1 - x0, y1 - y0, .0032, front=.1, back=.2)
    P.panel('厨里顶', pick(q, '厨房顶'), (x0, y1, z1), S, W, x1 - x0, y1 - y0, .006, front=.03, back=.2)
    P.prop('檩条', pick(q, '檩条'), 420, 700)
    P.prop('厨里窗洞', pick(q, '洞侧', '洞顶', '窗台'), 160, 400)
    P.solid = True
    P.prop('灶台', pick(q, '灶面'), 2600, 1100, out=.012, dist=.04)
    for n, u, v in (('灶台正面', E, UP), ('灶台南面', S, UP)):                            # 正对着拍：灶口、灰口是整齐的洞，裂缝不破
        o = pick(q, n)
        a, b = lowpoly.bounds(o)
        g = greens.relief(o, np.cross(u, v), miss=None)
        at = (b[0], a[1], a[2]) if u is E else (a[0], a[1], a[2])
        P.panel(n, o, at, u, v, b[1] - a[1] if u is E else b[0] - a[0], b[2] - a[2], .0014, front=.04, back=.12, step=.03, shape=g, cut='镂空')
    a, b = lowpoly.bounds(pick(q, '灶台正面', '灶台南面'))                                # 两面拼起来的转角后头垫一根圆角泥柱，不露缝
    v = np.array([[b[0] - .024 + .02 * np.cos(i / 10 * 6.2832), a[1] + .024 + .02 * np.sin(i / 10 * 6.2832), z] for z in (a[2], b[2] - .01) for i in range(10)])
    me = bpy.data.meshes.new('灶台角')
    me.from_pydata(v.tolist(), [], [(i, (i + 1) % 10, 10 + (i + 1) % 10, 10 + i) for i in range(10)])
    P.plain('灶台角', [bpy.data.objects.new('灶台角', me)], (.30, .22, .15), .95)
    P.prop('灶膛', pick(q, '灶膛'), 600, 512)
    P.solid = False
    P.prop('铁锅', pick(q, '大铁锅', '锅里的水'), 1800, 768)
    P.prop('炭', pick(q, '炭'), 2000, 512, out=.004, dist=.02, kind='亮')
    P.prop('灶里的柴', pick(q, '灶里的柴'), 500, 384, out=.004, dist=.02)
    P.prop('屋里烟囱', pick(q, '屋里烟囱'), 700, 640)
    done = ('厨房n', '厨房s', '厨房w', '厨房e', '砖', '灰缝', '厨房土地', '灶前的灰', '厨房顶', '檩条', '洞侧', '洞顶', '窗台', '灶台正面', '灶台南面', '灶面', '灶膛', '大铁锅', '锅里的水', '炭', '灶里的柴', '屋里烟囱', '火苗', '灯泡', '灯丝', '笊篱头')
    pots = [o for o in q if base(o) in ('锅耳', '盖口布', '扎口绳', '碗边', '粗瓷碗', '盆底', '洋瓷盆')]
    G = units([o for o in q if o not in pots], root=('厨房里头', '北墙挂的'), skip=done, join=[('铝锅', '铝锅盖', '锅盖钮'), ('柴', '地上的柴', '树枝'), ('挂筛', '圆筛子', '筛子绳'), ('辣椒串', '辣椒', '辣椒把', '辣椒绳'), ('电灯', '花线', '挂线盒', '灯头', '灯泡铜头', '灯丝架'), ('筐', '荆条筐', '玉米棒子', '苞叶'), ('架子', '木架子'), ('笊篱', '笊篱圈', '笊篱把', '笊篱钉')])
    greens.gauze(P, '笊篱网', pick(q, '笊篱头'), S, UP, texel=.0007, step=.02)
    P.solid0 = False
    s = dict(solid=True)
    every(P, '厨', G, opt={'筐': dict(tris=6000, size=900, **s), '蜂窝煤': dict(tris=3600, size=900, **s), '架子': s, '风箱': dict(tris=2600, size=900, **s), '咸菜缸': dict(tris=1500, **s), '面粉袋': dict(tris=1500, **s), '小板凳': s, '辣椒串': dict(tris=2400, size=512), '柴': dict(tris=1400), '挂筛': dict(tris=4200, size=900), '笊篱': dict(tris=460, size=320, out=.004, dist=.015)})
    near = lambda x, y: [o for o in pots if np.hypot(*(np.mean([np.array(o.matrix_world) @ np.r_[np.array(c), 1] for c in o.bound_box], 0)[:2] - (x, y))) < .3]
    P.prop('锅耳', [o for o in pots if base(o) == '锅耳'], 300, 200)
    P.prop('洋瓷盆', pick(q, '洋瓷盆', '盆底'), 1400, 512)
    P.prop('粗瓷碗', pick(q, '粗瓷碗', '碗边'), 800, 300)
    P.prop('盖口布', pick(q, '盖口布', '扎口绳'), 1400, 400)
    P.region = 'yard'


# ------------------------------------------------------------------ 北屋里头
def room(P, tag, objs, x0, x1, holes, texel=.0032, floor=None):
    """四面墙、地、顶。holes：{'S': [...], 'E':…}，横着按世界坐标给"""
    y0, y1, z0, z1 = 4.24, 8.76, FL, FL + 2.9
    kw = dict(front=.06, back=.12)
    h = lambda s, f: [(*sorted((f(a), f(b))), c - z0, d - z0) for a, b, c, d in holes.get(s, [])]
    P.panel(f'{tag}北', objs, (x0, y1 - .014, z0), S, UP, x1 - x0, z1 - z0, texel, holes=h('N', lambda v: v - x0), **kw)
    P.panel(f'{tag}南', objs, (x1, y0 + .014, z0), N, UP, x1 - x0, z1 - z0, texel, holes=h('S', lambda v: x1 - v), **kw)
    P.panel(f'{tag}西', objs, (x0 + .014, y0, z0), E, UP, y1 - y0, z1 - z0, texel, holes=h('W', lambda v: v - y0), **kw)
    P.panel(f'{tag}东', objs, (x1 - .014, y1, z0), W, UP, y1 - y0, z1 - z0, texel, holes=h('E', lambda v: y1 - v), **kw)
    P.panel(f'{tag}顶', objs, (x0, y1, z1 - .014), S, W, x1 - x0, y1 - y0, .007, front=.05, back=.1)
    P.panel(f'{tag}地', floor, (x0, y0, z0), S, E, x1 - x0, y1 - y0, .0034, front=.1, back=.2)


def bulb(P, tag, q):
    P.prop(f'{tag}电灯', pick(q, '花线', '挂线盒', '灯头', '灯泡铜头', '灯丝架', '明线', '瓷夹板'), 900, 200)


def west(P):
    P.region = 'west'
    q = [o for o in C('西北屋_墙地') if o.type == 'MESH']
    ops = [(x['x'] - x['width'] / 2, x['x'] + x['width'] / 2, FL + x.get('sill', 0), FL + x.get('sill', 0) + x['height']) for r in H['rooms'][:1] for x in [r['door']] + r['windows']]
    fl = pick(q, '地砖', '砖缝土')
    wl = [o for o in q if base(o) not in ('地砖', '砖缝土', '洞侧', '洞顶', '窗台')]
    dr = [(5.81, 6.61, FL, 2.35)]
    room(P, '外屋', wl, -7.26, -1.62, {'S': [o for o in ops if o[1] < -1.6], 'E': dr}, floor=fl)
    room(P, '里屋', wl, -1.38, 1.38, {'S': [o for o in ops if o[0] > -1.4], 'W': dr}, floor=fl)
    P.panel('里屋门洞左', wl + fl, (-1.38, 5.81, FL), N, UP, .24, 1.9, .004, front=.1, back=.06)
    P.panel('里屋门洞右', wl + fl, (-1.62, 6.61, FL), S, UP, .24, 1.9, .004, front=.1, back=.06)
    P.panel('里屋门洞地', fl, (-1.62, 5.81, FL), S, E, .24, .8, .004, front=.1, back=.2)
    P.prop('屋窗洞', pick(q, '洞侧', '洞顶', '窗台'), 400, 512)
    q = [o for o in C('西北屋_外屋') if o.type == 'MESH']
    for n, k, t in (('蚊帐顶', ((1, 0, 0), (0, 1, 0)), 1), ('蚊帐西', ((0, 1, 0), (0, 0, 1)), 1), ('荷叶边', ((0, 1, 0), (0, 0, 1)), 1)):
        greens.gauze(P, n, pick(q, n), *k, texel=.005, step=.25)
    for i, o in enumerate(pick(q, '蚊帐帘')):
        greens.gauze(P, f'蚊帐帘{i}', [o], (0, 1, 0), (0, 0, 1), texel=.004, step=.035)
    P.solid0 = False
    s = dict(solid=True)
    G = units(q, root=('西北屋',), skip=('蚊帐顶', '蚊帐西', '荷叶边', '蚊帐帘', '灯泡', '灯丝', '花线', '挂线盒', '灯头', '灯泡铜头', '灯丝架', '表针', '表蒙子', '针轴', '表盘', '钟圈'), split=('座钟', '暖水壶', '茶盘'), join=[
        ('炕', '炕板', '炕横木', '炕里头', '炕沿'), ('被垛', '棉花被'), ('蚊帐架', '蚊帐竿', '蚊帐横竿', '蚊帐绑带', '铜钩', '滚边'), ('茶叶筒', '茶叶筒盖'), ('门帘', '门帘竿', '钉子钩')])
    every(P, '外', G, opt={'炕': dict(tris=1600, size=1200, solid=True), '炕席': dict(tris=60, size=900), '被垛': dict(tris=2600, size=1024), '枕头': dict(tris=900, size=512), '条几': dict(tris=1500, size=1024, **s), '柜桌': dict(size=1024, **s),
                               '椅子': s, '电视': dict(tris=3400, size=900), '圆桌': dict(tris=1500, size=1024, **s), '脸盆架': dict(tris=4000, size=900, **s), '缝纫机': dict(tris=7000, size=1400, **s), '座钟': dict(tris=1600, size=768), '茶盘': dict(tris=3400, size=640), '暖水壶': dict(tris=2400, size=640), '门帘': dict(tris=1600, size=900)})
    for o in pick(q, '表针'):                                                        # 座钟的针单拿出来，网页里走现在的时间
        P.prop('表针时' if o.name == '表针' else '表针分', [o], 40, 32, loose=True)
    P.prop('表针轴', pick(q, '针轴'), 60, 32, loose=True)
    m = np.array(pick(q, '表盘')[0].matrix_world)                                      # 钟面正对着拍一张清楚的：有自己的光照格子，哪一档时间都看得清几点
    u, v = m[:3, 0] / np.linalg.norm(m[:3, 0]), m[:3, 2] / np.linalg.norm(m[:3, 2])
    P.panel('座钟脸', pick(q, '表盘'), m[:3, 3] - (u + v) * .0745, u, v, .149, .149, .149 / 640, step=.0093, disc=(m[:3, 3], .0738), front=.004, back=.004, ao=.002)
    P.prop('座钟圈', pick(q, '钟圈'), 1500, 256, out=.003, dist=.01, ao=.004)
    bulb(P, '外屋', q)
    q = [o for o in C('西北屋_里屋') if o.type == 'MESH']
    G = units(q, root=('西北屋', '西北屋里屋'), skip=('灯泡', '灯丝', '花线', '挂线盒', '灯头', '灯泡铜头', '灯丝架', '明线', '瓷夹板', '推拉玻璃', '挂历', '挂历夹条', '挂历钉', '挂绳'), join=[('里炕', '炕脸', '炕沿'), ('被垛', '棉花被', '枕头'), ('拉线', '木台', '拉线开关'), ('灯绳', '灯绳坠'), ('蜡滩',)])
    every(P, '里', G, opt={'里炕': dict(tris=300, size=768, solid=True), '里屋炕席': dict(tris=60, size=768), '被垛': dict(tris=3000, size=1024), '挂历': dict(tris=260, size=900, texel=.0009), '里屋水缸': dict(tris=2400, size=768, **s), '蜡机': dict(tris=4000, size=1024, **s), '煤球炉': dict(tris=2600, size=768, **s),
                               '大衣柜': dict(tris=1400, size=1200, **s), '碗柜': dict(tris=7000, size=1200, **s), '蜡壶': dict(tris=700, size=256)})
    bulb(P, '里屋', q)
    k = pick(q, '挂历', '挂历夹条', '挂历钉', '挂绳')
    for i, p in enumerate(LAYOUT['WEST_ROOM']['posters']):                              # 挂历：正对着拍一张，微微翘着
        y, z, w, h = -(LAYOUT['WEST_ROOM']['origin']['z'] + p['z']), FL + p['y'], p['w'] + .06, p['h'] + .16
        P.panel(f'挂历{i}', k, (-1.38, y - w / 2, z - h / 2 + .02), E, UP, w, h, .0009, front=.08, back=.02, cut='镂空', off=.022)
    P.region = 'yard'


def east(P):
    P.region = 'east'
    q = [o for o in C('东北屋') if o.type == 'MESH']
    ops = [(x['x'] - x['width'] / 2, x['x'] + x['width'] / 2, FL + x.get('sill', 0), FL + x.get('sill', 0) + x['height']) for r in H['rooms'][1:] for x in [r['door']] + r['windows']]
    fl = pick(q, '地砖', '砖缝土')
    wl = pick(q, '东屋北墙', '东屋西墙', '东屋东墙', '东屋南墙', '东屋顶棚', '墙裙')
    room(P, '东屋', wl, 1.62, 7.26, {'S': ops}, floor=fl)
    P.prop('东窗洞', pick(q, '洞侧', '洞顶', '窗台'), 200, 400)
    done = ('地砖', '砖缝土', '东屋北墙', '东屋西墙', '东屋东墙', '东屋南墙', '东屋顶棚', '墙裙', '洞侧', '洞顶', '窗台', '蛛网', '粮食粒', '灯泡', '灯丝', '花线', '挂线盒', '灯头', '灯泡铜头', '灯丝架', '粮食底', '粮食面', '瓢里粮食')
    s = dict(solid=True)
    for i, o in enumerate(pick(q, '粮食粒')):                                          # 粮食：正上方拍一张，按起伏铺一层
        a, b = lowpoly.bounds([o])
        L = [o] + pick(q, '粮食底')
        P.panel(f'粮食{i}', L, (a[0], a[1], 1.28), S, E, b[0] - a[0], b[1] - a[1], .0014, front=.2, back=.2, step=.04, shape=greens.relief(L, (0, 0, 1), miss=-.03), cut='镂空')
    P.prop('粮食面', pick(q, '粮食面'), 200, 300)
    G = units(q, root=('东北屋', '壁虎北', '壁虎东', '壁虎南'), skip=done, join=[('床', '床腿', '床腿顶', '床头横', '床头棂', '床帮', '床板'), ('铺盖', '褥子', '粗布床单', '棉花被', '枕头')])
    P.solid0 = False
    every(P, '东', G, opt={'粮缸': dict(tris=1500, size=768, **s), '床': dict(tris=1800, size=900, **s), '铺盖': dict(tris=3600, size=1200, out=.004, dist=.03), '棉花': dict(tris=2600, size=700, out=.02, dist=.08), '麻袋': dict(tris=1200, size=512), '壁虎': dict(tris=700, size=128, out=.003, dist=.01), '盖': dict(size=512), '瓢': dict(tris=600, size=256)})
    for i, o in enumerate(pick(q, '蛛网')):
        X = np.array([o.matrix_world @ v.co for v in o.data.vertices])
        n = np.linalg.svd(X - X.mean(0), full_matrices=False)[2][2]
        c = np.array([4.4, 6.5, 1.8]) - X.mean(0)
        n = n * np.sign(n @ c)
        u = np.cross([0, 0, 1], n)
        u = u / np.linalg.norm(u) if np.linalg.norm(u) > .1 else np.array([1., 0, 0])
        greens.gauze(P, f'蛛网{i}', [o], u, np.cross(n, u), texel=.0016, step=2)
    bulb(P, '东屋', q)
    P.region = 'yard'


# ------------------------------------------------------------------ 人和动物
HAIR = {'father': (.018, .014, .012), 'mother': (.016, .012, .011), 'girl': (.020, .014, .011), 'boy': (.018, .013, .011)}


def tree_of(o):
    p = o
    while p.parent is not None:
        p = p.parent
    return p


def kin(root):
    out, st = [], [root]
    while st:
        o = st.pop()
        st += list(o.children)
        out.append(o)
    return out


def family(P):
    roots = {o.name: o for o in C('一家人') if o.type == 'EMPTY' and o.parent is None}
    print('  人', list(roots), flush=True)
    for n, r in roots.items():
        P.region = 'kitchen' if n == 'girl' else 'yard'
        L = kin(r)
        M = [o for o in L if o.type == 'MESH']
        stool = [o for o in M if base(o) in ('凳面', '凳腿', '凳枨', '凳长枨')]
        wash = [o for o in M if base(o) in ('大铝盆', '盆耳')]
        water = [o for o in M if base(o) in ('洗衣水', '肥皂沫', '肥皂泡', '水里的衣服')]
        rest = [o for o in M if base(o) in ('搓衣板', '搓着的衣服', '脏衣服', '肥皂', '手里的柴')]
        body = [o for o in M if base(o) in ('身体', '眼珠')]
        knob = [o for o in M if base(o) in ('扣子', '扣子线')]
        cloth = [o for o in M if o not in stool + wash + water + rest + body + knob]
        P.solid = True
        P.prop(f'{n}衣', cloth, 6000 if n in ('father', 'mother', 'girl') else 4200, 1400 if n in ('father', 'mother') else 1024, out=.006, dist=.02, ao=.02, thin=True, after=greens.unbury)
        P.solid = False
        if knob:                                                                       # 扣子跟衣服一起减面会成小黑三角
            P.prop(f'{n}扣', knob, 90 * sum(base(o) == '扣子' for o in knob), 256, out=.002, dist=.006, ao=.002)
        cu = [o for o in L if o.type == 'CURVES']
        col = HAIR[re.sub(r'\d', '', n)]
        brow = [o for o in cu if base(o) == '眉毛']
        P.prop(f'{n}身', body, 5200, 1400 if n in ('father', 'mother') else 1024, out=.004, dist=.015, after=greens.tuck(cloth, greens.ink(greens.strands(brow)[0], col)) if not P.has(f'{n}身') else None)
        if stool:
            P.prop(f'{n}凳', stool, 260, 384)
        if wash:
            P.solid = True
            P.prop('洗衣盆', wash, 5000, 768)
            P.solid = False
            a, b = lowpoly.bounds(water)
            pa, pb = lowpoly.bounds(wash)
            P.panel('盆里水', water, (a[0], a[1], a[2]), S, E, b[0] - a[0], b[1] - a[1], .0009, front=b[2] - a[2] + .02, back=.02, step=.018, shape=greens.relief(water, (0, 0, 1), miss=(b[2] - a[2]) * .6), cut='镂空',
                    disc=([(pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2, a[2]], .282))           # 比盆里口小一圈，不从盆帮戳出来
        for i, o in enumerate(rest):
            P.prop(f'{n}_{base(o)}{i}', [o], 900, 512, out=.008, dist=.03)
        c = np.mean([np.array(o.matrix_world @ v.co) for o in pick(M, '眼珠') for v in o.data.vertices], 0)
        head = [o for o in cu if base(o) in ('头发', '刘海', '拢发', '马尾')]
        up = np.array(r.matrix_world.to_3x3() @ __import__('mathutils').Vector((0, 1, 0)))        # 后脑勺方向
        ctr = c + up * .075 + [0, 0, .01]
        short = n not in ('mother', 'girl')
        thick = [o for o in head if base(o) != '刘海'] if not short else head
        greens.cap(P, f'{n}发壳', thick, col, [o for o in body if base(o) == '身体'], ctr, 2600 if short else 3600, 1024 if n in ('father', 'mother', 'girl') else 768)
        greens.hair(P, f'{n}发', thick, col, 900 if short else 600, .0035 if short else .004, 3 if short else 7, center=ctr, dens=7 if short else 9, tip=.6, gap=.45)
        if not short:
            front = greens.strands([o for o in head if base(o) == '刘海'])
            greens.hair(P, f'{n}刘海', None, col, min(sum(map(len, front)) // 9, 900), .0035, 7, center=ctr, dens=3, tip=.7, seed=4, L=front, gap=.25)
        for k, kk, w in (('睫毛', 90, .0007), ('红头绳', 9, .004), ('红头绳结', 9, .004), ('头绳', 9, .004)):
            h = [o for o in cu if base(o) == k]
            if h:
                greens.hair(P, f'{n}{k}', h, (.35, .02, .02) if '绳' in k else col, kk, w, 2 if k == '睫毛' else 7, center=ctr, dens=5)
    P.region = 'yard'


def animals(P):
    q = C('大黄')
    m = [o for o in q if o.type == 'MESH']
    P.solid = True
    skin = [o for o in m if base(o) == '大黄身子']
    wool = [o for o in q if o.type == 'CURVES' and base(o) == '大黄的毛']
    if not P.has('大黄'):                                                              # 身子按毛的厚度鼓起来，真毛一根根烘在上头，外面再插稀疏的毛边
        X, c = greens.coat(wool)
        O = np.array(greens.out(skin, X[:, 0]))[:, None]
        P.prop('大黄', m + [greens.ribbons('毛', X, O, .0011, c, vary=.12, tip=.35)], 7000, 1400, out=.016, dist=.04, low=lambda: greens.puff(lowpoly.reduce('大黄_低', m, 7000), X, skin), after=greens.soft_ao)
    else:
        P.prop('大黄', m)
    P.solid = False
    greens.fur(P, '大黄毛', wool, skin, 13000, .0045, 2)
    greens.hair(P, '狗胡子', [o for o in q if base(o) == '狗胡子'], (.35, .3, .24), 40, .0006, 4, body=skin, dens=3)
    q = C('猪')
    for i, r in enumerate(o for o in q if o.type == 'EMPTY' and o.parent is None):
        L = kin(r)
        P.solid = True
        P.prop(f'猪{i}', [o for o in L if o.type == 'MESH'], 4200, 900, out=.008, dist=.03)
        P.solid = False
        greens.hair(P, f'猪毛{i}', [o for o in L if o.type == 'CURVES'], (.022, .020, .019), 2600, .003, 2, body=[o for o in L if o.type == 'MESH' and base(o) == '黑猪'], dens=8)
    q = C('鸡')
    for i, r in enumerate(o for o in q if o.type == 'EMPTY' and o.parent is None):
        L = kin(r)
        m = [o for o in L if o.type == 'MESH']
        if base(r) == '大公鸡':
            P.prop('大公鸡', m, 15000, 1536, out=.004, dist=.015, feather=True, after=greens.glossy)
            continue
        P.prop(f'小鸡{i}', m, 700, 192, out=.003, dist=.01)
        greens.hair(P, f'小鸡绒{i}', [o for o in L if o.type == 'CURVES'], (.72, .50, .17), 420, .005, 2, body=[o for o in m if base(o) == '小鸡'], dens=12)


NEED = {'family': ['ground', 'jujube', 'hearth', 'family'], 'animals': ['ground', 'south', 'walls', 'family', 'animals']}
ALL = ('house', 'walls', 'south', 'ground', 'trees', 'vat', 'pomegranate', 'jujube', 'well', 'garden', 'backyard', 'outside', 'cars', 'kitchen', 'hearth', 'west', 'east', 'family', 'animals')
