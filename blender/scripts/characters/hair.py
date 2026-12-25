"""头发、眉毛、睫毛：一根一根的发丝（Cycles 曲线）。

在站直的头上长出来，再整个跟着头骨转过去；重力按转过去以后的方向算。
"""
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from characters.human import data, ease, group


def curves(name, P, r0, r1, mat, col, parent):
    """P：(根数, 点数, 3)"""
    n, k = P.shape[:2]
    c = bpy.data.hair_curves.new(name)
    c.add_curves([k] * n)
    c.position_data.foreach_set('vector', P.astype('float32').ravel())
    t = np.linspace(0, 1, k)
    r = np.asarray(r0).reshape(-1, 1) * (1 - t) + np.asarray(r1).reshape(-1, 1) * t
    c.points.foreach_set('radius', np.broadcast_to(r, (n, k)).astype('float32').ravel())
    c.materials.append(mat)
    o = bpy.data.objects.new(name, c)
    o.parent = parent
    col.objects.link(o)
    return o


BOB = [(0, .60), (35, .56), (60, .34), (80, .02), (100, -.15), (130, -.45), (180, -.62)]
TAIL = [(0, .62), (35, .58), (60, .36), (80, .06), (100, -.10), (130, -.42), (180, -.60)]


class Head:
    def __init__(self, h):
        self.h = h
        F = group('body')[0]
        z = data()
        self.eye = (h.j('eye.L') + h.j('eye.R')) / 2
        ok = h.V[F].mean(1)[:, 2] > h.j('neck02')[2]
        self.F = F[ok]
        u, inv = np.unique(self.F, return_inverse=True)
        self.V, self.F = h.V[u], inv.reshape(self.F.shape)
        self.top = self.V[:, 2].max()
        self.U = self.top - self.eye[2]                                # 眼到头顶
        self.c = np.array([0, (self.V[:, 1][self.V[:, 2] > self.eye[2]].min() + self.V[:, 1][self.V[:, 2] > self.eye[2]].max()) / 2, self.eye[2] + .25 * self.U])
        self.bvh = BVHTree.FromPolygons(self.V.tolist(), self.F.tolist())
        i = z['B']['head']
        self.R, self.H, self.O = h.R[i], h.H[i], h.O[i]
        g = self.R.T @ np.array([0, 0, -1.0]) * .4 + [0, 0, -.6]
        self.g = g / np.linalg.norm(g)                     # 转过去以后重力在头里的方向

    def az(self, P):
        """0 正前，±90 左右耳，180 正后"""
        return np.degrees(np.arctan2(P[:, 0] - self.c[0], -(P[:, 1] - self.c[1])))

    def u(self, P):
        return (P[:, 2] - self.eye[2]) / self.U

    def scalp(self, me, V, line):
        """头皮：发根底下染暗，头缝里不露白"""
        i = me.attributes.new('头皮', 'FLOAT', 'POINT')
        w = ease(self.u(V) - np.interp(np.abs(self.az(V)), *zip(*line)), -.03, .10) * ~self.ear(V) * (V[:, 2] > self.eye[2] - .9 * self.U)
        w = np.maximum(w, ease(self.u(V), .55, .80) * 1.12)
        i.data.foreach_set('value', w.astype('float32'))

    def roots(self, n, line, rng, soft=.05):
        """line：[(方位, 发际线高度 u)]；在发际线以上撒根"""
        a, b, c, d = (self.V[self.F[:, i]] for i in range(4))
        T = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        C = T.mean(1)
        L = lambda P: np.interp(np.abs(self.az(P)), *zip(*line))
        T = T[self.u(C) > L(C) - .15]
        A = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
        i = rng.choice(len(T), n * 2, p=A / A.sum())
        r = rng.random((n * 2, 2))
        r = np.where((r.sum(1) > 1)[:, None], 1 - r, r)
        P = T[i, 0] + r[:, :1] * (T[i, 1] - T[i, 0]) + r[:, 1:] * (T[i, 2] - T[i, 0])
        N = np.cross(T[i, 1] - T[i, 0], T[i, 2] - T[i, 0])
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        w = self.u(P) - L(P)
        keep = (w > soft * (rng.random(len(P)) ** 1.5 * 2 - .6)) & ~self.ear(P)
        return P[keep][:n], N[keep][:n]

    def ear(self, P):
        e = self.eye + [0, 0, -.18 * self.U]
        side = np.abs(P[:, 0]) > np.interp(self.u(P), [-1, .4], [.60, .60]) * self.V[:, 0].max()
        return side & (P[:, 1] > self.c[1] - .012) & (P[:, 1] < self.c[1] + .032) & (P[:, 2] < e[2] + .40 * self.U)

    def push(self, P, off):
        """推到头皮外面 off 以外"""
        for i in range(len(P)):
            q, n, _, d = self.bvh.find_nearest(P[i])
            s = (P[i] - np.array(q)) @ np.array(n)
            if s < off[i]:
                P[i] = P[i] + np.array(n) * (off[i] - s)
        return P

    def grow(self, P, N, L, k, field, off, stiff=.55, clump=.3, cut=None, rng=None, tang=None, crown=None):
        """field(P, t) → 发丝要走的方向；cut(P) → 到这个高度就剪断"""
        n = len(P)
        X = np.zeros((n, k, 3))
        X[:, 0] = P - N * .001
        d = N * .5 + field(P, 0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        step = (L / (k - 1))[:, None]
        q = P.copy()
        alive = np.ones(n, bool)
        for j in range(1, k):
            t = j / (k - 1)
            f = field(q, t)
            if tang is not None:                                          # 贴着头皮走：去掉扎进去、翘起来的分量
                nn = np.array([self.bvh.find_nearest(p)[1] for p in q])
                f = f / np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-9)
                f = f - (f * nn).sum(1, keepdims=True) * nn + nn * (tang * (1 - 1.7 * t))
            d = d * stiff + f / np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-9) * (1 - stiff)
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            o = off * min(1, t * 3.0)
            if crown is not None:                                         # 发旋那儿薄，往四周慢慢厚起来，头顶才是圆的
                o = o * (.12 + .88 * ease(np.linalg.norm((q - crown)[:, :2], axis=1), .0, .085))
            q2 = self.push(q + d * step, o)
            if cut is not None:
                alive &= q2[:, 2] > cut(q2)
                q2 = np.where(alive[:, None], q2, q + (q2 - q) * .02)
            dd = q2 - q
            m = np.linalg.norm(dd, axis=1, keepdims=True)
            d = np.where(m > 1e-7, dd / np.maximum(m, 1e-9), d)
            q = q2
            X[:, j] = q
        if clump and n > 60:                                             # 一绺一绺
            m = max(n // 38, 4)
            c = rng.choice(n, m, replace=False)
            from mathutils.kdtree import KDTree
            kd = KDTree(m)
            for i, v in enumerate(X[c, 0]):
                kd.insert(v, i)
            kd.balance()
            g = c[[kd.find(p)[1] for p in X[:, 0]]]
            t = np.linspace(0, 1, k)[None, :, None] ** 1.4
            X += (X[g] - X) * t * clump * (.3 + .7 * rng.random((n, 1, 1)))
        X += (rng.normal(size=(n, 1, 3)) * .0016 + rng.normal(size=(n, k, 3)) * .0003) * np.linspace(0, 1, k)[None, :, None]
        return X

    def posed(self, X):
        return ((X.reshape(-1, 3) - self.H) @ self.R.T + self.O).reshape(X.shape)

    # -------------------------------------------------------- 发型
    def short(self, n, line, top, side, mat, col, f, back=1.0, rise=.35, seed=0, whorl=None, name='头发', clump=.35, r=.00012, part=None):
        """短发。back：头顶往后梳（1）还是往前趴（-1）；whorl：从头顶旋往四周"""
        rng = np.random.default_rng(seed)
        P, N = self.roots(n, line, rng)
        a, u = np.abs(self.az(P)), self.u(P)
        w = ease(u, .45, .85)
        L = (side + (top - side) * w) * (.75 + .5 * rng.random(len(P)))
        if part is not None:                                                      # 前头长、头顶往后渐短，后脑勺才不翘
            L *= 1 - .62 * ease(P[:, 1] - self.c[1], -.035, .035)
        hw = whorl if whorl is not None else self.c + [.01, .045 * self.U / .115, self.U]

        def field(Q, t):
            uq = self.u(Q)
            wq = ease(uq, .4, .8)[:, None]
            up = np.zeros_like(Q)
            up[:, 2] = 1
            if back > 0 and part is not None:                                 # 偏分：头缝在一边，长的那边斜着往后梳
                x = (Q[:, 0] - part) / .02
                tp = np.stack([np.where(x > 0, .75, -.85) * np.clip(np.abs(x), .25, 1), np.full(len(Q), .80), rise * (1 - 1.6 * t) * (1 - 1.5 * ease(Q[:, 1] - self.c[1], -.02, .05))], -1)
            elif back > 0:
                tp = np.stack([(Q[:, 0] - .015) * 5.0, np.ones(len(Q)), np.full(len(Q), rise * (1 - 1.6 * t))], -1)
            else:
                tp = Q - hw
                tp /= np.maximum(np.linalg.norm(tp, axis=1, keepdims=True), 1e-6)
                tp = tp + up * (rise * (1 - 1.5 * t)) + np.array([0, -.25, 0])
            sd = np.stack([np.sign(Q[:, 0]) * .28, np.full(len(Q), .45 if back > 0 else -.15), np.full(len(Q), -.9)], -1)
            return tp * wq + sd * (1 - wq)
        off = .0012 + rng.random(len(P)) * np.interp(w, [0, 1], [.005, .012 if back > 0 else .009])
        X = self.grow(P, N, L, 8, field, off, .45, clump, None, rng, tang=rise * .8)
        return curves(name, self.posed(X), np.full(len(X), r), np.full(len(X), r * .35), mat, col, f)

    def bob(self, n, mat, col, f, brow=.20, low=-.98, seed=0, name='头发'):
        """齐耳短发：前头齐眉刘海，两边和后头剪得齐齐的"""
        rng = np.random.default_rng(seed)
        line = BOB
        P, N = self.roots(n, line, rng)
        a = np.abs(self.az(P))
        fr = (a < 36 + 14 * rng.random(len(P))) & (P[:, 1] < self.c[1] - .02)
        crown = np.array([0, self.c[1] + .012, self.top])
        L = np.where(fr, .125, .27) * self.U / .115
        s = self.U / .115

        def field(Q, t):
            o = Q - crown
            o[:, 2] = 0
            o /= np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-6)
            o[~fr, 1] += .35 * ease(np.abs(o[~fr, 0]), .0, .8) * ease(-o[~fr, 1], -.5, .3)
            over = ease(self.u(Q), .1, .75)[:, None]
            tuck = ease(self.u(Q), low + .45, low)[:, None] * ~fr[:, None]
            return o * (over * .9 + .06) + self.g * (1.15 - .5 * over) - o * tuck * .5

        def cut(Q):
            z = np.where(fr | (np.abs(self.az(Q)) < 40), brow, low + .10 * ease(np.abs(self.az(Q)), 110, 180)) + .035 * np.sin(np.arange(len(Q)) * 12.9898) * .8
            return self.eye[2] + z * self.U
        off = (.002 + rng.random(len(P)) ** .8 * np.where(fr, .010, .017)) * s
        X = self.grow(P, N, L * (1 + .05 * rng.random(len(P))), 13, field, off, .5, .16, cut, rng, crown=crown)
        return curves(name, self.posed(X), np.full(len(X), .00010), np.full(len(X), .00006), mat, col, f)

    def ponytail(self, n, mat, tie, col, f, seed=0, length=.30, brow=.20):
        """马尾辫：头发往后拢到一处用红头绳扎住，前头齐刘海"""
        rng = np.random.default_rng(seed)
        line = TAIL
        s = self.U / .115
        P, N = self.roots(n, line, rng)
        a = np.abs(self.az(P))
        fr = (a < 40) & (self.u(P) < .90 - .16 * rng.random(len(P)))
        # 扎的地方：后脑勺偏上
        q, nn, _, _ = self.bvh.find_nearest((0, self.c[1] + .30, self.eye[2] + .30 * self.U))
        q, nn = np.array(q), np.array(nn)
        K = q + nn * .012 * s

        def bf(Q, t):
            o = Q - np.array([0, self.c[1] + .01, self.top])
            o[:, 2] = 0
            o /= np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-6)
            return o * ease(self.u(Q), .3, .8)[:, None] + self.g
        cut = lambda Q: self.eye[2] + (brow + .03 * np.sin(np.arange(len(Q)) * 12.9898)) * self.U
        X1 = self.grow(P[fr], N[fr], np.full(fr.sum(), .115 * s), 11, bf, (.002 + rng.random(fr.sum()) * .008) * s, .5, .25, cut, rng)
        B, BN = P[~fr], N[~fr]
        k = 10
        X2 = np.zeros((len(B), k, 3))
        off = (.0015 + rng.random(len(B)) * .005) * s
        jt = rng.normal(size=(len(B), 3)) * .003 * s
        q2 = B.copy()
        X2[:, 0] = B - BN * .001
        for j in range(1, k):                                         # 贴着头皮往扎的地方走
            t = j / (k - 1)
            q2 = q2 + (K + jt - q2) / (k - j)
            q2 = self.push(q2.copy(), off * min(1, t * 3) * (1 if j < k - 1 else 0))
            X2[:, j] = q2
        m = int(n * .55)
        k = 14
        X3 = np.zeros((m, k, 3))
        ang, rad = rng.random(m) * 2 * np.pi, np.sqrt(rng.random(m))
        e1 = np.array([1.0, 0, 0])
        e2 = np.cross(nn, e1)
        ob = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2
        d = np.tile(nn, (m, 1)) + ob * .15
        x = K + ob * rad[:, None] * .006 * s
        Lm = length * s * (.72 + .28 * rng.random(m))
        for j in range(k):
            X3[:, j] = x
            t = j / (k - 1)
            d = d * .78 + (self.g * 1.0 + ob * rad[:, None] * (.35 - .55 * t)) * .22
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            x = x + d * (Lm / (k - 1))[:, None]
            x = self.push(x, np.full(m, .006 * s)) if j < 8 else x
        X3 += (rng.normal(size=(m, 1, 3)) * .003 * np.linspace(0, 1, k)[None, :, None])
        for nm, X in (('刘海', X1), ('拢发', X2), ('马尾', X3)):
            curves(nm, self.posed(X), np.full(len(X), .00010), np.full(len(X), .00006), mat, col, f)
        T = np.linspace(0, 2 * np.pi * 5, 160)                         # 红头绳：绕五圈，再打个小结
        C = K + nn * ((T / T[-1] - .5) * .011 * s)[:, None] + (np.cos(T)[:, None] * e1 + np.sin(T)[:, None] * e2) * .0085 * s
        curves('红头绳', self.posed(C[None]), [.0016 * s], [.0016 * s], tie, col, f)
        for sg in (1, -1):
            v = np.linspace(0, 1, 14)
            C = K + nn * .004 + e2 * .009 * s + np.stack([sg * .018 * s * np.sin(v * 2.2), v * 0, v * 0], -1) + e2 * (np.sin(v * np.pi) * .010 * s)[:, None] - np.array([0, 0, 1]) * (v ** 2 * .018 * s)[:, None]
            curves('红头绳结', self.posed(C[None]), [.0015 * s], [.0013 * s], tie, col, f)

    def low_tail(self, n, mat, tie, col, f, seed=0, length=.27, part=.022, cloth=None):
        """低马尾：头发松松地拢到脖子后头扎住，偏分的薄刘海往两边撇，鬓角散下几缕。
        part：头缝偏左多少；cloth：(点, 面) 衬衫，马尾搭在后背上不穿进去"""
        rng = np.random.default_rng(seed)
        s = self.U / .115
        P, N = self.roots(n, TAIL, rng)
        a, u = np.abs(self.az(P)), self.u(P)
        x0 = part * s
        fr = (a < 52) & (u < .92) & (rng.random(len(P)) < .30 * (1 - ease(a, 38, 52)))
        side = np.where(P[:, 0] > x0 + rng.normal(size=len(P)) * .030 * s * ease(P[:, 1] - self.c[1], -.02, .03), 1.0, -1.0)      # 头顶往后就不分缝了
        # 刘海：先往前拱起一点，再顺着额头往两边撇，越靠鬓角越长
        def sweep(Q, t):
            out = side[fr] * (1.05 - .75 * t) * (1 - .8 * ease(np.abs(Q[:, 0]) / s, .052, .068))      # 到了鬓角就顺着脸往下垂
            return np.stack([out, np.where(np.abs(Q[:, 0]) > .045 * s, .30, -.30 + .30 * t), np.full(len(Q), -.75 - .75 * t)], -1)
        L = (.070 + .050 * rng.random(fr.sum())) * s
        X1 = self.grow(P[fr], N[fr], L, 14, sweep, (.0030 + rng.random(fr.sum()) * .006) * s, .55, .30, None, rng)
        # 鬓角散下的几缕，搭在耳朵前头
        T = []
        for sg in (1, -1):
            for az, w, ln in ((64, 46, .120), (74, 34, .150)):
                b = np.radians(az)
                c = self.c + np.array([sg * np.sin(b), -np.cos(b), 0]) * .2
                q = np.array(self.bvh.find_nearest((c[0], c[1], self.eye[2] + (.50 if az < 70 else .27) * self.U))[0])
                R0 = q + rng.normal(size=(w, 3)) * .0050 * s
                near = [self.bvh.find_nearest(p) for p in R0]
                R0, RN = np.array([i[0] for i in near]), np.array([i[1] for i in near])
                fl = lambda Q, t, sg=sg: np.tile(self.g + np.array([sg * (.30 - .75 * t), -.12 + .10 * t, 0]), (len(Q), 1))
                T.append(self.grow(R0, RN, ln * s * (.75 + .3 * rng.random(w)), 14, fl, (.003 + rng.random(w) * .005) * s, .7, .5, None, rng))
        X1 = np.concatenate([X1, *T])
        # 其余的都往脖子后头拢；头顶蓬一点，不是贴头皮
        q, nn, _, _ = self.bvh.find_nearest((0, self.c[1] + .30, self.eye[2] - .30 * self.U))
        q, nn = np.array(q), np.array(nn)
        K = q + nn * .013 * s
        B, BN, sd = P[~fr], N[~fr], side[~fr]
        k = 14
        X2 = np.zeros((len(B), k, 3))
        puff = 1 + 1.3 * ease(self.u(B), .35, .95) * (.45 + .55 * ease(np.abs(B[:, 0] - x0 * ease(self.c[1] - B[:, 1], -.02, .05)) / s, .0, .035))
        off = (.002 + rng.random(len(B)) * .0055) * s * puff
        jt = rng.normal(size=(len(B), 3)) * .0032 * s
        p = B.copy()
        X2[:, 0] = B - BN * .001
        fw = 1 - ease(np.abs(self.az(B)), 60, 120) * ease(self.c[1] + .02 - B[:, 1], .03, -.03)      # 头缝只分到头顶，后头是整片往下拢
        fw = fw * ease(np.abs(B[:, 0] - x0) / s, .0, .010)                       # 紧挨着头缝的往后顺，别两边一扒露出窟窿
        d = np.stack([sd * .34 * fw, np.full(len(B), .55), np.full(len(B), .10)], -1) + BN * .5
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        for j in range(1, k):                                                 # 先从头缝往两边、往后走，再收到扎的地方
            t = j / (k - 1)
            go = K + jt - p
            r = np.linalg.norm(go, axis=1, keepdims=True)
            w = np.clip(t * 1.5, 0, 1) ** .7
            v = d * (1 - w) + go / np.maximum(r, 1e-6) * w
            p = p + v / np.linalg.norm(v, axis=1, keepdims=True) * r / (k - j) * (1.06 if j < k - 2 else 1)
            if j == k - 1:
                p = K + jt
            else:
                p = self.push(p.copy(), off * min(1, t * 3.5) * (1 - .55 * ease(np.array(t), .75, 1)))
            X2[:, j] = p
        for _ in range(3):                                                    # 顺一顺，别有折
            X2[:, 1:-1] = .5 * X2[:, 1:-1] + .25 * (X2[:, :-2] + X2[:, 2:])
        X2 += (rng.normal(size=(len(B), 1, 3)) * .0011 + rng.normal(size=(len(B), k, 3)) * .00022) * np.sin(np.linspace(0, np.pi, k))[None, :, None]
        for nm, X in (('刘海', X1), ('拢发', X2)):
            curves(nm, self.posed(X), np.full(len(X), .00010), np.full(len(X), .00005), mat, col, f)
        # 马尾：按摆好的姿势算，顺着后背搭下来
        Kp, np_ = self.posed(K[None])[0], self.R @ nn
        m, k = int(n * .5), 22
        e1 = np.cross(np_, [1.0, 0, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(np_, e1)
        an, rad = rng.random(m) * 2 * np.pi, np.sqrt(rng.random(m))
        ob = np.cos(an)[:, None] * e1 + np.sin(an)[:, None] * e2
        x = Kp + ob * rad[:, None] * .0062 * s
        d = np_ * .55 + self.R @ np.array([0, 0, -.6]) + ob * .10
        bv = BVHTree.FromPolygons(cloth[0].tolist(), cloth[1].tolist()) if cloth else None
        core = cloth[0].mean(0) if cloth else None
        Lm = length * s * (.70 + .30 * rng.random(m) ** .6)
        X3 = np.zeros((m, k, 3))
        hd = self.R.T
        for j in range(k):
            X3[:, j] = x
            t = j / (k - 1)
            wide = ob * rad[:, None] * (.30 - .95 * t) + np.array([.14, 0, 0]) * t
            d = d * .74 + (np.array([0, 0, -1.0]) + wide) * .26
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            q2 = x + d * (Lm / (k - 1))[:, None]
            h = (q2 - self.O) @ self.R + self.H                              # 不扎进脖子
            if j < 14:
                h = self.push(h.copy(), np.full(m, .004 * s))
                q2 = (h - self.H) @ self.R.T + self.O
            if bv:
                lift = (.004 + .016 * (.5 + .5 * np.sin(an) * rad)) * s
                for i in range(m):
                    c, nb, _, g = bv.find_nearest(q2[i])
                    if g is None or g > .06:
                        continue
                    nb = np.array(nb) * (1 if (np.array(c) - core) @ np.array(nb) > 0 else -1)
                    v = (q2[i] - np.array(c)) @ nb
                    if v < lift[i]:
                        q2[i] += nb * (lift[i] - v)
            d = (q2 - x) / np.maximum(np.linalg.norm(q2 - x, axis=1, keepdims=True), 1e-7)
            x = q2
        x = X3[:, :, :].mean(0)
        X3 += (x - X3) * (np.linspace(0, 1, k) ** 2.2)[None, :, None] * .25            # 发梢收窄
        g = rng.integers(0, 70, m)                                            # 一绺一绺收尖
        for i in range(70):
            i = g == i
            if i.any():
                X3[i] += (X3[i].mean(0) - X3[i]) * (np.linspace(0, 1, k) ** 1.6)[None, :, None] * .75
        X3 += rng.normal(size=(m, 1, 3)) * .003 * np.linspace(0, 1, k)[None, :, None]
        curves('马尾', X3, np.full(m, .00010), np.full(m, .00005), mat, col, f)
        T = np.linspace(0, 2 * np.pi * 4, 140)                                # 黑皮筋
        C = Kp + np_ * ((T / T[-1] - .5) * .009 * s)[:, None] + (np.cos(T)[:, None] * e1 + np.sin(T)[:, None] * e2) * .0088 * s
        curves('头绳', C[None], [.0017 * s], [.0017 * s], tie, col, f)

    def brows(self, mat, col, f, n=420, thick=1.0, dens=1.0, length=.0085, lift=.0, arch=.3, r=.00009, sink=.0005):
        """眉毛：从里往外、往上长"""
        rng = np.random.default_rng(3)
        s = self.U / .115
        X = []
        for sg, b in ((1, 'eye.L'), (-1, 'eye.R')):
            e = self.h.j(b)
            m = int(n * dens)
            t = rng.random(m)
            x = e[0] * sg * .52 + t * .046 * s
            z = e[2] + (.0170 + lift) * s + (np.sin(np.clip(t * 1.25, 0, 1) * np.pi * .62) * .0052 * arch * 2 - .003 * ease(t, .62, 1)) * s
            z += (rng.random(m) - .5) * .0078 * s * thick * (1 - .72 * ease(t, .45, 1)) * ease(t, -.25, .12)
            R = []
            for xx, zz in zip(x * sg, z):
                q = self.bvh.ray_cast((xx, self.c[1] - .4, zz), (0, 1, 0))
                R.append((*q[0], *q[1]) if q[0] else (xx, self.c[1], zz, 0, -1, 0))
            R = np.array(R)
            o, nn = R[:, :3], R[:, 3:]
            d = np.stack([sg * (.35 + .75 * t), np.zeros(m), .85 - 1.15 * t], -1) + rng.normal(size=(m, 3)) * .14
            d -= (d * nn).sum(1, keepdims=True) * nn
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            v = np.linspace(0, 1, 5)[None, :, None]
            L = (length * s * (.6 + .5 * rng.random(m)))[:, None, None]
            X.append(o[:, None] - nn[:, None] * sink + d[:, None] * L * v + nn[:, None] * L * (.22 * v - .12 * v ** 2))
        X = np.concatenate(X)
        curves('眉毛', self.posed(X), np.full(len(X), r), np.full(len(X), .00003), mat, col, f)

    def lashes(self, mat, col, f, n=60, scale=1.0):
        """睫毛：沿底模自带的睫毛条长"""
        rng = np.random.default_rng(5)
        X = []
        for g in ('helper-l-eyelashes-1', 'helper-l-eyelashes-2', 'helper-r-eyelashes-1', 'helper-r-eyelashes-2'):
            F = group(g)[0]
            V = self.h.V
            e = self.h.j('eye.L' if '-l-' in g else 'eye.R')
            Q = V[F]
            r = np.linalg.norm(Q - e, axis=2)
            for q, w in zip(Q, r):
                o = np.argsort(w)
                a, b = q[o[:2]], q[o[2:]]
                if np.linalg.norm(a[0] - b[0]) > np.linalg.norm(a[0] - b[1]):
                    b = b[::-1]
                for t in rng.random(max(2, n // len(F) * 2)):
                    p0, p1 = a[0] + (a[1] - a[0]) * t, b[0] + (b[1] - b[0]) * t
                    v = np.linspace(0, 1, 5)[:, None]
                    X.append(p0 + (p1 - p0) * v * .75 * scale)
        X = np.array(X)
        curves('睫毛', self.posed(X), np.full(len(X), .00004), np.full(len(X), .00001), mat, col, f)

    def stubble(self, mat, col, f, n=2600, long=.0009):
        """胡茬：嘴唇上头、下巴"""
        rng = np.random.default_rng(9)
        s = self.U / .115
        T = self.V[self.F]
        C = T.mean(1)
        m = self.h.j('oris01') if 'oris01' in data()['B'] else self.eye - [0, 0, .07]
        k = (C[:, 2] < self.eye[2] - .040 * s) & (C[:, 2] > self.eye[2] - .125 * s) & (C[:, 1] < self.c[1] - .035 * s)
        T = T[k]
        i = rng.integers(len(T), size=n)
        w = rng.dirichlet([1, 1, 1, 1], n)
        P = (T[i] * w[:, :, None]).sum(1)
        N = np.cross(T[i, 2] - T[i, 0], T[i, 3] - T[i, 1])
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        lip = (np.abs(P[:, 0]) < .030 * s) & (np.abs(P[:, 2] - (self.eye[2] - .0690 * s)) < .0105 * s)
        P, N = P[~lip], N[~lip]
        v = np.linspace(0, 1, 3)[None, :, None]
        d = N + np.array([0, 0, -.7]) + rng.normal(size=P.shape) * .2
        X = P[:, None] + d[:, None] * v * long
        curves('胡茬', self.posed(X), np.full(len(X), .00004), np.full(len(X), .00003), mat, col, f)
