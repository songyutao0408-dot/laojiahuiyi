"""叶子、草、毛发、纱这些轻薄的东西：变成带透明边的小片。都存成“一个样子 + 很多份摆法”。"""
import bpy
import numpy as np

from web import flat, lowpoly
from web.pieces import cached, normals, quads


def cloud(ms):
    """几个网格放在原点时的点"""
    return np.concatenate([np.array([v.co for v in m.vertices]) for m in ms])


def snap(P, ms, u, v, n, box, size, name, soft=False):
    """从 n 方向正对着拍；box = (u0, u1, v0, v1)，返回贴图"""
    src = [bpy.data.objects.new('样子', m) for m in ms]
    a, b, c, d = box
    V = cloud(ms)
    z = V @ n
    m = flat.ortho(src, tuple(u * a + v * c), tuple(u), tuple(v), b - a, d - c, max(b - a, d - c) / size, float(z.max()) + .02, float(-z.min()) + .02,
                   kinds=('color', 'orm', 'normal'), tmp=str(P.tmp / f'ortho{P.tag}'), ao=.02, samples=8)
    for s in src:
        bpy.data.objects.remove(s)
    m['normal'][..., 3] = .5
    if soft:
        m['color'][..., :3] /= np.maximum(m['color'][..., 3:], .02)
        m['soft'] = np.ones(1)
    return m


def sheet(V, u, v, n, box, nu, nv, flat_=False):
    """跟着叶面弯的一张小格子；法线用正面方向（弯曲已经在法线图里了）"""
    a, b, c, d = box
    A, B = np.meshgrid(np.linspace(a, b, nu + 1), np.linspace(c, d, nv + 1), indexing='ij')
    Q = np.stack([V @ u, V @ v], -1)
    r = max((b - a) / nu, (d - c) / nv) * .45
    w = np.exp(-((A.reshape(-1, 1) - Q[:, 0]) ** 2 + (B.reshape(-1, 1) - Q[:, 1]) ** 2) / r ** 2) + 1e-9
    H = (w @ (V @ n)) / w.sum(1)
    if flat_:
        H[:] = np.median(V @ n)
    X = A.reshape(-1, 1) * u + B.reshape(-1, 1) * v + H[:, None] * n
    F, _ = quads(np.linspace(a, b, nu + 1), np.linspace(c, d, nv + 1))
    return X, F, np.stack([(A.ravel() - a) / (b - a), (B.ravel() - c) / (d - c)], -1)


E = np.eye(3)
VIEW = {'面': [(E[0], E[1])], '立': [(E[0], E[2])], '十字': [(E[0], E[2]), (E[1], E[2])], '叶十字': [(E[0], E[1]), (E[2], E[1])]}


@cached
def cards(P, name, objs, also=(), view='面', nu=1, nv=3, size=192, through=.42, sway=1.0, keep=1.0, crop=.995, flat_=False):
    """objs 每一份摆一张叶片卡。also：和 objs 一一对应、长在一起的（比如枣叶和枣吊）"""
    objs, also = list(objs), [list(q) for q in also]
    groups = {}
    for i, o in enumerate(objs):
        groups.setdefault((o.data.name,) + tuple(q[i].data.name for q in also), []).append(o)
    rng = np.random.default_rng(4)
    n = 0
    for i, (key, g) in enumerate(sorted(groups.items())):
        ms = [bpy.data.meshes[k] for k in key]
        for m, o in zip(ms, [g[0]] + [q[objs.index(g[0])] for q in also]):
            if not m.materials:
                m.materials.append(o.material_slots[0].material)
        for m, o in zip(ms, [g[0]] + [q[objs.index(g[0])] for q in also]):              # 材质挂在物体上的，借给网格
            if m.materials[0] is None:
                m.materials[0] = o.material_slots[0].material
        V = cloud(ms)
        M = np.array([np.array(o.matrix_world) for o in g], 'float32')
        M = M[rng.permutation(len(M))]
        two = next((list(q.material['两色']) for q in g[0].material_slots if q.material and '两色' in q.material), None)
        mid = [(p + q) / 2 for p, q in zip(two[:3], two[3:])] if two else None
        tint = [[p / q for p, q in zip(c, mid)] for c in (two[:3], two[3:])] if two else [[1] * 3] * 2
        for j, (u, v) in enumerate(VIEW[view]):
            nn = np.cross(u, v)
            lo, hi = [np.quantile(np.stack([V @ u, V @ v], -1), q, axis=0) for q in (1 - crop, crop)]
            pad = (hi - lo) * .02
            box = (lo[0] - pad[0], hi[0] + pad[0], lo[1] - pad[1], hi[1] + pad[1])
            m = snap(P, ms, u, v, nn, box, int(size * P.k), name)
            X, F, uv = sheet(V, u, v, nn, box, nu, nv, flat_)
            k = f'{name}{i}' + ('' if j == 0 else '侧')
            P.inst.append(dict(name=k, kind=name, V=X, F=F, uv=uv[F.ravel()], N=np.broadcast_to(nn, X.shape).astype(float), M=M, through=through, sway=sway, tint=tint, cut='镂空'))
            P.maps.append((k, m))
            n += len(F) * len(M)
    print(f'  片 {name} {len(groups)} 种 {len(objs)} 份 {n} 面', flush=True)


