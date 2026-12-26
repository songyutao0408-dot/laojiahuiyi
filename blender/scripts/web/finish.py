"""把各部分存好的低模合起来：按区域拼大图、展光照 UV、烘天光和反弹光、导出给网页。"""
import hashlib
import json
import pathlib
import pickle
import time

import bpy
import numpy as np

from web import atlas, flat
from web.pieces import Pieces


def to_web(p):
    return [float(p[0]), float(p[2]), float(-p[1])]


class Yard(Pieces):
    def load(self, tmp_parts):
        """tmp_parts：[(名字, 区域, 挡不挡人)]，从存档里拿；拿一个区域拼一个区域的大图，省内存"""
        for r in dict.fromkeys(q[1] for q in tmp_parts):
            t = time.time()
            for name, region, solid in tmp_parts:
                if region != r:
                    continue
                L, I, M = pickle.loads(self.file(name).read_bytes())
                for p in L + I:
                    p['region'], p['solid'] = r, solid
                self.list += L
                self.inst += I
                self.maps += M
            n = len(self.pages)
            self.pack(r)
            print(f'{r}: 大图 {len(self.pages) - n} 张，面数 {sum(len(p["F"]) for p in self.list if p["region"] == r)}，叶子 {sum(len(p["F"]) * len(p["M"]) for p in self.inst if p["region"] == r)} {time.time() - t:.0f}s', flush=True)

    def material(self, page, cut=''):
        key = self.pages[page] + ('_' + cut if cut else '')
        m = bpy.data.materials.get(key)
        if m:
            return m
        m = bpy.data.materials.new(key)
        t = m.node_tree
        t.nodes.clear()
        n, link = t.nodes.new, t.links.new
        im = {}
        for k in ('color', 'orm', 'normal'):
            im[k] = n('ShaderNodeTexImage')
            im[k].image = bpy.data.images.load(str(self.tmp / f'{self.pages[page]}_{k}.png'), check_existing=True)
            im[k].image.colorspace_settings.name = 'sRGB' if k == 'color' else 'Non-Color'
        b, o, s, nm = n('ShaderNodeBsdfPrincipled'), n('ShaderNodeOutputMaterial'), n('ShaderNodeSeparateColor'), n('ShaderNodeNormalMap')
        nm.uv_map = 'UVMap'
        link(im['color'].outputs[0], b.inputs['Base Color'])
        link(im['orm'].outputs[0], s.inputs[0])
        link(s.outputs[1], b.inputs['Roughness'])
        link(s.outputs[2], b.inputs['Metallic'])
        link(im['normal'].outputs[0], nm.inputs['Color'])
        link(nm.outputs[0], b.inputs['Normal'])
        if cut in ('镂空', '纱'):
            link(im['color'].outputs[1], b.inputs['Alpha'])
        link(b.outputs[0], o.inputs[0])
        return m

    # ------------------------------------------------------------ 光照 UV
    def charts(self, p, d, pad):
        """展开一件，每米 d 个点；展过的存着。太碎的（扫帚、树枝、柴火）改从六个方向平着拍，靠外的压在上头"""
        import xatlas
        person = p['name'][-1] in '衣身'                                                # 衣襟、袖口是叠着的两层，平着投会串到里层去
        f = self.tmp / 'uv2' / (hashlib.md5(p['V'].astype('float32').tobytes() + p['F'].astype('int32').tobytes() + f'{d:.3f}{pad}{"散" if person else "六面"}'.encode()).hexdigest() + '.npz')
        if f.exists():
            z = np.load(f)
            return int(z['w']), int(z['h']), z['uv'], z['order']
        q, inv = np.unique(np.round(p['V'], 5), axis=0, return_inverse=True)
        a = xatlas.Atlas()
        a.add_mesh(q.astype('float32'), inv.ravel()[p['F']].astype('uint32'))
        co, po = xatlas.ChartOptions(), xatlas.PackOptions()
        co.max_iterations, co.max_cost, co.normal_deviation_weight = 1, 10.0, .8
        po.texels_per_unit, po.padding, po.bilinear, po.blockAlign = d, pad, True, False
        a.generate(co, po)
        _, idx, uv = a[0]
        w, h, uv, order = a.width, a.height, uv[idx.ravel()] * [a.width, a.height], np.arange(len(p['F']))
        if a.chart_count > 60 and not person:
            T = p['V'][p['F']]
            n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            ax = np.abs(n).argmax(1)
            side = ax * 2 + (n[np.arange(len(n)), ax] < 0)
            u2, x, y, deep = np.zeros((len(T), 3, 2)), 0, 0, np.zeros(len(T))
            for s in range(6):
                k = side == s
                if not k.any():
                    continue
                e = [i for i in range(3) if i != s // 2]
                g = T[k][:, :, e] * d
                lo = g.reshape(-1, 2).min(0)
                u2[k] = g - lo + 1.5 + [0, y]
                m = np.ceil(np.ptp(g.reshape(-1, 2), axis=0)).astype(int) + 3
                x, y = max(x, m[0]), y + m[1]
                deep[k] = T[k][:, :, s // 2].mean(1) * (1 if s % 2 == 0 else -1)
            if x * y < w * h * .7:
                order = np.lexsort((deep, side))
                w, h, uv = int(x), int(y), u2[order].reshape(-1, 2)
        f.parent.mkdir(exist_ok=True)
        np.savez(f, w=w, h=h, uv=uv, order=order)
        return w, h, uv, order

    def spread(self, region, size):
        """平的一面就是一个长方形；别的各自展开；一个区域排进一张图，每米的像素数差不多"""
        L = [p for p in self.list if p['region'] == region]
        cross = lambda p: np.linalg.norm(np.cross(p['V'][p['F'][:, 1]] - p['V'][p['F'][:, 0]], p['V'][p['F'][:, 2]] - p['V'][p['F'][:, 0]]), axis=1).sum() / 2
        dim = lambda p: next((k for n, k in (('铺盖', 1.6), ('枝', .3), ('枣树枝', .45), ('远处', .1), ('野地远', .008), ('野地', .06), ('藤', .5), ('卷须', .3), ('女儿墙里', .1), ('后墙', .4), ('西山墙', .5), ('东山墙', .5), ('屋面', .5)) if p['name'].startswith(n)), next((k for n, k in (('发壳', 1.5), ('身', 2.6), ('衣', 2.0), ('大黄', 1.8), ('扣', 2.0), ('座钟', 3.0), ('座钟脸', 3.0), ('座钟圈', 3.0), ('茶盘', 2.0), ('条几', 1.5), ('柜桌', 1.5), ('电视', 1.5)) if p['name'].endswith(n) or '暖水壶' in p['name'] and k == 2.0), 1.0))
        area = sum((p['rect'][0] * p['rect'][1] if p['rect'] else cross(p) * 1.5) * dim(p) ** 2 for p in L)
        d = min(size / area ** .5 * .96, 90)

        def cut(d):
            out = []
            for p in L:
                if p['rect']:
                    w, h = (min(max(int(np.ceil(q * d * dim(p))), 3), size - 4) for q in p['rect'])
                    out.append((w, h, p['uv0'] * [w - 1, h - 1] + .5, None))
                else:
                    out.append(self.charts(p, d * dim(p), 2 if dim(p) >= .4 else 1))
            return out

        def lay(boxes, k=1.0):
            """从高到矮一排排摆；k：先按比例缩着试，不用重新展"""
            x = y = row = 0
            spots, ok = {}, True
            for i in sorted(range(len(boxes)), key=lambda i: -boxes[i][1]):
                w, h = int(np.ceil(boxes[i][0] * k)) + 4, int(np.ceil(boxes[i][1] * k)) + 4
                if x + w > size:
                    x, y, row = 0, y + row, 0
                spots[i], row, x = (x + 2, y + 2), max(row, h), x + w
                ok &= w <= size and y + h <= size
            return spots, ok, y + row
        boxes = cut(d)
        for _ in range(8):
            spots, ok, used = lay(boxes)
            if ok:
                break
            k = 1.0
            while not lay(boxes, k)[1]:
                k *= .98
            d *= k * .985
            boxes = cut(d)
        for i, p in enumerate(L):
            p['uv2'] = (boxes[i][2] + spots[i]) / size
            if boxes[i][3] is not None:
                p['F'], p['uv'] = p['F'][boxes[i][3]], p['uv'].reshape(-1, 3, 2)[boxes[i][3]].reshape(-1, 2)
        print(f'  光照图 {region} {size}²，每米 {d:.0f} 个点，用到第 {used} 行', flush=True)

    # 又暗又要凑近看的几件：各自合成一个物体，烘光时单独多采样。厨房门洞算在院子里，可是人在黑屋子里看它，网页里按屋里的亮度看
    CLOSE = {'yard': ('厨房门洞', ('厨洞左0', '厨洞右0', '厨洞上0', '厨房门框')),
             'west': ('外屋家具', ('外_条几', '外_柜桌', '外_椅子', '外_电视', '外_座钟', '座钟脸', '座钟圈', '外_暖水壶', '外_茶盘', '外_茶叶筒'))}

    def close(self, p):
        tag, names = self.CLOSE.get(p['region'], ('', ()))
        return tag if p['name'].split('.')[0] in names else ''

    def merge(self, sizes, moving=(), ghosts=()):
        """按区域、大图合成几个物体，展开光照 UV。moving：门扇，各自单独一个物体；装了骨头的（rig.py）一个人一组"""
        self.objs, self.sizes = {}, sizes
        for r in sizes:
            if not any(p['region'] == r for p in self.list):
                continue
            self.spread(r, sizes[r])
            self.list = [p for p in self.list if p['region'] != r or p['name'] not in ghosts]        # 占位的：格子留着，东西不要了
            self.objs[r] = []
            G = {}
            for p in self.list:
                if p['region'] == r:
                    G.setdefault((p['page'], p['cut'] or '', '动_' + p['actor'] if 'actor' in p else '动_' + p['name'] if p['name'] in moving else self.close(p)), []).append(p)
            for (pg, cut, own), L in sorted(G.items()):
                n = np.cumsum([0] + [len(p['V']) for p in L])
                V, N = (np.concatenate([p[k] for p in L]) for k in 'VN')
                F = np.concatenate([p['F'] + a for p, a in zip(L, n)])
                uv, uv2 = (np.concatenate([p[k] for p in L]) for k in ('uv', 'uv2'))
                me = bpy.data.meshes.new(own or f'{self.pages[pg]}{cut}')
                me.vertices.add(len(V))
                me.vertices.foreach_set('co', np.concatenate([p.get('show', p['V']) for p in L]).ravel().astype('float32'))      # show：只挪样子，光照图还按原来的算
                me.loops.add(F.size)
                me.loops.foreach_set('vertex_index', F.ravel().astype('int32'))
                me.polygons.add(len(F))
                me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype='int32'))
                me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel().astype('float32'))
                me.uv_layers.new(name='Lightmap').data.foreach_set('uv', uv2.ravel().astype('float32'))
                me.update(calc_edges=True)
                me.shade_smooth()
                me.normals_split_custom_set(N[F.ravel()].tolist())
                if 'actor' in L[0]:
                    self.boned(me, *(np.concatenate([p[k] for p in L]) for k in ('bone', 'weight')))
                o = bpy.data.objects.new(me.name, me)
                o.data.materials.append(self.material(pg, cut))
                bpy.context.scene.collection.objects.link(o)
                self.objs[r].append(o)

    @staticmethod
    def boned(me, bone, weight):
        """跟哪几根骨头走、各几成：存成两组点属性，网页里当 skinIndex / skinWeight 用"""
        for k, a in (('_BONE', bone / 255), ('_WEIGHT', weight)):
            me.attributes.new(k, 'FLOAT_COLOR', 'POINT').data.foreach_set('color', a.astype('float32').ravel())

    def everything(self):
        return [o for L in self.objs.values() for o in L]

    def leaves_in(self, skip=('far',)):
        """叶子摆进场景，烘光的时候挡光"""
        from mathutils import Matrix
        out = []
        for p in self.inst:
            if p['region'] in skip and p['name'][:2] != '杨树' or p['kind'] in ('土粒',):     # 院外的杨树林挡着西边低处的亮天，少了它西墙要亮三倍
                continue
            me = bpy.data.meshes.new(p['name'])
            me.from_pydata(p['V'].tolist(), [], p['F'].tolist())
            me.uv_layers.new(name='UVMap').data.foreach_set('uv', p['uv'].ravel())
            me.materials.append(self.material(p['page'], p['cut']))
            for m in p['M']:
                o = bpy.data.objects.new('挡_' + p['name'], me)
                o.matrix_world = Matrix(np.asarray(m, float).tolist())                   # 直接给列表会行列颠倒，位移就丢了
                out.append(o)
        return out

    # ------------------------------------------------------------ 烘光
    def bake_light(self, light, casters, samples, lamps=(), portals=(), keep=(), only=None):
        """天光、灯（直接+反弹）和太阳的反弹光，两遍加起来；太阳直射留给网页实时算。only=[区]：单独一层能开关的光（灶火、里屋的灯、电视），不要天光和太阳"""
        sc = bpy.context.scene
        for o in bpy.data.objects if only else ():                                     # 太阳不关掉，正午的树影就混进灶火、灯光里了
            o.hide_render = o.hide_render or (o.type == 'LIGHT' and o.data.type == 'SUN')
        suns = [] if only else [o for o in bpy.data.objects if o.type == 'LIGHT' and o.data.type == 'SUN']
        jobs = [(r, objs, samples[r], '') for r, objs in self.objs.items()]
        for r, (tag, _) in self.CLOSE.items():
            L = [o for o in self.objs.get(r, []) if o.name.startswith(tag)]
            jobs += [(r, L, 768 if samples['yard'] > 10 else 32, tag)] * bool(L)
        for r, objs, n_, part in jobs:
            if only and r not in only:
                continue
            inside = part or r in ('west', 'east', 'kitchen')
            done = self.tmp / f'{light}_{r}{part}_light.txt'
            geo = hashlib.md5(b''.join(np.asarray(p[k], 'float32').tobytes() for p in self.list if p['region'] == r for k in ('V', 'uv2')) + f'{self.sizes}'.encode()).hexdigest()      # 只看这个区自己变没变
            mark = f'{geo} {n_}' + ' 火另烘' * (r in ('kitchen', 'yard'))
            old = next((f for f in self.tmp.glob(f'*_{r}_light.txt') if f.read_text().split(' ')[0] == geo and (self.tmp / f.name.replace('_light.txt', '_near.npy')).exists()), None)      # 形状没变，“压在底下”不用再量
            old = old and np.load(self.tmp / old.name.replace('_light.txt', '_near.npy'))
            if done.exists() and r in keep:
                done.write_text(mark)
            if done.exists() and done.read_text() == mark:
                print(f'  {r} 的光没变，用上回的', flush=True)
                continue
            size, t = self.sizes[r], time.time()
            flat.engine(n_, 5 if inside else 4)
            sc.cycles.sample_clamp_indirect, sc.cycles.sample_clamp_direct = 4, 0
            b = sc.render.bake
            b.use_selected_to_active, b.margin, b.margin_type, b.use_pass_color, b.use_clear = False, 1 if part else 3, 'EXTEND', False, False
            im = bpy.data.images.new('光', size, size, alpha=True, float_buffer=True)
            im.colorspace_settings.name = 'Non-Color'
            tm = []
            for m in {s.material for o in objs for s in o.material_slots}:
                nd, u = m.node_tree.nodes.new('ShaderNodeTexImage'), m.node_tree.nodes.new('ShaderNodeUVMap')
                nd.image, u.uv_map = im, 'Lightmap'
                m.node_tree.links.new(u.outputs[0], nd.inputs[0])
                m.node_tree.nodes.active = nd
                tm.append((m, nd, u))
            dull = []                                                                 # 金属没有漫反射，烘出来是全黑；烘的时候先当不是金属
            for t_ in {m.node_tree for m, _, _ in tm}:
                for l in [l for l in t_.links if l.to_socket.name == 'Metallic']:
                    dull.append((t_, l.from_socket, l.to_socket))
                    l.to_socket.default_value = 0
                    t_.links.remove(l)
            for o in objs:
                o.data.uv_layers.active = o.data.uv_layers['Lightmap']
            bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
            sky = bg.inputs[1].default_value
            doors = list(portals) if inside else []
            tot = 0
            with flat.only(self.everything() + list(casters) + suns + list(lamps) + doors):
                bpy.ops.object.select_all(action='DESELECT')
                for o in objs:
                    o.select_set(True)
                bpy.context.view_layer.objects.active = objs[0]
                for on in (True,) if only else (True, False):                          # 先天光和灯，再太阳
                    bg.inputs[1].default_value = sky if on and not only else 0
                    for s in suns:
                        s.hide_render = on
                    for s in list(lamps) + doors:
                        s.hide_render = not on
                    b.use_pass_direct, b.use_pass_indirect = on, True
                    im.pixels.foreach_set(np.zeros(size * size * 4, 'float32'))
                    bpy.ops.object.bake(type='DIFFUSE')
                    a = np.empty(size * size * 4, 'float32')
                    im.pixels.foreach_get(a)
                    self.passes = getattr(self, 'passes', {})
                    self.passes[r, on] = a.reshape(size, size, 4)[::-1].copy()
                    tot = tot + a.reshape(size, size, 4)[::-1]
                for s in suns + list(lamps) + doors + list(casters):                   # 第三遍：八毫米以内就被挡住的，是压在别的东西底下的点
                    s.hide_render = True
                near = old
                if old is None:
                    sc.world.light_settings.distance, sc.cycles.samples = .008, 16
                    im.pixels.foreach_set(np.zeros(size * size * 4, 'float32'))
                    bpy.ops.object.bake(type='AO')
                    im.pixels.foreach_get(a)
                    near = a.reshape(size, size, 4)[::-1][..., 0].copy()
            bg.inputs[1].default_value = sky
            for s in suns:
                s.hide_render = False
            for t_, a, b_ in dull:
                t_.links.new(a, b_)
            for m, nd, u in tm:
                m.node_tree.nodes.remove(nd)
                m.node_tree.nodes.remove(u)
            bpy.data.images.remove(im)
            for o in objs:
                o.data.uv_layers.active = o.data.uv_layers['UVMap']
            f = self.tmp / f'{light}_{r}_light.npy'
            if part:                                                                   # 只补这一件，别的不动
                a, m = np.load(f), tot[..., 3] > .5
                a[m] = tot[m]
                np.save(f, a)
            else:
                np.save(f, tot.astype('float32'))
                np.save(self.tmp / f'{light}_{r}_near.npy', near.astype('float16'))
                for q in self.tmp.glob(f'{light}_{r}?*_light.txt'):                   # 整区重烘了，单独补的也要跟着重补
                    q.unlink()
            done.write_text(mark)
            print(f'  {light} {r}{part} 烘光 {time.time() - t:.0f}s', flush=True)

    # ------------------------------------------------------------ 导出
    def tree(self):
        from mathutils.bvhtree import BVHTree
        Vs, Fs, leafy, n = [], [], [], 0
        for p in self.list:
            if p['cut'] == '纱' or p['region'] == 'far' and p['name'].startswith('野地'):
                continue
            Vs.append(p['V']), Fs.append(p['F'] + n), leafy.append(np.zeros(len(p['F']), bool))
            n += len(p['V'])
        for p in self.inst:
            if p['region'] == 'far' or p['kind'] in ('土粒', '毛', '落叶'):
                continue
            V = np.einsum('nij,vj->nvi', p['M'][:, :3, :3], p['V']) + p['M'][:, None, :3, 3]
            Vs.append(V.reshape(-1, 3))
            Fs.append((p['F'][None] + np.arange(len(V))[:, None, None] * len(p['V'])).reshape(-1, 3) + n)
            leafy.append(np.ones(len(Fs[-1]), bool))
            n += V.shape[0] * V.shape[1]
        return BVHTree.FromPolygons(np.concatenate(Vs).tolist(), np.concatenate(Fs).tolist(), all_triangles=True), np.concatenate(leafy)

    def open_sky(self, rays=16):
        """每片叶子、每粒土能看见多少天（0..1）：树冠里头、墙根底下的就暗"""
        from mathutils import Vector
        tree, leafy = self.tree()
        i = np.arange(rays) + .5
        z, a = 1 - i / rays * .95, i * 2.399963
        D = [Vector(q) for q in np.stack([np.cos(a) * np.sqrt(1 - z * z), np.sin(a) * np.sqrt(1 - z * z), z], -1)]

        def see(c, away):
            tot = 0
            for d in D:
                q, left = Vector(c) + d * away + Vector((0, 0, .004)), 1.0
                for _ in range(3):                                                     # 叶子透光，挡一半；别的全挡
                    hit, _, f, _ = tree.ray_cast(q, d, 30)
                    if f is None:
                        break
                    left = left * .55 if leafy[f] else 0
                    if left < .2:
                        break
                    q = hit + d * .01
                tot += left
            return tot / rays
        for p in self.inst:
            if p['region'] == 'far':
                p['sky'] = np.ones(len(p['M']), 'float32')
                continue
            c = np.einsum('nij,j->ni', p['M'][:, :3, :3], p['V'].mean(0)) + p['M'][:, :3, 3]
            if p['kind'] in ('毛', '羽毛', '小件'):                                                       # 毛发是一整件，从上头那一圈看
                c = np.quantile(p['V'], .9, axis=0)[None] * [0, 0, 1] + np.median(p['V'], 0)[None] * [1, 1, 0]
            s = np.linalg.norm(p['M'][:, :3, 0], axis=1) * np.ptp(p['V'], axis=0).max()
            p['sky'] = np.array([see(q, min(w * .6, .12)) for q, w in zip(c, s)], 'float32')

    def rects(self, floor):
        """挡人的东西：脚底往上 0.22~1.3 米这一截，最小的包围长方形（院子坐标）"""
        out = []
        for p in self.list:
            if not p.get('solid') or p['rect']:
                continue
            V = p['V']
            if '枝干' in p['name']:                                                     # 树只算底下那截，枝子伸得远
                V = V.copy()
                V[:, 2] += np.where(V[:, 2] > .75, 9, 0)
            z0 = floor(np.median(V[:, 0]), -np.median(V[:, 1]))
            k = (V[:, 2] > z0 + .22) & (V[:, 2] < z0 + 1.3)
            F = V[p['F']]                                                               # 长三角形的边也算上
            mid = F[(F[..., 2].min(1) < z0 + 1.3) & (F[..., 2].max(1) > z0 + .22)].reshape(-1, 3)
            Q = V[k] if k.sum() > 40 else mid if len(mid) else None
            if Q is None or not len(Q):
                continue
            Q = Q[:, :2] * [1, -1]
            if p['name'] == '玉米秸':                                                   # 才二十厘米高，散开的梢子一抬脚就过去了，只有靠厨房墙压实的那头挡人；不然西北屋门口就堵死了
                Q = Q[Q[:, 0] < np.quantile(Q[:, 0], .5)]
            best = None
            for a in np.radians(np.arange(0, 90, 3)):
                c, s = np.cos(a), np.sin(a)
                u, v = Q @ [c, s], Q @ [-s, c]
                w, h = np.ptp(u), np.ptp(v)
                if best is None or w * h < best[0] - 1e-6:
                    m, n = (u.max() + u.min()) / 2, (v.max() + v.min()) / 2
                    best = (w * h, m * c - n * s, m * s + n * c, w / 2, h / 2, a)
            out.append([p['name']] + [round(float(q), 3) for q in best[1:]])
        return out

    def export(self, folder):
        t = time.time()
        self.open_sky()
        print(f'  叶子见天多少 {time.time() - t:.0f}s', flush=True)
        folder = pathlib.Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        info = {}
        for r, objs in self.objs.items():
            extra, meta, off = [], [], 0
            with open(folder / f'{r}.bin', 'wb') as f:
                C = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], 'float32')       # Blender → 网页坐标
                for p in self.inst:
                    if p['region'] != r:
                        continue
                    me = bpy.data.meshes.new(p['name'])
                    me.from_pydata(p['V'].tolist(), [], p['F'].tolist())
                    me.uv_layers.new(name='UVMap').data.foreach_set('uv', p['uv'].ravel())
                    me.shade_smooth()
                    if p['cut']:
                        me.normals_split_custom_set(np.asarray(p['N'])[p['F'].ravel()].tolist())
                    if 'actor' in p:
                        self.boned(me, p['bone'], p['weight'])
                    o = bpy.data.objects.new('叶_' + p['name'], me)
                    me.materials.append(self.material(p['page'], p['cut']))
                    bpy.context.scene.collection.objects.link(o)
                    extra.append(o)
                    M = (C @ p['M'] @ C.T).transpose(0, 2, 1).astype('<f4')               # 按列排，three.js 直接能用
                    f.write(M.tobytes())
                    f.write(p['sky'].astype('<f4').tobytes())
                    meta.append(dict(mesh=o.name, kind=p['kind'], cut=p['cut'], count=len(M), offset=off, through=p['through'], sway=p['sway'], tint=p.get('tint', [[1] * 3] * 2)) | ({'actor': p['actor']} if 'actor' in p else {}))
                    off += M.nbytes + p['sky'].nbytes
            bpy.ops.object.select_all(action='DESELECT')
            for o in objs + extra:
                o.hide_render = False
                o.select_set(True)
            bpy.ops.export_scene.gltf(filepath=str(folder / f'{r}.glb'), use_selection=True, export_format='GLB', export_yup=True, export_image_format='NONE',
                                      export_tangents=False, export_animations=False, export_attributes=True, export_lights=False, export_cameras=False, export_apply=False)
            pages = [q for q in self.pages if q.rstrip('0123456789') == r]
            info[r] = dict(pages=pages, instances=meta)
            for o in extra:
                bpy.data.objects.remove(o)
            print('导出', r, round((folder / f'{r}.glb').stat().st_size / 1e6, 1), 'MB', flush=True)
        return info

    # ------------------------------------------------------------ 光照图、天空、反光
    def soft(self, r, a, hid):
        """人、动物、被褥这些圆乎乎的：光照先收到顶点上、抹匀，再铺回去。拼缝、噪点、一个面一个面的亮暗都没了"""
        size = self.sizes[r]
        for p in self.list:
            if p['region'] != r or p['rect'] or not (p['name'].endswith(('身', '衣', '发壳', '枕头', '铺盖', '被垛', '面粉袋')) or '缸' in p['name'] or p['name'].startswith(('大黄', '猪0', '猪1', '小鸡'))):
                continue
            U = p['uv2'].reshape(-1, 3, 2) * size
            U = np.stack([U[..., 0] - .5, size - U[..., 1] - .5], -1)
            q, inv = np.unique(np.round(p['V'], 4), axis=0, return_inverse=True)
            F = inv.ravel()[p['F']]
            T = p['V'][p['F']]
            area = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
            s, w = np.zeros((len(q), 3)), np.zeros(len(q))
            for b in ((.8, .1, .1), (.1, .8, .1), (.1, .1, .8), (.45, .45, .1), (.1, .45, .45), (.45, .1, .45), (1 / 3, 1 / 3, 1 / 3)):
                c = np.clip(np.einsum('nij,i->nj', U, b).round().astype(int), 0, size - 1)
                ok = ~hid[c[:, 1], c[:, 0]]
                for k in range(3):
                    g = area * b[k] * ok
                    np.add.at(s, F[:, k], a[c[:, 1], c[:, 0]] * g[:, None])
                    np.add.at(w, F[:, k], g)
            E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0)
            for it in range(36 if p['name'].endswith(('铺盖', '枕头')) else 10):                                                        # 先把没量着的补上，再抹两遍
                t, n = np.zeros_like(s), np.zeros_like(w)
                for i, j in ((0, 1), (1, 0)):
                    np.add.at(t, E[:, i], s[E[:, j]]), np.add.at(n, E[:, i], w[E[:, j]])
                lack = w <= 1e-12
                s[lack], w[lack] = t[lack], n[lack]
                if it > 5:
                    m, d = s / np.maximum(w, 1e-12)[:, None], np.zeros_like(s)
                    c = np.zeros(len(w))
                    for i, j in ((0, 1), (1, 0)):
                        np.add.at(d, E[:, i], m[E[:, j]]), np.add.at(c, E[:, i], 1)
                    s = (m * .5 + d / np.maximum(c, 1)[:, None] * .5) * w[:, None]
            L = s / np.maximum(w, 1e-12)[:, None]
            for edge, u, f in [(e_, u, f) for e_ in (True, False) for u, f in zip(U, F)]:                # 先铺边外的，再写面里头的，窄面才不会被旁边的盖掉
                lo, hi = np.maximum(np.floor(u.min(0) - 1).astype(int), 0), np.minimum(np.ceil(u.max(0) + 1).astype(int), size - 1)
                x, y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
                e, g = u[1] - u[0], u[2] - u[0]
                z = e[0] * g[1] - e[1] * g[0]
                if abs(z) < 1e-6:
                    continue
                px, py = x - u[0, 0], y - u[0, 1]
                b1, b2 = (px * g[1] - py * g[0]) / z, (py * e[0] - px * e[1]) / z
                pad = 1.2 / max(abs(z) ** .5, 1) if edge else 1e-3
                k = (b1 > -pad) & (b2 > -pad) & (b1 + b2 < 1 + pad)
                B = np.clip(np.stack([1 - b1[k] - b2[k], b1[k], b2[k]], -1), 0, 1)
                a[y[k], x[k]] = (B / np.maximum(B.sum(1, keepdims=True), 1e-9)) @ L[f]

    def stuck(self, r, a, hid):
        """门上的倒福离门板只有一毫米，量出来全是“压着的”，补的光不对：直接用它背后那片门板正面的光"""
        size, by = self.sizes[r], {p['name']: p for p in self.list if p['region'] == r}
        for name, f in by.items():
            d = by.get(name.replace('福左', '左扇').replace('福右', '右扇'))
            if '福' not in name or not d or d is f:
                continue

            def side(p):
                T = p['V'][p['F']]
                n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
                k = np.linalg.norm(n, axis=1)
                return n / np.maximum(k, 1e-12)[:, None], k, T.mean(1)
            n = side(f)[0].mean(0)
            m, k, c = side(d)
            at = np.clip((d['uv2'].reshape(-1, 3, 2).mean(1) * [1, -1] + [0, 1]) * size, 0, size - 1).astype(int)
            q = (m @ (n / np.linalg.norm(n)) > .9) & ~hid[at[:, 1], at[:, 0]] & (k > 1e-5) & (abs(c[:, 2] - f['V'][:, 2].mean()) < .5)
            u = (f['uv2'].reshape(-1, 2) * [1, -1] + [0, 1]) * size
            lo, hi = np.floor(u.min(0)).astype(int) - 1, np.ceil(u.max(0)).astype(int) + 1
            a[lo[1]:hi[1], lo[0]:hi[0]] = np.average(a[at[q, 1], at[q, 0]], axis=0, weights=k[q])

    def clean(self, light, r):
        """烘好的光：补上压在底下的点，去噪，圆的东西抹匀"""
        a = np.load(self.tmp / f'{light}_{r}_light.npy')
        on = a[..., 3] > .5
        hid = on & (np.load(self.tmp / f'{light}_{r}_near.npy') < .3)              # 压在别的东西底下的点：从旁边看得见的地方补，墙角、衣襟才没有黑边
        c = np.concatenate([p['uv2'].reshape(-1, 3, 2).mean(1) for p in self.list if p['region'] == r and not p['cut']])      # 沿用上回的光时，确认位置对得上
        c = np.clip((c * [1, -1] + [0, 1]) * self.sizes[r], 0, self.sizes[r] - 1).astype(int)
        if on[c[:, 1], c[:, 0]].mean() < .85:
            print(f'  ！{r} 的光和模型对不上，要重烘', flush=True)
        if r in ('kitchen', 'west', 'east'):                                       # 一两个特别亮的噪点，去噪去不掉，会留下白星子：摊给周围一圈，总的光不能少
            self.share_out(a, on & ~hid, k=6 if r == 'kitchen' else 10)
        a = self.denoise(atlas.fill(a[..., :3], on & ~hid, 12))
        self.soft(r, a, hid)
        self.stuck(r, a, hid)
        if r == 'kitchen' and light in ('dawn', 'noon', 'dusk'):                   # 黑屋子里漏进来的一点点亮，按屋里的曝光看就是一块块白斑
            self.press(a, .0038)
        return a, on

    @staticmethod
    def share_out(a, on, w=7, k=6):
        """比周围一圈（15 格见方）平均还亮 k 倍的，多出来的匀给这一圈"""
        def box(q):
            for ax in (0, 1):
                c = np.cumsum(np.pad(q, [(w + 1, w) if i == ax else (0, 0) for i in range(q.ndim)]), axis=ax, dtype='float64')
                q = np.take(c, range(2 * w + 1, c.shape[ax]), ax) - np.take(c, range(0, c.shape[ax] - 2 * w - 1), ax)
            return q
        n = np.maximum(box(on.astype('float32')), 1)
        for _ in range(3):
            l = np.where(on, a[..., :3].max(-1), 0)
            m = (box(l) - l) / np.maximum(n - 1, 1)
            f = np.where(l > k * m, k * m / np.maximum(l, 1e-12), 1)
            more = a[..., :3] * ((1 - f) * on)[..., None]
            a[..., :3] = np.where(on[..., None], a[..., :3] - more + box(more / n[..., None]), a[..., :3])

    @staticmethod
    def press(a, k):
        """超过 k 的往下压"""
        m = a.max(-1, keepdims=True)
        a[...] = np.where(m > k, a / np.maximum(m, 1e-9) * k * (1 + np.log(np.maximum(m / k, 1)) * .5), a)
        return a

    @staticmethod
    def squeeze(path, a, on, top, pw, half=1):
        from PIL import Image
        rng = float(np.percentile(a.max(-1)[on], top))
        im = Image.fromarray((np.clip(a / rng, 0, 1) ** (1 / pw) * 255 + .5).astype('uint8'))
        if half > 1:
            im = im.resize((im.width // half, im.height // half), Image.BOX)
        im.save(path, quality=93, method=5)
        return dict(range=rng, pow=pw, mean=float(np.median(a[on] @ [.2126, .7152, .0722])))

    def save_layer(self, folder, name, regions):
        """能开关的光：灶火、里屋的灯、电视。记在 layers.json 里"""
        f = pathlib.Path(folder) / 'layers.json'
        J = json.loads(f.read_text()) if f.exists() else {}
        J[name] = {}
        for r in regions:
            a, on = self.clean(name, r)
            if name == 'fire':                                                         # 灶口跟前的柴离火太近，压一压，不然白成一片
                self.press(a, .0038)
            J[name][r] = self.squeeze(f.parent / f'{name}_{r}.webp', a, on, 99.95, 4, 2 if r == 'yard' else 1)
        f.write_text(json.dumps(J))
        print('层', name, J[name], flush=True)

    def save_light(self, folder, light, eye, rooms, casters, lamps=(), panes=(), leaf=.6, more=None, air=None):
        """光照图开方压成 8 位；天空和各屋四周各拍一张全景（半精度）；太阳的方向、颜色写进 json。air：只重拍这几处的全景，别的用原来的"""
        folder = pathlib.Path(folder)
        sc = bpy.context.scene
        s = next(o for o in bpy.data.objects if o.type == 'LIGHT' and o.data.type == 'SUN')
        bpy.context.view_layer.update()                                                # 沿用旧光时没烘过，太阳的方向还没算
        d = s.matrix_world.to_3x3() @ __import__('mathutils').Vector((0, 0, -1))
        out = dict(exposure=sc.view_settings.exposure, leaf=leaf, regions={}, sun=dict(dir=to_web(d), color=list(s.data.color), energy=s.data.energy, angle=float(np.degrees(s.data.angle))), **(more or {}))
        for r in self.objs:
            a, on = self.clean(light, r)
            out['regions'][r] = self.squeeze(folder / f'{light}_{r}.webp', a, on, 99.95 if r not in ('yard', 'far') or light == 'night' else 99.7,
                                          2 if r in ('yard', 'far') and light != 'night' else 4)          # 屋里、夜里：亮的极亮、暗的极暗，多开一次方
        all_ = self.everything() + list(casters) + [s] + list(lamps)
        out['sky'], out['env'] = [1024, 512], [512, 256]
        same = lambda k: air is not None and k not in air and (folder / f'{light}_{k}.bin').exists()
        if not same('sky'):
            self.panorama(folder / f'{light}_sky.bin', [], eye, 1024, 512, 16)
        if not same('env_yard'):
            self.panorama(folder / f'{light}_env_yard.bin', all_, eye, 512, 256, 64)
        for r, p in rooms.items():
            if r in self.objs and not same(f'env_{r}'):
                self.panorama(folder / f'{light}_env_{r}.bin', all_, p, 512, 256, 128)
        spots, near = [], []                                                           # 玻璃映的是它跟前的景：每扇窗前头半米拍一张
        for g in panes:
            n = g['n']
            p = (g['c'][0] + n[0] * .5, g['c'][1] + n[1] * .5, g['c'][2])
            k = next((i for i, q in enumerate(spots) if np.hypot(*np.subtract(q, p)[:2]) < .8), len(spots))
            if k == len(spots):
                spots.append(p)
            near.append(k)
        if not same('glass'):
            blob = b''
            for q in spots:
                self.panorama(self.tmp / 'probe.bin', all_, q, 512, 256, 48)
                blob += (self.tmp / 'probe.bin').read_bytes()
            (folder / f'{light}_glass.bin').write_bytes(blob)
        out['glass'] = near
        (folder / f'{light}.json').write_text(json.dumps(out))
        print('光', {k: v for k, v in out.items() if k != 'glass'}, flush=True)

    def denoise(self, a):
        """光照图去噪点（OIDN，借合成器跑）"""
        h, w = a.shape[:2]
        sc = bpy.data.scenes.new('去噪')
        im = bpy.data.images.new('噪', w, h, float_buffer=True, alpha=True)
        im.colorspace_settings.name = 'Non-Color'
        im.pixels.foreach_set(np.concatenate([a, np.ones((h, w, 1))], -1).astype('float32').ravel())
        im.update()
        t = bpy.data.node_groups.new('去噪', 'CompositorNodeTree')
        t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        i, d, o = t.nodes.new('CompositorNodeImage'), t.nodes.new('CompositorNodeDenoise'), t.nodes.new('NodeGroupOutput')
        i.image = im
        t.links.new(i.outputs[0], d.inputs[0])
        t.links.new(d.outputs[0], o.inputs[0])
        sc.compositing_node_group = t
        r = sc.render
        r.engine, r.compositor_device, r.use_compositing = 'CYCLES', 'CPU', True
        sc.cycles.samples, sc.cycles.device = 1, 'CPU'
        r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
        r.image_settings.file_format, r.image_settings.color_depth = 'OPEN_EXR', '32'
        r.filepath = str(self.tmp / 'dn.exr')
        c = bpy.data.objects.new('空相机', bpy.data.cameras.new('空相机'))
        sc.collection.objects.link(c)
        sc.camera = c
        bpy.ops.render.render(write_still=True, scene=sc.name)
        q = bpy.data.images.load(r.filepath)
        b = np.empty(w * h * 4, 'float32')
        q.pixels.foreach_get(b)
        bpy.data.images.remove(im)
        bpy.data.images.remove(q)
        bpy.data.scenes.remove(sc)
        return np.maximum(b.reshape(h, w, 4)[..., :3], 0)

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
        away = [o for o in self.everything() if o not in objs]                         # 拍天的时候房子要收起来
        for o in away:
            o.hide_render = True
        with flat.only(list(objs) + [cam]):
            bpy.ops.render.render(write_still=True)
        for o in away:
            o.hide_render = False
        a = flat.pixels(r.filepath).copy()
        a[..., 3] = 1
        pathlib.Path(path).write_bytes(np.minimum(a[::-1], 60000).astype('<f2').tobytes())
        bpy.data.objects.remove(cam)
        sc.cycles.use_denoising = False
