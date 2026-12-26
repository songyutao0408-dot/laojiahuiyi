"""三马车栏板上的五彩大公鸡、院子里的十只小鸡。羽毛一片片插上去。"""
import numpy as np

from animals.clay import Clay, _unit, fur, sample
from animals.dog import ball
from core.shapes import put, tube
from core.util import mesh
from materials import beast
from materials.lib import M, lin

RED, GOLD, ORANGE, BLACK, GREEN, WHITE = (np.array(lin(*c)[:3]) for c in ((118, 28, 18), (232, 158, 44), (206, 84, 20), (16, 16, 18), (10, 44, 42), (226, 214, 196)))


def feather_mat():
    """羽毛：中间一根羽轴，斜着的羽丝，墨绿的地方泛蓝绿光"""
    m = M('羽毛')
    s = m.sep(m.uv())
    c = m.n('ShaderNodeAttribute', attribute_name='羽色').outputs['Color']
    x = m.math('ABSOLUTE', s[0])
    b = m.math('SINE', m.math('MULTIPLY', m.math('ADD', s[1], m.math('MULTIPLY', x, -.55)), 2600))
    c = m.mix(m.math('MULTIPLY', m.step(b, .1, .9), .16), c, m.mix(.55, c, (0, 0, 0, 1)))
    c = m.mix(m.math('MULTIPLY', m.step(x, .0009, .0003), .55), c, lin(170, 130, 80))
    g = m.attr('光泽')
    fr = m.n('ShaderNodeLayerWeight', {'Blend': .35}).outputs['Facing']
    tint = m.mix(fr, lin(20, 120, 96), lin(40, 60, 150))
    c = m.mix(m.math('MULTIPLY', g, m.math('ADD', .14, m.math('MULTIPLY', fr, .4))), c, tint)
    return m.done(m.bsdf(c, m.math('SUBTRACT', .52, m.math('MULTIPLY', g, .20)), m.bump(b, .00022), **{'Specular_IOR_Level': .5, 'Specular_Tint': m.mix(g, (1, 1, 1, 1), lin(90, 220, 190)), 'Sheen_Weight': .2}))


class Plumage:
    def __init__(self, clay=None):
        self.clay = clay
        self.P, self.F, self.U, self.C, self.G, self.n = [], [], [], [], [], 0

    def add(self, O, N, D, L, W, c0, c1, gloss=0.0, lift=.12, bend=(0, 0, 0), pointed=.3, nu=9, nv=5, rng=None, cup=.25, out=True):
        """O 根部，N 面法线，D 走向；c0→c1 根到尖的颜色；bend 每段往哪弯"""
        n = len(O)
        L, W, lift, G = (np.broadcast_to(np.asarray(x, float), n) for x in (L, W, lift, gloss))
        c0, c1, bend = (np.broadcast_to(np.asarray(x, float), (n, 3)) for x in (c0, c1, bend))
        D = _unit(D - (D * N).sum(1, keepdims=True) * N)
        d = _unit(D + N * lift[:, None])
        q = O - N * .002
        t = np.linspace(0, 1, nu)
        v = np.linspace(-1, 1, nv)
        X = np.zeros((n, nu, nv, 3))
        for i in range(nu):
            S = _unit(np.cross(d, N))
            up = np.cross(S, d)
            w = W / 2 * max(np.sin(min(t[i] * (1 - .35 * pointed) + .10, 1) * np.pi) ** (.45 + .5 * pointed), .03)
            X[:, i] = q[:, None] + S[:, None] * (v[None, :, None] * w[:, None, None]) - up[:, None] * (v[None, :, None] ** 2 * w[:, None, None] * cup)
            d = _unit(d + bend / (nu - 1))
            q2 = q + d * (L / (nu - 1))[:, None]
            if self.clay is not None and out:                              # 别扎进身子里
                e = self.clay.dist(q2)
                w_ = .0012 + .0045 * t[i]
                q2 = q2 + self.clay.grad(q2) * np.maximum(w_ - e, 0)[:, None]
                d = _unit(q2 - q)
            q = q2
        i, j = np.meshgrid(np.arange(nu - 1), np.arange(nv - 1), indexing='ij')
        f = np.stack([i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1], -1).reshape(-1, 4)
        self.F.append((f[None] + (np.arange(n) * nu * nv)[:, None, None] + self.n).reshape(-1, 4))
        self.P.append(X.reshape(-1, 3))
        self.n += n * nu * nv
        U = np.zeros((n, nu, nv, 2))
        U[..., 0] = v[None, None] * W[:, None, None] / 2
        U[..., 1] = t[None, :, None] * L[:, None, None] + np.arange(n)[:, None, None] * .013
        self.U.append(U.reshape(-1, 2))
        j = (.82 + .36 * (rng or np.random.default_rng(0)).random((n, 1, 1, 1)))
        self.C.append(np.broadcast_to((c0[:, None, None] * (1 - t[None, :, None, None] ** 1.5) + c1[:, None, None] * t[None, :, None, None] ** 1.5) * j, X.shape).reshape(-1, 3))
        self.G.append(np.broadcast_to(G[:, None, None], X.shape[:3]).ravel())

    def put(self, name, col, f):
        me = mesh(name, np.concatenate(self.P), np.concatenate(self.F), np.concatenate(self.U), attrs={'光泽': np.concatenate(self.G)})
        C = np.concatenate(self.C)
        me.color_attributes.new('羽色', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.c_[C, np.ones(len(C))].astype('float32').ravel())
        return put(name, me, feather_mat(), col, f)


