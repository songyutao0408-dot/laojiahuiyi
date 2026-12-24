"""泡桐（当地叫梧桐）：先长枝干骨架，再长心形大叶子；近处的树干是真起伏的树皮。"""
import math

import numpy as np

from core.util import LAYOUT, collection, fbm, grid_faces, grid_normals, mesh, noise, obj, sample, smooth, yard
from materials import lib


def tube(path, rad, sides):
    path, rad = np.asarray(path), np.asarray(rad)
    T = np.gradient(path, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    up = np.array([0, 0, 1.]) if abs(T[0][2]) < .9 else np.array([1., 0, 0])
    A = []
    u = np.cross(T[0], up)
    u /= np.linalg.norm(u)
    for t in T:
        u = u - t * (u @ t)
        u /= np.linalg.norm(u)
        A.append(u.copy())
    A = np.array(A)
    B = np.cross(T, A)
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    P = path[None] + (np.cos(a)[:, None, None] * A[None] + np.sin(a)[:, None, None] * B[None]) * rad[None, :, None]
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    return P, a, L


def leaf_mesh(i, mat, rng, dry=False):
    """心形大叶子：u 横向、v 从叶柄到叶尖；叶面沿主脉折一点、边上起伏、叶尖下垂。"""
    nu, nv = 15, 17
    U, V = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv), indexing='ij')
    half = .58 * np.sqrt(np.clip(V, 0, 1)) ** .55 * (1 - V ** 1.7) ** .78 + .004
    X = U * half
    Y = V - .24 * np.abs(U) ** 2.2 * (1 - V) ** 2.2 * 1.3                   # 心形的凹口
    fold = rng.uniform(.10, .3)
    Z = fold * np.abs(X) ** 1.4 - rng.uniform(.15, .5) * V ** 2 + .035 * np.sin(V * 13 + i) * np.abs(U)
    P = np.stack([X, Y, Z], -1)
    P[..., 2] += .05 * noise(P, 3, i)
    if dry:                                                                 # 干叶子卷起来
        P[..., 2] += rng.uniform(.6, 1.3) * np.abs(X) ** 1.6 + .10 * noise(P, 5, i + 9) + rng.uniform(.2, .7) * (V - .4) ** 2
    F = grid_faces(nu, nv)
    uv = np.stack([U * half * .8 + .5, V], -1)
    # 叶柄
    t = np.linspace(0, 1, 6)
    st, _, _ = tube(np.stack([t * 0, -.45 * (1 - t), .10 * (1 - t) ** 2 - .0], -1), np.full(6, .013), 5)
    n = P.reshape(-1, 3).shape[0]
    V2 = np.concatenate([P.reshape(-1, 3), st.reshape(-1, 3)])
    F2 = np.concatenate([F, grid_faces(5, 6, wrap_u=True) + n])
    uv2 = np.concatenate([uv.reshape(-1, 2), np.full((30, 2), .5)])
    me = mesh(('干' if dry else '') + f'叶{i}', V2, F2, uv2)
    me.materials.append(mat)
    return me