def strands(objs):
    """发丝曲线 → 世界坐标 [(根, 点, 3)]"""
    out = []
    for o in objs:
        c = o.data
        k = np.empty(len(c.curves), 'int32')
        c.curves.foreach_get('points_length', k)
        X = np.empty(len(c.points) * 3, 'float32')
        c.position_data.foreach_get('vector', X)
        M = np.array(o.matrix_world)
        X = X.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        if len(set(k)) == 1:
            out.append(X.reshape(len(k), k[0], 3))
        else:
            e = np.cumsum(k)
            out.append(np.stack([X[b - a:b][np.linspace(0, a - 1, 8).round().astype(int)] for a, b in zip(k, e)]))
    return out


def lock(size=(128, 256), n=26, seed=1, tip=.35, deep=.35, low=.62):
    """一绺头发的样子：一根根细丝，梢上散开。返回贴图三张（灰的，颜色另外乘）"""
    W, H = size
    rng = np.random.default_rng(seed)
    a, c = np.zeros((H, W), 'float32'), np.full((H, W), (low + 1) / 2, 'float32')
    nx = np.zeros((H, W), 'float32')
    t = np.linspace(0, 1, H)[:, None]
    x = np.arange(W)[None] + .5
    for i in range(n):
        x0 = W * (.08 + .84 * (i + rng.uniform(0, 1)) / n)
        cx = x0 + W * (.05 * np.sin(t * rng.uniform(2, 6) + rng.uniform(0, 6)) + rng.normal(0, .06) * t ** 2)
        end = 1 - tip * rng.random() ** 1.5
        w = W / n * rng.uniform(.5, 1.0) * np.clip((end - t) / .25, 0, 1) ** .6
        d = np.abs(x - cx) / np.maximum(w, 1e-3)
        k = (d < 1) & (w > .25)
        s = rng.uniform(low, 1.0)
        a[k] = 1
        c = np.where(k, s * (1 - deep * d ** 2), c)
        nx = np.where(k, np.clip((x - cx) / np.maximum(w, 1e-3), -1, 1) * .6, nx)
    one = np.ones_like(a)
    return dict(color=np.stack([c, c, c, a], -1), orm=np.stack([one, one * .55, one * 0, one], -1), normal=np.stack([nx * .5 + .5, one * .5, np.sqrt(1 - nx ** 2) * .5 + .5, one * .5], -1))


