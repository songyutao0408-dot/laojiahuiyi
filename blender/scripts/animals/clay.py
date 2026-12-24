"""捏动物：一块块椭球、骨节按平滑并集融成一个身子（SDF），再抽出四边面；毛、羽毛按每块的走向长。

坐标：米，脚底 z=0，脸朝 -y。
"""
import bpy
import numpy as np

from core.util import fbm


def _unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Clay:
    def __init__(self, k=.03):
        self.k, self.prims, self.pinch = k, [], []

    def bone(self, pts, rad, k=None, tag=0, flat=(1, 1, 1), both=False, flow=None):
        """沿折线的一串粗细变化的骨节；both：左右各一个；flat：压扁的比例（在世界轴上）"""
        P, R = np.asarray(pts, float), np.broadcast_to(np.asarray(rad, float), len(pts))
        for s in ((1, -1) if both else (1,)):
            Q = P * [s, 1, 1]
            for a, b, r0, r1 in zip(Q[:-1], Q[1:], R[:-1], R[1:]):
                self.prims.append(('b', a, b, r0, r1, self.k if k is None else k, tag, np.asarray(flat, float), flow))
        return self

    def blob(self, c, r, rot=None, k=None, tag=0, both=False, flow=(0, 1, 0)):
        """椭球；rot：绕 x 轴转多少度（正：前头低）"""
        c, r = np.asarray(c, float), np.asarray(r, float)
        t = np.radians(rot or 0)
        M = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
        for s in ((1, -1) if both else (1,)):
            self.prims.append(('e', c * [s, 1, 1], r, M, None, self.k if k is None else k, tag, None, flow))
        return self

    def cut(self, pts, rad, k=.01, both=False):
        P, R = np.asarray(pts, float), np.broadcast_to(np.asarray(rad, float), len(pts))
        for s in ((1, -1) if both else (1,)):
            for a, b, r0, r1 in zip(P[:-1] * [s, 1, 1], P[1:] * [s, 1, 1], R[:-1], R[1:]):
                self.pinch.append((a, b, r0, r1, k))
        return self

    @staticmethod
    def _bone(X, a, b, r0, r1, flat=np.ones(3)):
        d = b - a
        t = np.clip(((X - a) @ d) / max(d @ d, 1e-12), 0, 1)
        return np.linalg.norm((X - a - t[:, None] * d) / flat, axis=1) - (r0 + (r1 - r0) * t)

    def dist(self, X):
        D = np.full(len(X), 1e3)
        for p in self.prims:
            if p[0] == 'b':
                d = self._bone(X, p[1], p[2], p[3], p[4], p[7]) * p[7].min()
            else:
                q = (X - p[1]) @ p[3]
                n = np.linalg.norm(q / p[2], axis=1)
                d = n * (n - 1) / np.maximum(np.linalg.norm(q / p[2] ** 2, axis=1), 1e-9)
            k = p[5]
            h = np.maximum(k - np.abs(D - d), 0) / k
            D = np.minimum(D, d) - h ** 3 * k / 6
        for a, b, r0, r1, k in self.pinch:
            d = -self._bone(X, a, b, r0, r1)
            h = np.maximum(k - np.abs(D - d), 0) / k
            D = np.maximum(D, d) + h ** 3 * k / 6
        return D

    def grad(self, X, e=.0015):
        return _unit(np.stack([self.dist(X + e * i) - self.dist(X - e * i) for i in np.eye(3)], -1))

    def mesh(self, cell=.006, bump=0.0, bscale=30.0, seed=0):
        """抽面（surface nets），返回 (V, F 四边面)"""
        lo, hi = np.full(3, 1e9), np.full(3, -1e9)
        for p in self.prims:
            for c, r in (((p[1], p[3]), (p[2], p[4])) if p[0] == 'b' else ((p[1], p[2].max()),)):
                lo, hi = np.minimum(lo, c - r), np.maximum(hi, c + r)
        lo, hi = lo - cell * 4, hi + cell * 4
        ax = [np.arange(l, h, cell) for l, h in zip(lo, hi)]
        S = tuple(map(len, ax))
        # 先粗后细：离面远的不细算
        G = np.stack(np.meshgrid(*[a[::4] for a in ax], indexing='ij'), -1)
        c = self.dist(G.reshape(-1, 3)).reshape(G.shape[:3])
        near = np.abs(c) < cell * 4 * 1.9
        D = np.repeat(np.repeat(np.repeat(c, 4, 0), 4, 1), 4, 2)[:S[0], :S[1], :S[2]].copy()
        from numpy.lib.stride_tricks import sliding_window_view
        m = np.pad(near, 1)
        m = sliding_window_view(m, (3, 3, 3)).any((3, 4, 5))
        M = np.repeat(np.repeat(np.repeat(m, 4, 0), 4, 1), 4, 2)[:S[0], :S[1], :S[2]]
        i = np.argwhere(M)
        X = np.stack([ax[q][i[:, q]] for q in range(3)], -1)
        d = np.concatenate([self.dist(x) for x in np.array_split(X, max(len(X) // 200000, 1))])
        if bump:
            d = d + bump * fbm(X * bscale + seed * 7.1, 1, 3)
        D[M] = d
        V, F = nets(D)
        V = lo + V * cell
        return V, F

    def owner(self, X):
        """每个点最靠近哪块：返回 (块号, 沿块走的方向, tag)"""
        Ds = []
        for p in self.prims:
            if p[0] == 'b':
                Ds.append(self._bone(X, p[1], p[2], p[3], p[4], p[7]))
            else:
                q = (X - p[1]) @ p[3]
                n = np.linalg.norm(q / p[2], axis=1)
                Ds.append(n * (n - 1) / np.maximum(np.linalg.norm(q / p[2] ** 2, axis=1), 1e-9))
        Ds = np.array(Ds)
        w = np.exp(-(Ds - Ds.min(0)) / .012)
        w /= w.sum(0)
        fl = np.array([_unit(p[8]) if p[8] is not None else _unit(p[2] - p[1]) for p in self.prims])
        return Ds.argmin(0), _unit(np.einsum('ij,ik->jk', w, fl)), w


def nets(D):
    """surface nets：D<0 是里面"""
    s = D < 0
    c = np.zeros(tuple(n - 1 for n in D.shape), int)
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                c += s[i:D.shape[0] - 1 + i, j:D.shape[1] - 1 + j, k:D.shape[2] - 1 + k]
    cells = np.argwhere((c > 0) & (c < 8))
    idx = np.full(c.shape, -1)
    idx[tuple(cells.T)] = np.arange(len(cells))
    P, W = np.zeros((len(cells), 3)), np.zeros(len(cells))
    for ax in range(3):
        o = [q for q in range(3) if q != ax]
        for i in (0, 1):
            for j in (0, 1):
                a = cells.copy()
                a[:, o[0]] += i
                a[:, o[1]] += j
                b = a.copy()
                b[:, ax] += 1
                da, db = D[tuple(a.T)], D[tuple(b.T)]
                m = (da < 0) != (db < 0)
                t = np.where(m, da / np.where(m, da - db, 1), 0)
                x = a.astype(float)
                x[:, ax] += t
                P += x * m[:, None]
                W += m
    P /= W[:, None]
    F = []
    for ax in range(3):
        o = [(ax + 1) % 3, (ax + 2) % 3]
        a = np.argwhere(np.take(s, range(D.shape[ax] - 1), ax) != np.take(s, range(1, D.shape[ax]), ax))
        a = a[(a[:, o[0]] > 0) & (a[:, o[1]] > 0) & (a[:, o[0]] < D.shape[o[0]] - 1) & (a[:, o[1]] < D.shape[o[1]] - 1)]
        q = []
        for i, j in ((0, 0), (1, 0), (1, 1), (0, 1)):
            b = a.copy()
            b[:, o[0]] -= 1 - i
            b[:, o[1]] -= 1 - j
            q.append(idx[tuple(b.T)])
        q = np.stack(q, -1)
        fl = ~s[tuple(a.T)]
        q[fl] = q[fl][:, ::-1]
        F.append(q)
    F = np.concatenate(F)
    return P, F[(F >= 0).all(1)]


def sample(V, F, n, rng, dens=None):
    """在面上均匀撒点；dens(X) 0..1 疏密"""
    A = np.linalg.norm(np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]]), axis=1)
    if dens is not None:
        A = A * dens(V[F].mean(1))
    i = rng.choice(len(F), n, p=A / A.sum())
    u, v = rng.random(n)[:, None], rng.random(n)[:, None]
    q = V[F[i]]
    P = (q[:, 0] * (1 - u) + q[:, 1] * u) * (1 - v) + (q[:, 3] * (1 - u) + q[:, 2] * u) * v
    N = _unit(np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]))
    return P, N