def skeleton(rng, height, crown, fork=3.7):
    """返回 [(路径, 半径, 级别)]，原点在树根"""
    out, tips = [], []

    def grow(p, d, L, r, lv):
        n = max(5, int(L / .22))
        path, rad = [p], [r]
        end = r * (.55 if lv < 3 else .35)
        for i in range(n):
            d = d + rng.normal(0, .085 + .03 * lv, 3) + np.array([0, 0, .035 if lv < 3 else -.01])
            d /= np.linalg.norm(d)
            p = p + d * L / n
            path.append(p)
            rad.append(r + (end - r) * (i + 1) / n)
        if lv == 1:                                                      # 大枝根部粗，和树干长成一体
            s = np.linspace(0, L, n + 1)
            rad = list(np.array(rad) + .075 * np.exp(-s / .30))
        out.append((np.array(path), np.array(rad), lv))
        if lv >= 4:
            tips.append((path[-1], d))
            tips.append((path[len(path) // 2], d))
            return
        k = {1: 3, 2: 4, 3: 3}[lv]
        for j in range(k):
            f = 1.0 if j == 0 else rng.uniform(.4, .95)
            q = np.array(path)[int(f * n)]
            a = rng.uniform(0, 2 * np.pi)
            perp = np.cross(d, [math.cos(a), math.sin(a), .3])
            perp /= np.linalg.norm(perp)
            nd = d * (1 if j == 0 else .75) + perp * (.35 if j == 0 else .8)
            grow(q, nd / np.linalg.norm(nd), L * rng.uniform(.58, .78), (r * (.75 if j == 0 else .55)) * (1 - .3 * f), lv + 1)

    trunk = np.array([[0, 0, z] for z in np.linspace(0, fork, 40)])
    trunk[:, 0] += .05 * np.sin(trunk[:, 2] * .8) * trunk[:, 2] / fork
    trunk[:, 1] += .04 * np.sin(trunk[:, 2] * .6 + 1) * trunk[:, 2] / fork
    top = trunk[-1]
    for j in range(5):
        a = 2 * np.pi * (j + rng.uniform(-.2, .2)) / 5
        d = np.array([math.cos(a) * .75, math.sin(a) * .75, .9 if j else 1.8])
        grow(top - np.array([0, 0, .12]) * (j % 3), d / np.linalg.norm(d), 2.7, .15, 1)
    # 缩放到目标树高、冠幅（只动树冠）
    allp = np.concatenate([p for p, _, _ in out])
    sz = (height - fork) / (allp[:, 2].max() - fork)
    sr = crown / np.percentile(np.hypot(allp[:, 0], allp[:, 1]), 98.5)
    S = lambda p: np.stack([p[..., 0] * sr, p[..., 1] * sr, fork + (p[..., 2] - fork) * sz], -1)
    return trunk, [(S(p), r, l) for p, r, l in out], [(S(p), d) for p, d in tips]


def trunk_mesh(path, r0, fine):
    """树干：树皮贴图做真位移，根部往外张。"""
    z = path[:, 2]
    nz = int((z[-1]) / (.007 if fine else .05))
    ns = 270 if fine else 40
    top = z[-1]
    zi = np.linspace(-.08, top + .34, nz + int(nz * .34 / top))                    # 树杈里头收成一个圆包
    nz = len(zi)
    pth = np.stack([np.interp(zi, z, path[:, 0]), np.interp(zi, z, path[:, 1]), zi], -1)
    a = np.linspace(0, 2 * np.pi, ns, endpoint=False)
    A, Z = np.meshgrid(a, zi, indexing='ij')
    C = np.stack([np.cos(A), np.sin(A), Z * .6], -1)
    r = r0 * (1.0 - .055 * Z) + .16 * np.exp(-np.maximum(Z, 0) / .16) * (.7 + .5 * np.cos(A * 5 + 1.3) + .3 * noise(C, 2, 5))
    r = r + .018 * fbm(C, 1.8, 3, 12)
    u, v = A * r0 / 1.0, Z
    if fine:
        r = r + .024 * (sample('polyhaven/bark_brown_01_disp.jpg', u / .95, v / 1.25) - .5)
    r = r * np.sqrt(np.clip(1 - np.clip((Z - top + .10) / .44, 0, 1) ** 2, .0004, 1))
    P = np.stack([pth[None, :, 0] + r * np.cos(A), pth[None, :, 1] + r * np.sin(A), Z], -1)
    # 接缝处多一列，UV 才不会倒卷
    P = np.concatenate([P, P[:1]])
    uv = np.stack([np.concatenate([u, u[:1] + 2 * np.pi * r0]), np.concatenate([v, v[:1]])], -1)
    return mesh('树干', P, grid_faces(ns + 1, nz), uv)


def build(which=0, fine=True, density=1.0, fallen=70, fallen_area=(-5, 1.4, -1.4, 3.0), seed=5):
    t = LAYOUT['TREES'][which]
    col = collection(t['name'])
    rng = np.random.default_rng(seed)
    x, y, _ = yard(t['x'], 0, t['z'])
    root = np.array([x, y, 0])
    bk = lib.bark() if 'bark' not in globals() else globals()['bark']
    globals()['bark'] = bk
    trunk, limbs, tips = skeleton(rng, t['height'], t['crown'])
    obj('树干', trunk_mesh(trunk, t['trunkRadius'], fine), bk, col, tuple(root))
    V, F, U, base = [], [], [], 0
    for p, r, lv in limbs:
        P, a, L = tube(p, r, {1: 20, 2: 12, 3: 8, 4: 5}[lv])
        P = np.concatenate([P, P[:1]])
        a = np.r_[a, 2 * np.pi]
        V.append(P.reshape(-1, 3))
        F.append(grid_faces(len(a), len(p)) + base)
        U.append(np.stack(np.meshgrid(a * r[0], L, indexing='ij'), -1).reshape(-1, 2))
        base += len(V[-1])
    obj('枝干', mesh('枝干', np.concatenate(V), np.concatenate(F), np.concatenate(U)), bk, col, tuple(root))

    green = lib.leaf('泡桐叶', lib.lin(58, 84, 30), lib.lin(110, 122, 44))
    yel = lib.leaf('泡桐叶_黄', lib.lin(150, 130, 48), lib.lin(132, 104, 42))
    lv = [leaf_mesh(i, green, rng) for i in range(6)] + [leaf_mesh(6 + i, yel, rng) for i in range(2)]
    n = 0
    for p, d in tips:
        for j in range(int(rng.poisson(9 * density))):
            a = rng.uniform(0, 2 * np.pi)
            s = rng.uniform(.22, .36)
            off = np.array([math.cos(a), math.sin(a), 0]) * rng.uniform(.1, .34) + rng.normal(0, .12, 3)
            me = lv[rng.integers(6)] if rng.random() > .07 else lv[6 + rng.integers(2)]
            obj('叶', me, None, col, tuple(root + p + off), (rng.normal(-.45, .35), rng.normal(0, .3), a - math.pi / 2), (s, s, s))
            n += 1
    # 蒴果：一串串尖卵形
    pod = lib.plain('蒴果', lib.lin(112, 96, 54), .7)
    aa, tt = np.meshgrid(np.linspace(0, 2 * np.pi, 10), np.linspace(0, 1, 9), indexing='ij')
    rr = .5 * np.sin(np.clip(tt, 0, 1) ** .8 * np.pi) ** .8 * (1 - .35 * tt)
    pm = mesh('蒴果', np.stack([rr * np.cos(aa), rr * np.sin(aa), tt * 1.6], -1), grid_faces(10, 9))
    for p, d in tips[::9]:
        for k in range(7):
            obj('蒴果', pm, pod, col, tuple(root + p + rng.normal(0, .06, 3) + [0, 0, .05 + k * .045]),
                tuple(rng.normal(0, .5, 3)), (.024,) * 3)
    # 落叶
    from ground.yard_ground import height
    brown = lib.leaf('落叶', lib.lin(128, 92, 50), lib.lin(164, 128, 70), dry=True)
    dl = [leaf_mesh(20 + i, brown, rng, dry=True) for i in range(7)]
    x0, x1, y0, y1 = fallen_area
    for i in range(fallen):
        a, b = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if i % 3 == 0:                                                      # 风刮到台阶根
            b = y1 + .02 - abs(rng.normal(0, .12))
        if math.hypot(a - x, b - y) < .45:
            continue
        s = rng.uniform(.10, .21)
        obj('落叶', dl[rng.integers(7)], None, col, (a, b, float(height(np.array(a), np.array(b))) + .012),
            (rng.normal(0, .18), rng.normal(0, .18), rng.uniform(0, 6.28)), (s, s, s))
    print('叶子', n)
