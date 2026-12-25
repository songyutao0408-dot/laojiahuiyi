"""衣服：从底模的紧身衣上剪一块、细分、放宽，再交给布料模拟（bake.py）。

每件衣服是一个 Cloth：V 站直时的点，F 四边面，UV 布面上的位置（米），Wi/Ww 骨架权重，pin 固定程度。
"""
import numpy as np

from characters.human import data, ease, group, unit


def subdivide(F, *A):
    """线性细分一次；A 里每个数组都按边中点、面中点插值"""
    n = A[0].shape[0]
    E = np.concatenate([np.stack([F[:, i], F[:, (i + 1) % 4]], -1) for i in range(4)])
    Es = np.sort(E, 1)
    u, inv = np.unique(Es, axis=0, return_inverse=True)
    inv = inv.reshape(4, -1).T
    out = [np.concatenate([a, a[u].mean(1), a[F].mean(1)]) for a in A]
    e, c = n + inv, n + len(u) + np.arange(len(F))
    G = np.concatenate([np.stack([F[:, i], e[:, i], c, e[:, (i + 3) % 4]], -1) for i in range(4)])
    return G, *out


def edges(F):
    E = np.sort(np.concatenate([np.stack([F[:, i], F[:, (i + 1) % 4]], -1) for i in range(4)]), 1)
    return np.unique(E, axis=0, return_counts=True)


def laplace(V, F, n=1, k=.5, fix=None):
    E, c = edges(F)
    V = V.copy()
    b = np.zeros(len(V), bool)
    b[E[c == 1].ravel()] = True
    d = np.bincount(E.ravel(), minlength=len(V))
    EB = E[c == 1]
    db = np.bincount(EB.ravel(), minlength=len(V))
    for _ in range(n):
        S = np.zeros_like(V)
        np.add.at(S, E[:, 0], V[E[:, 1]])
        np.add.at(S, E[:, 1], V[E[:, 0]])
        N = S / np.maximum(d, 1)[:, None]
        S = np.zeros_like(V)
        np.add.at(S, EB[:, 0], V[EB[:, 1]])
        np.add.at(S, EB[:, 1], V[EB[:, 0]])
        N[b] = (S / np.maximum(db, 1)[:, None])[b]
        w = k if fix is None else k * (1 - fix)[:, None]
        V = V + w * (N - V)
    return V


def hem(P, R, F, part, under, high=.10, gap=.004, turns=160):
    """衣摆：模拟时胯两边容易卷起小角，像撕破了。边沿顺着抹平，再从裤子上托起来一点。under：底下那件的 (点, 面)"""
    from mathutils.bvhtree import BVHTree
    P = P.astype(float).copy()
    e, c = np.unique(np.sort(np.concatenate([F[:, [i, (i + 1) % 4]] for i in range(4)]), 1), axis=0, return_counts=True)
    z0 = R[part == 0, 2].min()
    w = np.where(part == 0, np.clip(1 - (R[:, 2] - z0 - .02) / high, 0, 1), 0)
    rim = e[(c == 1) & (R[e, 2].max(1) < z0 + .03)]
    edge = np.zeros(len(P), bool)
    edge[rim] = True
    both = np.concatenate([e[~edge[e[:, 0]]], e[~edge[e[:, 1]]][:, ::-1], rim, rim[:, ::-1]])          # 边上的点只跟着边走，里头的跟着四周走
    n = np.bincount(both[:, 0], minlength=len(P)).clip(1)[:, None]
    tree = BVHTree.FromPolygons(under[0].tolist(), under[1].tolist())
    near = np.nonzero(w > 0)[0]
    for t in range(turns):
        s = np.zeros_like(P)
        np.add.at(s, both[:, 0], P[both[:, 1]])
        P += (s / n - P) * w[:, None] * .5
        if t % 10 == 9 and t < turns - 9:                                                  # 最后几遍只抹不托，不然托出小刺
            for i in near:
                q, no, _, d = tree.find_nearest(P[i], .03)
                if q is not None and (P[i] - np.array(q)) @ np.array(no) < gap:
                    P[i] = np.array(q) + np.array(no) * gap
    return P


