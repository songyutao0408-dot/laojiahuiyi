"""把一家人和大黄、猪、鸡放进院子里，连着手边的东西：洗衣盆、搓衣板、小板凳、手里的柴。"""
import math

import bpy
import numpy as np

from core.shapes import Merge, frame, put, scatter, tube
from core import util
from core.util import LAYOUT, collection, grid_faces, mesh, yard
from materials import lib
from materials.lib import lin


def noise(*a):
    return .5 + .5 * util.noise(*a)


def fbm(*a):
    return .5 + .5 * util.fbm(*a)


GROUND = ('院子地面', '黄土', '地面', '猪圈烂泥', '土墙')


def drop(x, z, top=.6, floor=0.0):
    """这个位置的地面（墙头）有多高：直接查地面网格的点，不去算整个场景（省内存）"""
    p = np.array(yard(x, 0, z)[:2])
    best = None
    for o in bpy.data.objects:
        if o.type != 'MESH' or len(o.data.vertices) < 3000 or not o.name.startswith(GROUND):
            continue
        V = np.zeros(len(o.data.vertices) * 3, 'float32')
        o.data.vertices.foreach_get('co', V)
        V = V.reshape(-1, 3) + np.array(o.location)
        d = np.hypot(*(V[:, :2] - p).T)
        k = (d < .06) & (V[:, 2] < top)
        if k.any():
            h = np.percentile(V[k, 2], 70)
            best = h if best is None else max(best, h)
    return floor if best is None else float(best)


def place(name, col, x, z, rot, top=.6, floor=0.0, y=None):
    f = frame(name, col, yard(x, drop(x, z, top, floor) if y is None else y, z), rot)
    return f


def people():
    from characters import build, human
    C = LAYOUT['CHARACTERS']
    col = collection('一家人')
    F = {}
    spots = {n: (C[n]['x'], C[n]['z'], C[n]['rot']) for n in ('father', 'mother')}
    for n, (x, z, r) in spots.items():
        F[n] = place(n, col, x, z, r)
        build.person(n, F[n], col)
    g = C['girl']
    F['girl'] = place('girl', col, g['x'], g['z'], g['rot'], y=LAYOUT['KITCHEN']['floor'])
    h = build.person('girl', F['girl'], col)
    firewood(h, F['girl'], col)
    s, a = seat()
    F['boy6'] = frame('boy6', col, (s[0], s[1], 0), a)
    build.person('boy6', F['boy6'], col)
    t = math.radians(a)
    k = C['boys']['pusher']['behind']
    b = np.array(s[:2]) - k * np.array([math.sin(t), -math.cos(t)])
    F['boy8'] = place('boy8', col, b[0], -b[1], a)
    build.person('boy8', F['boy8'], col)
    from rooms.kitchen import stool
    x, y = build.STOOL['mother'][:2]
    stool(col, F['mother'], x, y, 4)
    washing(col, F['mother'])
    human.data.cache_clear()


def seat():
    """秋千座板中间在哪、朝哪（朝西南）"""
    T, SW = LAYOUT['TREES'][3], LAYOUT['SWING']
    d = np.array([SW['dir'][0], -SW['dir'][1]])
    o = bpy.data.objects.get('秋千板')
    if o:
        s = o.location
        s = (s[0], s[1])
    else:
        s = np.array(yard(T['x'], 0, T['z'])[:2]) + d * SW['hang']
    side = np.array([-d[1], d[0]])
    side = side if side[1] < 0 else -side
    return s, math.degrees(math.atan2(side[0], -side[1]))


def firewood(h, f, col):
    """右手攥着的一根柴，往灶膛里送"""
    d, p = np.array([.93, 0, -.36]), np.array([-.30, .20, -.93])
    ax = np.cross(d, p)
    ax /= np.linalg.norm(ax)
    ax *= -np.sign(ax[1])
    o = (h.at('finger2-1.R') + h.at('finger5-1.R')) / 2 + p / np.linalg.norm(p) * .020 + d * .018
    t = np.linspace(-.16, .46, 40)
    w = np.stack([noise(np.c_[t * 5, t * 0, t * 0 + k], 1, 7) - .5 for k in (0, 5, 9)], -1) * .022
    w -= np.array([np.interp(0, t, w[:, i]) for i in range(3)])
    P, F, U = tube(o + ax * t[:, None] + w, np.interp(t, [-.16, .46], [.0095, .0065]) * (1 + .15 * np.sin(t * 60)), 12)
    put('手里的柴', mesh('手里的柴', P, F, U), lib.wood('柴火棍', lin(120, 92, 66), lin(50, 36, 26), 1.3, .85), col, f)


