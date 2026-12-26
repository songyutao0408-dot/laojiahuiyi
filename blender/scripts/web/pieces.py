"""攒一批低模：拍平的墙（panel）、减面烘过的东西（prop）、一片片重复的叶子（leaves）、纯色的挡光体（plain）。
拼大图、展光照 UV、烘光、导出在 finish.py。"""
import functools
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
        self.names.append((name, self.region, self.solid))
        n0 = len(self.list), len(self.inst)
        f = self.file(name)
        if self.has(name):
            if self.hold:
                return
            L, I, M = pickle.loads(f.read_bytes())
        else:
            n = len(self.list), len(self.inst), len(self.maps)
            fn(self, name, *a, **k)
            L, I, M = self.list[n[0]:], self.inst[n[1]:], self.maps[n[2]:]
            del self.list[n[0]:], self.inst[n[1]:], self.maps[n[2]:]
            M = [(key, {c: m.astype('float16') for c, m in d.items()}) for key, d in M]
            f.parent.mkdir(exist_ok=True)
            I = [dict(q, M=np.asarray(q['M'], 'float32')) for q in I]
            f.write_bytes(pickle.dumps((L, I, M), 4))
        if self.hold:                                                                  # 分进程拍的时候只存盘，不占内存
            return
        self.list += L
        self.inst += I
        self.maps += M
        for p in self.list[n0[0]:] + self.inst[n0[1]:]:
            p['region'] = self.region
    return go


