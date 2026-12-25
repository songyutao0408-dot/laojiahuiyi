"""减面、展 UV、把高模的细节烘到低模上。"""
import bpy
import numpy as np

from core.util import mesh
from web.flat import engine, flat, only


def arrays(objs):
    """几个物体变成一整份 (V, 三角面)，世界坐标；修改器先算好"""
    dg = bpy.context.evaluated_depsgraph_get()
    Vs, Fs, n = [], [], 0
    for o in objs:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        me.calc_loop_triangles()
        v = np.empty(len(me.vertices) * 3, 'float32')
        me.vertices.foreach_get('co', v)
        f = np.empty(len(me.loop_triangles) * 3, 'int32')
        me.loop_triangles.foreach_get('vertices', f)
        M = np.array(o.matrix_world)
        v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        f = f.reshape(-1, 3)
        if np.linalg.det(M[:3, :3]) < 0:
            f = f[:, ::-1]
        Vs.append(v)
        Fs.append(f + n)
        n += len(v)
        e.to_mesh_clear()
    return np.concatenate(Vs), np.concatenate(Fs)


def joined(objs, name='并', rand=None):
    """把一堆物体并成一个（世界坐标）。每件自己的坐标、随机数、UV、属性都带着，材质算出来才和原来一样"""
    dg = bpy.context.evaluated_depsgraph_get()
    rng = np.random.default_rng(5)
    got, mats, parts, names = {}, {}, [], set()
    for o in objs:
        plain = not o.modifiers
        key = o.data.name if plain else o.name
        if key not in got:
            e = o.evaluated_get(dg)
            me = e.to_mesh()
            me.calc_loop_triangles()
            nt = len(me.loop_triangles)
            q = lambda a, k, n, ty: (lambda b: (a.foreach_get(k, b), b)[1])(np.empty(n, ty))
            d = dict(V=q(me.vertices, 'co', len(me.vertices) * 3, 'float32').reshape(-1, 3), N=q(me.vertices, 'normal', len(me.vertices) * 3, 'float32').reshape(-1, 3), F=q(me.loop_triangles, 'vertices', nt * 3, 'int32').reshape(-1, 3),
                     m=q(me.loop_triangles, 'material_index', nt, 'int32'), at={}, uv=None, flat=not (len(me.polygons) and me.polygons[0].use_smooth))
            if me.uv_layers:
                d['uv'] = q(me.uv_layers[0].data, 'uv', len(me.loops) * 2, 'float32').reshape(-1, 2)[q(me.loop_triangles, 'loops', nt * 3, 'int32')]
            for a in me.attributes:
                if a.domain == 'POINT' and a.data_type in ('FLOAT', 'FLOAT_COLOR', 'BYTE_COLOR') and not a.name.startswith('.'):
                    k = 1 if a.data_type == 'FLOAT' else 4
                    d['at'][a.name] = q(a.data, 'value' if k == 1 else 'color', len(me.vertices) * k, 'float32').reshape(-1, k)
                    names.add((a.name, k))
            d['mat'] = [s.material for s in o.material_slots]
            e.to_mesh_clear()
            got[key] = d
        d = got[key]
        M = np.array(o.matrix_world)
        F = d['F'][:, ::-1] if np.linalg.det(M[:3, :3]) < 0 else d['F']
        uv = None if d['uv'] is None else (d['uv'].reshape(-1, 3, 2)[:, ::-1].reshape(-1, 2) if F is not d['F'] else d['uv'])
        idx = np.array([mats.setdefault(m.name, len(mats)) if m else 0 for m in ([s.material for s in o.material_slots] or [None])], 'int32')
        parts.append((d, d['V'] @ M[:3, :3].T + M[:3, 3], F, uv, idx[np.minimum(d['m'], len(idx) - 1)], rng.random() if rand is None else rand))
    n = np.cumsum([0] + [len(p[1]) for p in parts])
    V = np.concatenate([p[1] for p in parts]).astype('float32')
    F = np.concatenate([p[2] + a for p, a in zip(parts, n)]).astype('int32')
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V))
    me.vertices.foreach_set('co', V.ravel())
    me.loops.add(F.size)
    me.loops.foreach_set('vertex_index', F.ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype='int32'))
    for m in mats:
        me.materials.append(bpy.data.materials[m])
    me.polygons.foreach_set('material_index', np.concatenate([p[4] for p in parts]).astype('int32'))
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.concatenate([np.zeros((len(p[2]) * 3, 2), 'float32') if p[3] is None else p[3] for p in parts]).ravel())
    me.attributes.new('自己的坐标', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.concatenate([p[0]['V'] for p in parts]).ravel())
    me.attributes.new('自己的朝向', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.concatenate([p[0]['N'] for p in parts]).ravel())
    me.attributes.new('自己的随机', 'FLOAT', 'POINT').data.foreach_set('value', np.concatenate([np.full(len(p[1]), p[5], 'float32') for p in parts]))
    for a, k in names:
        x = np.concatenate([p[0]['at'].get(a, np.zeros((len(p[1]), k), 'float32')) for p in parts])
        me.attributes.new(a, 'FLOAT' if k == 1 else 'FLOAT_COLOR', 'POINT').data.foreach_set('value' if k == 1 else 'color', x.ravel())
    me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.concatenate([np.full(len(p[2]), not p[0]['flat']) for p in parts]))
    return bpy.data.objects.new(name, me)