def skin_mat(name, color, rough=.5, scale=420.0, depth=.0011, sss=.2):
    m = M(name)
    q = m.obj()
    c = m.mix(m.math('MULTIPLY', m.noise(q, 60, 4), .4), lin(*color), m.mix(.5, lin(*color), (0, 0, 0, 1)))
    return m.done(m.bsdf(c, rough, m.bump(m.n('ShaderNodeTexVoronoi', {'Vector': q, 'Scale': scale}).outputs[0], depth), **{'Subsurface_Weight': sss, 'Subsurface_Radius': (.008, .002, .001), 'Subsurface_Scale': .6}))


def legs(x, hip, knee, foot, r, toes, mat, claw, col, f, spur=False, s0=1.0, perch=None):
    """两条腿、四个脚趾。perch=(身子转了多少, 杠子半宽)：站在一根东西向的杠子上，两脚都踩在杠子中线，脚趾弯下去抓着"""
    c = Clay(.006 * s0)
    base = foot
    for s in (1, -1):
        if perch:
            a, half = perch
            e, g = np.array([-np.sin(a), -np.cos(a), 0]), np.array([np.cos(a), -np.sin(a), 0])          # 杠子的朝外、顺长，换到身子自己的方向
            foot = (base[0] - s * x * e[0] / e[1], base[1])
            knee_ = (knee[0] + (foot[0] - base[0]) * .55, knee[1])
        else:
            knee_ = knee
        c.bone([(s * x, *hip), (s * x, *knee_), (s * x, *foot)], [r * 1.5, r * 1.15, r], .006 * s0)
        for a, L in ((-28, 1), (0, 1.15), (28, 1), (180, .55)):
            t = np.radians(a)
            d = np.array([np.sin(t), -np.cos(t), 0])
            o = np.array([s * x, foot[0], foot[1]])
            if perch:                                                                  # 平走到边上，拐过棱，贴着侧面往下
                d, h = np.cos(t) * e + np.sin(t) * g, r * .75
                flat, turn, S = half / abs(np.cos(t)), h * np.pi / 2, L * toes
                def at(q):
                    b = min(max(q - flat, 0) / h, np.pi / 2)
                    return o * [1, 1, 0] + d * (min(q, flat) + h * np.sin(b)) + [0, 0, h * np.cos(b) - max(q - flat - turn, 0)]
                k = np.linspace(0, 1, 9)
                u = [at(S * q) + [0, 0, (foot[1] - h) * max(1 - q / .3, 0)] for q in k]
                c.bone(u, list(np.interp(k, [0, .45, 1], [r * .95, r * .85, r * .62])), .003 * s0)
                put('鸡爪尖', mesh('鸡爪尖', *tube(np.stack([at(S), at(S * 1.08), at(S * 1.17)]), [r * .55, r * .38, r * .08], 8)), claw, col, f)
                continue
            u = [o + d * L * toes * k + [0, 0, (z_ - 1) * (foot[1] - r * .75)] for k, z_ in ((0, 1), (.45, .55), (1, 0))]
            c.bone(u, [r * .95, r * .85, r * .62], .004 * s0)
            e_ = u[-1] + d * toes * .16 * L
            put('鸡爪尖', mesh('鸡爪尖', *tube(np.stack([u[-1], (u[-1] + e_) / 2 + [0, 0, r * .25], e_ - [0, 0, r * .35]]), [r * .55, r * .38, r * .08], 8)), claw, col, f)
        if spur:
            o = np.array([s * x, foot[0] + r, foot[1] + .035])
            put('鸡距', mesh('鸡距', *tube(np.stack([o, o + [-s * .004, .010, .001], o + [-s * .006, .020, .005]]), [.0045, .0034, .0008], 8)), claw, col, f)
    put('鸡腿', mesh('鸡腿', *c.mesh(r * .32)), mat, col, f)


