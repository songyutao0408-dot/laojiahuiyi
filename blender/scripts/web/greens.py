"""叶子、草、毛发、纱这些轻薄的东西：变成带透明边的小片。都存成“一个样子 + 很多份摆法”。"""
import bpy
import numpy as np

from web import atlas, flat, lowpoly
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


def lock(size=(128, 256), n=26, seed=1, tip=.35, deep=.35, low=.62, gap=1.0):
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
        w = gap * W / n * rng.uniform(.5, 1.0) * np.clip((end - t) / .25, 0, 1) ** .6
        d = np.abs(x - cx) / np.maximum(w, 1e-3)
        k = (d < 1) & (w > .25 * gap)
        s = rng.uniform(low, 1.0)
        a[k] = 1
        c = np.where(k, s * (1 - deep * d ** 2), c)
        nx = np.where(k, np.clip((x - cx) / np.maximum(w, 1e-3), -1, 1) * .6, nx)
    one = np.ones_like(a)
    return dict(color=np.stack([c, c, c, a], -1), orm=np.stack([one, one * .55, one * 0, one], -1), normal=np.stack([nx * .5 + .5, one * .5, np.sqrt(1 - nx ** 2) * .5 + .5, one * .5], -1))


@cached
def hair(P, name, objs, color, n=1600, width=.007, segs=6, center=None, body=None, through=0, seed=1, dens=26, tip=.35, L=None, gap=1.0):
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
    q = lock(n=dens, seed=seed, tip=tip, gap=gap) if tree is None else lock(n=dens, seed=seed, tip=tip, deep=.12, low=.86, gap=gap)
    q['color'][..., :3] *= np.asarray(color[:3])
    P.inst.append(dict(name=name, kind='毛', V=V, F=F, uv=U[F.ravel()], N=N, M=np.eye(4, dtype='float32')[None], through=through, sway=0, tint=[[1] * 3] * 2, cut='镂空'))
    P.maps.append((name, q))
    print(f'  毛 {name} {tot} 根 → {len(F)} 面', flush=True)


