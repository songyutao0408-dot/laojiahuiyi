"""常用造型：局部坐标架、砌砖墙、抹灰皮、管子、旋转体。"""
import math

import bpy
import numpy as np

from core.util import fbm, grid_faces, mesh, noise, obj, rounded_box, smooth

BL, BW, BH, JOINT = .24, .115, .053, .010      # 砖长、宽、厚、灰缝
ROW = BH + JOINT


def frame(name, col, origin, angle=0.0):
    """局部坐标架。墙面用时：局部 x 沿墙走，-y 朝外，z 朝上。
    angle（度）：0 面朝南、90 面朝东、-90 面朝西、180 面朝北。"""
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = .2
    o = tuple(origin) + ((0,) if len(origin) == 2 else ())
    e.location = o
    e.rotation_euler[2] = math.radians(angle)
    col.objects.link(e)
    return e


def put(name, me, mat, col, parent, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    o = obj(name, me, mat, col, loc, rot, scale)
    o.parent = parent
    return o


def rbox(name, size, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), res=.02, r=.004, seed=0, rough=.001, chips=0,
         chip_size=.02, big=.0):
    P, F, U = rounded_box(size, res, r, seed, rough, chips, chip_size, big)
    return put(name, mesh(name, P, F, U), mat, col, parent, loc, rot)


def brick_meshes(mat, n=14, size=(BL, BW, BH), chips=2, res=.0085, tag='砖', rough=.0018):
    out = []
    for i in range(n):
        P, F, U = rounded_box(size, res, r=.0020 + .0012 * (i % 3), seed=i + 1, rough=rough,
                              chips=chips if i % 3 else chips + 2, chip_size=.02, big=.0012)
        me = mesh(f'{tag}{i}', P, F, U)
        me.materials.append(mat)
        out.append(me)
    return out