def aluminium(name='旧铝盆'):
    m = lib.M(name)
    q = m.obj()
    s = m.sep(q)
    ring = m.noise(m.n('ShaderNodeCombineXYZ', {'X': 0, 'Y': 0, 'Z': m.math('MULTIPLY', s[2], 900)}).outputs[0], 1, 2)
    d = m.step(m.noise(q, 14, 6, .7), .45, .72)
    c = m.mix(m.math('MULTIPLY', d, .55), lin(196, 196, 192), lin(128, 124, 116))
    h = m.math('ADD', m.math('MULTIPLY', ring, .3), m.math('MULTIPLY', m.noise(q, 60, 5, .7), .8))
    return m.done(m.bsdf(c, m.math('ADD', .30, m.math('MULTIPLY', d, .25)), m.bump(h, .0008), Metallic=.92))


def heap(name, mat, col, f, loc, r, hgt, seed, fold=9.0, n=150, clip=None):
    """一件团着的湿衣服、脏衣服：一堆叠褶"""
    u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing='ij')
    X = np.stack([u * r[0], v * r[1]], -1)
    q = np.stack([X[..., 0] * fold, X[..., 1] * fold, np.full(u.shape, seed * 3.7)], -1)
    w = np.stack([fbm(q * .6, 1, 3, seed), fbm(q * .6 + 9, 1, 3, seed)], -1) - .5
    q2 = q + np.concatenate([w * 3.2, np.zeros((n, n, 1))], -1)
    rid = 1 - np.abs(fbm(q2, 1, 2, seed + 1) * 2 - 1) * 2.2
    R = np.hypot(u, v) * (1 + .5 * (fbm(q * .35, 1, 3, seed + 2) - .5))
    e = np.clip(1 - R ** 2.6, 0, 1) ** .55
    z = hgt * e * (.55 + .45 * np.clip(rid, -.4, 1)) + .012 * e * (fbm(q * 3, 1, 3, seed) - .5)
    P = np.stack([X[..., 0] + w[..., 0] * .10 * r[0], X[..., 1] + w[..., 1] * .10 * r[1], z - .006], -1)
    k = grid_faces(n, n)
    k = k[(e.reshape(-1)[k] > .02).any(1)]
    put(name, mesh(name, P, k, np.stack([X[..., 0] * 1.4, X[..., 1] * 1.4], -1)), mat, col, f, loc, (0, 0, seed * 1.3))


