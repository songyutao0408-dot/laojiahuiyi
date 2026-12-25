"""攒一批低模：拍平的墙（panel）、减面烘过的东西（prop）、一片片重复的叶子（leaves）、纯色的挡光体（plain）。
最后拼大图、展光照 UV、烘光、导出。"""
import functools
import json
import pathlib
import pickle
import time

import bpy
import numpy as np

from web import atlas, flat, lowpoly


def normals(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    out = np.zeros_like(V)
    for i in range(3):
        np.add.at(out, F[:, i], n)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def quads(X, Y):
    """两串坐标线 → 网格三角面，点按 (i, j) 排"""
    n, m = len(X), len(Y)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij')
    a = i * m + j
    q = np.stack([a, a + m, a + m + 1, a + 1], -1).reshape(-1, 4)
    return np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]), np.stack([i, j], -1).reshape(-1, 2)


def cached(fn):
    """每件拍完存一份，下回直接拿来用；换了精度、点名重做（redo）的才重拍"""
    @functools.wraps(fn)
    def go(self, name, *a, **k):
        f = self.tmp / 'pieces' / f'{name}@{self.k:g}.pkl'
        if f.exists() and not any(name.startswith(r) for r in self.redo):
            L, I, M = pickle.loads(f.read_bytes())
        else:
            n = len(self.list), len(self.inst), len(self.maps)
            fn(self, name, *a, **k)
            L, I, M = self.list[n[0]:], self.inst[n[1]:], self.maps[n[2]:]
            del self.list[n[0]:], self.inst[n[1]:], self.maps[n[2]:]
            M = [(key, {c: m.astype('float16') for c, m in d.items()}) for key, d in M]
            f.parent.mkdir(exist_ok=True)
            f.write_bytes(pickle.dumps((L, I, M), 4))
            for key, d in M:
                bad = float((d['normal'][..., 2] < .45)[d['color'][..., 3] > .5].mean())
                if bad > .2:
                    print(f'  ！{key} 有 {bad:.0%} 的面里外反了', flush=True)
        self.list += L
        self.inst += I
        self.maps += M
    return go