def modify(o, *mods):
    for kind, kw in mods:
        m = o.modifiers.new(kind, kind)
        for k, v in kw.items():
            setattr(m, k, v)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    old = o.data
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)
    return o


def bounds(objs):
    with only(objs):
        V, _ = arrays(objs)
    return V.min(0), V.max(0)


def reduce(name, objs, tris, remesh=None, smooth=2, flip=False, clip=None, thin=False, double=True, fine=()):
    """remesh：先按这么细的格子融成一整张皮（许多小件叠在一起、看不见里头的时候用）。fine：{名字: 面数}，门环这种小圆件单独减，不然跟着大块减成六边形"""
    small = [o for o in objs if o.name.split('.')[0] in fine]
    if small:
        big = reduce(name, [o for o in objs if o not in small], tris, remesh, smooth, flip, clip, thin, double)
        more = [reduce(f'{name}_{i}', [o], fine[o.name.split('.')[0]], double=False) for i, o in enumerate(small)]
        with bpy.context.temp_override(active_object=big, object=big, selected_objects=[big] + more, selected_editable_objects=[big] + more):
            bpy.ops.object.join()
        return big
    from core.util import mesh
    solid = [m for o in objs for m in o.modifiers if thin and m.type == 'SOLIDIFY']      # 衣服只取一层：两层挨太近，减面以后里层会戳出来
    for m in solid:
        m.show_viewport = False
    with only(objs):
        V, F = arrays(objs)
    for m in solid:
        m.show_viewport = True
    if clip:                                                                           # 只要这个盒子里的
        c = V[F].mean(1)
        F = F[((c > clip[0]) & (c < clip[1])).all(1)]
        k, F = np.unique(F, return_inverse=True)
        V, F = V[k], F.reshape(-1, 3)
    me = mesh(name, V, F[:, ::-1] if flip else F)                                      # flip：原来的面朝里，网页只画正面，要翻过来
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    mods = [('WELD', dict(merge_threshold=1e-5))]
    if remesh:
        mods += [('REMESH', dict(mode='VOXEL', voxel_size=remesh)), ('SMOOTH', dict(iterations=smooth))]
    n = len(F) if not remesh else None
    o = modify(o, *mods)
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if n > tris:
        o = modify(o, ('DECIMATE', dict(ratio=tris / n, use_collapse_triangulate=True)))
    outward(o, double and not name.endswith('身_低'))                                              # 身体里头看不见，不补背面
    o.data.materials.clear()
    o.data.shade_smooth()
    return o


def drift(o, objs, n=600):
    """减面走样了没有：原来的面上随便点 n 个点，离低模多远（米）。返回 (九成五以内, 偏出 1 厘米的占几成)"""
    from mathutils.bvhtree import BVHTree
    with only(objs):
        V, F = arrays(objs)
    T = V[F]
    a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    rng = np.random.default_rng(1)
    k = rng.choice(len(F), n, p=a / a.sum())
    w = rng.dirichlet((1, 1, 1), n)
    P = np.einsum('ni,nij->nj', w, T[k])
    v, f = arrays([o])
    t = BVHTree.FromPolygons(v.tolist(), f.tolist(), all_triangles=True)
    d = np.array([9 if q is None else q for q in (t.find_nearest(p.tolist())[3] for p in P)])
    return float(np.quantile(d, .95)), float((d > .01).mean())