class Bricks:
    """一种砖的一套网格，砌几面墙都用它。decay：酥碱掉皮的比例（下半截, 上半截）"""

    def __init__(self, mat, mortar, decay=(.2, .05), tag='砖', seed=1):
        self.mortar = mortar
        self.st = brick_meshes(mat, 14, tag=tag)
        self.hd = brick_meshes(mat, 8, (BW, BW, BH), 1, tag=tag + '丁')
        self.bad = brick_meshes(mat, 8, chips=9, tag=tag + '酥', rough=.0055)
        self.decay = decay
        self.rng = np.random.default_rng(seed)

    def one(self, col, parent, loc, rot=(0, 0, 0), L=BL):
        r = self.rng
        me, base = (self.st[r.integers(14)], BL) if L > BW * 1.15 else (self.hd[r.integers(8)], BW)
        return put('砖', me, None, col, parent, loc, rot, (L / base, 1, 1))

    def wall(self, col, parent, length, height, holes=(), y=0.0, z0=0.0, toothed=(None, None), top=None, mortar_res=.016,
             rowdy=.0016, inset=BW + JOINT):
        """在 parent 的局部坐标里砌一面（一层丁顺相间的面砖 + 灰缝）。
        holes: [(x0, x1, z0, z1)]；toothed: 两头 (奇偶, 奇偶)，和另一面墙咬槎时隔一皮缩进去；top(x): 顶上高低不齐"""
        r = self.rng
        row, z = 0, z0 + .002
        while z + BH < z0 + height + .004:
            head = row % 2 == 1
            L = BW if head else BL
            x = -(L / 2 if row % 4 == 2 else (.0625 if head else 0))
            a0 = inset if toothed[0] is not None and row % 2 == toothed[0] else 0
            a1 = length - (inset if toothed[1] is not None and row % 2 == toothed[1] else 0)
            segs = [(a0, a1)]
            for a, b, c, d in holes:
                if z + BH > c + .012 and z < d - .012:
                    segs = [s for p, q in segs for s in ((p, min(q, a)), (max(p, b), q)) if s[1] - s[0] > .02]
            while x < length:
                for p, q in segs:
                    a, b = max(x, p), min(x + L, q)
                    w = b - a
                    if w < .022 or (top is not None and z + BH / 2 > top((a + b) / 2)):
                        continue
                    rot = r.random() < self.decay[0 if z < 1.4 else 1] and w > BW * 1.15
                    if w < BW * 1.15:
                        me, base = self.hd[r.integers(8)], BW
                    else:
                        me, base = (self.bad[r.integers(8)] if rot else self.st[r.integers(14)]), BL
                    put('砖', me, None, col, parent,
                        ((a + b) / 2, y + BW / 2 + r.normal(0, rowdy) + (r.uniform(.002, .009) if rot else 0), z + BH / 2 + r.normal(0, .0009)),
                        (r.normal(0, .004), r.normal(0, .004), r.normal(0, .005)),
                        (w / base * (1 if r.random() < .5 else -1), 1, 1))
                x += L + JOINT
            row += 1
            z = z0 + .002 + row * ROW
        nx, nz = max(4, int(length / mortar_res)), max(4, int(height / mortar_res))
        X, Z = np.meshgrid(np.linspace(.004, length - .004, nx), np.linspace(z0, z0 + height - .004, nz), indexing='ij')
        P = np.stack([X, np.full_like(X, y), Z], -1)
        q = P + (parent.location.x * 3.1 + parent.rotation_euler[2])
        P[..., 1] += .0056 + .0042 * fbm(q, 7, 5, 3) + .0014 * noise(q, 60, 4)
        F = grid_faces(nx, nz)
        cx, cz = X.ravel()[F].mean(1), Z.ravel()[F].mean(1)
        keep = np.ones(len(F), bool)
        for a, b, c, d in holes:
            keep &= ~((cx > a) & (cx < b) & (cz > c) & (cz < d))
        if top is not None:
            keep &= cz < np.array([top(v) for v in cx]) + BH / 2
        put('灰缝', mesh('灰缝', P, F[keep]), self.mortar, col, parent)

    def core(self, col, parent, length, height, holes, thick, mat, y0=.05, z0=0.0, inset=.03):
        """墙心，挡光用，分段绕开门窗"""
        xs = sorted({inset, length - inset, *[v for h in holes for v in h[:2]]})
        for a, b in zip(xs, xs[1:]):
            hs = [h for h in holes if h[0] <= a + 1e-6 and h[1] >= b - 1e-6]
            zs = [(z0, hs[0][2]), (hs[0][3], z0 + height)] if hs else [(z0, z0 + height)]
            for c, d in zs:
                if d - c > .01:
                    a, b = a + .006, b - .006
                    rbox('墙心', (b - a, thick - y0, d - c), mat, col, parent, ((a + b) / 2, (y0 + thick) / 2, (c + d) / 2), res=5, r=.001, rough=0)

    def free_wall(self, col, parent, length, height, thick, holes=(), core=None, toothed=(None, None)):
        """两面都看得见的矮墙：前后各砌一面。parent 的 y=0 是前脸，y=thick 是后脸。"""
        k = dict(toothed=toothed, inset=thick + JOINT)
        self.wall(col, parent, length, height, holes, **k)
        back = frame('墙背', col, (length, thick, 0), 180)
        back.parent = parent
        self.wall(col, back, length, height, [(length - b, length - a, c, d) for a, b, c, d in holes],
                  toothed=toothed[::-1], inset=thick + JOINT)
        self.core(col, parent, length, height - .01, list(holes), thick - .05, core or self.mortar)