def rooster(f, col, perch=None):
    rng = np.random.default_rng(21)
    c = Clay(.05)
    c.blob((0, .010, .300), (.076, .125, .088), -18, tag=0)
    c.blob((0, -.070, .315), (.066, .075, .088), -20, tag=1)                              # 挺着的胸
    c.bone([(0, -.075, .370), (0, -.110, .450), (0, -.118, .528)], [.055, .037, .026], .04, tag=2)
    c.blob((0, -.125, .552), (.0235, .032, .0255), 0, k=.02, tag=3)
    c.bone([(0, .090, .320), (0, .150, .365)], [.055, .030], .04, tag=4)
    c.blob((.040, .015, .240), (.036, .050, .062), 0, both=True, tag=5)                     # 大腿
    V, F = c.mesh(.005)
    G = lambda n, d: (lambda P: (P, c.grad(P)))(sample(V, F, n, rng, d)[0])
    put('鸡身子', mesh('鸡身子', V, F), skin_mat('鸡皮底', (70, 30, 20)), col, f)
    pl = Plumage(c)
    back = np.array([0, 1.0, -.25])
    P, N = G(2600, lambda X: (X[:, 2] < .44) * 1.0)                                    # 黑胸脯、肚子、大腿
    u = rng.random(len(P))
    dn = np.where((P[:, 1] < -.02)[:, None], [0, .55, -.85], [0, .9, -.45])
    up = (N[:, 2] > .15) & (P[:, 1] > -.06)
    pl.add(P[~up], N[~up], dn[~up] + rng.normal(size=(len(P), 3))[~up] * .06, .034 + .010 * u[~up], .0185, BLACK, BLACK * 1.2, .45, .10, rng=rng)
    pl.add(P[up], N[up], np.tile(back, (len(P), 1))[up], .040 + .012 * u[up], .020, RED * .8, RED * 1.15, .08, .10, rng=rng)
    P, N = G(700, lambda X: ((X[:, 2] < .275) & (np.abs(X[:, 0]) > .03) & (np.abs(X[:, 1] - .015) < .06)) * 1.0)       # 大腿上的绒羽
    pl.add(P, N, np.tile([0, .15, -1.0], (len(P), 1)), .034, .016, BLACK, BLACK, .3, .08, rng=rng)
    for s in (1, -1):                                                              # 翅膀：肩羽一层层，后头长翎
        for row, (y0, z0, n, L, W, c0, c1, g) in enumerate(((-.060, .345, 26, .050, .024, RED, RED * 1.1, .1), (-.045, .328, 24, .060, .025, RED * 1.2, ORANGE * .6, .1), (-.030, .308, 20, .070, .025, BLACK, GREEN, .8), (-.010, .295, 15, .115, .024, ORANGE * .55, ORANGE * .45, .1), (.000, .278, 10, .125, .022, BLACK, GREEN, .7))):
            k = np.linspace(0, 1, n)
            y, z = y0 + .100 * k + rng.normal(size=n) * .003, z0 + .022 * (1 - (k * 2 - 1) ** 2) - .030 * k * (row > 2) + rng.normal(size=n) * .004
            x = s * (.062 + .020 * np.sin(np.clip((y + .10) / .21, 0, 1) * np.pi) + .0035 * (5 - row))
            O = np.stack([x, y, z], -1)
            pl.add(O, np.tile([s, 0, .18], (n, 1)), np.tile([0, 1.0, -.22 - .06 * row], (n, 1)) + rng.normal(size=(n, 3)) * .03, L, W, c0, c1, g, .03, (-s * .10, 0, .04), rng=rng, out=False)
    P, N = G(1500, lambda X: ((X[:, 2] > .315) & (X[:, 1] > .035)) * 1.0)                   # 披在腰两边的蓑羽
    k = rng.random(len(P))
    pl.add(P, N, np.stack([np.sign(P[:, 0]) * .75, np.full(len(P), .75), np.full(len(P), -.7)], -1), .075 + .040 * k, .0085, ORANGE * .8, GOLD * (.75 + .3 * k[:, None]), .05, .14, (0, 0, -.9), 1.0, rng=rng)
    n = 1900                                                                       # 颈羽：从头往下披到肩背
    P, N = G(n, lambda X: ((X[:, 2] > .385) & (X[:, 2] < .555) & (X[:, 1] > -.150)) * 1.0)
    h = np.clip((P[:, 2] - .385) / .16, 0, 1)
    col1 = GOLD * (1 - .35 * (1 - h[:, None])) + ORANGE * .35 * (1 - h[:, None])
    pl.add(P, N, np.tile([0, .42, -1.0], (n, 1)) + N * [1, .3, 0] * .25 + rng.normal(size=(n, 3)) * .05, .050 + .050 * (1 - h) + .012 * rng.random(n), .0070 + .003 * (1 - h), ORANGE * (.7 + .5 * h[:, None]), col1, .05, .10, (0, .25, -.7), 1.0, rng=rng)
    # 尾巴：主尾羽、镰刀羽
    for s in (1, -1):
        k = np.linspace(0, 1, 8)
        O = np.stack([s * (.006 + .012 * k), .150 - .012 * k, .372 - .028 * k], -1)
        pl.add(O, np.tile([s, 0, .1], (8, 1)), np.stack([s * .10 * k, .55 + .55 * k, 1.25 - .85 * k], -1), .175, .040, BLACK, GREEN * .8, .8, .05, (0, .35, -.25), .1, 14, rng=rng, out=False)
        m = 17
        k = np.sort(rng.random(m))
        k[0] = 0
        O = np.stack([s * (.004 + .024 * k), .140 - .010 * k, .385 - .045 * k], -1)
        D = np.stack([s * (.05 + .30 * k), .42 + .75 * k, 1.35 - .95 * k], -1)
        pl.add(O, np.tile([s, 0, .15], (m, 1)), D, .40 - .19 * k, .036 - .013 * k, BLACK, GREEN, 1.0, .06, np.stack([s * .10 * np.ones(m), 1.15 + .2 * k, -2.55 + .5 * k], -1), .45, 26, rng=rng, cup=.4, out=False)
    pl.put('公鸡羽毛', col, f)
    # 头：鸡冠五个尖、肉垂、白耳叶、嘴、眼
    red = skin_mat('鸡冠', (188, 22, 20), .42, 900)
    k = Clay(.010)
    k.bone([(0, -.150, .566), (0, -.120, .582), (0, -.088, .574)], [.0075, .0115, .0085], flat=(.42, 1, 1))
    for y, z, a in ((-.152, .600, -.15), (-.138, .616, -.1), (-.119, .621, 0), (-.099, .611, .12), (-.082, .592, .3)):
        k.bone([(0, y + a * -.05 + .002, .580), (0, y + a * .06, z)], [.0092, .0030], .008, flat=(.42, 1, 1))
    k.blob((.0195, -.133, .553), (.0050, .0150, .0125), both=True, k=.005)                   # 红脸皮
    for s in (1, -1):
        k.bone([(s * .0085, -.146, .532), (s * .0105, -.146, .508), (s * .0105, -.143, .494)], [.0062, .0100, .0080], .006, flat=(.5, 1, 1))
    put('鸡冠', mesh('鸡冠', *k.mesh(.0014)), red, col, f)
    k = Clay(.004)
    k.blob((.0225, -.112, .541), (.0035, .0062, .0095), both=True)
    put('白耳叶', mesh('白耳叶', *k.mesh(.0010)), skin_mat('白耳叶', (222, 208, 184), .6, 900, .0005), col, f)
    k = Clay(.004)
    k.bone([(0, -.150, .5520), (0, -.166, .5500), (0, -.183, .5400)], [.0092, .0068, .0014])
    k.bone([(0, -.148, .5430), (0, -.172, .5390)], [.0068, .0020])
    k.cut([(-.02, -.150, .5455), (-.02, -.182, .5405)], [.0004] * 2, .001)
    put('鸡嘴', mesh('鸡嘴', *k.mesh(.0008)), beast.nose('鸡嘴料', (176, 138, 74), .15), col, f)
    for s in (1, -1):
        ball('鸡眼', (s * .0222, -.1365, .5565), .0050, beast.eyeball('鸡眼珠', (206, 92, 20), .0050), col, f, (s, -.28, .05))
    legs(.042, (.015, .200), (.030, .125), (.008, .012), .0068, .050, skin_mat('鸡腿皮', (206, 160, 60), .5, 330, .0016, .1), beast.nose('鸡爪料', (120, 96, 60), .1), col, f, True, perch=perch)