class Pieces:
    def __init__(self, tmp, scale=1.0, redo=()):
        self.redo = tuple('' if r == '全部' else r for r in redo)
        self.tmp, self.k = pathlib.Path(tmp), scale                                   # scale：贴图清楚到几成，打草稿时小一点
        self.tmp.mkdir(parents=True, exist_ok=True)
        self.list, self.inst, self.maps, self.pages, self.names = [], [], [], [], []
        self.region, self.solid, self.solid0, self.hold = 'door', False, False, False
        self.tag = ''                                                                  # 几个进程一起拍时，临时文件别互相盖

    def file(self, name):
        return self.tmp / 'pieces' / f'{name}@{self.k:g}.pkl'

    def has(self, name):
        return self.file(name).exists() and not any(name.startswith(r) for r in self.redo)

    def add(self, name, V, F, uv, maps, N=None, cut='', rect=None):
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
    def _panel(self, name, objs, origin, u, v, w, h, texel=.0022, holes=(), front=.1, back=.3, step=None, shape=None, off=0.0, cut='', ao=.05, samples=4, soft=False, ticks=((), ()), disc=None):
        """一面平的（或微微起伏的）：shape(x, y) 给出沿法线抬多高，step 是网格多密，ticks 是另加的网格线，disc=(圆心, 半径) 只要圆里头的"""
        t = time.time()
        u, v, o = (np.asarray(q, float) for q in (u, v, origin))
        n = np.cross(u, v)
        m = flat.ortho(objs, tuple(o), tuple(u), tuple(v), w, h, texel / self.k, front, back, tmp=str(self.tmp / f'ortho{self.tag}'), ao=ao, samples=samples)
        if step:
            X, Y = np.linspace(0, w, max(int(w / step), 1) + 1), np.linspace(0, h, max(int(h / step), 1) + 1)
            X, Y = np.union1d(X, ticks[0]), np.union1d(Y, ticks[1])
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
        if soft:
            m['color'][..., :3] /= np.maximum(m['color'][..., 3:], .02)
            m['soft'] = np.ones(1)
        m['normal'][..., 3] = np.where(ok, np.clip(z / .05 + .5, 0, 1), .5)               # 法线图的第四格存高低：±2.5 厘米
        F, ij = quads(X, Y)
        cx, cy = (X[ij[:, 0]] + X[ij[:, 0] + 1]) / 2, (Y[ij[:, 1]] + Y[ij[:, 1] + 1]) / 2
        keep = np.ones(len(ij), bool)
        for a, b, c, d in holes:
            keep &= ~((cx > a) & (cx < b) & (cy > c) & (cy < d))
        F = F[np.r_[keep, keep]]
        A, B = np.meshgrid(X, Y, indexing='ij')
        P = o + A.reshape(-1, 1) * u + B.reshape(-1, 1) * v + n * off
        if disc:
            d = P - np.asarray(disc[0], float)
            d = d - np.outer(d @ n, n)
            q = np.linalg.norm(d, axis=1)
            F = F[(q[F] < disc[1]).any(1)]
            P = P - d * (1 - disc[1] / np.maximum(q, disc[1]))[:, None]
            A, B = (P - o) @ u, (P - o) @ v
        if shape is not None:
            P = P + n * np.asarray(shape(P)).reshape(-1, 1)
        self.add(name, P, F, np.stack([A.ravel() / w, B.ravel() / h], -1), m, N=n, cut=cut, rect=(w, h))
        print(f'  拍 {name} {m["color"].shape[1]}×{m["color"].shape[0]} {time.time() - t:.0f}s', flush=True)

    @cached
    def prop(self, name, objs, tris=None, size=None, remesh=None, out=.012, dist=.05, ao=.02, low=None, keep_uv=False, samples=4, texel=.002, most=1024, kind='', thin=False, after=None, feather=False, fine=(), loose=False):
        t = time.time()
        objs = list(objs)
        lo = low() if low else lowpoly.reduce(name + '_低', objs, tris, remesh, thin=thin, fine=fine)
        if not size:                                                                   # 按表面积定贴图多大
            size = min(max((sum(q.area for q in lo.data.polygons) / .6) ** .5 / texel, 40), most)
        size = max(int(size * self.k / 8), 4) * 8
        util = 1 if keep_uv else lowpoly.unwrap(lo, size, 4 if size > 500 else 2)
        ao = min(ao, .3 * max(lo.dimensions))                                          # 小东西量近一点，不然自己把自己遮黑
        m = lowpoly.bake(lo, objs, size, out, dist, ao=ao, samples=samples, margin=8 if size > 500 else 4)            # 没打着的地方不透明度是 0，拼图时拿旁边的颜色补
        V, F, uv = self.read(lo)
        if after:
            after(V, F, uv, m)
        if feather or loose:                                                           # loose：拿得起来、会动的小件（竹竿、表针）；羽毛这么碎的，光照图一格比一片还大；改按太阳和天光直接算
            m['color'][..., 3], m['normal'][..., 3] = 1, .5
            self.inst.append(dict(tint=[[1] * 3] * 2, name=name, kind='羽毛' if feather else '小件', cut='', V=V, F=F, uv=uv, N=normals(V, F), M=np.eye(4, dtype='float32')[None], through=.3 if feather else 0, sway=0))
            self.maps.append((name, m))
        else:
            self.add(name, V, F, uv, m, cut=kind)
        far = lowpoly.drift(lo, objs)
        bpy.data.objects.remove(lo)
        print(f'  烘 {name} {len(F)} 面 {size}² 用了 {util:.0%} 走样 {far[0] * 1000:.0f} 毫米 {far[1]:.0%}{" ！" if far[1] > .06 else ""} {time.time() - t:.0f}s', flush=True)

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
        m = flat.ortho([o], tuple(org), tuple(u), tuple(v), w, h, texel / self.k, front, .1, tmp=str(self.tmp / f'ortho{self.tag}'), ao=.02)
        P = V[idx] + np.cross(u, v) * .0012
        q = P - org
        self.add(name, P, F, np.stack([q @ u / w, q @ v / h], -1), m, N=np.cross(u, v), cut='镂空', rect=(w, h))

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
    def leaves(self, name, objs, tris, size=256, through=.42, sway=1.0, kinds=99):
        """同一批小网格撒了很多份：每种网格减面、烘一张小图，再记下每一份摆在哪儿。kinds：最多留几种样子，多的借前头的"""
        t = time.time()
        groups = {}
        for o in objs:
            groups.setdefault(o.data.name, []).append(o)
        G = [g for _, g in sorted(groups.items())]
        for i in range(kinds, len(G)):
            G[i % kinds] += G[i]
        for i, g in enumerate(G[:kinds]):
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
            self.inst.append(dict(tint=[[p / q for p, q in zip(c, mid)] for c in (two[:3], two[3:])] if two else [[1] * 3] * 2, name=key, kind=name, cut='', V=V, F=F, uv=uv, N=normals(V, F), M=np.array([np.array(o.matrix_world) for o in g], 'float32'), through=through, sway=sway))
            self.maps.append((key, m))
            bpy.data.objects.remove(lo)
            bpy.data.objects.remove(src)
        print(f'  叶 {name} {len(groups)} 种 {len(objs)} 份 {time.time() - t:.0f}s', flush=True)

    # ------------------------------------------------------------ 收尾
    def pack(self, name, size=4096):
        at = atlas.Atlas(size)
        for k, m in self.maps:
            at.add(k, m)
        pages, spot = at.build()
        atlas.save(pages, self.tmp, name)
        n0 = len(self.pages)
        self.pages += [f'{name}{i}' for i in range(len(pages))]
        for p in self.list + self.inst:
            if p['name'] not in spot or 'page' in p:
                continue
            pg, x, y, w, h = spot[p['name']]
            p['page'], q, p['uv0'] = n0 + pg, p['uv'], p['uv']
            p['uv'] = np.stack([x + q[:, 0] * w, 1 - (y + (1 - q[:, 1]) * h)], -1)
        self.maps = []
