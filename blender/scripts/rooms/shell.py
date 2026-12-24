"""屋里的壳子：旧大白墙、水泥墙裙、磨旧的砖地、白灰顶棚。

屋里的坐标架：局部 x 往东、y 往北（屋里坐标的 -z）、z 从地坪往上，原点在屋子西北角。
"""
import numpy as np

from core.shapes import brick_meshes, frame, put, rbox
from core.util import fbm, grid_faces, mesh, noise, smooth, yard
from materials import indoor, lib


def room_frame(name, col, R, floor):
    x, y, _ = yard(R['origin']['x'], 0, R['origin']['z'])
    return frame(name, col, (x, y, floor), 0)


def sub(name, col, parent, loc, angle=0.0):
    f = frame(name, col, loc, angle)
    f.parent = parent
    return f


def grid(a, b, step, cuts=()):
    g = np.linspace(a, b, max(2, int((b - a) / step) + 1))
    return np.unique(np.r_[g, [c for c in cuts if a < c < b]].round(5))


def wall(name, col, f, L, H, mat, dado_mat, holes=(), dado=.55, seed=0, amp=.007, gaps=()):
    """一面墙。holes [(x0,x1,z0,z1)]；gaps 是墙裙断开的地方（门洞）"""
    X = grid(0, L, .045, [h for q in holes for h in q[:2]])
    Z = grid(0, H, .045, [h for q in holes for h in q[2:]])
    A, B = np.meshgrid(X, Z, indexing='ij')
    q = np.stack([A, A * 0 + seed * 5.1, B], -1)
    e = np.minimum(np.minimum(A, L - A), np.minimum(B, H - B))
    Y = -.014 - amp * (fbm(q, 1.3, 4, seed) + .5 * noise(q, 7, seed + 1)) * smooth(0, .15, e)
    F = grid_faces(len(X), len(Z))
    P = np.stack([A, Y, B], -1)
    c = P.reshape(-1, 3)[F].mean(1)
    keep = np.ones(len(F), bool)
    for x0, x1, z0, z1 in holes:
        keep &= ~((c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 2] > z0) & (c[:, 2] < z1))
    put(name, mesh(name, P, F[keep]), mat, col, f)
    if not dado:
        return
    edges = [0.0] + [v for g in sorted(gaps) for v in g] + [L]
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a < .03:
            continue
        X = grid(a, b, .03)
        z = np.r_[np.linspace(0, dado - .012, 26), dado - .006, dado - .002, dado, dado + .001]
        y = np.r_[np.full(26, .013), .012, .009, .004, -.010]
        A, B = np.meshgrid(X, z, indexing='ij')
        q = np.stack([A, A * 0 + seed * 3.7, B], -1)
        Y = -.014 - np.broadcast_to(y, A.shape) - .005 * (fbm(q, 2.2, 4, seed + 4) + .4) * (y > 0) - amp * .4
        B = B + .007 * noise(np.stack([A, A * 0, A * 0], -1), 5, seed) * (B > dado - .05)
        put('墙裙', mesh('墙裙', np.stack([A, Y, B], -1), grid_faces(len(X), len(z))), dado_mat, col, f)


def ceiling(name, col, f, x0, x1, y0, y1, z, mat, seed=0):
    X, Y = np.meshgrid(grid(x0, x1, .06), grid(y0, y1, .06), indexing='ij')
    q = np.stack([X, Y, X * 0], -1)
    P = np.stack([X, Y, z - .016 - .010 * fbm(q, .9, 4, seed)], -1)
    put(name, mesh(name, P, grid_faces(*X.shape, flip=True)), mat, col, f)


def floor(col, f, x0, x1, y0, y1, paths=(), seed=5, skip=None):
    """淡红旧砖错缝平铺：常走的地方踩低了、磨白了，砖缝里都是土"""
    rng = np.random.default_rng(seed)
    m = lib.old_brick('磨旧的地砖', stain=False, pale=.75, tone=(1.0, .95, .90, 1))
    br = brick_meshes(m, 12, tag='地砖', res=.012, chips=3)
    BL, BW, BH, g = .24, .115, .053, .008

    def sink(x, y):
        s = 0
        for (ax, ay), (bx, by), w in paths:
            t = np.clip(((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), 0, 1)
            s = np.maximum(s, np.exp(-((x - ax - t * (bx - ax)) ** 2 + (y - ay - t * (by - ay)) ** 2) / w ** 2))
        return -.010 * s
    X, Y = np.meshgrid(grid(x0, x1, .05), grid(y0, y1, .05), indexing='ij')
    q = np.stack([X, Y, X * 0], -1)
    put('砖缝土', mesh('砖缝土', np.stack([X, Y, sink(X, Y) - .0065 + .0022 * fbm(q, 6, 4, 2)], -1), grid_faces(*X.shape)), lib.cement('砖缝土', .8), col, f)
    for j in range(int((y1 - y0) / (BW + g)) + 2):
        for i in range(int((x1 - x0) / (BL + g)) + 2):
            x, y = x0 + (i + (.5 if j % 2 else 0)) * (BL + g), y0 + (j + .5) * (BW + g)
            if x > x1 + .1 or y > y1 + .05 or (skip and skip(x, y)):
                continue
            put('地砖', br[rng.integers(12)], None, col, f, (x, y, sink(x, y) - BH / 2 + rng.normal(0, .0011)),
                (rng.normal(0, .004) + rng.integers(2) * np.pi, rng.normal(0, .003), rng.normal(0, .004)))


def reveal(col, f, x0, x1, z0, z1, depth, mat, sill=None):
    """窗洞里侧：抹灰的两边和顶，水泥窗台。局部：墙面 y=0、往里（+y）是洞"""
    for x, s in ((x0, -1), (x1, 1)):
        rbox('洞侧', (.02, depth, z1 - z0), mat, col, f, (x + s * .008, depth / 2 + .002, (z0 + z1) / 2), res=.06, r=.006, seed=3, rough=.001)
    rbox('洞顶', (x1 - x0, depth, .02), mat, col, f, ((x0 + x1) / 2, depth / 2 + .002, z1 + .008), res=.06, r=.006, seed=4, rough=.001)
    if sill:
        rbox('窗台', (x1 - x0 + .06, depth + .05, .035), sill, col, f, ((x0 + x1) / 2, depth / 2 - .02, z0 - .014), res=.02, r=.008, seed=5, rough=.002, chips=4)
