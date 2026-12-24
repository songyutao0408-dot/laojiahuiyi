"""长植物的工具：叶片、枝条、花、把叶子插到枝上。叶片局部坐标：x 横、y 叶柄→叶尖、z 叶面朝上。"""
import math

import numpy as np
from mathutils import Matrix

from core.shapes import Merge, tube
from core.util import grid_faces, mesh, noise, obj


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-9)


def orient(d, up=(0, 0, 1), roll=0.0):
    """旋转矩阵：y 轴指向 d，z 轴尽量朝 up"""
    y = unit(d)
    x = np.cross(y, up)
    if np.linalg.norm(x) < 1e-3:
        x = np.cross(y, [1, 0, 0])
    x = unit(x)
    z = np.cross(x, y)
    if roll:
        c, s = math.cos(roll), math.sin(roll)
        x, z = x * c + z * s, z * c - x * s
    return np.stack([x, y, z], 1)


def place(name, me, col, loc, M, s=1.0, mat=None):
    o = obj(name, me, mat, col, tuple(float(v) for v in loc))
    o.rotation_euler = Matrix(np.asarray(M).tolist()).to_euler()
    o.scale = (s, s, s)
    return o


def blade(L, W, peak=.35, tip=1.0, base=.6, cup=.25, droop=.2, wave=.0, serr=0, amp=.0, seed=0, nu=7, nv=16):
    """单片叶：L 长、W 半宽；peak 最宽的地方；serr 锯齿个数"""
    U, V = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv), indexing='ij')
    k = math.log(.5) / math.log(peak)
    h = np.clip(np.sin(np.pi * V ** k), 0, 1) ** np.where(V < peak, base, tip) + .02
    if serr:
        saw = (V * serr) % 1
        h = h * (1 - amp * saw * (np.abs(U) > .9))
    X = U * h * W
    Z = cup * np.abs(X) - droop * L * V ** 2 + wave * L * np.sin(V * 11 + seed) * np.abs(U)
    P = np.stack([X, L * V, Z], -1)
    P += .02 * L * np.stack([noise(P / L + seed * 3.1, 3, k2) for k2 in range(3)], -1) * V[..., None]
    return P, grid_faces(nu, nv), np.stack([U * h * .5 + .5, V], -1)


def palmate(R, lobes=5, depth=.45, seed=0, cup=.2, droop=.3, n=96, k=9):
    """掌状叶（丝瓜）：一圈裂片，叶脉从叶柄放射出去；返回 P, F, uv, vein"""
    rng = np.random.default_rng(seed)
    a = np.linspace(-math.pi * .92, math.pi * .92, n)
    c = np.linspace(-2.1, 2.1, lobes)
    r = np.zeros(n)
    for i, q in enumerate(c):
        le = 1 - .28 * abs(q) / 2.1 + rng.uniform(-.05, .05)
        w = .40
        r = np.maximum(r, le * (1 - depth + depth * np.exp(-(np.abs(a - q) / w) ** 1.6)))
    r *= 1 - .055 * np.abs(((a * 13) % 1) * 2 - 1)                       # 小锯齿
    r *= .55 + .45 * np.clip((math.pi * .92 - np.abs(a)) / .5, 0, 1) ** .6
    A, T = np.meshgrid(a, np.linspace(0, 1, k), indexing='ij')
    Rr = T * r[:, None] * R
    X, Y = Rr * np.sin(A), Rr * np.cos(A) + .18 * R * T * 0
    v = np.zeros_like(A)
    for q in c:
        v = np.maximum(v, np.exp(-((A - q) * Rr / (.012 * R + .004 * R * (1 - T))) ** 2))
    Z = cup * R * T ** 2 * (.35 + .65 * np.abs(np.sin((A) * 1.5))) - droop * R * T ** 2 * np.cos(A / 1.6) + .035 * R * noise(np.stack([X, Y, X * 0], -1) / R, 4, seed) - .012 * R * v
    uv = np.stack([X / R * .4 + .5, Y / R * .5 + .5], -1)
    return np.stack([X, Y, Z], -1), grid_faces(n, k), uv, v


def wander(rng, p, d, L, n, bend=.1, lift=0.0, zig=0.0):
    """一根弯弯曲曲的枝条，返回路径点；zig 是之字形（枣树）"""
    p, d = np.asarray(p, float), unit(d)
    out = [p]
    side = unit(np.cross(d, rng.normal(0, 1, 3)))
    for i in range(n):
        d = unit(d + rng.normal(0, bend, 3) + [0, 0, lift])
        q = d + side * zig * (1 if i % 2 else -1)
        p = p + unit(q) * L / n
        out.append(p)
    return np.array(out), d


def add_limb(g, path, r0, r1, sides=8, power=1.0, tag=0.0):
    t = np.linspace(0, 1, len(path)) ** power
    P, F, U = tube(path, r0 + (r1 - r0) * t, sides)
    g.add(P, F, U, tag=tag)


def flower(rng, layers, cup=.5, ruffle=.12, nu=7, nv=8):
    """重瓣花：layers [(几瓣, 瓣长, 瓣半宽, 往上抬的角度)]，朝 +z 开。合成一个 Merge"""
    g = Merge()
    for j, (n, L, W, up) in enumerate(layers):
        for i in range(n):
            a = 2 * math.pi * (i + .5 * (j % 2)) / n + rng.normal(0, .12)
            U, V = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv), indexing='ij')
            h = W * np.sqrt(np.clip(1 - (2 * np.clip(V * .97, 0, 1) - 1.05) ** 2, 0, 1)) * (.35 + .65 * V) * 1.25
            X = U * h
            l = L * rng.uniform(.88, 1.1) * (V - .07 * (np.abs(U) < .2) * V ** 6)
            e = up + cup * (1 - V) + rng.normal(0, .08)
            Y = l * np.cos(e)
            Z = l * np.sin(e) + .30 * np.abs(X) + ruffle * L * np.sin(U * 5 + i * 2.1 + V * 3) * V ** 2
            c, s = math.cos(a), math.sin(a)
            P = np.stack([X * c + Y * s, -X * s + Y * c, Z], -1)
            g.add(P, grid_faces(nu, nv), np.stack([U * .5 + .5, V], -1), tag=rng.random() * .4)
    return g
