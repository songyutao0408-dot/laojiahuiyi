"""车上通用的零件。车头朝局部 -y，右手边是 -x。"""
import math

import numpy as np

from core.shapes import Merge, euler, frame, lathe, loft_rect, put, rbox, tube
from core.util import grid_faces, mesh, noise, smooth
from materials import lib


def bend(pts, n=60):
    """控制点连成光滑管路"""
    from trees.jujube import smooth_path
    return smooth_path(np.asarray(pts, float), n)


def pipe(name, pts, r, mat, col, parent, sides=14, n=60, loc=(0, 0, 0)):
    path = bend(pts, n) if len(pts) > 2 else np.linspace(pts[0], pts[1], 12)
    P, F, U = tube(path, r, sides)
    return put(name, mesh(name, P, F, U), mat, col, parent, loc)


def rod(name, a, b, r, mat, col, parent, sides=12):
    P, F, U = tube(np.linspace(a, b, 6), r, sides)
    return put(name, mesh(name, P, F, U), mat, col, parent)


def spin(name, prof, mat, col, parent, loc, axis='x', sides=120, n=120, wob=.0, attrs=None, fine=0.0):
    """绕 x 轴（车轮）或 z 轴的旋转体"""
    P, F, U, A, Z = lathe(prof, n, sides, wob, 1, fine=fine)
    P = P.reshape(-1, 3)
    if axis == 'x':
        P = P[:, [2, 1, 0]] * [1, 1, -1]
    elif axis == 'y':
        P = P[:, [0, 2, 1]] * [1, -1, 1]
    return put(name, mesh(name, P, F, U), mat, col, parent, loc)


def truck_tire(R, W, lugs=26, n=520, k=54):
    """农用车胎：两排人字花纹"""
    A, T = np.meshgrid(np.linspace(0, 2 * np.pi, n, endpoint=False), np.linspace(-1, 1, k), indexing='ij')
    x = np.sign(T) * np.abs(np.sin(np.clip(np.abs(T), 0, 1) * np.pi / 2 * 1.0)) * W / 2
    s = np.clip((np.abs(T) - .42) / .58, 0, 1)
    r = R - .003 * (np.abs(T) / .42).clip(0, 1) ** 2 - (.42 * R) * s ** 1.7
    x = np.where(np.abs(T) < .42, T / .42 * W * .43, np.sign(T) * W * (.43 + .07 * np.sin(s * np.pi)) - np.sign(T) * W * .10 * s ** 3)
    ph = (A * lugs / (2 * np.pi) + np.abs(T) * 1.15 + (T > 0) * .5) % 1
    lug = smooth(.0, .06, ph) * smooth(.58, .52, ph) * smooth(.03, .06, np.abs(T))
    tread = smooth(.60, .48, np.abs(T))
    r = r + tread * (.013 * lug - .009)
    side = np.exp(-((s - .55) / .03) ** 2) * .0022
    x = x + np.sign(T) * side
    P = np.stack([x, r * np.cos(A), r * np.sin(A)], -1)
    return P, grid_faces(n, k, wrap_u=True)


def truck_wheel(col, parent, loc, R=.335, W=.15, out=1):
    """黑胎白钢圈，五颗螺丝、几个圆孔。out: 轮子外面朝 +x 还是 -x"""
    f = frame('车轮', col, loc)
    f.parent = parent
    P, F = truck_tire(R, W)
    put('车胎', mesh('车胎', P, F), lib.rubber('三马车胎'), col, f)
    white = lib.painted_rust('白钢圈', lib.lin(196, 190, 176), keep=.72, dust=.7, local=True)
    r0 = R * .62
    P, F, U, A, Z = lathe([(0, .012), (.05, .012), (.062, .002), (.10, -.012), (.135, -.018), (.150, -.002), (.168, .022), (.180, .018), (.184, .044), (r0, .050), (r0 + .004, .058), (r0 - .004, .062), (r0 - .012, .052), (r0 - .016, .0), (r0 - .012, -.05), (r0, -.055)], 170, 160, 0, 1, fine=.0002)
    q = P.reshape(-1, 3)
    c = q[F].mean(1)
    a, r = np.arctan2(c[:, 1], c[:, 0]), np.hypot(c[:, 0], c[:, 1])
    hole = np.zeros(len(F), bool)
    for i in range(6):
        t = i * math.pi / 3
        hole |= (np.hypot(c[:, 0] - .128 * math.cos(t), c[:, 1] - .128 * math.sin(t)) < .0185) & (np.abs(c[:, 2] + .014) < .02)
    q = q[:, [2, 1, 0]] * [out, 1, -out]
    put('钢圈', mesh('钢圈', q, F[~hole], U), white, col, f)
    dark = lib.plain('轮子里头', lib.lin(34, 30, 27))
    spin('轮毂后', [(0, .0), (r0 - .02, .0), (r0 - .02, -.03), (0, -.03)], dark, col, f, (-.050 if out > 0 else .080, 0, 0), sides=60, n=30)
    rust = lib.painted_rust('车底铁', lib.lin(52, 44, 38), keep=.4, dust=.8, local=True)
    spin('轮头', [(0, .038), (.024, .036), (.032, .026), (.034, 0), (0, 0)][::1], rust, col, f, (out * .010 if out > 0 else -.048, 0, 0), sides=40, n=40)
    for i in range(5):
        t = i * 2 * math.pi / 5 + .3
        rbox('轮胎螺丝', (.016, .017, .017), rust, col, f, (out * .018, .049 * math.cos(t), .049 * math.sin(t)), (t, 0, 0), res=.004, r=.002)
    return f


def sheet(name, fn, nu, nv, mat, col, parent, thick=.003, uv=None, one_side=False):
    """薄铁皮：fn(U, V) → (…,3)，正反两面加边。one_side：字只印在外面"""
    U, V = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing='ij')
    P = np.stack(np.broadcast_arrays(*fn(U, V)), -1).astype(float)
    from core.util import grid_normals
    N = grid_normals(P)
    Q = P + N * thick
    g = Merge()
    w = np.stack([U, V], -1) if uv is None else uv(U, V)
    g.add(P, grid_faces(nu, nv, flip=True), w * 0 - 1 if one_side else w)
    g.add(Q, grid_faces(nu, nv), w)
    for a, b in ((P[0], Q[0]), (Q[-1], P[-1]), (Q[:, 0], P[:, 0]), (P[:, -1], Q[:, -1])):
        g.add(np.stack([a, b], 1), grid_faces(len(a), 2), np.full((len(a), 2, 2), -1.0))
    return put(name, g.mesh(name), mat, col, parent)