@cached
def hair(P, name, objs, color, n=1600, width=.007, segs=6, center=None, body=None, through=0, seed=1, dens=26, tip=.35, L=None):
    """从发丝里挑出 n 根，每根放宽成一绺。center：朝外的方向按它算；body：贴着身体的毛，按身体表面朝向"""
    rng = np.random.default_rng(seed)
    Vs, Fs, Us, Ns, m = [], [], [], [], 0
    L = L or strands(objs)
    tot = sum(len(x) for x in L)
    tree = None
    if body is not None:
        from mathutils.bvhtree import BVHTree
        with flat.only(body):
            bv, bf = lowpoly.arrays(body)
        tree = BVHTree.FromPolygons(bv.tolist(), bf.tolist(), all_triangles=True)
    for X in L:
        k = min(len(X), max(1, round(n * len(X) / tot)))
        X = X[rng.choice(len(X), k, False)][:, np.linspace(0, X.shape[1] - 1, segs + 1).round().astype(int)]
        T = np.gradient(X, axis=1)
        T /= np.maximum(np.linalg.norm(T, axis=2, keepdims=True), 1e-9)
        if tree is not None:
            O = np.array([np.array(tree.find_nearest(p.tolist())[1]) for p in X[:, 0]])[:, None]
            O = np.broadcast_to(O, X.shape)
        else:
            O = X - np.asarray(center)
        O = O + rng.normal(0, .25, (k, 1, 3)) * np.linalg.norm(O, axis=2, keepdims=True)
        S = np.cross(T, O)
        S /= np.maximum(np.linalg.norm(S, axis=2, keepdims=True), 1e-9)
        N = np.cross(S, T)
        if tree is not None:                                                           # 贴身的短毛跟着皮的朝向亮，不一根根发花
            N = np.broadcast_to(np.array([np.array(tree.find_nearest(p.tolist())[1]) for p in X[:, 0]])[:, None], X.shape)
        w = width * rng.uniform(.7, 1.25, (k, 1, 1)) / 2
        V = np.stack([X - S * w, X + S * w], 2).reshape(k, -1, 3)                      # (绺, 段*2, 3)
        a = np.arange(segs) * 2
        f = np.concatenate([np.stack([a, a + 1, a + 3], 1), np.stack([a, a + 3, a + 2], 1)])
        uv = np.stack(np.meshgrid(np.linspace(1, 0, segs + 1), [0, 1], indexing='ij')[::-1], -1).reshape(-1, 2)
        Fs.append((f[None] + np.arange(k)[:, None, None] * V.shape[1]).reshape(-1, 3) + m)
        Vs.append(V.reshape(-1, 3)), Us.append(np.tile(uv, (k, 1))), Ns.append(np.repeat(N[:, :, None], 2, 2).reshape(-1, 3))
        m += V.shape[0] * V.shape[1]
    V, F, U, N = np.concatenate(Vs), np.concatenate(Fs), np.concatenate(Us), np.concatenate(Ns)
    q = lock(n=dens, seed=seed, tip=tip) if tree is None else lock(n=dens, seed=seed, tip=tip, deep=.12, low=.86)
    q['color'][..., :3] *= np.asarray(color[:3])
    P.inst.append(dict(name=name, kind='毛', V=V, F=F, uv=U[F.ravel()], N=N, M=np.eye(4, dtype='float32')[None], through=through, sway=0, tint=[[1] * 3] * 2, cut='镂空'))
    P.maps.append((name, q))
    print(f'  毛 {name} {tot} 根 → {len(F)} 面', flush=True)


def fur(P, name, objs, body, n, width, segs, tones=6):
    """皮毛：按每根的“毛色”分成几档深浅，每档一绺贴图"""
    if P.has(name + '0'):
        for i in range(tones):
            hair(P, f'{name}{i}', None, None)
        return
    X = strands(objs)[0]
    a = objs[0].data.attributes['毛色']
    c = np.empty(len(a.data) * 4, 'float32')
    a.data.foreach_get('color', c)
    c = c.reshape(-1, 4)[:, :3]
    c = c[::len(c) // len(X)] if len(c) != len(X) else c
    k = np.argsort(np.argsort(c.sum(1))) * tones // len(c)
    for i in range(tones):
        hair(P, f'{name}{i}', objs, np.median(c[k == i], 0) * 1.25, n // tones, width, segs, body=body, seed=i + 1, L=[X[k == i]], dens=15, tip=.8)


@cached
def gauze(P, name, objs, u, v, texel=.004, step=.12, off=.0):
    """纱帐、塑料布、蛛网：半透明的一张，跟着褶子起伏"""
    u, v = np.asarray(u, float), np.asarray(v, float)
    n = np.cross(u, v)
    with flat.only(objs):
        V, _ = lowpoly.arrays(objs)
    a, b, c, d = (V @ u).min(), (V @ u).max(), (V @ v).min(), (V @ v).max()
    z = V @ n
    org = u * a + v * c + n * np.median(z)
    m = flat.ortho(objs, tuple(org), tuple(u), tuple(v), b - a, d - c, texel / P.k, float(z.max() - np.median(z)) + .01, float(np.median(z) - z.min()) + .01, kinds=('color', 'orm', 'normal'), tmp=str(P.tmp / f'ortho{P.tag}'), ao=.02, samples=16)
    m['color'][..., :3] /= np.maximum(m['color'][..., 3:], .02)
    m['soft'], m['normal'][..., 3] = np.ones(1), .5
    X, F, uv = sheet(V[::max(len(V) // 20000, 1)], u, v, n, (a, b, c, d), max(int((b - a) / step), 1), max(int((d - c) / step), 1))
    P.add(name, X + n * off, F, uv, m, N=n, cut='纱', rect=(b - a, d - c))


def relief(objs, n, up=.5, miss=0.0):
    """起伏的表面：给 panel 的 shape 用，往下打一条线看有多高"""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    with flat.only(objs):
        V, F = lowpoly.arrays(objs)
    t = BVHTree.FromPolygons(V.tolist(), F.tolist(), all_triangles=True)
    n = Vector(n)

    def f(P):
        out = np.full(len(P), miss, float)
        for i, p in enumerate(P):
            h = t.ray_cast(Vector(p) + n * up, -n, up * 3)[3]
            if h is not None:
                out[i] = up - h
        return out
    return f