def tidy(V, F, limit=.40, rounds=3, rest=None):
    """把布料模拟里揉成一团的碎褶抚平：只动皱得不像话的地方，正常的褶子留着"""
    E, c = edges(F)
    n = len(V)
    d = np.maximum(np.bincount(E.ravel(), minlength=n), 1)

    def avg(X):
        X = X.reshape(n, -1)
        S = np.zeros_like(X)
        np.add.at(S, E[:, 0], X[E[:, 1]])
        np.add.at(S, E[:, 1], X[E[:, 0]])
        return S / d[:, None]
    V = np.asarray(V, float).copy()
    rim = np.zeros(n, bool)
    rim[E[c == 1].ravel()] = True
    near = np.zeros(n)
    if rest is not None:                                                      # 袖口、裤脚那一圈：先抹顺，再把附近的布理平
        for l in loops(F):
            if abs(rest[l, 0].mean()) < .04:
                continue
            L = len(l)
            g = np.exp(-.5 * (np.minimum(np.arange(L), L - np.arange(L)) / (L * .085)) ** 2)
            V[l] = np.real(np.fft.ifft(np.fft.fft(V[l], axis=0) * (np.fft.fft(g / g.sum()))[:, None], axis=0)) * 1.0
            near[l] = 1
        for _ in range(9):
            near = np.maximum(near, avg(near)[:, 0] * 1.35 * (avg(near)[:, 0] > .1))
        near = np.clip(near, 0, 1)
        near[rim] = 0
        for _ in range(40):
            V += (avg(V) - V) * (near * .7)[:, None]
    for _ in range(rounds):
        l = avg(V)
        e = np.zeros(n)
        q = np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1)
        np.add.at(e, E[:, 0], q)
        np.add.at(e, E[:, 1], q)
        r = np.linalg.norm(V - l, axis=1) / np.maximum(e / d, 1e-6)
        r[rim] = 0
        m = (r > limit).astype(float)
        for _ in range(5):
            m = np.maximum(m, avg(m)[:, 0])
        m = np.clip(m * 1.6, 0, 1)
        m[rim] = 0
        if not m.any():
            break
        for _ in range(14):
            V += (avg(V) - V) * (m * .6)[:, None]
    return V


