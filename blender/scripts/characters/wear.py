"""每个人穿什么、梳什么头。"""
import numpy as np

from characters import dress
from characters.build import garment
from characters.garments import loops
from characters.hair import TAIL, Head
from characters.human import data, group, unit
from materials import people as M
from materials.lib import lin

LINE = {'father': [(0, .60), (18, .61), (34, .66), (46, .60), (56, .44), (66, .28), (76, .08), (88, -.18), (104, -.10), (125, -.40), (180, -.66)]}
DARK = (.0035, .003, .003)


def feet(o, h, mat, skin_too=()):
    """脚上套袜子：脚踝以下（和小腿一截）换成袜子的材质"""
    me = o.data
    me.materials.append(mat)


def loop_at(d, k, z=None, x=None, low=True):
    """d 里某件衣服的边圈：按站直时的高度挑"""
    R, F = d[f'{k}_R'], d[f'{k}_F']
    L = [l for l in loops(F) if len(l) > 20]
    return sorted(L, key=lambda l: R[l, 2].mean())


def sock(h, col, f, mat, top=.10):
    """袜子：从底模的脚上剥一层，垫起来一点"""
    from characters.garments import laplace, normals
    from core.shapes import put
    from core.util import mesh
    z = data()
    F = group('body')[0]
    V = h.V
    lead = z['W_i'][np.arange(len(V)), z['W_w'].argmax(1)]
    ok = [i for n, i in z['B'].items() if n.startswith(('foot', 'toe', 'lowerleg02', 'lowerleg01'))]
    k = np.isin(lead, ok) & (V[:, 2] < h.j('foot.L')[2] + top * h.height / 1.7)
    for s in 'LR':
        fr = dress.foot_frame(h, s)
        q = (V - fr['o']) @ fr['M']
        k &= ~((q[:, 0] > fr['L'] * .63) & (np.abs(q[:, 1]) < .12))
    F = F[k[F].all(1)]
    u, inv = np.unique(F, return_inverse=True)
    G = inv.reshape(F.shape)
    P = laplace(V[u], G, 10, .5)
    P = P + normals(P, G) * .003
    from mathutils.bvhtree import BVHTree
    bv = BVHTree.FromPolygons(V[u].tolist(), G.tolist())                        # 抹平以后会缩：缩进皮肤里的（脚踝骨、后跟）顶出来
    for _ in range(3):
        for i, p in enumerate(P):
            q, n, _, _ = bv.find_nearest(p)
            e = (p - np.array(q)) @ np.array(n)
            if e < .003:
                P[i] = p + np.array(n) * (.003 - e)
        P = laplace(P, G, 1, .2)
    Q = h.skin(P, z['W_i'][u], z['W_w'][u])
    o = put('袜子', mesh('袜子', Q, G, np.stack([np.arctan2(P[:, 1], P[:, 0]) * .04, P[:, 2]], -1)), mat, col, f)
    s = o.modifiers.new('细分', 'SUBSURF')
    s.levels = s.render_levels = 1


def check(a, b, c, s=.0085):
    """小格子：两个方向的条叠起来"""
    def p(m, u, v, base):
        w = lambda x: m.math('MULTIPLY', m.step(m.math('SINE', m.math('MULTIPLY', x, 2 * np.pi / s)), .15, .35), .55)
        t = m.math('ADD', w(u), w(v))
        q = m.mix(m.step(t, .02, .5), a, b)
        return m.mix(m.step(t, .56, 1.0), q, c)
    return p


def plaid(base, line1, line2, s=.045):
    """毛背心的大格子：藏青底，细浅线和暗红线"""
    def p(m, u, v, c):
        def ln(x, off, w):
            y = m.math('ABSOLUTE', m.math('SUBTRACT', m.math('FRACT', m.math('ADD', m.math('DIVIDE', x, s), off)), .5))
            return m.step(y, w, w * .6)
        q = m.mix(m.math('MULTIPLY', m.math('ADD', ln(u, 0, .20), ln(v, 0, .20)), .28), base, line1)
        q = m.mix(m.math('MULTIPLY', m.math('MAXIMUM', ln(u, 0, .030), ln(v, 0, .030)), .75), q, line1)
        return m.mix(m.math('MULTIPLY', m.math('MAXIMUM', ln(u, .5, .024), ln(v, .5, .024)), .7), q, line2)
    return p


