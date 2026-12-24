"""炕上的东西：炕席、叠着的棉花被、枕头、蚊帐。"""
import math

import numpy as np

from core.shapes import put, rbox, tube
from core.util import fbm, grid_faces, mesh, noise, rounded_box, smooth
from materials import indoor, lib

L = lib.lin
SATINS = {'大红': (L(158, 18, 28), L(226, 150, 70), L(196, 70, 56)), '枣红': (L(108, 18, 34), L(206, 128, 120), L(150, 56, 66)),
          '绿': (L(28, 92, 62), L(206, 190, 120), L(72, 140, 92)), '粉': (L(206, 104, 124), L(244, 206, 200), L(222, 146, 152)),
          '蓝': (L(38, 66, 128), L(196, 200, 214), L(84, 116, 170))}


def mat(col, f, x0, x1, y0, y1, z, name='炕席'):
    X, Y = np.meshgrid(np.linspace(x0, x1, int((x1 - x0) / .03)), np.linspace(y0, y1, int((y1 - y0) / .03)), indexing='ij')
    q = np.stack([X, Y, X * 0], -1)
    put(name, mesh(name, np.stack([X, Y, z + .006 * fbm(q, 2, 4, 2) + .003], -1), grid_faces(*X.shape)), indoor.reed_mat(name), col, f)


def quilt(col, f, loc, size, color, seed, rot=0.0):
    """叠成长方块的棉花被：正面（+x）看得见一折一折，翻出白布里子"""
    w, d, h = size
    P, F, U = rounded_box((w, d, h), .014, r=h * .42, seed=seed, rough=.0004, big=.022)
    x, y, z = P.T
    n = 2
    side = smooth(.75, .98, np.maximum(np.abs(x) / (w / 2), np.abs(y) / (d / 2)))
    u = (z / h + .5) * n + .10 * noise(P * [0, 3, 0] + seed, 1.5, seed)
    crease = np.exp(-(((u % 1) - np.where(u % 1 > .5, 1, 0)) / .10) ** 2) * (np.abs(z) < h * .40)
    N = np.stack([x / w, y / d, x * 0], -1)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)
    P = P - N * (side * crease * .040)[:, None]
    q = P + seed * 5.3
    puff = .012 * fbm(q, 5, 4, seed) - .010 * np.exp(-np.abs(noise(q * [1, 1, 2.4], 7, seed + 3)) / .10)
    P = P + np.sign(P * [0, 0, 1]) * puff[:, None] * [0, 0, 1] + N * (side * puff)[:, None]
    P[:, 2] -= .018 * (1 - np.abs(x) / w * 2) * (z > 0)
    lining = side * smooth(.80, .88, np.abs((u + .5) % 1 - .5) * 2) * (u > .35)
    return put('棉花被', mesh('棉花被', P, F, U, attrs={'tag': lining}), indoor.satin(f'缎子_{color}{seed}', *SATINS[color]), col, f, loc, (0, 0, rot))


def pillow(col, f, loc, size, m, seed, rot=0.0):
    """鼓鼓的荞麦皮枕头，中间睡塌了，两头收口带褶"""
    w, d, h = size
    P, F, U = rounded_box((w, d, h), .010, r=h * .47, seed=seed, rough=.0003, big=.006)
    x, y, z = P.T
    e = smooth(.6, 1.0, np.abs(y) / (d / 2))
    P[:, 2] = z * (1 - .30 * e) - .022 * np.exp(-(x / (w * .33)) ** 2 - (y / (d * .30)) ** 2) * (z > 0)
    P[:, 0] = x * (1 - .10 * e)
    a = np.arctan2(z, x)
    P[:, 1] += np.sign(y) * e * .004 * np.sin(a * 17)
    P[:, 2] += .006 * fbm(P + seed * 3, 9, 4, seed) - .004 * np.exp(-np.abs(noise(P * [1, 2, 1] + seed, 9, seed)) / .08)
    return put('枕头', mesh('枕头', P, F, U), m, col, f, loc, (0, 0, rot))


def pole(name, a, b, r, col, f, mat):
    a, b = np.array(a, float), np.array(b, float)
    ln = np.linalg.norm(b - a)
    t = np.linspace(0, 1, max(20, int(ln / .012)))
    node = np.exp(-(((t * ln / .27 + a.sum()) % 1 - .5) / .02) ** 2)
    P, F, U = tube(a + np.outer(t, b - a), r + .0022 * node, 14)
    return put(name, mesh(name, P, F, U), mat, col, f)