def fur(name, P, N, flow, L, lift, mat, col, parent, rng, color=None, r=.00011, k=5, droop=.35, mess=.18, tip=.25):
    """毛：贴着走向长。L 每根多长，lift 翘多高（0 贴着、1 竖着），color (n,3)"""
    n = len(P)
    T = _unit(flow - (flow * N).sum(1, keepdims=True) * N + rng.normal(size=(n, 3)) * mess)
    lift = np.broadcast_to(lift, n)[:, None]
    d = _unit(T * (1 - lift) + N * (lift + .12))
    X = np.zeros((n, k, 3))
    q = P - N * .001
    for j in range(k):
        X[:, j] = q
        d = _unit(d + (T * droop + np.array([0, 0, -droop * .35])) * .35)
        q = q + d * (L / (k - 1))[:, None]
    c = bpy.data.hair_curves.new(name)
    c.add_curves([k] * n)
    c.position_data.foreach_set('vector', X.astype('float32').ravel())
    t = np.linspace(1, tip, k)
    c.points.foreach_set('radius', np.broadcast_to(np.broadcast_to(r, n)[:, None] * t, (n, k)).astype('float32').ravel())
    if color is not None:
        a = c.attributes.new('毛色', 'FLOAT_COLOR', 'CURVE')
        a.data.foreach_set('color', np.c_[color, np.ones(n)].astype('float32').ravel())
    c.materials.append(mat)
    o = bpy.data.objects.new(name, c)
    o.parent = parent
    col.objects.link(o)
    return o