def ribbons(name, X, O, width, color, seed=1, vary=.45, tip=.3):
    """真发丝 → 一根根中间鼓起来的细带子，给低模烘贴图用。X (根, 点, 3)；O 每根朝外的方向 (根, 1, 3)；color 一个颜色或每根一个"""
    rng = np.random.default_rng(seed)
    k, s = X.shape[:2]
    T = np.gradient(X, axis=1)
    T /= np.maximum(np.linalg.norm(T, axis=2, keepdims=True), 1e-9)
    Q = np.cross(T, np.broadcast_to(O, X.shape))
    Q /= np.maximum(np.linalg.norm(Q, axis=2, keepdims=True), 1e-9)
    N = np.cross(Q, T)
    w = width * rng.uniform(.7, 1.3, (k, 1, 1)) * np.linspace(1, tip, s)[None, :, None] / 2
    V = np.stack([X - Q * w, X + N * w * .8, X + Q * w], 2).reshape(k, -1, 3)
    a = (np.arange(s - 1)[:, None] * 3 + np.arange(2)).ravel()
    f = np.concatenate([np.stack([a, a + 1, a + 4], 1), np.stack([a, a + 4, a + 3], 1)])
    F = (f[None] + np.arange(k)[:, None, None] * V.shape[1]).reshape(-1, 3)
    c = np.broadcast_to(np.asarray(color, float)[..., :3].reshape(-1, 3), (k, 3)) * rng.uniform(1 - vary, 1 + vary, (k, 1))
    me = bpy.data.meshes.new(name)
    me.vertices.add(V.shape[0] * V.shape[1])
    me.vertices.foreach_set('co', V.astype('float32').ravel())
    me.loops.add(F.size)
    me.loops.foreach_set('vertex_index', F.astype('int32').ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype='int32'))
    me.update(calc_edges=True)
    me.shade_smooth()
    at = me.attributes.new('发色', 'FLOAT_COLOR', 'POINT')
    at.data.foreach_set('color', np.repeat(np.c_[c, np.ones(k)][:, None], V.shape[1], 1).astype('float32').ravel())
    m = bpy.data.materials.new(name)
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    n = t.nodes.new('ShaderNodeAttribute')
    n.attribute_name = '发色'
    t.links.new(n.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .42
    me.materials.append(m)
    return bpy.data.objects.new(name, me)


def out(body, P):
    """这些点跟前的皮朝哪边"""
    t = bvh(body)
    return [np.array(t.find_nearest(p.tolist())[1]) for p in P]


def bvh(objs):
    from mathutils.bvhtree import BVHTree
    with flat.only(objs):
        V, F = lowpoly.arrays(objs)
    return BVHTree.FromPolygons(V.tolist(), F.tolist(), all_triangles=True)


@cached
def cap(P, name, objs, color, body, center, tris=2600, size=1024, voxel=.0045, fat=.0055):
    """一头头发：外头包一层壳，真发丝的纹路烘在壳上；发际线那一圈靠透明露出发茬"""
    X = np.concatenate([x[:, np.linspace(0, x.shape[1] - 1, 9).round().astype(int)] for x in strands(objs)])
    rng = np.random.default_rng(2)
    skin = bvh(body)
    some = X[rng.choice(len(X), min(len(X), 9000), False)]
    out = some - np.asarray(center)
    solid = ribbons('发团', some, out[:, 4:5], fat, (1, 1, 1), vary=0, tip=.6)
    me = solid.data                                                                    # 带子底下补一面，成了封口的条，才能并成一团
    s = X.shape[1]
    a = np.arange(s - 1) * 3
    f = np.concatenate([np.stack([a, a + 3, a + 5], 1), np.stack([a, a + 5, a + 2], 1), [[0, 2, 1], [s * 3 - 3, s * 3 - 2, s * 3 - 1]]])
    V0, F0 = np.array([v.co for v in me.vertices]), np.array([p.vertices[:] for p in me.polygons])
    F0 = np.concatenate([F0, (f[None] + np.arange(len(some))[:, None, None] * s * 3).reshape(-1, 3)])
    me = bpy.data.meshes.new('发团')
    me.from_pydata(V0.tolist(), [], F0.tolist())
    solid = bpy.data.objects.new('发团', me)
    lo = lowpoly.reduce(name + '_低', [solid], tris * 2, voxel)
    import bmesh
    b = bmesh.new()
    b.from_mesh(lo.data)
    for _ in range(3):
        bmesh.ops.smooth_vert(b, verts=b.verts, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    b.normal_update()
    M = lo.matrix_world
    drop = [q for q in b.faces if skin.ray_cast(M @ q.calc_center_median(), q.normal, .025)[0] is not None]      # 朝着头皮的里子不要
    bmesh.ops.delete(b, geom=drop, context='FACES')
    seen, small = set(), []                                                            # 零碎的小块不要
    for q in b.faces:
        if q in seen:
            continue
        st, isle = [q], [q]
        seen.add(q)
        while st:
            for e in st.pop().edges:
                for r in e.link_faces:
                    if r not in seen:
                        seen.add(r), st.append(r), isle.append(r)
        if len(isle) < 60:
            small += isle
    bmesh.ops.delete(b, geom=small, context='FACES')
    b.to_mesh(lo.data)
    b.free()
    lo.data.shade_smooth()
    fine = X[rng.permutation(len(X))[:60000]]
    hi = ribbons('发丝', fine, (fine - np.asarray(center))[:, 4:5], .0011, np.asarray(color[:3]) * .5)
    size = max(int(size * P.k / 8), 4) * 8
    lowpoly.unwrap(lo, size, 4)
    m = lowpoly.bake(lo, [hi], size, .012, .035, kinds=('color', 'normal'), margin=6)
    hit = (m['color'][..., :3].max(-1) > 0) & (m['color'][..., 3] > .5)
    m['orm'] = np.ones_like(m['color']) * np.array([1, .48, 0, 1], 'float32')
    thick = atlas.blur(hit.astype('float32'), max(int(4 * P.k), 1)) > .45                                            # 头发密的地方，丝缝里垫上暗色，不透
    for k, v in (('color', np.r_[np.asarray(color[:3]) * .55, 1]), ('orm', [.7, .5, 0, 1]), ('normal', [.5, .5, 1, .5])):
        m[k][~hit] = v
    m['color'][..., 3] = hit | thick
    V, F, uv = P.read(lo)
    P.add(name, V, F, uv, m, cut='镂空')
    print(f'  发壳 {name} {len(X)} 根 → {len(F)} 面 {size}²', flush=True)


def unbury(V, F, uv, m):
    """几层衣服叠在一起，有几处互相陷进去，量出来全黑，露在外头就是一块黑斑：用旁边的补。布的褶子也压到四成，斜着照才不碎"""
    calm(V, F, uv, m, .4)
    r, ok = m['orm'][..., :1].astype('float32'), m['orm'][..., :3].max(-1) > 0
    good = ok & (atlas.blur((r[..., 0] < .12).astype('float32'), 1) < .01)
    m['orm'][..., 0] = np.where(ok, atlas.fill(np.repeat(r, 3, -1), good, 24)[..., 0] * .7 + .3, 0)


def soft_ao(V, F, uv, m):
    """毛一根挨一根，互相挡得发花，抬匀"""
    m['orm'][..., 0] = np.where(m['orm'][..., :3].max(-1) > 0, .75 + .25 * m['orm'][..., 0], 0)
    m['orm'][..., 1] = np.where(m['orm'][..., 1] > .3, np.maximum(m['orm'][..., 1], .92), m['orm'][..., 1])      # 毛不反光；鼻头、眼珠还是亮的
    m['normal'][..., :3] = m['normal'][..., :3] * .45 + np.array([.5, .5, 1]) * .55       # 毛尖的起伏太碎，亮点会闪


def puff(lo, X, body, k=.6):
    """把减面后的身子按毛的厚度鼓起来：看附近的毛梢离皮有多高"""
    from mathutils.kdtree import KDTree
    t = bvh(body)
    X = X[::max(len(X) // 30000, 1)]
    h = np.array([t.find_nearest(p.tolist())[3] or 0 for p in X[:, -1]])
    kd = KDTree(len(X))
    for i, p in enumerate(X[:, 0]):
        kd.insert(p.tolist(), i)
    kd.balance()
    me = lo.data
    H = np.zeros(len(me.vertices))
    for i, v in enumerate(me.vertices):
        q = kd.find_n(lo.matrix_world @ v.co, 12)
        H[i] = np.median([h[j] for _, j, d in q]) if q[4][2] < .012 else 0
    E = np.array([e.vertices[:] for e in me.edges])
    for _ in range(3):                                                                 # 厚薄抹匀，但没毛的地方（眼、鼻、嘴）不动
        s, n = np.zeros_like(H), np.zeros_like(H)
        for a, b in ((0, 1), (1, 0)):
            np.add.at(s, E[:, a], H[E[:, b]]), np.add.at(n, E[:, a], 1)
        H = np.where(H > 0, H * .5 + .5 * s / np.maximum(n, 1), 0)
    N = np.array([v.normal for v in me.vertices])
    C = np.array([v.co for v in me.vertices]) + N * (H * k)[:, None]
    me.vertices.foreach_set('co', C.astype('float32').ravel())
    me.update()
    print(f'    毛厚 {np.median(H[H > 0]) * 1000:.1f} 毫米，最厚 {H.max() * 1000:.0f}', flush=True)
    return lo


def tuck(cloth, then=None, near=.02, by=.005):
    """衣服盖着的皮肤往里收一点，减面以后才不会从布里戳出来。给 prop(after=…) 用"""
    def f(V, F, uv, m):
        calm(V, F, uv, m)
        if then:
            then(V, F, uv, m)
        t = bvh(cloth)
        N = normals(V, F)
        n = 0
        for i, (p, q) in enumerate(zip(V.copy(), N)):
            if t.ray_cast((p - q * .004).tolist(), q.tolist(), near + .004)[0] is not None:
                V[i] = p - q * by
                n += 1
        print(f'    往里收了 {n} 个点', flush=True)
    return f


def calm(V, F, uv, m, k=.3):
    """真皮肤会透光，毛孔的影子很淡；网页里不透光，起伏压到三成，不然斜着照像砂纸"""
    n = m['normal']
    n[..., :3] = (n[..., :3] - [.5, .5, 1]) * k + [.5, .5, 1]
    n[..., 3] = (n[..., 3] - .5) * k + .5


def glossy(V, F, uv, m):
    """公鸡尾巴、胸脯的黑羽毛是闪蓝绿光的，颜色图里没有这层光，添一点"""
    c = m['color'][..., :3]
    k = np.clip(1 - c.mean(-1, keepdims=True) / .09, 0, 1)
    m['color'][..., :3] = c + k * np.array([.012, .08, .09], c.dtype)


def ink(X, color, r=.00016, most=.8):
    """把眉毛一根根画进脸的贴图里。给 prop(after=…) 用"""
    def f(V, F, uv, m):
        from mathutils.bvhtree import BVHTree
        t = BVHTree.FromPolygons(V.tolist(), F.tolist(), all_triangles=True)
        c = m['color']
        H, W = c.shape[:2]
        acc = np.zeros((H, W), 'float32')
        U = uv.reshape(-1, 3, 2)
        s = np.linspace(0, X.shape[1] - 1, 40)
        i = np.minimum(s.astype(int), X.shape[1] - 2)
        Q = X[:, i] * (1 - (s - i))[None, :, None] + X[:, i + 1] * (s - i)[None, :, None]
        area = 0
        for p in Q.reshape(-1, 3):
            q, _, j, d = t.find_nearest(p.tolist())
            if q is None or d > .01:
                continue
            a, b, e = V[F[j]]
            u, v, w = b - a, e - a, np.array(q) - a
            uu, uv_, vv, wu, wv = u @ u, u @ v, v @ v, w @ u, w @ v
            z = max(uu * vv - uv_ * uv_, 1e-18)
            g, k = (vv * wu - uv_ * wv) / z, (uu * wv - uv_ * wu) / z
            x, y = ((1 - g - k) * U[j, 0] + g * U[j, 1] + k * U[j, 2]) * (W, H) - .5
            y = H - 1 - y
            area = area or ((np.linalg.norm(np.cross(u, v)) / max(abs(np.linalg.det([U[j, 1] - U[j, 0], U[j, 2] - U[j, 0]])) * W * H, 1e-9)) ** .5)
            ix, iy = int(np.floor(x)), int(np.floor(y))
            for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                if 0 <= ix + dx < W and 0 <= iy + dy < H:
                    acc[iy + dy, ix + dx] += (1 - abs(x - ix - dx)) * (1 - abs(y - iy - dy))
        step = np.linalg.norm(np.diff(Q, axis=1), axis=2).mean()
        k = most * (1 - np.exp(-acc * step * 2 * r / max(area, 1e-6) ** 2))
        c[..., :3] = c[..., :3] * (1 - k[..., None]) + np.asarray(color[:3]) * k[..., None]
        m['orm'][..., 1] = m['orm'][..., 1] * (1 - k) + .7 * k
        print(f'    画眉毛 {len(X)} 根，一格 {area * 1000:.2f} 毫米', flush=True)
    return f


def coat(objs):
    """皮毛的每一根和它的颜色"""
    X = strands(objs)[0]
    a = objs[0].data.attributes['毛色']
    c = np.empty(len(a.data) * 4, 'float32')
    a.data.foreach_get('color', c)
    c = c.reshape(-1, 4)[:, :3]
    return X, c[::len(c) // len(X)] if len(c) != len(X) else c


def fur(P, name, objs, body, n, width, segs, tones=6):
    """皮毛：按每根的“毛色”分成几档深浅，每档一绺贴图"""
    if P.has(name + '0'):
        for i in range(tones):
            hair(P, f'{name}{i}', None, None)
        return
    X, c = coat(objs)
    k = np.argsort(np.argsort(c.sum(1))) * tones // len(c)
    mid = np.array([np.median(c[k == i], 0) for i in range(tones)])
    mid[:2] = mid[:2] * .35 + mid[2] * .65                                             # 毛边是稀疏插上去的，最深的两档太跳
    for i in range(tones):
        hair(P, f'{name}{i}', objs, mid[i] * 1.25, n // tones, width, segs, body=body, seed=i + 1, L=[X[k == i]], dens=8, tip=.85, gap=.6)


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
        out = np.full(len(P), np.nan if miss is None else miss, float)
        for i, p in enumerate(P):
            h = t.ray_cast(Vector(p) + n * up, -n, up * 3)[3]
            if h is not None:
                out[i] = up - h
        no = np.isnan(out)
        if no.any() and not no.all():                                                  # 边上、洞里没打着的，跟着最近的走
            Q = np.asarray(P)
            for i in np.nonzero(no)[0]:
                out[i] = out[~no][np.linalg.norm(Q[~no] - Q[i], axis=1).argmin()]
        return out
    return f