def normals(V, F):
    n = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]])
    N = np.zeros_like(V)
    for i in range(4):
        np.add.at(N, F[:, i], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def loops(F):
    """边界圈，按顺序"""
    E, c = edges(F)
    nb = {}
    for a, b in E[c == 1]:
        nb.setdefault(a, []).append(b)
        nb.setdefault(b, []).append(a)
    out, seen = [], set()
    for s in nb:
        if s in seen:
            continue
        L, p, q = [s], None, s
        seen.add(s)
        while True:
            nx = [x for x in nb[q] if x != p and x not in seen]
            if not nx:
                break
            p, q = q, nx[0]
            L.append(q)
            seen.add(q)
        out.append(np.array(L))
    return out


class Cloth:
    def __init__(self, V, F, Wi, Ww, uv, part, pin=None):
        self.V, self.F, self.Wi, self.Ww, self.uv, self.part = V, F, Wi, Ww, uv, part
        self.pin = np.zeros(len(V)) if pin is None else pin

    def cut(self, keep):
        """keep：每个面留不留"""
        F = self.F[keep]
        u, inv = np.unique(F, return_inverse=True)
        return Cloth(self.V[u], inv.reshape(F.shape), self.Wi[u], self.Ww[u], self.uv[u], self.part[u], self.pin[u])


def limb(h, V, kind):
    """每个点在胳膊 / 腿上的位置：0 肩 / 胯 → 1 手腕 / 脚踝，和绕着骨头的角度"""
    s = np.where(V[:, 0] >= 0, 'L', 'R')
    t, a, r = np.zeros(len(V)), np.zeros(len(V)), np.zeros(len(V))
    for q in 'LR':
        m = s == q
        p = [h.j(f'{b}.{q}') for b in (('upperarm01', 'lowerarm01', 'wrist') if kind == 'arm' else ('upperleg01', 'lowerleg01', 'foot'))]
        L1, L2 = np.linalg.norm(p[1] - p[0]), np.linalg.norm(p[2] - p[1])
        d1, d2 = unit(p[1] - p[0]), unit(p[2] - p[1])
        x = V[m]
        t1, t2 = (x - p[0]) @ d1, (x - p[1]) @ d2
        w = ease((x - p[1]) @ (d1 + d2) / 2, -.06, .06)                          # 胳膊肘、膝盖处慢慢过渡
        t[m] = ((1 - w) * t1 + w * (L1 + t2)) / (L1 + L2)
        d = (1 - w)[:, None] * (x - p[0] - t1[:, None] * d1) + w[:, None] * (x - p[1] - t2[:, None] * d2)
        ax = d1 * (1 - w)[:, None] + d2 * w[:, None]
        e1 = np.cross(ax, [0, 1, 0])
        e1 /= np.linalg.norm(e1, axis=1, keepdims=True)
        a[m] = np.arctan2((d * np.cross(ax, e1)).sum(1), (d * e1).sum(1))
        r[m] = np.linalg.norm(d, axis=1)
    return t, a, r


def base(h, levels=2, smooth=6, legs=True):
    """紧身衣底子，细分好、分好胳膊 / 腿 / 身子"""
    z = data()
    F = group('helper-tights')[0]
    u, inv = np.unique(F, return_inverse=True)
    F, V = inv.reshape(F.shape), h.V[u]
    nb = len(z['bones'])
    W = np.zeros((len(u), nb))
    for k in range(4):
        W[np.arange(len(u)), z['W_i'][u, k]] += z['W_w'][u, k]
    for _ in range(levels):
        F, V, W = subdivide(F, V, W)
        V = laplace(V, F, 2, .5)
    V = laplace(V, F, smooth, .5)
    names = [str(b) for b in z['bones']]
    arm = W[:, [i for i, b in enumerate(names) if b.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metac'))]].sum(1)
    leg = W[:, [i for i, b in enumerate(names) if b.startswith(('upperleg', 'lowerleg', 'foot', 'toe'))]].sum(1)
    part = np.where(arm > .5, 1, np.where(leg > .5, 2, 0))
    Wi = np.argsort(-W, 1)[:, :4]
    Ww = np.take_along_axis(W, Wi, 1)
    Ww /= Ww.sum(1, keepdims=True)
    ta, aa, _ = limb(h, V, 'arm')
    tl, al, _ = limb(h, V, 'leg')
    LA = np.linalg.norm(h.j('lowerarm01.L') - h.j('upperarm01.L')) + np.linalg.norm(h.j('wrist.L') - h.j('lowerarm01.L'))
    uv = np.stack([np.arctan2(V[:, 0], -(V[:, 1] - .0)) * .165 * h.height / 1.7, V[:, 2]], -1)
    # 肩膀上头是平的：竖着的线顺着肩膀翻到后背去，横着的按左右量，格子才不打转
    r, z0, per = .085 * h.height / 1.7, h.j('upperarm01.L')[2] - .035, getattr(h, 'period', .0085)
    turn_ = np.round((np.pi * r + 2 * z0) / per) * per                             # 格子大小的整数倍，前后片才接得上
    r = (turn_ - 2 * z0) / np.pi
    th = np.arctan2(np.maximum(V[:, 2] - z0, 0), -(V[:, 1] - h.j('neck01')[1]))
    back = V[:, 1] > h.j('neck01')[1]
    w = ease(V[:, 2], z0 - .06, z0 + .02)
    up = V[:, 2] > z0
    uv[:, 0] = np.where(back, uv[:, 0], uv[:, 0] * (1 - w) + V[:, 0] * w)
    uv[:, 1] = np.where(up, z0 + r * th, np.where(back, turn_ - V[:, 2], V[:, 2])) if len(V) else uv[:, 1]
    uv = np.where((part == 1)[:, None], np.stack([aa * .055 * h.height / 1.7, 3 - ta * LA], -1), uv)
    if not legs:                                                               # 上衣下摆盖在胯上的那截还是身子的布
        part = np.where(part == 2, 0, part)
    uv = np.where((part == 2)[:, None], np.stack([al * .085 * h.height / 1.7 + 2 * np.sign(V[:, 0]), V[:, 2]], -1), uv)
    c = Cloth(V, F, Wi, Ww, uv, part)
    c.arm, c.leg = ease(arm, .1, .9), ease(leg, .1, .9)
    c.ta, c.tl = np.where(part == 1, ta, 0), np.where(part == 2, tl, 0)
    return c


def soft(c, w, a, b):
    """胳膊（腿）和身子的放宽量慢慢过渡"""
    e = a * w + b * (1 - w)
    return laplace(np.repeat(e[:, None], 3, 1), c.F, 40, .5)[:, 0]


def top(h, sleeve=.97, hem=.0, ease_=.020, neck=.012, sleeve_ease=.018):
    """上衣。sleeve：袖长（0..1）；hem：下摆比胯低多少（米）；ease_：放宽多少"""
    b = base(h, legs=False)
    zh, zn = h.j('upperleg01.L')[2] - hem, h.j('neck01')[2]
    V = b.V
    fc = V[b.F].mean(1)
    pa = np.array([np.bincount(p, minlength=3).argmax() for p in b.part[b.F]])
    ta = b.ta[b.F].mean(1)
    slope = zn + neck + .55 * (fc[:, 1] - h.j('neck01')[1])                          # 领口前低后高
    keep = (fc[:, 2] > zh) & (fc[:, 2] < slope) & ~((pa == 1) & (ta > sleeve))
    keep |= (pa == 1) & (ta <= sleeve) & (ta > .15)
    t = b.ta
    c = b.cut(keep)
    i = np.unique(b.F[keep])
    c.ta, c.arm = t[i], b.arm[i]
    N = normals(c.V, c.F)
    s = h.height / 1.7
    e = soft(c, c.arm, sleeve_ease * (.75 + .5 * ease(c.ta, .1, .5)) * np.where(sleeve > .9, 1 - .45 * ease(c.ta, .85, .97), 1 + .6 * ease(c.ta, sleeve * .4, sleeve)), ease_ * (.55 + .6 * ease(h.j('spine01')[2] + .05 - c.V[:, 2], 0, .28)))
    e = e * (1 - .8 * ease(c.V[:, 2], zn - .05 * s, zn + .01))
    c.V = laplace(c.V + N * (e * s)[:, None], c.F, 3, .4)
    near = ease(c.V[:, 2], zn - .035 * s, zn - .005) * (np.hypot(c.V[:, 0], c.V[:, 1]) < .10 * s)
    c.pin = near.astype(float)
    if sleeve > .9:
        c.pin = np.maximum(c.pin, ease(c.ta, sleeve - .035, sleeve - .012) * (c.part == 1))
    return c


def trousers(h, length=.97, ease_=.026, waist=.115, cuff=.0, taper=0.0):
    """裤子。length：裤长；taper：裤脚收口（运动裤）"""
    b = base(h)
    zw = h.j('upperleg01.L')[2] + waist * h.height / 1.7
    pa = np.array([np.bincount(p, minlength=3).argmax() for p in b.part[b.F]])
    fc = b.V[b.F].mean(1)
    tl = b.tl[b.F].mean(1)
    keep = (pa != 1) & (fc[:, 2] < zw) & (tl < length)
    t = b.tl
    c = b.cut(keep)
    i = np.unique(b.F[keep])
    c.tl, c.leg = t[i], b.leg[i]
    N = normals(c.V, c.F)
    s = h.height / 1.7
    e = soft(c, c.leg, ease_ * (1 + .55 * ease(c.tl, .1, .6)) * (1 - taper * ease(c.tl, length - .12, length - .02)), ease_ * .6) * (1 - .9 * ease(c.V[:, 2], zw - .05, zw - .01))
    x = c.V + N * (e * s)[:, None]
    m = np.sign(c.V[:, 0])
    x[:, 0] = np.where(c.part == 2, m * np.maximum(m * x[:, 0], .004), x[:, 0])       # 两条裤腿不互相穿
    c.V = laplace(x, c.F, 3, .4)
    c.pin = ease(c.V[:, 2], zw - .045, zw - .015)
    if taper:
        c.pin = np.maximum(c.pin, ease(c.tl, length - .05, length - .02))
    return c


def lap_skirt(h, P, R, F, length=.47):
    """坐着时的裙子：从腰上那一圈撑开，罩在大腿上头，过了膝盖往下垂，再交给布料模拟落下来。
    P / R / F：上衣模拟好的点、站直时的点、面"""
    L = min((l for l in loops(F) if len(l) > 40 and abs(R[l, 0].mean()) < .05), key=lambda l: R[l, 2].mean())
    ring = P[L]
    c = ring.mean(0)
    a = np.arctan2(ring[:, 0] - c[0], -(ring[:, 1] - c[1]))
    o = np.argsort(a)
    n, k = 360, 60
    th = np.linspace(-np.pi, np.pi, n, endpoint=False)
    W = np.stack([np.interp(th, a[o], ring[o, i], period=2 * np.pi) for i in range(3)], -1)
    for _ in range(6):
        W = .5 * W + .25 * (np.roll(W, 1, 0) + np.roll(W, -1, 0))
    kn = (h.at('lowerleg01.L') + h.at('lowerleg01.R')) / 2
    hx = abs(h.at('lowerleg01.L')[0]) + .085
    y0, y1 = kn[1] - .085, h.at('upperleg01.L')[1] + .150                        # 前头过膝盖，后头过屁股
    cy, ry = (y0 + y1) / 2, (y1 - y0) / 2
    E = np.stack([np.sign(np.sin(th)) * np.abs(np.sin(th)) ** .75 * max(hx, .165), cy - np.sign(np.cos(th)) * np.abs(np.cos(th)) ** .75 * ry], -1)
    top = max(kn[2] + .078, h.at('upperleg01.L')[2] + .085)
    V, uv = [], []
    s = np.linspace(0, length, k)
    for i in range(n):
        d = E[i] - W[i, :2]
        D = np.linalg.norm(d)
        q0, q1 = W[i], np.array([*E[i], top + .010])
        l1 = np.linalg.norm(q1 - q0)
        x = np.where((s < l1)[:, None], q0 + (q1 - q0) * (s / l1)[:, None], q1 + np.array([0, 0, -1.0]) * (s - l1)[:, None])
        x[:, :2] += (d / max(D, 1e-6)) * (.013 * np.sin(i * 2 * np.pi * 34 / n) * ease(s, .01, .10))[:, None] + (d / max(D, 1e-6)) * (.10 * np.maximum(s - l1, 0))[:, None]
        V.append(x)
        uv.append(np.stack([np.full(k, i / n * 1.9), 5 - s], -1))
    V, uv = np.concatenate(V), np.concatenate(uv)
    V[:, 2] = np.maximum(V[:, 2], .02)
    i, j = np.meshgrid(np.arange(n), np.arange(k - 1), indexing='ij')
    f = lambda a_, b_: (a_ % n) * k + b_
    G = np.stack([f(i, j), f(i, j + 1), f(i + 1, j + 1), f(i + 1, j)], -1).reshape(-1, 4)
    z = np.zeros((len(V), 1), int)
    q = Cloth(V, G, z, np.ones((len(V), 1)), uv, np.zeros(len(V), int))
    q.pin = np.tile((np.arange(k) < 2).astype(float), n)
    return q