def chick(f, col, peck=False, striped=False, seed=0, n=5500):
    rng = np.random.default_rng(seed + 40)
    c = Clay(.012)
    if peck:
        c.blob((0, .004, .050), (.0250, .0320, .0250), 22)
        hd = np.array([0, -.047, .034])
        aim = np.array([0, -.45, -.9])
    else:
        c.blob((0, .002, .047), (.0255, .0320, .0265), -10)
        hd = np.array([0, -.026, .0805])
        aim = np.array([rng.normal() * .3, -1, -.10])
    aim = _unit(aim)
    c.bone([(0, -.018, .055), hd], [.016, .0135], .012)
    c.blob(hd, (.0152, .0165, .0150), k=.008, tag=1)
    c.bone([(.0225, -.004, .050), (.0230, .018, .043)], [.0085, .0045], .006, both=True, flat=(.5, 1, 1), tag=2)       # 小翅膀
    c.bone([(0, .026, .050), (0, .037, .054)], [.012, .005], .010)
    V, F = c.mesh(.0022)
    y = np.array(lin(*((238, 204, 104) if not striped else (206, 164, 98)))[:3])
    b = np.array(lin(92, 58, 32)[:3])

    def paint(X):
        d = np.tile(y, (len(X), 1)) * (.85 + .3 * rng.random((len(X), 1)))
        d = d + (np.array(lin(250, 232, 178)[:3]) - d) * np.clip((.045 - X[:, 2:]) / .03, 0, 1) * .6
        if striped:
            w = np.maximum(np.exp(-(X[:, 0] / .0040) ** 2), np.exp(-((np.abs(X[:, 0]) - .0140) / .0028) ** 2)) * np.clip((X[:, 2] - .045) / .012, 0, 1)
            d = d * (1 - w[:, None]) + b * w[:, None]
        return d
    me = mesh('小鸡', V, F)
    me.color_attributes.new('皮色', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.c_[paint(V) * .7, np.ones(len(V))].astype('float32').ravel())
    put('小鸡', me, beast.hide('小鸡皮', rough=.9), col, f)
    P, _ = sample(V, F, n, rng)
    N = c.grad(P)
    k = np.linalg.norm(P - hd - aim * .017, axis=1) > .0065
    P, N = P[k], N[k]
    hdm = np.linalg.norm(P - hd, axis=1) < .018
    fur('小鸡绒毛', P, N, np.tile([0, 1.0, -.5], (len(P), 1)), np.where(hdm, .0052, .0085) * (.7 + .6 * rng.random(len(P))), .55, beast.fur('绒毛', .55, .05), col, f, rng, paint(P), .00011, droop=.12, mess=.5, k=3)
    s_ = np.cross(aim, [1.0, 0, 0])
    o = hd + aim * .0140
    pts = lambda *q: np.stack([o + aim * a + s_ * -bb for a, bb in q])
    up = -s_ if s_[2] < 0 else s_
    kk = Clay(.002)
    kk.bone([o + up * .0010, o + aim * .0050 + up * .0008, o + aim * .0100 - up * .0012], [.0034, .0026, .0006])
    kk.bone([o - up * .0014, o + aim * .0070 - up * .0018], [.0026, .0007])
    put('小鸡嘴', mesh('小鸡嘴', *kk.mesh(.0005)), beast.nose('小鸡嘴料', (214, 146, 78), .1), col, f)
    for s in (1, -1):
        ball('小鸡眼', hd + np.array([s * .0132, 0, 0]) + aim * .0062 + up * .0030, .0026, beast.nose('小鸡眼珠', (8, 6, 6), 1.0), col, f)
    legs(.0105, (.004, .030), (.007, .020), (.002, .0030), .0016, .0135, skin_mat('小鸡腿', (226, 160, 92), .5, 900, .0003, .2), beast.nose('小鸡爪', (190, 140, 90), .1), col, f, s0=.35)


def chicks(f, col):
    from core.shapes import frame
    for i in range(4):
        g = frame('鸡', col, (-.12 + i * .08, 0, 0), -30 + i * 40)
        g.parent = f
        chick(g, col, i % 2 == 1, i == 2, i)
