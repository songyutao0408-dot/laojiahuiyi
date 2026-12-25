"""衣服上的零碎：领子、扣子、门襟、袖口、毛背心、鞋袜。都贴着模拟好的布长。"""
import numpy as np
from mathutils.bvhtree import BVHTree

from characters.garments import laplace, loops, normals
from characters.human import data, ease, unit
from core.shapes import Merge, put, tube
from core.util import grid_faces, mesh


class Fit:
    """站直时的位置 → 摆好姿势的布面上的位置"""

    def __init__(self, d, k):
        self.R, self.P, self.F = d[f'{k}_R'].astype(float), d[f'{k}_P'].astype(float), d[f'{k}_F']
        self.N = normals(self.P, self.F)
        self.bvh = BVHTree.FromPolygons(self.R.tolist(), self.F.tolist())

    def __call__(self, X, lift=0.0):
        X = np.atleast_2d(np.asarray(X, float))
        lift = np.broadcast_to(lift, len(X))
        O, N = [], []
        for x, l in zip(X, lift):
            q, _, i, _ = self.bvh.find_nearest(x)
            f = self.F[i]
            w = 1 / (np.linalg.norm(self.R[f] - np.array(q), axis=1) + 1e-5) ** 2
            w /= w.sum()
            n = unit(w @ self.N[f])
            O.append(w @ self.P[f] + n * l)
            N.append(n)
        return np.array(O), np.array(N)

    def front(self, x, z):
        """正面某处（横 x、高 z）在布上的站直坐标"""
        out = []
        for a, b in zip(*np.broadcast_arrays(np.atleast_1d(x), np.atleast_1d(z))):
            q = self.bvh.ray_cast((a, -1, b), (0, 1, 0))
            out.append(q[0] if q[0] else (a, -.1, b))
        return np.array(out, float)


def resample(L, n):
    q = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[L, L[:1]], axis=0), axis=1))]
    t = np.linspace(0, q[-1], n, endpoint=False)
    return np.stack([np.interp(t, q, np.r_[L[:, i], L[0, i]]) for i in range(3)], -1), q[-1]


def ring(P, k=3):
    for _ in range(k):
        P = .5 * P + .25 * (np.roll(P, 1, 0) + np.roll(P, -1, 0))
    return P