def floral(s=.034):
    """碎花：红的蓝的小花，花心黄，带两片小叶子"""
    def p(m, u, v, c):
        for k, (sc, o1, o2) in enumerate(((s, 0, 0), (s * .72, .37, .61))):
            x = m.math('ADD', m.math('DIVIDE', u, sc), o1)
            y = m.math('ADD', m.math('DIVIDE', v, sc), o2)
            q = m.n('ShaderNodeCombineXYZ', {'X': x, 'Y': y}).outputs[0]
            vo = m.n('ShaderNodeTexVoronoi', {'Vector': q, 'Scale': 1.0, 'Randomness': .75}, voronoi_dimensions='2D')
            d = m.sep(m.n('ShaderNodeVectorMath', {0: q, 1: vo.outputs['Position']}, operation='SUBTRACT').outputs[0])
            r, col = vo.outputs['Distance'], m.sep(vo.outputs['Color'])
            an = m.math('ADD', m.math('ARCTAN2', d[1], d[0]), m.math('MULTIPLY', col[2], 6))
            pet = m.math('ADD', .62, m.math('MULTIPLY', m.math('ABSOLUTE', m.math('COSINE', m.math('MULTIPLY', an, 2.5))), .38))
            rr = m.math('DIVIDE', r, pet)
            R = .30 if k == 0 else .22
            leaf = m.math('MULTIPLY', m.step(m.math('ABSOLUTE', m.math('SINE', an)), .30, .18), m.math('MULTIPLY', m.step(r, R * 1.75, R * 1.6), m.step(d[0], 0, .02)))
            c = m.mix(m.math('MULTIPLY', leaf, .8), c, lin(84, 122, 74))
            fl = m.mix(m.step(col[0], .48, .52), lin(196, 44, 46), lin(52, 84, 160))
            c = m.mix(m.math('MULTIPLY', m.step(rr, R, R * .9), .92), c, fl)
            c = m.mix(m.step(r, R * .30, R * .24), c, lin(228, 184, 70))
        return c
    return p


def stripes(a, b, s=.024, duty=.5):
    def p(m, u, v, c):
        x = m.math('FRACT', m.math('DIVIDE', v, s))
        return m.mix(m.step(x, duty, duty + .03), a, b)
    return p


def limb_axis(h, x, z):
    """这圈布边套在哪段胳膊、腿上：返回那段骨头朝外的方向（站直时的位置 x、z）"""
    s = 'L' if x > 0 else 'R'
    best = None
    for a, b in (('upperarm01', 'lowerarm01'), ('lowerarm01', 'wrist'), ('upperleg01', 'lowerleg01'), ('lowerleg01', 'foot')):
        A, B = h.j(f'{a}.{s}'), h.j(f'{b}.{s}')
        t = np.clip(((x - A[0]) * (B[0] - A[0]) + (z - A[2]) * (B[2] - A[2])) / ((B[0] - A[0]) ** 2 + (B[2] - A[2]) ** 2), 0, 1)
        e = np.hypot(x - A[0] - t * (B[0] - A[0]), z - A[2] - t * (B[2] - A[2]))
        if best is None or e < best[0]:
            best = (e, unit(h.at(f'{b}.{s}') - h.at(f'{a}.{s}')))
    return best[1]


def cuff(name, h, d, k, l, w, t, mat, col, f, **kw):
    x, _, z = d[f'{k}_R'][l].mean(0)
    dress.band(name, d[f'{k}_P'].astype(float), d[f'{k}_F'], l, w, t, mat, col, f, axis=limb_axis(h, x, z), **kw)