def skin(name, col, parent, length, height, regions, mat, y=0.0, thick=.011, res=.0065, seed=0, ragged=.09, z0=0.0, holes=(), wrap=0.0):
    """墙上残留的灰皮：regions 是 [(x0, x1, z0, z1)] 的大概范围，边上自然破开，边沿翘起、有厚度。"""
    nx, nz = int(length / res), int(height / res)
    X, Z = np.meshgrid(np.linspace(-wrap, length + wrap, nx), np.linspace(z0, z0 + height, nz), indexing='ij')
    P = np.stack([X, np.zeros_like(X), Z], -1)
    q = P + seed * 5.7
    d = np.full_like(X, -9.)
    for a, b, c, e in regions:
        d = np.maximum(d, np.minimum(np.minimum(X - a, b - X), np.minimum(Z - c, e - Z)))
    k = d + ragged * fbm(q, 3.2, 6, seed, .6) * 1.7 + .02 * noise(q, 40, seed)
    m = smooth(-.004, .005, k)
    lift = np.exp(-(np.clip(k, 0, None) / .035) ** 1.0) * .006 * (1 + noise(q, 5, seed + 2))
    crack = np.abs(fbm(q + .04 * np.stack([noise(q, 9, 3), 0 * X, noise(q, 9, 4)], -1), 4.5, 3, seed + 9))
    cr = smooth(.022, .006, crack) * smooth(-.1, .3, fbm(q, 1.7, 3, seed + 4))
    hgt = thick + .0035 * fbm(q, 5, 4, seed + 1) + lift - cr * .007
    P[..., 1] = y - (-.012 + m * (.012 + hgt))
    F = grid_faces(nx, nz)
    keep = (m.ravel()[F] > .003).any(1)
    cx, cz = X.ravel()[F].mean(1), Z.ravel()[F].mean(1)
    for a, b, c, e in holes:
        keep &= ~((cx > a) & (cx < b) & (cz > c) & (cz < e))
    F = F[keep]
    used, inv = np.unique(F, return_inverse=True)
    at = {'edge': (np.exp(-np.clip(k, 0, None) / .02)).ravel()[used], 'crack': cr.ravel()[used]}
    return put(name, mesh(name, P.reshape(-1, 3)[used], inv.reshape(F.shape), attrs=at), mat, col, parent)


def tube(path, rad, sides=8, cap=True):
    """沿路径的管子，返回 (verts, faces, uv)，uv 以米为单位、v 顺着管子"""
    path = np.asarray(path, float)
    rad = np.broadcast_to(np.asarray(rad, float), len(path))
    T = np.gradient(path, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    u = np.cross(T[0], [0, 0, 1.] if abs(T[0][2]) < .9 else [1., 0, 0])
    u /= np.linalg.norm(u)
    A = []
    for t in T:
        u = u - t * (u @ t)
        u /= np.linalg.norm(u)
        A.append(u.copy())
    A = np.array(A)
    B = np.cross(T, A)
    a = np.linspace(0, 2 * np.pi, sides + 1)
    P = path[None] + (np.cos(a)[:, None, None] * A[None] + np.sin(a)[:, None, None] * B[None]) * rad[None, :, None]
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    if cap:
        P = np.concatenate([np.broadcast_to(path[0], (sides + 1, 1, 3)), P, np.broadcast_to(path[-1], (sides + 1, 1, 3))], 1)
        L = np.r_[-rad[0], L, L[-1] + rad[-1]]
    U = np.stack(np.meshgrid(a * float(rad.max()), L, indexing='ij'), -1)
    return P.reshape(-1, 3), grid_faces(sides + 1, len(L)), U.reshape(-1, 2)


class Merge:
    """把许多小件并成一个网格（麦秸、编条这类几千根的东西）"""

    def __init__(self):
        self.V, self.F, self.U, self.A, self.E, self.n = [], [], [], [], [], 0

    def add(self, P, F, U=None, tag=0.0, M=None, vein=0.0):
        P = np.asarray(P, float).reshape(-1, 3)
        if M is not None:
            P = P @ np.asarray(M[0]).T + np.asarray(M[1])
        self.V.append(P)
        self.F.append(F + self.n)
        self.U.append(np.zeros((len(P), 2)) if U is None else np.asarray(U).reshape(-1, 2))
        self.A.append(np.full(len(P), tag))
        self.E.append(np.broadcast_to(np.ravel(vein), len(P)) if np.size(vein) == 1 else np.ravel(vein))
        self.n += len(P)

    def mesh(self, name):
        return mesh(name, np.concatenate(self.V), np.concatenate(self.F), np.concatenate(self.U), attrs={'tag': np.concatenate(self.A), 'vein': np.concatenate(self.E)})


def scatter(name, base, T, R=None, S=None, tag=None):
    """把一个小件（P, F）撒成一整个网格：粮食粒这种成千上万的东西。T (n,3)，R (n,3,3)，S (n,)"""
    P, F = np.asarray(base[0], float).reshape(-1, 3), np.asarray(base[1])
    n, k = len(T), len(P)
    V = np.broadcast_to(P, (n, k, 3)) if S is None else P[None] * np.asarray(S)[:, None, None]
    if R is not None:
        V = np.einsum('nij,nkj->nki', R, V)
    V = (V + np.asarray(T)[:, None]).reshape(-1, 3)
    Q = (F[None] + (np.arange(n) * k)[:, None, None]).reshape(-1, F.shape[1])
    tag = np.random.default_rng(3).random(n) if tag is None else tag
    return mesh(name, V, Q, attrs={'tag': np.repeat(tag, k)})


def eulers(e):
    """一串欧拉角 (n,3) → 旋转矩阵 (n,3,3)"""
    c, s = np.cos(e), np.sin(e)
    (cx, cy, cz), (sx, sy, sz), o = c.T, s.T, np.zeros(len(e))
    return np.stack([np.stack([cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx], -1),
                     np.stack([sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx], -1),
                     np.stack([-sy, cy * sx, cy * cx], -1)], 1)


def euler(rx, ry, rz):
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]))