def net(col, f, x0, x1, y0, y1, z0, z1, gap, corners=True):
    """白纱蚊帐：四根竹竿，纱罩住整铺炕，朝东一面从中间撩开、两边各拢成一束挂在铜钩上。gap：撩开的 y 范围"""
    g, hem = indoor.gauze(), lib.cloth('蚊帐滚边', L(222, 214, 194))
    bam = lib.wood('蚊帐竹竿', L(184, 152, 92), L(112, 82, 46), .8, .45, gloss=.15)
    P0 = {}
    for i, x in enumerate((x0 + .04, x1)):
        for j, y in enumerate((y0 + .05, y1 - .05)):
            pole('蚊帐竿', (x, y, z0 - (.0 if i == 0 else .0)), (x, y, z1 + .05), .013, col, f, bam)
    for a, b in (((x1, y0 + .02, z1), (x1, y1 - .02, z1)), ((x0 + .04, y0 + .02, z1), (x0 + .04, y1 - .02, z1)), ((x0 + .02, y0 + .05, z1 + .02), (x1 + .04, y0 + .05, z1 + .02)), ((x0 + .02, y1 - .05, z1 + .02), (x1 + .04, y1 - .05, z1 + .02))):
        pole('蚊帐横竿', a, b, .011, col, f, bam)
    X, Y = np.meshgrid(np.linspace(x0 + .04, x1, 60), np.linspace(y0 + .03, y1 - .03, 150), indexing='ij')      # 顶
    sag = .07 * np.sin(np.pi * (X - x0) / (x1 - x0)) * np.sin(np.pi * (Y - y0) / (y1 - y0))
    put('蚊帐顶', mesh('蚊帐顶', np.stack([X, Y, z1 - .012 - sag + .006 * noise(np.stack([X, Y, X * 0], -1), 5, 3)], -1), grid_faces(60, 150)), g, col, f)

    def cloth(name, along, base, n, amp, k):
        """垂着的一面。along: (n,3) 上沿"""
        V = np.linspace(0, 1, 50)
        T, W = np.meshgrid(np.linspace(0, 1, n), V, indexing='ij')
        top = np.stack([np.interp(T, np.linspace(0, 1, len(along)), along[:, c]) for c in range(3)], -1)
        o = amp * (.35 + .65 * W) * np.sin(T * k + 1.6 * np.sin(T * 9) + .7 * np.sin(W * 2.5))
        return top + np.stack([o * base[0], o * base[1], -(z1 - z0) * W], -1), T, W
    for name, a, b, nrm, k in (('蚊帐西', (x0 + .03, y0 + .03), (x0 + .03, y1 - .03), (.6, 0), 150),):
        P, T, W = cloth(name, np.array([[*a, z1], [*b, z1]], float), nrm, 360, .02, k)
        put(name, mesh(name, P, grid_faces(360, 50)), g, col, f)
    tie = z0 + .62
    for s, a, b in ((-1, y0 + .04, gap[0]), (1, gap[1], y1 - .04)):               # 朝东的两幅，各拢成一束
        n, nv = 420, 110
        T, W = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, nv), indexing='ij')
        z = z1 + (z0 + .02 - z1) * W
        mid = (y0 + y1) / 2
        wide0, wide1 = (a, mid + .02) if s < 0 else (mid - .02, b)               # 上沿两幅正好对上
        side = a + .05 if s < 0 else b - .05
        k = smooth(z1, tie, z) ** 1.6
        low = smooth(tie, z0 + .1, z)
        y_top = wide0 + (wide1 - wide0) * T
        bw = .035 + .30 * low
        yb = side + (-s) * bw * (T if s < 0 else 1 - T)
        y = y_top * (1 - k) + yb * k
        fold = (.012 + .020 * k + .03 * low) * np.sin(T * 78 + 2 * np.sin(T * 7) + .8 * np.sin(z * 3))
        fold = fold * np.where(np.abs(z - tie) < .06, .55, 1)
        x = x1 + .012 + fold + .02 * k
        z = z - .05 * k * (1 - low) * np.sin(np.pi * T)
        put('蚊帐帘', mesh('蚊帐帘', np.stack([x, y, z], -1), grid_faces(n, nv)), g, col, f)
        yy = side - s * .018
        t = np.linspace(0, 2 * np.pi, 40)                                         # 绑带、铜钩
        P, F, U = tube(np.stack([x1 + .035 + .042 * np.cos(t), yy + .036 * np.sin(t), tie + .008 * np.sin(t * 2)], -1), .007, 8)
        put('蚊帐绑带', mesh('蚊帐绑带', P, F), lib.cloth('蚊帐绑带', L(176, 44, 48)), col, f)
        t = np.linspace(0, 1, 40)
        P, F, U = tube(np.stack([x1 + .012 + .045 * np.sin(t * 4.2), np.full(40, side + s * .012), tie + .11 - .13 * t + .0 * t], -1), .0028, 8)
        put('铜钩', mesh('铜钩', P, F), lib.bsdf_simple('黄铜', L(170, 122, 56), .3, 1.0), col, f)
    for y in ((y0 + .03), (y1 - .03)):
        P, F, U = tube(np.array([[x0 + .04, y, z1 + .004], [x1 + .01, y, z1 + .004]]), .008, 8)
        put('滚边', mesh('滚边', P, F), hem, col, f)
    t = np.linspace(y0 + .03, y1 - .03, 200)                                       # 顶上一圈白布滚边，带荷叶褶
    V = np.linspace(0, 1, 8)
    T, W = np.meshgrid(t, V, indexing='ij')
    put('荷叶边', mesh('荷叶边', np.stack([x1 + .022 + .014 * W * np.sin(T * 60), T, z1 + .012 - .11 * W - .010 * np.abs(np.sin(T * 14)) * W], -1), grid_faces(200, 8)), hem, col, f)