class Pieces:
    def __init__(self, tmp, scale=1.0, redo=()):
        self.redo = tuple('' if r == '全部' else r for r in redo)
        self.tmp, self.k = pathlib.Path(tmp), scale                                   # scale：贴图清楚到几成，打草稿时小一点
        self.tmp.mkdir(parents=True, exist_ok=True)
        self.list, self.inst, self.maps = [], [], []

    def add(self, name, V, F, uv, maps, N=None, cut=False, rect=None):
        """uv 按点给（n,2）或按面拐点给（3m,2），0..1，v 朝上；N 按点"""
        V, F = np.asarray(V, float), np.asarray(F)
        uv = np.asarray(uv, float)
        uv = uv[F.ravel()] if len(uv) == len(V) and len(uv) != F.size else uv
        N = normals(V, F) if N is None else np.broadcast_to(np.asarray(N, float), V.shape)
        self.list.append(dict(name=name, V=V, F=F, uv=uv, N=N, cut=cut, rect=rect))
        self.maps.append((name, maps))
        if rect is None or cut:
            maps['normal'][..., 3] = .5

    def panel(self, name, objs, origin, u, v, w, h, texel=.0022, holes=(), **k):
        """大的一面切成几块，每块不超过一张大图"""
        most = 2030 * texel / self.k
        nx, ny = max(int(np.ceil(w / most)), 1), max(int(np.ceil(h / most)), 1)
        for i in range(nx):
            for j in range(ny):
                x, y, a, b = w * i / nx, h * j / ny, w / nx, h / ny
                hs = [(max(p[0] - x, 0), min(p[1] - x, a), max(p[2] - y, 0), min(p[3] - y, b)) for p in holes]
                hs = [q for q in hs if q[1] > q[0] and q[3] > q[2]]
                self._panel(name if nx * ny == 1 else f'{name}_{i}{j}', objs, np.asarray(origin, float) + np.asarray(u, float) * x + np.asarray(v, float) * y, u, v, a, b, texel, hs, **k)

    @cached
    def _panel(self, name, objs, origin, u, v, w, h, texel=.0022, holes=(), front=.1, back=.3, step=None, shape=None, off=0.0, cut=False, ao=.05, samples=4):
        """一面平的（或微微起伏的）：shape(x, y) 给出沿法线抬多高，step 是网格多密"""
        t = time.time()
        u, v, o = (np.asarray(q, float) for q in (u, v, origin))
        n = np.cross(u, v)
        m = flat.ortho(objs, tuple(o), tuple(u), tuple(v), w, h, texel / self.k, front, back, tmp=str(self.tmp / 'ortho'), ao=ao, samples=samples)
        if step:
            X, Y = np.linspace(0, w, max(int(w / step), 1) + 1), np.linspace(0, h, max(int(h / step), 1) + 1)
        else:
            X = np.array(sorted({0, w, *[q for a in holes for q in a[:2]]}), float)
            Y = np.array(sorted({0, h, *[q for a in holes for q in a[2:]]}), float)
        H, W = m['color'].shape[:2]
        z = (m.pop('height')[..., 0] - .5) * 4
        if shape is not None:
            from PIL import Image                                                      # 起伏是缓的，隔十来格算一个，中间插出来
            q, k = W // 12 + 2, H // 12 + 2
            A, B = np.meshgrid((np.arange(q) + .5) / q * w, (1 - (np.arange(k) + .5) / k) * h)
            c = np.asarray(shape(o + A.reshape(-1, 1) * u + B.reshape(-1, 1) * v), 'float32').reshape(k, q)
            z = z - np.asarray(Image.fromarray(c).resize((W, H), Image.BILINEAR))
        ok = m['color'][..., 3] > .5
        z = z - (np.median(z[ok]) if ok.any() else 0)
        m['normal'][..., 3] = np.where(ok, np.clip(z / .05 + .5, 0, 1), .5)               # 法线图的第四格存高低：±2.5 厘米
        F, ij = quads(X, Y)
        cx, cy = (X[ij[:, 0]] + X[ij[:, 0] + 1]) / 2, (Y[ij[:, 1]] + Y[ij[:, 1] + 1]) / 2
        keep = np.ones(len(ij), bool)
        for a, b, c, d in holes:
            keep &= ~((cx > a) & (cx < b) & (cy > c) & (cy < d))
        F = F[np.r_[keep, keep]]
        A, B = np.meshgrid(X, Y, indexing='ij')
        P = o + A.reshape(-1, 1) * u + B.reshape(-1, 1) * v + n * off
        if shape is not None:
            P = P + n * np.asarray(shape(P)).reshape(-1, 1)
        self.add(name, P, F, np.stack([A.ravel() / w, B.ravel() / h], -1), m, N=n, cut=cut, rect=(w, h))
        print(f'  拍 {name} {m["color"].shape[1]}×{m["color"].shape[0]} {time.time() - t:.0f}s', flush=True)

    @cached
    def prop(self, name, objs, tris, size, remesh=None, out=.012, dist=.05, ao=.05, low=None, keep_uv=False, samples=4):
        t = time.time()
        size = int(size * self.k)
        objs = list(objs)
        lo = low() if low else lowpoly.reduce(name + '_低', objs, tris, remesh)
        util = 1 if keep_uv else lowpoly.unwrap(lo, size)
        m = lowpoly.bake(lo, objs, size, out, dist, ao=ao, samples=samples)            # 没打着的地方不透明度是 0，拼图时拿旁边的颜色补
        V, F, uv = self.read(lo)
        self.add(name, V, F, uv, m)
        bpy.data.objects.remove(lo)
        print(f'  烘 {name} {len(F)} 面 {size}² 用了 {util:.0%} {time.time() - t:.0f}s', flush=True)

    @staticmethod
    def read(o):
        me = o.data
        me.calc_loop_triangles()
        V, F, L = np.empty(len(me.vertices) * 3), np.empty(len(me.loop_triangles) * 3, int), np.empty(len(me.loop_triangles) * 3, int)
        me.vertices.foreach_get('co', V)
        me.loop_triangles.foreach_get('vertices', F)
        me.loop_triangles.foreach_get('loops', L)
        uv = np.empty(len(me.loops) * 2)
        me.uv_layers[0].data.foreach_get('uv', uv)
        M = np.array(o.matrix_world)
        return V.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3], F.reshape(-1, 3), uv.reshape(-1, 2)[L]

    @cached
    def sheet(self, name, o, step, w, h, texel=.0012, front=.08):
        """糊在墙上的纸：原来就是 (nx, nz) 的格子，隔几格取一个点；破边靠透明"""
        M = np.array(o.matrix_world)
        with flat.only([o]):
            V, F = lowpoly.arrays([o])
        L = np.array([v.co for v in o.data.vertices])
        nz = int(np.argmax(L[1:, 0] != L[:-1, 0])) + 1
        nx = len(L) // nz
        i, j = (np.unique(np.r_[np.arange(0, n, step), n - 1]) for n in (nx, nz))
        idx = (i[:, None] * nz + j[None]).ravel()
        F, _ = quads(i, j)
        u, v = M[:3, 0] / np.linalg.norm(M[:3, 0]), M[:3, 2] / np.linalg.norm(M[:3, 2])
        org = M[:3, 3] - u * w / 2 - v * h / 2
        m = flat.ortho([o], tuple(org), tuple(u), tuple(v), w, h, texel / self.k, front, .1, tmp=str(self.tmp / 'ortho'), ao=.02)
        P = V[idx] + np.cross(u, v) * .0012
        q = P - org
        self.add(name, P, F, np.stack([q @ u / w, q @ v / h], -1), m, N=np.cross(u, v), cut=True, rect=(w, h))

    @cached
    def plain(self, name, objs, color, rough=.9):
        with flat.only(objs):
            V, F = lowpoly.arrays(objs)
        V, F = V[F.ravel()], np.arange(F.size).reshape(-1, 3)                         # 平直的，各面各算各的朝向
        c = np.ones((8, 8, 4), 'float32')
        c[..., :3] = color[:3]
        r = np.ones_like(c)
        r[..., :3] = 1, rough, 0
        n = np.ones_like(c)
        n[..., :3] = .5, .5, 1
        self.add(name, V, F, np.full((F.size, 2), .5), dict(color=c, orm=r, normal=n))

    @cached
    def leaves(self, name, objs, tris, size=256, through=.42, sway=1.0):
        """同一批小网格撒了很多份：每种网格减面、烘一张小图，再记下每一份摆在哪儿"""
        t = time.time()
        groups = {}
        for o in objs:
            groups.setdefault(o.data.name, []).append(o)
        for i, (_, g) in enumerate(sorted(groups.items())):
            src = bpy.data.objects.new('样子', g[0].data)
            lo = lowpoly.reduce(f'{name}{i}_低', [src], tris)
            sz = max(np.ptp([v.co for v in lo.data.vertices], axis=0))
            lowpoly.unwrap(lo, size, 2)
            m = lowpoly.bake(lo, [src], size, out=.06 * sz, dist=.2 * sz, ao=.001, margin=4, rand=.5)
            m['color'][..., 3], m['normal'][..., 3] = 1, .5
            V, F, uv = self.read(lo)
            key = f'{name}{i}'
            two = next((list(q.material['两色']) for q in g[0].material_slots if q.material and '两色' in q.material), None)
            mid = [(p + q) / 2 for p, q in zip(two[:3], two[3:])] if two else None
            self.inst.append(dict(tint=[[p / q for p, q in zip(c, mid)] for c in (two[:3], two[3:])] if two else [[1] * 3] * 2, name=key, kind=name, V=V, F=F, uv=uv, N=normals(V, F), M=np.array([np.array(o.matrix_world) for o in g], 'float32'), through=through, sway=sway))
            self.maps.append((key, m))
            bpy.data.objects.remove(lo)
            bpy.data.objects.remove(src)
        print(f'  叶 {name} {len(groups)} 种 {len(objs)} 份 {time.time() - t:.0f}s', flush=True)

    # ------------------------------------------------------------ 收尾
    def pack(self, name, size=2048):
        at = atlas.Atlas(size)
        for k, m in self.maps:
            at.add(k, m)
        pages, spot = at.build()
        atlas.save(pages, self.tmp, name)
        self.pages = [f'{name}{i}' for i in range(len(pages))]
        for p in self.list + self.inst:
            pg, x, y, w, h = spot[p['name']]
            p['page'], q, p['uv0'] = pg, p['uv'], p['uv']
            p['uv'] = np.stack([x + q[:, 0] * w, 1 - (y + (1 - q[:, 1]) * h)], -1)
        self.maps = []

    def material(self, page, cut=False):
        key = self.pages[page] + ('_镂空' if cut else '')
        m = bpy.data.materials.get(key)
        if m:
            return m
        m = bpy.data.materials.new(key)
        t = m.node_tree
        t.nodes.clear()
        n = t.nodes.new
        im = {}
        for k in ('color', 'orm', 'normal'):
            im[k] = n('ShaderNodeTexImage')
            im[k].image = bpy.data.images.load(str(self.tmp / f'{self.pages[page]}_{k}.png'), check_existing=True)
            im[k].image.colorspace_settings.name = 'sRGB' if k == 'color' else 'Non-Color'
        b, o, s, nm = n('ShaderNodeBsdfPrincipled'), n('ShaderNodeOutputMaterial'), n('ShaderNodeSeparateColor'), n('ShaderNodeNormalMap')
        nm.uv_map = 'UVMap'
        t.links.new(im['color'].outputs[0], b.inputs['Base Color'])
        t.links.new(im['orm'].outputs[0], s.inputs[0])
        t.links.new(s.outputs[1], b.inputs['Roughness'])
        t.links.new(s.outputs[2], b.inputs['Metallic'])
        t.links.new(im['normal'].outputs[0], nm.inputs['Color'])
        t.links.new(nm.outputs[0], b.inputs['Normal'])
        if cut:
            t.links.new(im['color'].outputs[1], b.inputs['Alpha'])
        t.links.new(b.outputs[0], o.inputs[0])
        return m

    def spread(self, size):
        """光照 UV：平的一面就是一个长方形；别的东西各自展开；再一起排进一张图，每米的像素数都一样"""
        import xatlas
        area = sum(p['rect'][0] * p['rect'][1] if p['rect'] else np.linalg.norm(np.cross(p['V'][p['F'][:, 1]] - p['V'][p['F'][:, 0]], p['V'][p['F'][:, 2]] - p['V'][p['F'][:, 0]]), axis=1).sum() / 2 for p in self.list)
        fine = lambda p: 1.0 if not p['name'].startswith(('枝', '树干1')) and not p['name'].endswith('影') else .25    # 高处、远处的粗一点
        d = size / area ** .5 * 1.1
        while True:
            boxes = []
            for p in self.list:
                if p['rect']:
                    w, h = (min(max(int(np.ceil(q * d)), 3), size - 4) for q in p['rect'])
                    boxes.append((w, h, p['uv0'] * [w - 1, h - 1] + .5))
                    continue
                q, inv = np.unique(np.round(p['V'], 5), axis=0, return_inverse=True)
                a = xatlas.Atlas()
                a.add_mesh(q.astype('float32'), inv.ravel()[p['F']].astype('uint32'))
                co, po = xatlas.ChartOptions(), xatlas.PackOptions()
                co.max_iterations, co.max_cost, co.normal_deviation_weight = 1, 10.0, .8
                po.texels_per_unit, po.padding, po.bilinear, po.blockAlign = d * fine(p), 2 if fine(p) == 1 else 1, True, False
                a.generate(co, po)
                _, idx, uv = a[0]
                boxes.append((a.width, a.height, uv[idx.ravel()] * [a.width, a.height]))
            order, x, y, row, spots, ok = sorted(range(len(boxes)), key=lambda i: -boxes[i][1]), 0, 0, 0, {}, True
            for i in order:
                w, h = boxes[i][0] + 4, boxes[i][1] + 4
                if x + w > size:
                    x, y, row = 0, y + row, 0
                spots[i], row, x = (x + 2, y + 2), max(row, h), x + w
                ok &= w <= size and y + h <= size
            if ok:
                break
            print(f'    每米 {d:.0f} 点排不下（到 {y + row} 行）', flush=True)
            d *= .92
        for i, p in enumerate(self.list):
            p['uv2'] = (boxes[i][2] + spots[i]) / size
        self.light = (size, size)
        print(f'  光照图 {size}²，每米 {d:.0f} 个点，用到第 {y + row} 行', flush=True)

    def merge(self, light=1024):
        """按大图合成几个物体，展开光照 UV"""
        self.spread(light)
        out = []
        for pg in range(len(self.pages)):
            for cut in (False, True):
                L = [p for p in self.list if p['page'] == pg and p['cut'] == cut]
                if not L:
                    continue
                n = np.cumsum([0] + [len(p['V']) for p in L])
                V, N = (np.concatenate([p[k] for p in L]) for k in 'VN')
                F = np.concatenate([p['F'] + a for p, a in zip(L, n)])
                uv, uv2 = (np.concatenate([p[k] for p in L]) for k in ('uv', 'uv2'))
                me = bpy.data.meshes.new(f'块{pg}{"镂空" if cut else ""}')
                me.vertices.add(len(V))
                me.vertices.foreach_set('co', V.ravel().astype('float32'))
                me.loops.add(F.size)
                me.loops.foreach_set('vertex_index', F.ravel().astype('int32'))
                me.polygons.add(len(F))
                me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype='int32'))
                me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel().astype('float32'))
                me.uv_layers.new(name='Lightmap').data.foreach_set('uv', uv2.ravel().astype('float32'))
                me.update(calc_edges=True)
                me.shade_smooth()
                me.normals_split_custom_set(N[F.ravel()].tolist())
                o = bpy.data.objects.new(me.name, me)
                o.data.materials.append(self.material(pg, cut))
                bpy.context.scene.collection.objects.link(o)
                out.append((o, V, F))
        self.objs = [o for o, _, _ in out]
        return self.objs

    def bake_light(self, name, casters, samples=96, sun=None):
        """天光（直接+反弹）和太阳的反弹光，两遍加起来；太阳直射留给网页实时算"""
        import hashlib
        mark = hashlib.md5(b''.join(np.asarray(p[k], 'float32').tobytes() for p in self.list for k in ('V', 'uv2')) + f'{self.light}{samples}'.encode()).hexdigest()
        done = self.tmp / f'{name}_light.txt'
        if done.exists() and done.read_text() == mark:
            print('  光没变，用上回的', flush=True)
            return
        sc = flat.engine(samples, 4)
        sc.cycles.sample_clamp_indirect = 6
        b = sc.render.bake
        b.use_selected_to_active, b.margin, b.margin_type = False, 6, 'EXTEND'
        b.use_pass_color = False
        im = bpy.data.images.new('光', *self.light, alpha=True, float_buffer=True)
        im.colorspace_settings.name = 'Non-Color'
        tm = []
        for m in {s.material for o in self.objs for s in o.material_slots}:
            nd = m.node_tree.nodes.new('ShaderNodeTexImage')
            nd.image = im
            u = m.node_tree.nodes.new('ShaderNodeUVMap')
            u.uv_map = 'Lightmap'
            m.node_tree.links.new(u.outputs[0], nd.inputs[0])
            m.node_tree.nodes.active = nd
            tm.append((m, nd, u))
        for o in self.objs:
            o.data.uv_layers.active = o.data.uv_layers['Lightmap']
        suns = [o for o in bpy.data.objects if o.type == 'LIGHT' and o.data.type == 'SUN']
        bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
        sky = bg.inputs[1].default_value
        tot = 0
        with flat.only(list(self.objs) + list(casters) + suns):
            bpy.ops.object.select_all(action='DESELECT')
            for o in self.objs:
                o.select_set(True)
            bpy.context.view_layer.objects.active = self.objs[0]
            for on in (True, False):                                                  # 先天光，再太阳
                t = time.time()
                bg.inputs[1].default_value = sky if on else 0
                for s in suns:
                    s.hide_render = on
                b.use_pass_direct, b.use_pass_indirect = on, True
                bpy.ops.object.bake(type='DIFFUSE')
                a = np.empty(self.light[0] * self.light[1] * 4, 'float32')
                im.pixels.foreach_get(a)
                tot = tot + a.reshape(self.light[1], self.light[0], 4)[::-1, :, :3]
                print(f'  {"天光" if on else "反弹光"} {time.time() - t:.0f}s', flush=True)
        bg.inputs[1].default_value = sky
        for s in suns:
            s.hide_render = False
        for m, nd, u in tm:
            m.node_tree.nodes.remove(nd)
            m.node_tree.nodes.remove(u)
        bpy.data.images.remove(im)
        for o in self.objs:
            o.data.uv_layers.active = o.data.uv_layers['UVMap']
        np.save(self.tmp / f'{name}_light.npy', tot.astype('float32'))
        done.write_text(mark)

    def open_sky(self, rays=20):
        """每片叶子、每粒土能看见多少天（0..1）：树冠里头、墙根底下的就暗"""
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        Vs, Fs, leafy, n = [], [], [], 0
        for p in self.list:
            Vs.append(p['V']), Fs.append(p['F'] + n), leafy.append(np.zeros(len(p['F']), bool))
            n += len(p['V'])
        for p in self.inst:
            if p['kind'] in ('土粒',):
                continue
            V = np.einsum('nij,vj->nvi', p['M'][:, :3, :3], p['V']) + p['M'][:, None, :3, 3]
            Vs.append(V.reshape(-1, 3))
            Fs.append((p['F'][None] + np.arange(len(V))[:, None, None] * len(p['V'])).reshape(-1, 3) + n)
            leafy.append(np.ones(len(Fs[-1]), bool))
            n += V.shape[0] * V.shape[1]
        leafy = np.concatenate(leafy)
        tree = BVHTree.FromPolygons(np.concatenate(Vs).tolist(), np.concatenate(Fs).tolist(), all_triangles=True)
        i = np.arange(rays) + .5
        z, a = 1 - i / rays * .95, i * 2.399963
        D = [Vector(q) for q in np.stack([np.cos(a) * np.sqrt(1 - z * z), np.sin(a) * np.sqrt(1 - z * z), z], -1)]
        for p in self.inst:
            size = np.linalg.norm(p['M'][:, :3, 0], axis=1) * np.ptp(p['V'], axis=0).max()
            out = np.empty(len(p['M']))
            for k, (c, s) in enumerate(zip((np.einsum('nij,j->ni', p['M'][:, :3, :3], p['V'].mean(0)) + p['M'][:, :3, 3]), size)):
                tot = 0
                for d in D:
                    q, left = Vector(c) + d * float(s) * .75 + Vector((0, 0, .004)), 1.0
                    for _ in range(3):                                                 # 叶子透光，挡一半；别的全挡
                        hit, _, f, _ = tree.ray_cast(q, d, 30)
                        if f is None:
                            break
                        left = left * .5 if leafy[f] else 0
                        if left < .2:
                            break
                        q = hit + d * .01
                    tot += left
                out[k] = tot / rays
            p['sky'] = out.astype('float32')

    def export(self, folder, name, glass=()):
        t = time.time()
        self.open_sky()
        print(f'  叶子见天多少 {time.time() - t:.0f}s', flush=True)
        folder = pathlib.Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        extra = []
        meta = []
        for p in self.inst:
            V, F, uv, N = p['V'], p['F'], p['uv'], p['N']
            me = bpy.data.meshes.new(p['name'])
            me.from_pydata(V.tolist(), [], F.tolist())
            me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel())
            me.shade_smooth()
            o = bpy.data.objects.new('叶_' + p['name'], me)
            me.materials.append(self.material(p['page']))
            bpy.context.scene.collection.objects.link(o)
            extra.append(o)
        off = 0
        with open(folder / f'{name}.bin', 'wb') as f:
            C = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], 'float32')   # Blender → 网页坐标
            for p in self.inst:
                M = (C @ p['M'] @ C.T).transpose(0, 2, 1).astype('<f4')                       # 按列排，three.js 直接能用
                f.write(M.tobytes())
                f.write(p['sky'].astype('<f4').tobytes())
                meta.append(dict(mesh='叶_' + p['name'], kind=p['kind'], count=len(M), offset=off, through=p['through'], sway=p['sway'], tint=p.get('tint', [[1] * 3] * 2)))
                off += M.nbytes + p['sky'].nbytes
        (folder / f'{name}.json').write_text(json.dumps(dict(pages=self.pages, instances=meta, glass=glass), ensure_ascii=False))
        bpy.ops.object.select_all(action='DESELECT')
        for o in self.objs + extra:
            o.hide_render = False
            o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(folder / f'{name}.glb'), use_selection=True, export_format='GLB', export_yup=True, export_image_format='NONE',
                                  export_tangents=False, export_animations=False, export_lights=False, export_cameras=False, export_apply=False)
        print('导出', folder / f'{name}.glb', round((folder / f'{name}.glb').stat().st_size / 1e6, 1), 'MB', flush=True)

    # ------------------------------------------------------------ 光照图、天空、反光
    def save_light(self, folder, name, light, eye, center, radius, casters, leaf=.6, panes=()):
        """光照图开方压成 8 位；天空和四周各拍一张全景（半精度）；太阳的方向、颜色写进 json"""
        from PIL import Image
        folder = pathlib.Path(folder)
        a = np.load(self.tmp / f'{light}_light.npy')
        for ax in (0, 1):                                                              # 轻轻抹一下噪点
            a = (np.roll(a, 1, ax) + 2 * a + np.roll(a, -1, ax)) / 4
        rng = float(np.percentile(a.max(-1), 99.9))
        Image.fromarray((np.sqrt(np.clip(a / rng, 0, 1)) * 255 + .5).astype('uint8')).save(folder / f'{name}_{light}.webp', quality=94, method=5)
        sc = bpy.context.scene
        s = next(o for o in bpy.data.objects if o.type == 'LIGHT' and o.data.type == 'SUN')
        d = s.matrix_world.to_3x3() @ __import__('mathutils').Vector((0, 0, -1))
        W, H = 1024, 512
        self.panorama(folder / f'{name}_{light}_sky.bin', [], eye, W, H, 16)
        self.panorama(folder / f'{name}_{light}_env.bin', list(self.objs) + list(casters) + [s], eye, 512, 256, 96)
        spots, near = [], []                                                           # 玻璃映的是它跟前的景：每扇窗前头半米拍一张
        for g in panes:
            x, y, z = g['at'][0] + np.sin(g.get('rot', 0)) * .5, -g['at'][2] - np.cos(g.get('rot', 0)) * .5, g['at'][1]
            k = next((i for i, s in enumerate(spots) if np.hypot(*np.subtract(s, (x, y, z))[:2]) < .8), len(spots))
            if k == len(spots):
                spots.append((x, y, z))
            near.append(k)
        blob = b''
        for q in spots:
            self.panorama(self.tmp / 'probe.bin', list(self.objs) + list(casters) + [s], q, 512, 256, 48)
            blob += (self.tmp / 'probe.bin').read_bytes()
        (folder / f'{name}_{light}_glass.bin').write_bytes(blob)
        info = dict(glass=near, range=rng, exposure=sc.view_settings.exposure, env=[512, 256], sky=[W, H], leaf=leaf,
                    sun=dict(dir=[d.x, d.z, -d.y], color=list(s.data.color), energy=s.data.energy, angle=float(np.degrees(s.data.angle)), center=[center[0], center[2], -center[1]], radius=radius))
        (folder / f'{name}_{light}.json').write_text(json.dumps(info))
        print('光', info, flush=True)

    def panorama(self, path, objs, eye, w, h, samples):
        sc = flat.engine(samples, 3)
        sc.cycles.use_denoising, sc.cycles.denoiser = True, 'OPENIMAGEDENOISE'
        cam = bpy.data.objects.new('全景', bpy.data.cameras.new('全景'))
        cam.data.type, cam.data.panorama_type = 'PANO', 'EQUIRECTANGULAR'
        cam.location, cam.rotation_euler = eye, (np.pi / 2, 0, -np.pi / 2)                # 朝东；和 three.js 的全景方向对上
        r = sc.render
        r.film_transparent = False
        r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
        r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = 'OPEN_EXR', 'RGBA', '16'
        r.filepath = str(self.tmp / 'pano.exr')
        sc.camera = cam
        away = [o for o in self.objs if o not in objs]                                 # 拍天的时候房子要收起来
        for o in away:
            o.hide_render = True
        with flat.only(list(objs) + [cam]):
            bpy.ops.render.render(write_still=True)
        for o in away:
            o.hide_render = False
        a = flat.pixels(r.filepath)
        a[..., 3] = 1
        pathlib.Path(path).write_bytes(np.minimum(a[::-1], 60000).astype('<f2').tobytes())
        bpy.data.objects.remove(cam)
        sc.cycles.use_denoising = False