def hems(h, d, k, mat, col, f, w=.02, t=.0032, which=None, into=.96, off=.0004):
    """布边窝一道边"""
    for i, l in enumerate(loop_at(d, k)):
        if which is None or i in which:
            if abs(d[f'{k}_R'][l, 0].mean()) > .04:
                cuff('布边', h, d, k, l, w, t, mat, col, f, into=into, off=off, sm=25)
            else:
                dress.band('布边', d[f'{k}_P'].astype(float), d[f'{k}_F'], l, w, t, mat, col, f, into=into, off=off, sm=14)


def father(h, body, d, col, f):
    shirt = M.fabric('淡紫灰衬衫', lin(160, 153, 175), worn=.12, crease=.011, rough=.92)
    pants = M.fabric('黑运动裤', lin(20, 20, 24), sheen=.18, rough=.75, worn=.07, crease=.006)
    knit = M.fabric('藏青格子毛背心', lin(24, 28, 44), plaid(lin(22, 26, 42), lin(40, 45, 70), lin(54, 56, 80)), sheen=.35, rough=.95, thick=.005, knit=True, worn=.1)
    rib = M.fabric('藏青罗纹', lin(28, 34, 54), sheen=.35, rough=.95, thick=.008, knit=True, worn=.1)
    white, black = M.plain('白线', lin(214, 210, 200), .8), M.plain('黑扣子', lin(22, 20, 22), .28)
    garment('father', d, '裤子', pants, col, f, .0022)
    garment('father', d, '衬衫', shirt, col, f)
    lo = loop_at(d, '裤子')
    for l in lo[:2]:
        cuff('裤脚', h, d, '裤子', l, .030, .006, pants, col, f, into=.7, sm=30)
    L = loop_at(d, '衬衫')
    R = d['衬衫_R']
    for l in L:
        if abs(R[l, 0].mean()) > .15:
            cuff('袖口', h, d, '衬衫', l, .055, .0045, shirt, col, f, into=.55, sm=40, off=.001)
    fit = dress.Fit(d, '衬衫')
    zn = h.j('neck01')[2]
    dress.strip('衬衫门襟', fit, 0, zn - .24, zn - .018, .032, .0022, shirt, col, f)
    dress.buttons(fit, 0, (zn - .045, zn - .125), M.plain('衬衫扣', lin(206, 202, 208), .25), white, col, f)
    dress.collar('衬衫领', h, d, '衬衫', shirt, col, f, stand=.030, fall=.046, tip=.032)
    dress.vest(h, d, '衬衫', (knit, rib, black, white), col, f)
    fp = dress.Fit(d, '裤子')                                                    # 左大腿的小白标（不是哪家的商标）
    z = np.linspace(-.007, .007, 6)
    G = np.stack([fp(fp.front(np.full(6, .125) + x + z * .4, h.j('upperleg01.L')[2] - .115 + z), .0035)[0] for x in np.linspace(-.016, .016, 8)], 0)
    from core.shapes import put
    from core.util import grid_faces, mesh
    put('小白标', mesh('小白标', G, grid_faces(8, 6)), white, col, f)
    from characters.build import SLIT
    x, z = (np.linspace(SLIT[0][i], SLIT[1][i], 30) for i in (0, 1))                 # 左边裤兜口
    C = fp(fp.front(x, h.j('upperleg01.L')[2] + z), .003)[0]
    dress.ribbon('兜口', C, unit(np.cross(C[-1] - C[0], fp(fp.front(.12, h.j('upperleg01.L')[2] - .02))[1][0])), .011, .0025, pants, col, f)
    sock(h, col, f, M.fabric('深灰袜子', lin(52, 52, 58), knit=True))
    for s in 'LR':
        dress.shoe(h, s, 'sneaker', (M.fabric('黑运动鞋面', lin(24, 24, 27), sheen=.2, rough=.6, worn=.35), M.plain('运动鞋底', lin(58, 57, 56), .7, dust=.5), M.plain('黑鞋带', lin(30, 30, 32), .85)), col, f)
    hd = Head(h)
    hm = M.hair('黑头发_父亲', DARK, .30)
    hd.short(42000, LINE['father'], .058, .015, hm, col, f, back=1, rise=.85, seed=1, part=.030, r=.000105)
    hd.brows(hm, col, f, n=820, thick=1.05, length=.0078, lift=-.0008, arch=.24, r=.000044, sink=-.0006)
    hd.lashes(hm, col, f, 50, .8)
    hd.stubble(M.hair('胡茬', (.03, .027, .025), .5), col, f, n=2200, long=.0005)