def band(name, P, F, L, w, t, mat, col, f, into=.3, n=260, sm=4, flare=0.0, off=.0, axis=None):
    """沿一圈布边包一道边（罗纹、袖口、裤脚）。w 宽 t 厚；into：压在布上多少"""
    N = normals(P, F)
    X, per = resample(P[L], n)
    Nn = ring(resample(N[L], n)[0], max(6, sm))
    X = ring(X, sm)
    if axis is not None:                                                  # 一圈平着收口：朝外是离开轴线的方向
        Nn = X - X.mean(0)
        Nn = Nn - (Nn @ axis)[:, None] * axis
    T = np.roll(X, -1, 0) - np.roll(X, 1, 0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    Nn -= (Nn * T).sum(1, keepdims=True) * T
    Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
    D = np.cross(T, Nn)
    c = P[np.unique(F[np.isin(F, L).any(1)])].mean(0)
    inner = P[F[np.isin(F, L).any(1)]].mean(1)
    if ((X.mean(0) - inner.mean(0)) @ D.mean(0) if np.linalg.norm(D.mean(0)) > .3 else np.mean([(x - inner[np.argmin(((inner - x) ** 2).sum(1))]) @ d for x, d in zip(X[::20], D[::20])])) < 0:
        D = -D
    if axis is not None:
        D = np.where((D @ axis)[:, None] < 0, -D, D)
    a = np.linspace(0, 2 * np.pi, 18, endpoint=False)
    u = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .5 * w / 2 + w * (.5 - into)
    v = np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .7 * t / 2 + off
    Q = X[:, None] + D[:, None] * u[None, :, None] + Nn[:, None] * (v + flare * np.maximum(u, 0))[None, :, None]
    i, j = np.meshgrid(np.arange(n), np.arange(18), indexing='ij')
    g = lambda p, q: (p % n) * 18 + q % 18
    FF = np.stack([g(i, j), g(i + 1, j), g(i + 1, j + 1), g(i, j + 1)], -1).reshape(-1, 4)
    me = mesh(name, Q, FF)
    uv = me.uv_layers.new(name='布面')
    U = np.stack([np.stack([i, i + 1, i + 1, i], -1) / n * per, np.stack([j, j, j + 1, j + 1], -1) / 18 * w * 2], -1)
    uv.data.foreach_set('uv', U.reshape(-1).astype('float32'))
    return put(name, me, mat, col, f)


def strip(name, fit, x, z0, z1, w, t, mat, col, f, n=90):
    """正面竖着一条门襟"""
    z = np.linspace(z0, z1, n)
    A = []
    for s, l in ((-.5, .0004), (-.46, t), (.46, t), (.5, .0004)):
        A.append(fit(fit.front(x + s * w, z), l)[0])
    P = np.stack(A, 1)
    return put(name, mesh(name, P, grid_faces(n, 4), np.stack([np.tile(np.array([-.5, -.46, .46, .5]) * w, n), np.repeat(z, 4)], -1)), mat, col, f)


def buttons(fit, x, zs, mat, thread, col, f, r=.0055, t=.0022, lift=.0022):
    prof = [(0, 0), (r * .92, 0), (r, t * .35), (r * .96, t * .9), (r * .80, t), (r * .68, t * .62), (0, t * .62)]
    a = np.linspace(0, 2 * np.pi, 28, endpoint=False)
    B = np.array([[(np.cos(q) * u, np.sin(q) * u, v) for u, v in prof] for q in a])
    me = mesh('扣子', B, grid_faces(28, len(prof), True))
    from mathutils import Matrix
    for z in np.atleast_1d(zs):
        p, n = fit(fit.front(x, z), lift)
        n = unit(n[0])
        e = unit(np.cross([0, 0, 1], n))
        M = np.stack([e, np.cross(n, e), n], -1)
        o = put('扣子', me, mat, col, f, tuple(p[0]))
        o.rotation_mode = 'QUATERNION'
        q = Matrix(M.tolist()).to_quaternion()
        o.rotation_quaternion = q
        th = Merge()
        for a in (45, 135):
            c, s = np.cos(np.radians(a)) * r * .34, np.sin(np.radians(a)) * r * .34
            A = np.array([[-c, -s, t * .45], [-c * .8, -s * .8, t * .95], [c * .8, s * .8, t * .95], [c, s, t * .45]])
            th.add(*tube(A, .00032, 6))
        o2 = put('扣子线', th.mesh('扣子线'), thread, col, f, tuple(p[0]))
        o2.rotation_mode = 'QUATERNION'
        o2.rotation_quaternion = q


def collar(name, h, d, k, mat, col, f, stand=.026, fall=.042, tip=.030, gap=.010, spread=.022, neck='neck01', round_=False, lift=.002, t=.0022, open_=0.0):
    """翻领：立一截再翻下来，前头两个领尖；round_ 小圆领"""
    P, F, R = d[f'{k}_P'].astype(float), d[f'{k}_F'], d[f'{k}_R']
    zt = h.j(neck)[2]
    L = min(loops(F), key=lambda l: np.linalg.norm(R[l].mean(0) - h.j(neck)))
    n = 220
    X, per = resample(P[L], n)
    Rr, _ = resample(R[L].astype(float), n)
    X = ring(X, 8)
    Rr = ring(Rr, 8)
    a = np.degrees(np.arctan2(Rr[:, 0] - 0, -(Rr[:, 1] - h.j(neck)[1])))           # 0 在正前
    o = np.argsort(a % 360)                                                       # 从前头左边绕一圈到右边，前头留口
    X, a = X[o], a[o]
    b = data()['B'][neck]
    up = unit(h.R[b] @ np.array([0, .12, 1.0]))
    c = X.mean(0)
    out = X - c
    out -= (out @ up)[:, None] * up
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    s = h.height / 1.7
    m = np.abs(a) * per / 360
    k_ = np.clip((np.abs(a) - np.degrees(gap / (per / 2 / np.pi))) / 40, 0, 1)
    front = 1 - ease(np.abs(a), 0, 58)                                             # 越靠前越往下、往外
    st = stand * s * (1 - .55 * front)
    fl = (fall + tip * front ** 2) * s
    if round_:
        fl = fl * np.sqrt(np.clip(1 - np.clip((14 - np.abs(a)) / 14, 0, 1) ** 2, .02, 1))
    pr = [(0, .0, 0), (.001, .55, 0), (.0025, 1, 0), (.0055, 1.10, 0), (.0085, 1.02, .08), (.012, 1, .30), (.016, 1, .55), (.020, 1, .80), (.023, 1, 1.0)]
    rows = []
    for w, v, q in pr:
        sp = spread * s * (q ** .8) * (1 + .35 * front)
        rows.append(X + out * np.broadcast_to(lift + w * s * .55 + sp, n)[:, None] + up * (st * v - fl * q)[:, None])
    Q = np.stack(rows, 1)
    side = np.cross(up, out)
    sl = np.array([p[2] for p in pr]) ** 1.2                                        # 领尖往两边撇
    Q += (side * (np.sign((side * out[np.argmin(np.abs(a))]).sum(1)) * -1 * front ** 3)[:, None])[:, None] * (.020 * s * (0 if round_ else 1)) * sl[None, :, None]
    keep = np.abs(a) > gap * 360 / per
    Q = Q[keep]
    # 别扎进衣服里
    bv = BVHTree.FromPolygons(P.tolist(), F.tolist())
    for i in range(Q.shape[0]):
        for j in range(4, Q.shape[1]):
            q, nn, _, dist = bv.find_nearest(Q[i, j])
            sd = (Q[i, j] - np.array(q)) @ np.array(nn)
            want = lift + .0015 + (.0035 if j < 7 else .001)
            if sd < want and dist < .04:
                Q[i, j] += np.array(nn) * (want - sd)
    n2 = len(Q)
    me = mesh(name, Q, grid_faces(n2, len(pr)), np.stack([np.repeat(np.linspace(0, per, n2), len(pr)), np.tile(np.linspace(0, .06, len(pr)), n2)], -1))
    ob = put(name, me, mat, col, f)
    q = ob.modifiers.new('细分', 'SUBSURF')
    q.levels = q.render_levels = 1
    q = ob.modifiers.new('厚', 'SOLIDIFY')
    q.thickness, q.offset = t, 0
    return ob


def vest(h, d, k, mats, col, f, vneck=.17, hem=-.050, thick=.0045):
    """格子开衫毛背心：从模拟好的衬衫上剪一块，抹平小褶，垫起来，边上收罗纹"""
    knit, rib, btn, thread = mats
    R, P, F, part = d[f'{k}_R'].astype(float), d[f'{k}_P'].astype(float), d[f'{k}_F'], d[f'{k}_part']
    s = h.height / 1.7
    c = R[F].mean(1)
    sh = abs(h.j('upperarm01.L')[0])
    zn = h.j('neck01')[2]
    fr = (c[:, 1] < h.j('neck01')[1] + .005) & (normals(R, F)[F].mean(1)[:, 1] < .25)      # 前片（后领口别也剪成 V）
    v = np.where(fr, zn - vneck * s + np.abs(c[:, 0]) * vneck / .068, 9)            # V 领
    nk = np.hypot(c[:, 0], (c[:, 1] - h.j('neck01')[1]) * .9) > .078 * s
    nk |= ~fr & (c[:, 2] < zn + .004)                                            # 后领口齐着脖子根
    arm = (np.abs(c[:, 0]) < sh * (.99 - .10 * np.exp(-((c[:, 2] - zn + .16 * s) / (.09 * s)) ** 2))) | (c[:, 2] < zn - .30 * s)                                # 胯比肩膀宽的地方别剪掉
    keep = (c[:, 2] < v) & nk & arm & (c[:, 2] > h.j('upperleg01.L')[2] + hem * s) & ((part[F] == 1).sum(1) < 3)
    G = F[keep]
    # 只留最大一块
    lab = np.arange(len(P))
    for _ in range(400):
        m = lab[G].min(1)
        old = lab.copy()
        np.minimum.at(lab, G.ravel(), np.repeat(m, 4))
        if (old == lab).all():
            break
    r = np.bincount(lab[G[:, 0]]).argmax()
    G = G[lab[G[:, 0]] == r]
    u, inv = np.unique(G, return_inverse=True)
    G = inv.reshape(G.shape)
    Q, Rq, uv = P[u], R[u], d[f'{k}_UV'][u]
    for l in loops(G):                                                          # 剪出来的锯齿边抹顺
        Q[l], Rq[l] = ring(Q[l], 60), ring(Rq[l], 60)
    Q = laplace(Q, G, 14, .5)
    Q = Q + normals(Q, G) * .006 * s
    bv = BVHTree.FromPolygons(P.tolist(), F.tolist())
    for it in range(4):
        N = normals(Q, G)
        for i in range(len(Q)):
            q, nn, _, dist = bv.find_nearest(Q[i])
            sd = (Q[i] - np.array(q)) @ np.array(nn)
            if sd < .005 * s:
                Q[i] += np.array(nn) * (.005 * s - sd)
        if it < 3:
            Q = laplace(Q, G, 3, .5)
    l = min((x for x in loops(G) if len(x) > 30), key=lambda x: Rq[x, 2].mean())        # 罗纹收着下摆：把波浪拉平
    ax = unit(h.R[data()['B']['spine05']] @ np.array([0, 0, 1.0]))
    dl = ((ring(Q[l], 160) - Q[l]) @ ax)[:, None] * ax + normals(Q, G)[l] * .004      # 只把高低拉平，不往里缩
    dd = ((Rq[:, None, :] - Rq[l][None]) ** 2).sum(-1)
    j = dd.argmin(1)
    Q = Q + dl[j] * (1 - ease(np.sqrt(dd[np.arange(len(Q)), j]), 0, .075 * s))[:, None]
    for _ in range(2):                                                          # 拉平以后又陷进衬衫里的，再垫出来
        for i in range(len(Q)):
            q, nn, _, dist = bv.find_nearest(Q[i])
            sd = (Q[i] - np.array(q)) @ np.array(nn)
            if sd < .006 * s and dist < .03:
                Q[i] += np.array(nn) * (.006 * s - sd)
        Q = laplace(Q, G, 1, .3)
    D = {'背心_P': Q, '背心_F': G, '背心_UV': uv, '背心_part': np.zeros(len(Q), int), '背心_R': Rq}
    from characters.build import garment
    garment('父亲', D, '背心', knit, col, f, thick, height=1.72)
    for L in loops(G):
        if len(L) < 30:
            continue
        z = Rq[L, 2].mean()
        hemline = z < h.j('spine04')[2]
        band('罗纹', Q, G, L, .058 * s if hemline else .024 * s, .0085, rib, col, f, into=.30 if hemline else .45, n=420, sm=60 if hemline else 30, off=.003, axis=-unit(h.R[data()['B']['spine05']] @ np.array([0, 0, 1.0])) if hemline else None)
    fit = Fit(D, '背心')
    z0, z1 = h.j('upperleg01.L')[2] + (hem - .005) * s, zn - (vneck - .012) * s
    strip('门襟', fit, .0, z0, z1, .030 * s, .0052, rib, col, f)
    buttons(fit, .0, np.linspace(z0 + .02, z1 - .015, 6), btn, thread, col, f, r=.0085, t=.0035, lift=.0052)
    return fit


# ------------------------------------------------------------ 鞋袜
def foot_frame(h, s):
    """脚底坐标架：原点在脚后跟底下，x 朝脚尖，z 朝上"""
    z = data()
    b = z['B'][f'foot.{s}']
    V = h.V
    F = z['F'][z['G'] == 0]
    lead = z['W_i'][np.arange(len(V)), z['W_w'].argmax(1)]
    ft = [i for n, i in z['B'].items() if n.startswith(('foot', 'toe')) and n.endswith(s)]
    P = V[np.unique(F)][np.isin(lead[np.unique(F)], ft)]
    d = unit((h.j(f'toe2-1.{s}') - h.j(f'foot.{s}')) * [1, 1, 0])
    y = np.array([-d[1], d[0], 0])
    q = P @ d
    lo = P[P[:, 2] < P[:, 2].min() + .03]
    L = q.max() - q.min()
    yy = lo @ y
    ankle = h.j(f'foot.{s}')
    o = d * q.min() + y * ((lo @ y)[np.abs(lo @ d - q.min()) < L * .25].mean())
    o[2] = P[:, 2].min()
    M = np.stack([d, y, [0, 0, 1.0]], -1)
    return dict(o=o, M=M, L=L, W=(yy.max() - yy.min()), b=b, mid=(yy.max() + yy.min()) / 2 - o @ y, ankle=(ankle - o) @ M, sg=1 if s == 'L' else -1)


def to_world(h, fr, X):
    """脚架子里的点 → 摆好姿势"""
    P = fr['o'] + X @ fr['M'].T
    b = fr['b']
    return (h.R[b] @ (P - h.H[b]).T).T + h.O[b]


def outline(t, W, sg, toe=.42):
    """鞋底的里外两边（t：0 脚跟 … 1 脚尖）。sg：左脚 1（大脚趾在里面）"""
    heel = np.sqrt(np.clip(1 - np.clip((.13 - t) / .13, 0, 1) ** 2, 0, 1))
    tip = np.sqrt(np.clip(1 - np.clip((t - .74) / .26, 0, 1) ** 2.3, 0, 1))
    wo = W * (.36 + .16 * ease(t, .15, .62)) * heel * tip                      # 外侧
    wi = W * (.35 + .12 * ease(t, .30, .72) - .06 * np.exp(-((t - .42) / .16) ** 2)) * heel * tip
    return wo, wi


def shoe(h, s, kind, mats, col, f):
    """kind：cloth 黑布鞋、strap 带襻布鞋、sneaker 运动鞋、sandal 凉鞋"""
    up, sole, extra = mats
    fr = foot_frame(h, s)
    sg = fr['sg']
    L0 = fr['L']
    pad = .012 * h.height / 1.7
    L, W = L0 + 2 * pad * .8, fr['W'] + (.010 if kind != 'sneaker' else .018)
    x0 = -pad * .8
    th = {'cloth': .012, 'strap': .011, 'sneaker': .026, 'sandal': .014}[kind] * (h.height / 1.7) ** .5
    n = 70
    t = np.linspace(0, 1, n) ** 1.0
    t = .5 - .5 * np.cos(np.pi * t)
    wo, wi = outline(t, W, sg)
    # 左脚：外侧在 +y（人的左边）吗：脚尖朝 -y(世界)，M 的 y 轴 = z×d；左脚外侧是 +x(世界)
    lat = np.sign((fr['M'][:, 1] @ np.array([1.0, 0, 0])) * sg)                   # +1：局部 +y 是外侧
    yo, yi = lat * wo + fr['mid'] * .5, -lat * wi + fr['mid'] * .5
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    ca, sa = np.cos(a), np.sin(a)
    yy = lambda k=1.0: (np.where(ca[None] >= 0, yo[:, None], yi[:, None]) * np.abs(ca[None]) ** .5 * k)
    X = x0 + t * L
    # 鞋底：上下两圈
    rock = .010 * ease(t, .72, 1.0) * (L / .27)
    m = Merge()
    rings = []
    e_ = .004 if kind == 'sneaker' else .0025
    for z, k in ((-th, .94), (-th * .9, 1.0), (-th * .12, 1.0), (0, .97)):
        rings.append(np.stack([X * 1.0, yo * k * 1.015, rock + z], -1))
    R2 = []
    for i, (z, k) in enumerate(((-th, .94), (-th * .88, 1.01), (-th * .5, 1.0), (-th * .12, 1.01), (0, .96))):
        A = np.stack([X, yo * k, rock + z], -1)
        B = np.stack([X, yi * k, rock + z], -1)[::-1][1:-1]
        R2.append(np.concatenate([A, B]))
    R2 = np.array(R2)
    k = R2.shape[1]
    c0, c1 = R2[0].mean(0), R2[-1].mean(0)
    i, j = np.meshgrid(np.arange(len(R2) - 1), np.arange(k), indexing='ij')
    g = lambda p, q: p * k + q % k
    FF = np.stack([g(i, j), g(i, j + 1), g(i + 1, j + 1), g(i + 1, j)], -1).reshape(-1, 4)
    # 上下盖：左右边对着连
    cap = []
    for r in (0, len(R2) - 1):
        for q in range(n - 1):
            a_, b_ = q, q + 1
            c_, d_ = (k - (q + 1)) % k, (k - q) % k
            c_ = c_ if q + 1 < n - 1 else n - 1
            d_ = d_ if q > 0 else 0
            cap.append([g(r, a_), g(r, b_), g(r, c_), g(r, d_)])
    S = to_world(h, fr, R2.reshape(-1, 3))
    cap = [c for c in cap if len(set(c)) == 4]
    o = put('鞋底', mesh('鞋底', S, np.concatenate([FF, np.array(cap)])), sole, col, f)
    # 鞋帮：从鞋底边往上兜，鞋口开在脚背
    H = {'cloth': (.052, .036), 'strap': (.050, .032), 'sneaker': (.074, .052), 'sandal': (0, 0)}[kind]
    q = h.height / 1.7
    if kind != 'sandal':
        op = {'cloth': .54, 'strap': .60, 'sneaker': .47}[kind]                   # 鞋口开到哪
        toeh = .040 * q ** .8
        v = np.linspace(0, 1, 15)
        G = []
        for i in range(n):
            tt = t[i]
            top = np.interp(tt, [0, .12, .35, op, 1], [H[0] * q * 1.12, H[0] * q, H[1] * q * .95, H[1] * q * 1.15, .004])
            if tt > op:                                                       # 盖住脚背、脚趾
                top = max(toeh * np.sqrt(max(1 - ((tt - op) / (1 - op)) ** 2.6, 0)) * np.interp(tt, [op, op + .2], [1.42 if kind == 'sneaker' else 1.25, 1.05]), .003)
            row = []
            closed = ease(tt, op - .02, op + .015)
            for sd in (1, -1):
                w = yo[i] if sd == 1 else yi[i]
                rr = []
                for vv in v:
                    ph = vv * np.pi / 2
                    y_open = w * (1.02 - .16 * vv ** 2)                              # 开口段：竖起来略往里收
                    z_open = top * vv
                    y_cl, z_cl = w * 1.02 * np.cos(ph) ** .72, top * np.sin(ph) ** .9
                    rr.append([X[i], y_open + (y_cl - y_open) * closed, rock[i] + z_open + (z_cl - z_open) * closed])
                row += rr if sd == 1 else rr[::-1][0 if tt <= op else 0:]
            G.append(row)
        G = np.array(G)
        nv = G.shape[1]
        FF = []
        for i in range(n - 1):
            for j in range(nv - 1):
                if j == len(v) - 1 and t[i + 1] <= op + .012:
                    continue
                FF.append([i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j])
        Q = to_world(h, fr, G.reshape(-1, 3))
        me = mesh('鞋帮', Q, np.array(FF))
        o = put('鞋帮', me, up, col, f)
        z = o.modifiers.new('厚', 'SOLIDIFY')
        z.thickness, z.offset = .0028, -1
        z = o.modifiers.new('细分', 'SUBSURF')
        z.levels = z.render_levels = 1
        # 鞋口滚边
        i0 = np.nonzero(t <= op + .012)[0]
        A = G[i0, len(v) - 1]
        B = G[i0, len(v)][::-1]
        E = to_world(h, fr, np.concatenate([A, B]))
        E = ring(resample(E, 90)[0], 2)
        curve_tube('滚边', np.r_[E, E[:2]], .0017 if kind != 'sneaker' else .0034, extra if kind == 'cloth' else up, col, f)
        if kind == 'strap':
            i = np.argmin(np.abs(t - .40))
            p, r = G[i, len(v) - 1], G[i, len(v)]
            u = np.linspace(0, 1, 24)[:, None]
            C = p + (r - p) * u + np.array([0, 0, 1]) * np.sin(u * np.pi) * .030 * q + [0, 0, -.004]
            ribbon('鞋襻', to_world(h, fr, C), fr['M'][:, 0] @ h.R[fr['b']].T, .012 * q, .002, up, col, f)
        if kind == 'sneaker':
            for i_, tt in enumerate(np.linspace(op + .02, op + .20, 5)):                # 鞋带
                i = np.argmin(np.abs(t - tt))
                for sl in (-1, 1):
                    u = np.linspace(-1, 1, 14)
                    j = np.round((len(v) - .5) + u * 4.2).astype(int)
                    C = G[np.clip(i + np.round(sl * u * 2).astype(int), 0, n - 1), np.clip(j, 0, nv - 1)] + [0, 0, .0035]
                    curve_tube('鞋带', to_world(h, fr, C), .0021, extra, col, f)
            u = np.linspace(0, 2 * np.pi, 30)
            for sl in (-1, 1):
                C = np.stack([x0 + (op + .02) * L + .012 * np.sin(u) * sl * .6, sl * .014 * (1 - np.cos(u)) * 1.1, H[1] * q * 1.25 + rock[0] + .010 * np.sin(u * .5) - .012 * (1 - np.cos(u)) * .5], -1)
                curve_tube('鞋带结', to_world(h, fr, C), .0021, extra, col, f)
    else:                                                                  # 凉鞋：前后几道皮带
        def over(tt, hh, w_=.013, lean=0.0):
            i = np.argmin(np.abs(t - tt))
            u = np.linspace(0, np.pi, 30)
            y = np.where(np.cos(u) >= 0, yo[i], yi[i]) * np.abs(np.cos(u)) ** .6 * 1.04
            C = np.stack([X[i] + lean * np.sin(u), y, rock[i] + hh * q * np.sin(u) ** .75 - .003], -1)
            ribbon('皮带', to_world(h, fr, C), fr['M'][:, 0] @ h.R[fr['b']].T, w_ * q ** .5, .0024, up, col, f)
        over(.80, .034), over(.70, .042), over(.60, .050, .010)
        i = np.argmin(np.abs(t - .30))
        u = np.linspace(0, np.pi, 30)
        C = np.stack([x0 + .30 * L - .34 * L * np.sin(u) ** .5 * 0 + (-.30 * L - .004) * np.sin(u) ** .45, np.where(np.cos(u) >= 0, yo[i], yi[i]) * np.sign(np.abs(np.cos(u))) * np.abs(np.cos(u)) ** .5, .030 * q + .008 * np.sin(u)], -1)
        ribbon('后带', to_world(h, fr, C), h.R[fr['b']] @ np.array([0, 0, 1.0]), .012 * q ** .5, .0024, up, col, f)
        over(.34, .062, .010, .02)
    return fr


def curve_tube(name, P, r, mat, col, f):
    P = np.asarray(P, float)
    return put(name, mesh(name, *tube(P, r, 8)), mat, col, f)


def ribbon(name, C, side, w, t, mat, col, f):
    """一条扁带子：中线 C，side 是带子宽的方向"""
    C = np.asarray(C, float)
    T = np.gradient(C, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    S = np.asarray(side, float) - (T @ np.asarray(side, float))[:, None] * T
    S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-9)
    N = np.cross(T, S)
    a = np.array([(-.5, -.5), (-.5, .5), (.5, .5), (.5, -.5), (-.5, -.5)])
    P = np.stack([C + S * u * w + N * v * t for u, v in a], 1)
    o = put(name, mesh(name, P, grid_faces(len(C), 5)), mat, col, f)
    b = o.modifiers.new('倒角', 'BEVEL')
    b.width, b.segments, b.limit_method = t * .3, 2, 'ANGLE'
    return o
