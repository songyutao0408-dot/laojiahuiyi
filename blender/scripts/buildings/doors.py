"""老式木板门：两扇竖木板，背后两道横穿带，木门闩，向屋里开着。局部坐标：门洞中心 x=0，墙外皮 y=0。"""
import math

import bpy
import numpy as np

from core.shapes import put, rbox
from core.util import grid_faces, mesh, noise, rounded_box, smooth, fbm
from core.shapes import BH, JOINT, ROW
from materials import lib


def plank(name, w, h, t, seed, mat, col, parent, loc, rot=(0, 0, 0), res=.012, chips=2, horizontal=False):
    size = (h, t, w) if horizontal else (w, t, h)
    P, F, U = rounded_box(size, res, r=min(.003, t * .3), seed=seed, rough=.0008, chips=chips, chip_size=.012, big=.0016)
    q = P.copy()
    q[:, 0 if horizontal else 2] *= .06
    P = P + np.array([0, 1, 0]) * (.0009 * noise(q + seed * 3.1, 160, seed))[:, None]
    return put(name, mesh(name, P, F, U), mat, col, parent, loc, rot)


def paper(name, img, w, h, col, parent, loc, rot=(0, 0, 0), curl=.03, seed=0, joints=True):
    """糊上去的红纸：跟着砖缝微微凹，边角翘起来。朝 -y。"""
    nx, nz = max(24, int(w / .006)), max(24, int(h / .006))
    U, V = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, nz), indexing='ij')
    X, Z = (U - .5) * w, (V - .5) * h
    q = np.stack([X, np.zeros_like(X), Z], -1) + seed * 11.3
    Y = -.004 - .0022 * (fbm(q, 9, 4, seed) + .6)
    if joints:
        Y += .0028 * np.exp(-((((loc[2] + Z) % ROW) - BH - JOINT / 2) / .006) ** 2)
    cor = np.maximum(smooth(.72, 1.02, np.abs(U - .5) * 1.1 + (1 - V) * .5), .5 * smooth(.8, 1.05, np.abs(U - .5) + V * .5))
    lift = cor * smooth(-.35, .35, noise(q, 4.0, seed + 3))
    P = np.stack([X, Y - curl * lift ** 2, Z + lift ** 2 * curl * .5 * np.where(V < .5, 1, -1)], -1)
    return put(name, mesh(name, P, grid_faces(nx, nz), np.stack([U, V], -1)), lib.paper(name, img), col, parent, loc, rot)


def ring(R, r, n=32, k=10):
    A, B = np.meshgrid(np.linspace(0, 2 * np.pi, n, endpoint=False), np.linspace(0, 2 * np.pi, k + 1), indexing='ij')
    P = np.stack([(R + r * np.cos(B)) * np.sin(A), r * np.sin(B), (R + r * np.cos(B)) * np.cos(A)], -1)
    return P, grid_faces(n, k + 1, wrap_u=True)


def plank_door(col, parent, w, h, z0, wall_t, angles, fu=(None, None), board=None, frame=None, seed=200, side=None, single=False, leaves=True):
    x0, x1, z1 = -w / 2, w / 2, z0 + h
    board = board or lib.wood('门板_桐油', lib.lin(142, 98, 52), lib.lin(44, 28, 17), 1.0, .55, grime=(z0 + .1, z0 + 1.25), gloss=.12)
    frame = frame or lib.wood('门框', lib.lin(112, 78, 48), lib.lin(40, 27, 18), 1.1, .7, grime=(z0 - .1, z0 + .6))
    iron = lib.plain('旧铁', lib.lin(62, 46, 38), .6, Metallic=.5)
    fw, fy = .06, .10
    rng = np.random.default_rng(seed)
    for i, x in enumerate((x0 + fw / 2, x1 - fw / 2)):
        plank('门框', fw, h, .09, seed + i, frame, col, parent, (x, fy, z0 + h / 2), chips=5)
    plank('门框上', .07, w, .09, seed + 3, frame, col, parent, (0, fy, z1 - .035), horizontal=True, chips=4)
    plank('门槛', .075, w - 2 * fw, .07, seed + 4, frame, col, parent, (0, fy, z0 + .036), horizontal=True, chips=8)
    side = side or lib.limewash('门洞抹灰')
    for x in (x0 - .01, x1 + .01):
        rbox('门洞侧', (.02, wall_t - .13, h), side, col, parent, (x, .145 + (wall_t - .13) / 2, z0 + h / 2), res=.3, r=.001, rough=0)
    rbox('门洞顶', (w, wall_t - .13, .02), side, col, parent, (0, .145 + (wall_t - .13) / 2, z1 + .01), res=.3, r=.001, rough=0)
    lz0, LH = z0 + .078, h - .156
    LW = (w - 2 * fw) / (1 if single else 2) - .003
    for k, (hx, sg, ang) in enumerate(((x0 + fw + .001, 1, angles[0]), (x1 - fw - .001, -1, angles[-1]))[:(1 if single else 2) if leaves else 0]):
        piv = bpy.data.objects.new(('左' if k == 0 else '右') + '门轴', None)
        piv.empty_display_size = .1
        piv.location = (hx, fy + .02, lz0)
        piv.rotation_euler[2] = math.radians(ang) * sg
        col.objects.link(piv)
        piv.parent = parent
        ws = rng.uniform(.8, 1.25, 6 if single else 4)
        ws = ws / ws.sum() * LW
        x = 0
        nail = rounded_box((.009, .005, .009), .0025, r=.0024, rough=.0003)
        nm = mesh('钉帽', nail[0], nail[1], nail[2])
        for j, pw in enumerate(ws):
            plank('门板', pw - .0035, LH - rng.uniform(0, .012), .03, seed + 10 + k * 10 + j, board, col, piv,
                  (sg * (x + pw / 2), rng.normal(0, .0015), LH / 2 + rng.normal(0, .002)), (0, 0, rng.normal(0, .012)), res=.010, chips=3)
            for zz in (.38, LH - .36):
                for dx in (-.25, .25):
                    put('钉帽', nm, iron, col, piv, (sg * (x + pw * (.5 + dx)), -.0165, zz + rng.normal(0, .006)))
            x += pw
        for zz in (.38, LH - .36):
            plank('横穿带', .06, LW - .03, .03, seed + 40 + k * 4 + int(zz), frame, col, piv, (sg * LW / 2, .029, zz), horizontal=True)
        plank('门闩座', .05, .2, .035, seed + 60 + k, frame, col, piv, (sg * (LW - .07), .032, LH * .5))
        rx = sg * (LW - .05)
        rbox('门鼻垫', (.035, .004, .075), iron, col, piv, (rx, -.017, LH * .52), res=.004, r=.0018, rough=.0004)
        P, F = ring(.026, .0035)
        put('门环', mesh('门环', P, F), iron, col, piv, (rx, -.024, LH * .52 - .02), (.12, 0, 0))
        if fu[k]:
            paper(f'倒福{fu[k]}', f'painted/{fu[k]}.png', .27, .27, col, piv, (sg * LW * .5, -.0165, LH * .66),
                  (0, math.radians(rng.uniform(-3, 3)), 0), curl=.02, seed=k + seed, joints=False)