def mother(h, body, d, col, f):
    shirt = M.fabric('淡蓝小格子衬衫', lin(196, 212, 226), check(lin(214, 224, 232), lin(150, 180, 210), lin(104, 142, 184)), worn=.10, crease=.008)
    pants = M.fabric('深蓝裤子', lin(38, 46, 74), worn=.3, crease=.007)
    white = M.plain('白扣子', lin(222, 218, 210), .25)
    garment('mother', d, '裤子', pants, col, f, .002)
    garment('mother', d, '衬衫', shirt, col, f)
    hems(h, d, '裤子', pants, col, f, .024, which=(0, 1))
    R = d['衬衫_R']
    for l in loop_at(d, '衬衫'):
        if abs(R[l, 0].mean()) > .1:                                         # 袖子挽了三道
            for i in range(3):
                cuff('挽袖', h, d, '衬衫', l, .040 - i * .005, .0048, shirt, col, f, into=.90 + i * .10, sm=60 + i * 20, off=.0015 + i * .0030)
    hems(h, d, '衬衫', shirt, col, f, .018, which=(0,))
    fit = dress.Fit(d, '衬衫')
    zn, zl = h.j('neck01')[2], h.j('upperleg01.L')[2] - .05
    dress.strip('门襟', fit, 0, zl, zn - .016, .028, .002, shirt, col, f)
    dress.buttons(fit, 0, np.linspace(zl + .05, zn - .04, 6), white, white, col, f, r=.0052)
    co = dress.collar('衬衫领', h, d, '衬衫', shirt, col, f, stand=.022, fall=.040, tip=.024, gap=.014).data
    sock(h, col, f, M.fabric('肉色袜子', lin(176, 150, 128), knit=True))
    for s in 'LR':
        dress.shoe(h, s, 'cloth', (M.fabric('黑布鞋面', lin(20, 20, 23), sheen=.4, worn=.4), M.plain('白布鞋底', lin(176, 166, 146), .9, dust=.55), M.plain('黑滚边', lin(15, 15, 17), .8)), col, f)
    hd = Head(h)
    hm = M.hair('黑头发_母亲', DARK, .28)
    hd.low_tail(34000, hm, M.plain('深红头绳', lin(120, 24, 30), .8), col, f, seed=2, cloth=(np.r_[d['衬衫_P'].astype(float), np.array([v.co for v in co.vertices])], np.r_[d['衬衫_F'], np.array([p.vertices for p in co.polygons]) + len(d['衬衫_P'])]))
    hd.brows(hm, col, f, n=760, thick=.62, length=.0060, arch=.46, r=.000042, sink=-.0006)
    hd.lashes(hm, col, f, 70, 1)


def girl(h, body, d, col, f):
    dress_m = M.fabric('碎花布', lin(232, 224, 206), floral(), worn=.08, crease=.006)
    white = M.fabric('小白领', lin(232, 228, 218), worn=.08)
    garment('girl', d, '裙身', dress_m, col, f)
    garment('girl', d, '裙摆', dress_m, col, f)
    lo = loop_at(d, '裙身')
    dress.band('裙腰', d['裙身_P'].astype(float), d['裙身_F'], lo[0], .020, .004, dress_m, col, f, into=.5, sm=10)
    hems(h, d, '裙摆', dress_m, col, f, .018, which=(0,))
    R = d['裙身_R']
    for l in lo[1:]:
        if abs(R[l, 0].mean()) > .08:
            cuff('泡泡袖口', h, d, '裙身', l, .014, .005, white, col, f, into=.5, sm=40)
    dress.collar('小圆领', h, d, '裙身', white, col, f, stand=.012, fall=.046, tip=.008, gap=.004, spread=.030, round_=True)
    sock(h, col, f, M.fabric('白袜子', lin(224, 220, 210), knit=True, worn=.25), .12)
    for s in 'LR':
        dress.shoe(h, s, 'strap', (M.fabric('黑布鞋面', lin(20, 20, 23), sheen=.4, worn=.4), M.plain('白布鞋底', lin(176, 166, 146), .9, dust=.55), M.plain('黑滚边', lin(15, 15, 17), .8)), col, f)
    hd = Head(h)
    hm = M.hair('黑头发_女孩', DARK, .28)
    hd.ponytail(28000, hm, M.plain('红头绳', lin(190, 26, 30), .75), col, f, seed=3)
    hd.brows(hm, col, f, n=300, thick=.7, length=.0065)
    hd.lashes(hm, col, f, 70, 1)


