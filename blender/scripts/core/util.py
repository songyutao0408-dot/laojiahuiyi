"""公共工具：坐标换算、读布局数据、噪声、建网格、读贴图。"""
import functools
import math
import pathlib
import runpy

import bpy
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[3]
TEX = ROOT / 'textures'
LAYOUT = {k: v for k, v in runpy.run_path(str(ROOT / 'prompt' / 'layout.py')).items() if k.isupper()}


def yard(x, y, z):
    """院子坐标 (x 东, y 上, z 南) → Blender (x 东, y 北, z 上)。全项目只在这里换算。"""
    return (x, -z, y)


# ---------------------------------------------------------------- 噪声
def _hash(ix, iy, iz, seed):
    seed = int(seed)
    ix, iy, iz = np.asarray(ix, np.uint64), np.asarray(iy, np.uint64), np.asarray(iz, np.uint64)
    h = (ix * 374761393 + iy * 668265263 + iz * 1274126177 + seed * 974711) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1103515245) & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 2246822519) & 0xFFFFFFFF
    return ((h ^ (h >> 13)) & 0xFFFFFF) / 0xFFFFFF


def noise(p, scale=1.0, seed=0):
    """三维值噪声，返回约 -1..1。p: (..., 3)"""
    p = np.asarray(p, float) * scale
    i = np.floor(p).astype(np.int64)
    f = p - i
    i = i + 100000
    f = f * f * f * (f * (f * 6 - 15) + 10)
    r = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = ((f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1])
                     * (f[..., 2] if dz else 1 - f[..., 2]))
                r = r + w * _hash(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return r * 2 - 1


def fbm(p, scale=1.0, octaves=4, seed=0, gain=0.5):
    a, s, r, t = 1.0, scale, 0, 0
    for o in range(octaves):
        r = r + a * noise(p, s, seed + o * 17)
        t += a
        a *= gain
        s *= 2.03
    return r / t


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- 贴图
def image(name, color=True):
    """按路径载入图片（重复用同一份）。"""
    path = str(TEX / name)
    key = name + ('' if color else '|data')
    im = bpy.data.images.get(key)
    if im is None:
        im = bpy.data.images.load(path)
        im.name = key
        im.colorspace_settings.name = 'sRGB' if color else 'Non-Color'
    return im


@functools.lru_cache(None)
def _pixels(name):
    im = image(name, False)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[..., 0]
    return a


def sample(name, u, v):
    """双线性取灰度贴图（平铺），用来做真的位移。"""
    a = _pixels(name)
    h, w = a.shape
    x = (np.asarray(u) % 1) * w - .5
    y = (np.asarray(v) % 1) * h - .5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    g = lambda i, j: a[j % h, i % w]
    return ((g(x0, y0) * (1 - fx) + g(x0 + 1, y0) * fx) * (1 - fy)
            + (g(x0, y0 + 1) * (1 - fx) + g(x0 + 1, y0 + 1) * fx) * fy)


# ---------------------------------------------------------------- 网格
def collection(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def mesh(name, verts, faces, uv=None, smooth_shade=True, attrs=None):
    """verts (n,3)；faces (m,4) 或 (m,3)；uv (n,2) 按顶点给；attrs {名字: (n,) 数值}"""
    verts = np.asarray(verts, np.float32).reshape(-1, 3)
    faces = np.asarray(faces, np.int32)
    k = faces.shape[1]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set('co', verts.ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set('vertex_index', faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set('loop_start', np.arange(0, faces.size, k, dtype=np.int32))
    if uv is not None:
        l = me.uv_layers.new(name='UVMap')
        l.data.foreach_set('uv', np.asarray(uv, np.float32).reshape(-1, 2)[faces.ravel()].ravel())
    for n, a in (attrs or {}).items():
        at = me.attributes.new(n, 'FLOAT', 'POINT')
        at.data.foreach_set('value', np.asarray(a, np.float32).ravel())
    me.update(calc_edges=True)
    me.validate()
    if smooth_shade:
        me.shade_smooth()
    return me


def grid_faces(nu, nv, wrap_u=False, flip=False):
    """P[i, j] 排成 (nu, nv) 的网格面。"""
    iu = np.arange(nu if wrap_u else nu - 1)
    jv = np.arange(nv - 1)
    i, j = np.meshgrid(iu, jv, indexing='ij')
    i2 = (i + 1) % nu
    f = np.stack([i * nv + j, i2 * nv + j, i2 * nv + j + 1, i * nv + j + 1], -1).reshape(-1, 4)
    return f[:, ::-1] if flip else f


def obj(name, me, mat=None, col=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    o = bpy.data.objects.new(name, me)
    if mat is not None and me is not None and len(me.materials) == 0:
        me.materials.append(mat)
    o.location, o.rotation_euler, o.scale = loc, rot, scale
    (col or bpy.context.scene.collection).objects.link(o)
    return o


def grid_normals(P, wrap_u=False):
    if wrap_u:
        du = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    else:
        du = np.gradient(P, axis=0)
    dv = np.gradient(P, axis=1)
    n = np.cross(du, dv)
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)


def rounded_box(size, res, r=0.004, seed=0, rough=0.0012, chips=0, chip_size=.02, big=0.0):
    """带圆角、磕碰、起伏的长方体，返回 (verts, faces, uv)。中心在原点；uv 以米为单位（长边为 v）。"""
    size = np.asarray(size, float)
    h = size / 2
    n = np.maximum((size / res).astype(int), 2)
    V, F, U = [], [], []
    base = 0
    L = int(np.argmax(size))
    for ax in range(3):
        a, b = [k for k in range(3) if k != ax]
        for s in (-1, 1):
            u = np.linspace(-1, 1, n[a] + 1)
            v = np.linspace(-1, 1, n[b] + 1)
            # 边上加密，圆角才圆
            u = np.sign(u) * (1 - (1 - np.abs(u)) ** 1.25)
            v = np.sign(v) * (1 - (1 - np.abs(v)) ** 1.25)
            A, B = np.meshgrid(u, v, indexing='ij')
            P = np.zeros(A.shape + (3,))
            P[..., a], P[..., b], P[..., ax] = A * h[a], B * h[b], s * h[ax]
            f = grid_faces(len(u), len(v), flip=((s > 0) == (ax == 1)))
            V.append(P.reshape(-1, 3))
            F.append(f + base)
            base += len(V[-1])
            c = [a, b]
            uu = P[..., [k for k in c if k != L][0]] if L in c else P[..., a]
            vv = P[..., L] if L in c else P[..., b]
            U.append(np.stack([uu + ax * .37, vv], -1).reshape(-1, 2))
    V, F, U = np.concatenate(V), np.concatenate(F), np.concatenate(U)
    q = V + seed * 7.31
    rr = min(r, h.min() * .95)
    rad = rr
    for c in range(chips):  # 磕掉的角
        rng = np.random.default_rng(seed * 100 + c)
        corner = h * rng.choice([-1, 1], 3)
        corner[L] *= rng.uniform(.2, 1)
        d = np.linalg.norm(V - corner, axis=1) / (chip_size * rng.uniform(.6, 1.4))
        rad = np.maximum(rad, np.minimum(h.min() * .9, rr + chip_size * .7 * (1 - smooth(.3, 1.1, d))))
    rad = np.asarray(rad)[..., None] if np.ndim(rad) else rad
    inner = np.clip(V, -(h - rad), h - rad)
    d = V - inner
    ln = np.linalg.norm(d, axis=1, keepdims=True)
    N = np.where(ln > 1e-9, d / np.maximum(ln, 1e-9), 0)
    P = inner + N * rad
    P = P + N * (rough * fbm(q, 60, 3, seed) + rough * .8 * noise(q, 220, seed))[:, None]
    if big:
        P = P + big * np.stack([noise(q, 3, seed + 5), noise(q, 3, seed + 6), noise(q, 3, seed + 7)], -1)
    return P, F, U


def box(name, x0, x1, y0, y1, z0, z1, mat, col):
    """平直的盒子，只给遮光体、暗处用。"""
    P, F, U = rounded_box((x1 - x0, y1 - y0, z1 - z0), 10, r=.001, rough=0)
    return obj(name, mesh(name, P, F, U, False), mat, col, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def rot2(deg):
    a = math.radians(deg)
    return np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