def outward(o, double=True):
    """面都朝外：网页只画正面。封口的按里外翻；不封口的一片（铁皮、布、瓦）打几条线看哪边敞亮，两边都看得见的补一层背面"""
    import bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    b = bmesh.new()
    b.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(b)
    i = np.arange(9) + .5
    z, a = 1 - i / 9 * .9, i * 2.399963
    D = np.stack([np.cos(a) * np.sqrt(1 - z * z), np.sin(a) * np.sqrt(1 - z * z), z], -1)

    def clear(f, sign):
        """从这一面出去，多少线跑得出去"""
        n = np.array(f.normal) * sign
        u = np.cross(n, [0, 0, 1] if abs(n[2]) < .9 else [1, 0, 0])
        u /= max(np.linalg.norm(u), 1e-9)
        c = f.calc_center_median() + Vector(n * 6e-4)
        return np.mean([tree.ray_cast(c, Vector(d @ np.stack([u, np.cross(n, u), n])), .6)[3] is None for d in D])
    seen, turn, both = set(), [], []
    for f in b.faces:
        if f.index in seen:
            continue
        isle, st = [], [f]
        seen.add(f.index)
        while st:
            g = st.pop()
            isle.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        st.append(h)
        if not any(len(e.link_faces) == 1 for g in isle for e in g.edges):
            continue
        top = sorted(isle, key=lambda g: -g.calc_area())[:8]
        w = np.array([g.calc_area() for g in top]) + 1e-12
        front, back = (np.average([clear(g, s) for g in top], weights=w) for s in (1, -1))
        if back > front:
            turn += isle
        if double and min(front, back) > .35:
            both += isle
    bmesh.ops.reverse_faces(b, faces=turn)
    if both:
        q = bmesh.ops.duplicate(b, geom=both)
        bmesh.ops.reverse_faces(b, faces=[g for g in q['geom'] if isinstance(g, bmesh.types.BMFace)])
        b.normal_update()
        for v in [g for g in q['geom'] if isinstance(g, bmesh.types.BMVert)]:            # 和正面错开一点，不然两层叠着，烘光互相遮黑
            v.co += v.normal * 8e-4
        print(f'  {o.name} 补背面 {len(both)}/{len(b.faces) - len(both)} 面', flush=True)
    b.to_mesh(o.data)
    b.free()


def unwrap(o, size=1024, pad=4, layer='UVMap'):
    """xatlas 展开；按面拐点写 UV"""
    import xatlas
    me = o.data
    me.calc_loop_triangles()
    V = np.empty(len(me.vertices) * 3, 'float32')
    me.vertices.foreach_get('co', V)
    F = np.empty(len(me.loop_triangles) * 3, 'int32')
    me.loop_triangles.foreach_get('vertices', F)
    L = np.empty(len(F), 'int32')
    me.loop_triangles.foreach_get('loops', L)
    a = xatlas.Atlas()
    a.add_mesh(V.reshape(-1, 3), F.reshape(-1, 3).astype('uint32'))
    co, po = xatlas.ChartOptions(), xatlas.PackOptions()
    co.max_iterations, co.normal_deviation_weight, co.max_cost = 2, 1.2, 6.0
    po.resolution, po.padding, po.bilinear = size, pad, True
    a.generate(co, po)
    _, idx, uv = a[0]
    q = np.zeros((len(me.loops), 2), 'float32')
    q[L] = uv[idx.ravel()]
    (me.uv_layers.get(layer) or me.uv_layers.new(name=layer)).data.foreach_set('uv', q.ravel())
    return a.utilization