KID = [(0, .62), (30, .60), (55, .44), (72, .22), (84, -.02), (100, -.05), (125, -.38), (180, -.58)]


LINE.update(mother=TAIL, girl=TAIL, boy6=KID, boy8=KID)


def boy6(h, body, d, col, f):
    red, navy = M.fabric('红短袖', lin(188, 34, 34), worn=.25, crease=.007), M.fabric('深蓝短裤', lin(36, 46, 84), worn=.3, crease=.006)
    white = M.fabric('白包边', lin(224, 216, 204), worn=.15)
    garment('boy6', d, '短裤', navy, col, f)
    garment('boy6', d, '短袖', red, col, f)
    hems(h, d, '短裤', navy, col, f, .022, which=(0, 1))
    for i, l in enumerate(loop_at(d, '短袖')):
        kw = dict(into=.7, sm=30)
        if abs(d['短袖_R'][l, 0].mean()) > .06:
            cuff('包边', h, d, '短袖', l, .014, .0036, white if i else red, col, f, **kw)
        else:
            dress.band('包边', d['短袖_P'].astype(float), d['短袖_F'], l, .014 if i else .018, .0036, white if i else red, col, f, **kw)
    for s in 'LR':
        dress.shoe(h, s, 'sandal', (M.plain('棕塑料凉鞋', lin(112, 62, 34), .42), M.plain('棕凉鞋底', lin(96, 54, 32), .6, dust=.4), None), col, f)
    hd = Head(h)
    hm = M.hair('黑头发_小弟', DARK, .30)
    hd.short(26000, KID, .034, .013, hm, col, f, back=-1, rise=.42, seed=4)
    hd.brows(hm, col, f, n=300, thick=.8, length=.0065)
    hd.lashes(hm, col, f, 60, .9)


def boy8(h, body, d, col, f):
    sea = M.fabric('海魂衫', lin(222, 220, 212), stripes(lin(34, 50, 96), lin(224, 220, 210)), worn=.2, crease=.007)
    green, navy = M.fabric('深绿短裤', lin(44, 68, 50), worn=.3, crease=.006), M.fabric('蓝包边', lin(34, 50, 96), worn=.2)
    garment('boy8', d, '短裤', green, col, f)
    garment('boy8', d, '海魂衫', sea, col, f)
    hems(h, d, '短裤', green, col, f, .022, which=(0, 1))
    for i, l in enumerate(loop_at(d, '海魂衫')):
        kw = dict(into=.7, sm=30)
        if abs(d['海魂衫_R'][l, 0].mean()) > .06:
            cuff('包边', h, d, '海魂衫', l, .014, .0036, navy, col, f, **kw)
        else:
            dress.band('包边', d['海魂衫_P'].astype(float), d['海魂衫_F'], l, .014 if i else .018, .0036, navy, col, f, **kw)
    for s in 'LR':
        dress.shoe(h, s, 'cloth', (M.fabric('黑布鞋面', lin(20, 20, 23), sheen=.4, worn=.4), M.plain('白布鞋底', lin(176, 166, 146), .9, dust=.55), M.plain('黑滚边', lin(15, 15, 17), .8)), col, f)
    hd = Head(h)
    hm = M.hair('黑头发_大哥', DARK, .32)
    hd.short(26000, KID, .028, .010, hm, col, f, back=-1, rise=.55, seed=5)
    hd.brows(hm, col, f, n=320, thick=.9, length=.007)
    hd.lashes(hm, col, f, 60, .9)