def hermite(prof, n):
    """把一串 (r, z) 控制点连成光滑曲线"""
    prof = np.asarray(prof, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]
    m = np.gradient(prof, d, axis=0)
    t = np.linspace(0, d[-1], n)
    k = np.clip(np.searchsorted(d, t) - 1, 0, len(d) - 2)
    h = (d[k + 1] - d[k])[:, None]
    s = ((t - d[k]) / (d[k + 1] - d[k]))[:, None]
    return ((2 * s ** 3 - 3 * s ** 2 + 1) * prof[k] + (s ** 3 - 2 * s ** 2 + s) * h * m[k]
            + (-2 * s ** 3 + 3 * s ** 2) * prof[k + 1] + (s ** 3 - s ** 2) * h * m[k + 1]), t, d


def lathe(prof, n=200, sides=160, wob=.004, seed=0, attrs=None, fine=.0008):
    """旋转体：prof [(r, z)]；手工做的歪扭由 wob 控制。返回 (P(sides,n,3), faces, uv, A, Z)"""
    C, _, _ = hermite(prof, n)
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    A, R = np.meshgrid(a, np.maximum(C[:, 0], 0), indexing='ij')
    Z = np.broadcast_to(C[:, 1], R.shape)
    q = np.stack([np.cos(A) * .3, np.sin(A) * .3, Z], -1) + seed * 3.3
    R = R + (wob * noise(q, 3, seed) + fine * fbm(q, 20, 3, seed)) * np.minimum(R / .05, 1)
    P = np.stack([R * np.cos(A), R * np.sin(A), Z], -1)
    uv = np.stack([A / (2 * np.pi), Z], -1)
    return P, grid_faces(sides, n, wrap_u=True), uv, A, Z


def loft_rect(prof, L, W, corner=.06, n=160, seed=0, rough=.004):
    """长方盆、石槽：prof [(往里缩多少, z)]，断面是圆角长方形（L 沿 y、W 沿 x）。"""
    C, _, _ = hermite(prof, 120)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    P = np.zeros((n, len(C), 3))
    for j, (d, z) in enumerate(C):
        hx, hy = max(W / 2 - d, .002), max(L / 2 - d, .002)
        k = 2 / (2 + 9 * min(1, min(hx, hy) / corner / 2))
        c, s = np.cos(a), np.sin(a)
        P[:, j] = np.stack([hx * np.sign(c) * np.abs(c) ** k, hy * np.sign(s) * np.abs(s) ** k, np.full(n, z)], -1)
    P += rough * np.stack([fbm(P, 9, 5, seed + i) for i in range(3)], -1)
    return P, grid_faces(n, len(C), wrap_u=True)