def target(o, size, name='烘', alpha=False):
    """给低模一个材质，里头一张空图当烘焙的落点"""
    im = bpy.data.images.new(name, size, size, alpha=True, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    m = bpy.data.materials.new(name)
    t = m.node_tree
    nd = t.nodes.new('ShaderNodeTexImage')
    nd.image = im
    t.nodes.active = nd
    o.data.materials.clear()
    o.data.materials.append(m)
    return im, m


def bake(low, high, size, out=.02, dist=.05, kinds=('color', 'orm', 'normal'), samples=4, ao=.05, margin=8, rand=None):
    """高模 → 低模。返回 {kind: (H, W, 4)}，第一行在上头"""
    with only(high):
        one = joined(high, rand=rand)
    high = [one]
    sc = engine(samples)
    r = sc.render.bake
    r.use_selected_to_active, r.cage_extrusion, r.max_ray_distance = True, out, dist
    r.margin, r.margin_type, r.use_clear = margin, 'EXTEND', True
    res, turned = {}, np.zeros(1, bool)
    with only(list(high) + [low]):
        bpy.ops.object.select_all(action='DESELECT')
        for h in high:
            h.select_set(True)
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        for k in [*kinds, 'back']:
            if k == 'back' and ('orm' not in kinds or not turned.any()):
                break
            im, m = target(low, size)
            if k == 'normal':
                r.normal_space = 'TANGENT'
                with flat(high, None, None, True):
                    bpy.ops.object.bake(type='NORMAL')
            else:
                with flat(high, k, ao if k in ('orm', 'back') else None, True):
                    bpy.ops.object.bake(type='EMIT')
            a = np.empty(size * size * 4, 'float32')
            im.pixels.foreach_get(a)
            res[k] = a.reshape(size, size, 4)[::-1].copy()
            if k == 'normal':
                turned = res[k][..., 2] < .5
                res[k][..., :3] = face_out(res[k][..., :3])
            low.data.materials.clear()
            bpy.data.materials.remove(m)
            bpy.data.images.remove(im)
    if 'back' in res:                                                                  # 原模型朝里的面，遮挡量反了会全黑
        q = res.pop('back')
        res['orm'][turned, 0] = q[turned, 0]
    me = one.data
    bpy.data.objects.remove(one)
    bpy.data.meshes.remove(me)
    return res


def face_out(n):
    """高模朝里的面，法线翻过来"""
    return np.where(n[..., 2:3] < .5, 1 - n, n)


def tube(name, o, nu, nv, knee=2.4, share=.78):
    """树干这样一圈一圈的网格（(ns+1) × nz，最后一列和头一列重合）：抹平了隔几格取一点，绕一圈展成长方形。
    knee：这么高以下是人眼跟前，分到贴图的 share 成"""
    me = o.data
    P = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', P)
    P = P.reshape(-1, 3)
    nz = int(np.argmax(np.abs(np.diff(P[:, 2])) > .5 * np.ptp(P[:, 2]))) + 1
    P = P.reshape(-1, nz, 3)
    ring = P[:-1]
    kz, ku = nz // nv + 1, len(ring) // nu + 1
    S = sum(np.roll(ring, i, 0) for i in range(-ku // 2, ku // 2 + 1)) / (ku // 2 - -ku // 2 + 1)
    pad = np.pad(S, ((0, 0), (kz // 2, kz // 2), (0, 0)), 'edge')
    pad[:, :kz // 2, 2] = 2 * S[:, :1, 2] - S[:, 1:kz // 2 + 1, 2][:, ::-1]
    pad[:, -(kz // 2):, 2] = 2 * S[:, -1:, 2] - S[:, -kz // 2 - 1:-1, 2][:, ::-1][:, :kz // 2]
    S = np.stack([pad[:, i:i + nz] for i in range(2 * (kz // 2) + 1)]).mean(0)
    i, j = np.linspace(0, len(ring), nu + 1).round().astype(int), np.unique(np.linspace(0, nz - 1, nv + 1).round().astype(int))
    Q = S[i % len(ring)][:, j]
    z = Q[..., 2].mean(0)
    v = np.where(z < knee, (z - z[0]) / (knee - z[0]) * share, share + (z - knee) / (z[-1] - knee) * (1 - share))
    U, W = np.meshgrid(np.linspace(0, 1, nu + 1), v, indexing='ij')
    a, b = np.meshgrid(np.arange(nu), np.arange(len(j) - 1), indexing='ij')
    n = len(j)
    a = (a * n + b).ravel()
    F = np.concatenate([np.stack([a, a + n, a + n + 1], 1), np.stack([a, a + n + 1, a + 1], 1)])
    m = mesh(name, (Q.reshape(-1, 3) @ np.array(o.matrix_world)[:3, :3].T + np.array(o.matrix_world)[:3, 3]).astype('float32'), F)
    m.uv_layers.new(name='UVMap').data.foreach_set('uv', np.stack([U, W], -1).reshape(-1, 2)[F.ravel()].ravel().astype('float32'))
    m.shade_smooth()
    c = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(c)
    return c
