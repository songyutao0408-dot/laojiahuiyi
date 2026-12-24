"""西北屋门口的粗陶大水缸：大肚小底、口沿外卷，上半截黑褐釉往下淌，缸里有水，半块木盖盖着、半块靠着。"""
import math

import numpy as np

from core.util import LAYOUT, collection, fbm, grid_faces, mesh, noise, obj, smooth, yard
from materials import lib


def half_lid(name, R, mat, col, loc, rot, rng):
    """半圆木盖：四块板拼的，背后一道横带"""
    n = 4
    ys = np.linspace(0, R, n + 1)
    from buildings.north_house import plank
    import bpy
    piv = bpy.data.objects.new(name, None)
    piv.location, piv.rotation_euler = loc, rot
    col.objects.link(piv)
    for i in range(n):
        a, b = ys[i] + .002, ys[i + 1] - .002
        nu, nv = 90, 14
        U, V = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv), indexing='ij')
        Y = a + (b - a) * V
        half = np.sqrt(np.maximum(R * R - Y * Y, 1e-5))
        X = U * half
        for s, zz in ((1, .024), (-1, 0)):
            P = np.stack([X, Y, np.full_like(X, zz)], -1)
            e = np.minimum(np.minimum((V) * (b - a), (1 - V) * (b - a)), (1 - np.abs(U)) * half)
            P[..., 2] -= s * .005 * (1 - smooth(0, .008, e))
            q = P * np.array([.07, 1, 1])
            P[..., 2] += s * .0012 * noise(q, 150, i) + .002 * noise(P, 5, i)
            obj('盖板', mesh('盖板', P, grid_faces(nu, nv, flip=s < 0), np.stack([Y + i * .31, X], -1)), mat, col).parent = piv
        # 板边
        ring = []
        for (Xe, Ye) in ((X[:, 0], Y[:, 0]), (X[:, -1], Y[:, -1]), (X[0], Y[0]), (X[-1], Y[-1])):
            P = np.stack([np.stack([Xe, Ye, np.full_like(Xe, z)], -1) for z in (.002, .022)], 1)
            obj('盖边', mesh('盖边', P, grid_faces(len(Xe), 2), np.stack([P[..., 2], P[..., 0]], -1)), mat, col).parent = piv
    o = plank('盖带', .045, R * .8, .022, 60, mat, col, (R * .42, R * .46, .036), (math.pi / 2, 0, math.pi / 2), horizontal=True)
    o.parent = piv
    return piv


def build():
    col = collection('大水缸')
    w = LAYOUT['WATER_VAT']
    x, y, _ = yard(w['x'], 0, w['z'])
    H, rr, rb, r0 = w['height'], w['rimRadius'], w['bellyRadius'], w['baseRadius']
    # 外形：底 → 肚子 → 收口 → 外卷的口沿 → 里面
    prof = np.array([(0, 0), (r0 * .97, 0), (r0, .012), (r0 * 1.12, .10), (rb * .85, .26), (rb * .965, .42), (rb, .56),
                     (rb * .985, .66), (rb * .93, .74), (rr * .99, .793), (rr * .955, .812), (rr * 1.0, .826),
                     (rr * 1.055, .838), (rr * 1.06, .853), (rr * 1.01, H), (rr * .93, H - .003), (rr * .895, .84),
                     (rr * .90, .80), (rb * .88, .72), (rb * .93, .58), (rb * .9, .40)])
    prof[:, 1] *= H / .86
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]
    # Catmull-Rom 平滑
    m = np.gradient(prof, d, axis=0)
    t = np.linspace(0, d[-1], 420)
    k = np.clip(np.searchsorted(d, t) - 1, 0, len(d) - 2)
    h = (d[k + 1] - d[k])[:, None]
    s = ((t - d[k]) / (d[k + 1] - d[k]))[:, None]
    C = ((2 * s ** 3 - 3 * s ** 2 + 1) * prof[k] + (s ** 3 - 2 * s ** 2 + s) * h * m[k]
         + (-2 * s ** 3 + 3 * s ** 2) * prof[k + 1] + (s ** 3 - s ** 2) * h * m[k + 1])
    ns = 360
    a = np.linspace(0, 2 * np.pi, ns, endpoint=False)
    A, R = np.meshgrid(a, C[:, 0], indexing='ij')
    Z = np.broadcast_to(C[:, 1], R.shape)
    q = np.stack([np.cos(A) * rb, np.sin(A) * rb, Z], -1)
    outer = t < d[14]
    R = R + (.007 * noise(q, 1.6, 2) + .003 * fbm(q, 6, 3, 3)) * np.minimum(R / .1, 1)
    # 手拉坯的一圈圈棱
    R = R + .0011 * np.sin(Z * 150 + 9 * noise(q * np.array([.25, .25, 1]), 7, 6)) * (.5 + .5 * noise(q, 3, 16)) * outer
    # 釉往下淌的边
    line = .285 + .035 * noise(np.stack([np.cos(A), np.sin(A), A * 0], -1), 1.5, 9)
    drip = np.abs(noise(np.stack([np.cos(A) * 1.0, np.sin(A), A * 0], -1), 5, 10)) ** 1.3 * .10
    glaze = smooth(-.012, .012, Z - (line - drip))
    glaze = np.where(outer[None], glaze, 1.0)
    R = R + .0022 * glaze
    R = np.maximum(R, 0)
    P = np.stack([R * np.cos(A), R * np.sin(A), Z - .012], -1)
    obj('水缸', mesh('水缸', P, grid_faces(ns, len(t), wrap_u=True), attrs={'glaze': glaze}), lib.glazed_jar(), col, (x, y, 0))
    # 水面
    aa, r = np.meshgrid(np.linspace(0, 2 * np.pi, 64), np.linspace(0, 1, 6), indexing='ij')
    rw = rb * .9
    obj('水', mesh('水', np.stack([r * rw * np.cos(aa), r * rw * np.sin(aa), r * 0], -1), grid_faces(64, 6)), lib.water(), col, (x, y, .66))
    lid = lib.wood('缸盖木板', lib.lin(134, 104, 72), lib.lin(58, 42, 30), 1.1, .75)
    rng = np.random.default_rng(2)
    half_lid('缸盖半块', rr * 1.12, lid, col, (x, y + .01, H - .013), (0, 0, math.radians(20)), rng)
    # 另一半靠在缸东边
    R2 = rr * 1.12
    half_lid('靠着的半块', R2, lid, col, (x + .567, y - .16, .004), (math.radians(68), 0, math.radians(72)), rng)