def washing(col, f):
    """大铝盆、灰白的洗衣水、肥皂沫、搓衣板、衣服"""
    from core.shapes import lathe
    from characters.wear import stripes
    from materials.people import fabric
    y0, R, h = -.78, .310, .205
    prof = [(0, .004), (.20, .004), (.232, .010), (.262, .050), (.280, .120), (R - .012, h - .012), (R, h), (R + .010, h + .003), (R + .014, h - .003), (R + .009, h - .008), (R - .003, h - .014), (.286, .119), (.268, .046), (.238, .003), (.20, -.002), (0, -.002)]
    P, F, U, *_ = lathe(prof, 160, 150, .0012, 3)
    al = aluminium()
    put('大铝盆', mesh('大铝盆', P, F, U), al, col, f, (0, y0, .012))
    for s in (1, -1):                                                          # 两个盆耳朵
        a = np.linspace(0, np.pi, 24)
        c = np.stack([s * (R + .012 + .036 * np.sin(a)), y0 + .055 * np.cos(a), .172 + 0 * a], -1)
        put('盆耳', mesh('盆耳', *tube(c, .0048, 10)[:2]), al, col, f)
    zw, rw = .145, .294
    n, m = 80, 160
    T, A = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 2 * np.pi, m), indexing='ij')
    X = np.stack([T * rw * np.cos(A), T * rw * np.sin(A)], -1)
    d = np.hypot(X[..., 0], X[..., 1] - .20)
    z = .0022 * np.cos(d * 130) * np.exp(-d * 8) + .003 * (noise(np.dstack([X * 9, X[..., :1] * 0]), 1, 4) - .5)
    w = lib.M('洗衣水')
    q = w.obj()
    c = w.mix(w.step(w.noise(q, 6, 5, .6), .35, .7), lin(150, 150, 142), lin(186, 186, 178))
    w.done(w.bsdf(c, .12, w.bump(w.noise(q, 20, 3), .0015), **{'Coat_Weight': .8, 'Coat_Roughness': .03, 'Subsurface_Weight': .3}))
    put('洗衣水', mesh('洗衣水', np.dstack([X, z]), grid_faces(n, m, flip=True)), w.m, col, f, (0, y0, zw))
    # 肥皂沫：一片软软的沫子（细泡做在材质里），边上和顶上浮着些透亮的大泡
    rng = np.random.default_rng(5)
    rf = .279

    def foam(p):
        d = fbm(np.c_[p * 9, np.zeros(len(p))], 1, 4, 3) + .22 * (np.hypot(*p.T) / rf) ** 6 + .25 * np.exp(-((p[:, 1] - .16) / .07) ** 2 - (p[:, 0] / .19) ** 2)
        e = np.clip((d - .58) / .20, 0, 1)
        return np.sqrt(e) * .010 + np.clip(d - .62, 0, 1) * .045 + .0016 * fbm(np.c_[p * 90, np.zeros(len(p))], 1, 3, 6) * (e > 0)
    n, m = 230, 620
    T, A = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 2 * np.pi, m), indexing='ij')
    X = np.stack([T * rf * np.cos(A), T * rf * np.sin(A)], -1)
    H = foam(X.reshape(-1, 2)).reshape(n, m)
    F = grid_faces(n, m, flip=True)
    F = F[(H.ravel()[F] > .0012).any(1)]
    u, inv = np.unique(F, return_inverse=True)
    fm = lib.M('肥皂沫')
    q = fm.obj()
    vo = lambda k: fm.n('ShaderNodeTexVoronoi', {'Vector': q, 'Scale': k}).outputs['Distance']
    b = fm.bump(fm.math('MULTIPLY', vo(240.0), -1), .0030, .9)
    b = fm.bump(fm.math('MULTIPLY', vo(560.0), -1), .0012, .8, b)
    fm.done(fm.bsdf(fm.mix(fm.step(vo(240.0), .25, .75), lin(240, 241, 240), lin(208, 212, 212)), .28, b, **{'Subsurface_Weight': .85, 'Subsurface_Radius': (.012, .012, .013), 'Subsurface_Scale': 1.0, 'Coat_Weight': .35, 'Coat_Roughness': .12}))
    put('肥皂沫', mesh('肥皂沫', np.dstack([X, H - .001]).reshape(-1, 3)[u], inv.reshape(F.shape)), fm.m, col, f, (0, y0, zw + .001))
    a, t = np.meshgrid(np.linspace(0, 2 * np.pi, 13)[:-1], np.linspace(-.3, np.pi / 2, 7), indexing='ij')
    ball = (np.stack([np.cos(a) * np.cos(t), np.sin(a) * np.cos(t), np.sin(t)], -1), grid_faces(12, 7, True))
    a, r = rng.random(16000) * 2 * np.pi, rf * np.sqrt(rng.random(16000)) * .985
    p = np.stack([r * np.cos(a), r * np.sin(a)], -1)
    hh = foam(p)
    ok = (hh > .0002) & (rng.random(len(p)) < np.where(hh < .010, .55, .10))
    p, hh = p[ok], hh[ok]
    bb = lib.M('肥皂泡')
    fr = bb.math('ADD', bb.n('ShaderNodeFresnel', {0: 1.35}).outputs[0], .04)
    bb.done(bb.n('ShaderNodeMixShader', {0: fr, 1: bb.n('ShaderNodeBsdfTransparent', {0: (.97, .975, .97, 1)}).outputs[0], 2: bb.n('ShaderNodeBsdfGlossy', {0: (1, 1, 1, 1), 'Roughness': .04}).outputs[0]}).outputs[0])
    put('肥皂泡', scatter('肥皂泡', ball, np.c_[p, hh - .001], None, .0014 + .0042 * rng.random(len(p)) ** 3), bb.m, col, f, (0, y0, zw + .001))
    # 搓衣板：脚在盆底，斜靠着盆沿，上头冲着人
    p0, p1 = np.array([0, y0 + .085, .025]), np.array([0, y0 + R + .006, .222])
    u = (p1 - p0) / np.linalg.norm(p1 - p0)
    L, W = .54, .235
    v = np.linspace(0, L, 420)
    x = np.linspace(-W / 2, W / 2, 60)
    V, Xx = np.meshgrid(v, x, indexing='ij')
    rib = (np.abs(((V / .0115) % 1) - .5) * 2) ** 1.4 * .0045 * ((V > .06) & (V < L - .10) & (np.abs(Xx) < W / 2 - .014))
    nn = np.array([0, -u[2], u[1]])
    top = p0 + V[..., None] * u + Xx[..., None] * np.array([1, 0, 0]) + nn * (.011 - rib)[..., None]
    bot = p0 + V[..., None] * u + Xx[..., None] * np.array([1, 0, 0]) - nn * .007
    G = np.concatenate([top, bot[:, ::-1]], 1)
    G = np.concatenate([G, G[:, :1]], 1)
    fc = np.concatenate([grid_faces(420, 121), [[i, i + 1, 120 - 2 - i, 120 - 1 - i] for i in range(59)], [[419 * 121 + q for q in (120 - 1 - i, 120 - 2 - i, i + 1, i)] for i in range(59)]])
    put('搓衣板', mesh('搓衣板', G, fc, np.dstack([np.tile(np.r_[x, x[::-1], x[0]] * 1.0, (420, 1)), np.tile(v[:, None], (1, 121))])), lib.wood('搓衣板', lin(176, 142, 100), lin(104, 76, 50), .9, .55), col, f)
    # 正在搓的那件：搭在搓衣板上，手底下攒着褶，下半截泡在水里
    n, m = 190, 130
    s, t = np.meshgrid(np.linspace(0, 1, n), np.linspace(-1, 1, m), indexing='ij')
    vv = .455 - .40 * s
    e = np.stack([t * 2.2, s * 7, np.full(s.shape, 2.2)], -1)
    wx = fbm(e * .8, 1, 3, 4) - .5
    bunch = np.exp(-((s - .30) / .16) ** 2)
    ridge = (1 - np.abs(np.sin((s * 17 + wx * 7 + t * 1.2))) ** .8) * (.006 + .016 * bunch)
    hgt = .013 + ridge + .020 * bunch * np.exp(-(t / .7) ** 2) + .006 * (fbm(e * 3, 1, 3, 6) - .5)
    wd = (.085 + .030 * bunch + .020 * s) * (1 + .25 * (fbm(e * .7 + 5, 1, 3, 8) - .5))
    P = p0 + vv[..., None] * u + (t * wd + wx * .02)[..., None] * np.array([1, 0, 0]) + nn * (hgt * np.clip(1 - np.abs(t) ** 6, 0, 1) + .010)[..., None]
    wet = fabric('湿蓝褂子', lin(66, 88, 128), rough=.45, sheen=.05, worn=.2)
    o = put('搓着的衣服', mesh('搓着的衣服', P, grid_faces(n, m), np.dstack([t * .12, s * .4])), wet, col, f)
    o.modifiers.new('厚', 'SOLIDIFY').thickness = .0025
    cloths = [fabric('湿白背心', lin(202, 200, 190), rough=.5, sheen=.05), fabric('湿红线衣', lin(150, 44, 42), rough=.5, sheen=.1), fabric('脏灰裤子', lin(92, 90, 86), worn=.55), fabric('脏绿褂子', lin(82, 98, 66), worn=.5), fabric('脏条床单', lin(196, 186, 168), stripes(lin(196, 186, 168), lin(140, 70, 66), .05, .8), worn=.45)]
    heap('水里的衣服', cloths[0], col, f, (-.13, y0 - .10, zw - .022), (.115, .10), .052, 2)
    heap('水里的衣服', cloths[1], col, f, (.13, y0 - .08, zw - .024), (.11, .115), .050, 5)
    heap('脏衣服', cloths[2], col, f, (.58, -.42, 0), (.21, .17), .15, 7)
    heap('脏衣服', cloths[3], col, f, (.70, -.55, .015), (.17, .19), .13, 11)
    heap('脏衣服', cloths[4], col, f, (.56, -.62, 0), (.19, .15), .10, 13)
    from core.shapes import rbox
    sm = lib.M('肥皂')
    sm.done(sm.bsdf(lin(206, 176, 104), .38, sm.bump(sm.noise(sm.obj(), 60, 4), .001), **{'Subsurface_Weight': .3}))
    rbox('肥皂', (.075, .045, .026), sm.m, col, f, (-.47, -.68, .016), (0, 0, .5), res=.004, r=.009, seed=2)


def animals():
    from animals import dog, fowl, pig
    C, K, G = LAYOUT['CHARACTERS'], LAYOUT['CHICKENS'], LAYOUT['PIGPEN']
    col = collection('大黄')
    d = C['dog']
    f = place('大黄', col, d['x'], d['z'], d['rot'])
    f.scale = (d['scale'],) * 3
    dog.build(f, col)
    col = collection('猪')
    for i, q in enumerate(G['pigs']):
        f = place('黑猪', col, q['x'], q['z'], q['rot'], .5)
        pig.build(f, col, q['pose'], i * 3)
    col = collection('鸡')
    r = K['rooster']
    f = place('大公鸡', col, r['x'], r['z'], r['rot'], y=r['y'])
    f.location -= f.matrix_basis.to_3x3() @ __import__('mathutils').Vector((0, .008, 0))                    # 脚的正中对准栏板沿
    fowl.rooster(f, col, (math.radians(r['rot']), r['rail']))
    rng = np.random.default_rng(8)
    for i, q in enumerate(K['chicks']):
        a = rng.uniform(-180, 180) if i > 2 else (-30, 70, -110)[i]
        fowl.chick(place('小鸡', col, q['x'], q['z'], a, .3), col, i % 3 == 1, i in (2, 6), i)
