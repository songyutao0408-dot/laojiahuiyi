"""把 Blender 的材质“摊平”：颜色、粗糙度、法线各自变成自发光，好拍下来、烘下来给网页用。"""
import contextlib

import bpy
import numpy as np


def _out(m):
    outs = [n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL']
    return next((n for n in outs if n.is_active_output), outs[0] if outs else None)


class Swap:
    """在一个材质的节点树里临时加几个节点，用完拆掉"""

    def __init__(self, m, kind, ref=None, own=False):
        self.m, self.t, self.kind, self.ref, self.new, self.back = m, m.node_tree, kind, ref, [], []
        self.src = None
        if own:                                                                        # 并成一块以后，自己的坐标、随机数从属性里读
            for n in list(self.t.nodes):
                for s, a, k in (((n.outputs['Object'], '自己的坐标', 'Vector'), (n.outputs['Normal'], '自己的朝向', 'Vector')) if n.type == 'TEX_COORD' else ((n.outputs['Random'], '自己的随机', 'Fac'),) if n.type == 'OBJECT_INFO' else ()):
                    if s.is_linked:
                        q = self.node('ShaderNodeAttribute', attribute_name=a)
                        for l in list(s.links):
                            to = l.to_socket
                            self.back.append((s, to))
                            self.t.links.new(q.outputs[k], to)
        if kind is None:
            return
        o = _out(m)
        self.sock = o.inputs['Surface'] if o else None
        self.src = self.sock.links[0].from_socket if o and self.sock.is_linked else None
        if self.src is None:
            return
        e = self.node('ShaderNodeEmission')
        v, a = self.value(self.src)
        self.set(e.inputs['Color'], v)
        s = e.outputs[0]
        if a is not None and kind == 'color':                                          # 透明的地方留空
            x = self.node('ShaderNodeMixShader')
            self.set(x.inputs[0], a)
            self.t.links.new(self.node('ShaderNodeBsdfTransparent').outputs[0], x.inputs[1])
            self.t.links.new(s, x.inputs[2])
            s = x.outputs[0]
        self.t.links.new(s, self.sock)

    def node(self, kind, **p):
        n = self.t.nodes.new(kind)
        for k, v in p.items():
            setattr(n, k, v)
        self.new.append(n)
        return n

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif hasattr(sock.default_value, '__len__'):
            v = tuple(v) if hasattr(v, '__len__') else (v, v, v)
            sock.default_value = (tuple(v) + (1,))[:len(sock.default_value)]
        else:
            sock.default_value = float(v if not hasattr(v, '__len__') else v[0])

    @staticmethod
    def inp(n, *names):
        for k in names:
            if k in n.inputs:
                s = n.inputs[k]
                if s.is_linked:
                    return s.links[0].from_socket
                d = s.default_value
                return tuple(d) if hasattr(d, '__len__') else d
        return None

    def math(self, op, *a):
        n = self.node('ShaderNodeMath', operation=op)
        for i, v in enumerate(a):
            self.set(n.inputs[i], v)
        return n.outputs[0]

    def mix(self, f, a, b):
        n = self.node('ShaderNodeMix', data_type='RGBA')
        for i, v in ((0, f), (6, a), (7, b)):
            self.set(n.inputs[i], v)
        return n.outputs[2]

    def value(self, s):
        """(值, 不透明度)；None 表示全透明"""
        n = s.node
        if n.type == 'MIX_SHADER':
            f = self.inp(n, 'Fac', 'Factor')
            if f is None:
                f = n.inputs[0].links[0].from_socket if n.inputs[0].is_linked else n.inputs[0].default_value
            L = [i.links[0].from_socket if i.is_linked else None for i in n.inputs[1:3]]
            if L[1] and L[1].node.name.startswith('远雾'):                               # 远处的雾网页自己算，别拍进颜色里
                return self.value(L[0])
            (va, aa), (vb, ab) = (self.value(q) if q else (None, 0.0) for q in L)
            if va is None and vb is None:
                return None, 0.0
            one = lambda x: 1.0 if x is None else x
            if va is None:
                return vb, self.math('MULTIPLY', f, one(ab))
            if vb is None:
                return va, self.math('MULTIPLY', self.math('SUBTRACT', 1.0, f), one(aa))
            a = None if aa is None and ab is None else self.mix(f, one(aa), one(ab))
            return self.mix(f, va, vb), a
        if n.type == 'ADD_SHADER':
            return self.value(n.inputs[0].links[0].from_socket)
        if n.type == 'BSDF_TRANSPARENT':
            return None, 0.0
        return self.leaf(n), None

    def leaf(self, n):
        k = self.kind
        if k == 'color':
            v = self.inp(n, 'Base Color', 'Color')
            v = (.5, .5, .5) if v is None else v
            f = self.inp(n, 'Sheen Weight')                                            # 布面那层绒光，网页里没有，折进颜色
            if isinstance(f, bpy.types.NodeSocket) or (f or 0) > .02:
                k = self.math('MULTIPLY', f, .09)
                s = self.node('ShaderNodeMix', data_type='RGBA', blend_type='ADD')
                for i, q in ((0, 1.0), (6, v), (7, self.mix(k, (0, 0, 0), (1, 1, 1)))):
                    self.set(s.inputs[i], q)
                return s.outputs[2]
            return v
        if k == 'normal':
            s = self.inp(n, 'Normal') if 'Normal' in n.inputs and n.inputs['Normal'].is_linked else None
            nv = s or self.node('ShaderNodeNewGeometry').outputs['Normal']
            c = self.node('ShaderNodeCombineXYZ')
            for i, ax in enumerate(self.ref):                                          # 换到墙面自己的方向
                d = self.node('ShaderNodeVectorMath', operation='DOT_PRODUCT')
                self.t.links.new(nv, d.inputs[0])
                d.inputs[1].default_value = ax
                self.t.links.new(self.math('MULTIPLY_ADD', d.outputs['Value'], .5, .5), c.inputs[i])
            return c.outputs[0]
        if k == 'height':                                                              # 离墙面多高：-2..2 米 → 0..1
            o, ax = self.ref
            s = self.node('ShaderNodeVectorMath', operation='SUBTRACT')
            self.t.links.new(self.node('ShaderNodeNewGeometry').outputs['Position'], s.inputs[0])
            s.inputs[1].default_value = o
            d = self.node('ShaderNodeVectorMath', operation='DOT_PRODUCT')
            self.t.links.new(s.outputs[0], d.inputs[0])
            d.inputs[1].default_value = ax
            return self.math('MULTIPLY_ADD', d.outputs['Value'], .25, .5)
        if k == 'back':                                                                # 朝里的面：遮挡往反方向量
            ao = self.node('ShaderNodeAmbientOcclusion', samples=8)
            ao.inputs['Distance'].default_value = self.ref or .06
            s = self.node('ShaderNodeVectorMath', operation='SCALE')
            self.t.links.new(self.node('ShaderNodeNewGeometry').outputs['Normal'], s.inputs[0])
            s.inputs['Scale'].default_value = -1
            self.t.links.new(s.outputs[0], ao.inputs['Normal'])
            return ao.outputs['AO']
        if k == 'orm':
            ao = self.node('ShaderNodeAmbientOcclusion', samples=8)
            ao.inputs['Distance'].default_value = self.ref or .06
            c = self.node('ShaderNodeCombineXYZ')
            self.t.links.new(ao.outputs['AO'], c.inputs[0])
            r = self.inp(n, 'Roughness')
            r = .8 if r is None else r
            coat = self.inp(n, 'Coat Weight')
            if isinstance(coat, bpy.types.NodeSocket) or (coat or 0) > .05:             # 有清漆、釉的，按亮面算
                r = self.mix(coat, r, self.inp(n, 'Coat Roughness'))
            self.set(c.inputs[1], r)
            m = self.inp(n, 'Metallic')
            self.set(c.inputs[2], 0.0 if m is None else m)
            return c.outputs[0]
        raise KeyError(k)

    def undo(self):
        for a, b in self.back:
            self.t.links.new(a, b)
        if self.src is not None:
            self.t.links.new(self.src, self.sock)
        for n in self.new:
            self.t.nodes.remove(n)


@contextlib.contextmanager
def flat(objs, kind, ref=None, own=False):
    """objs 用到的材质临时换成只显示 kind（color / orm / normal）"""
    ms = {s.material.name: s.material for o in objs for s in o.material_slots if s.material}
    ss = [Swap(m, kind, ref, own) for m in ms.values()]
    try:
        yield
    finally:
        for s in ss:
            s.undo()


def engine(samples=4, bounces=0):
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    r.engine = 'CYCLES'
    c.device, c.samples = 'CPU', samples
    c.use_adaptive_sampling = c.use_denoising = False
    c.max_bounces = c.diffuse_bounces = c.glossy_bounces = bounces
    c.transparent_max_bounces = 8
    c.pixel_filter_type = 'BLACKMAN_HARRIS'
    r.film_transparent = True
    r.use_persistent_data = False
    sc.render.dither_intensity = 0
    return sc


def pixels(path):
    im = bpy.data.images.load(str(path), check_existing=False)
    im.colorspace_settings.name = 'Non-Color'
    w, h = im.size
    a = np.empty(w * h * 4, 'float32')
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1]                                                    # 第一行在上头


def stow():
    """东西都从场景里收起来（还在内存里），要谁再拿谁，不然几万件每次都得过一遍"""
    bpy.context.view_layer.update()
    root = bpy.context.scene.collection
    for c in list(root.children):
        c.use_fake_user = True
        root.children.unlink(c)
    c = bpy.data.collections.new('收起来的')
    c.use_fake_user = True
    for o in list(root.objects):
        c.objects.link(o)
        root.objects.unlink(o)
    bpy.context.view_layer.update()


@contextlib.contextmanager
def only(objs):
    """场景里只摆这几样"""
    c = bpy.data.collections.new('台面')
    bpy.context.scene.collection.children.link(c)
    was = []
    for o in {o.name: o for o in objs}.values():
        if o.name not in bpy.context.view_layer.objects:
            c.objects.link(o)
        was.append((o, o.hide_render))
        o.hide_render = False
    bpy.context.view_layer.update()
    try:
        yield
    finally:
        for o, h in was:
            o.hide_render = h
        bpy.data.collections.remove(c)
        bpy.context.view_layer.update()                                                # 名单要刷新，不然下回以为还摆着


def ortho(objs, origin, u, v, w, h, texel, front=.3, back=.5, kinds=('color', 'orm', 'normal', 'height'), samples=4, tmp='/tmp/ortho', ao=.05):
    """正对着一面墙（或地面）拍平：origin 是左下角，u 往右、v 往上，单位方向。返回 {kind: (H, W, 4)}"""
    from mathutils import Matrix, Vector
    u, v = Vector(u), Vector(v)
    n = u.cross(v)
    sc = engine(samples)
    cam = bpy.data.objects.new('拍平', bpy.data.cameras.new('拍平'))
    cam.data.type = 'ORTHO'
    W, H = max(int(round(w / texel)), 4), max(int(round(h / texel)), 4)
    cam.data.ortho_scale = max(w, h)
    cam.data.sensor_fit = 'HORIZONTAL' if w >= h else 'VERTICAL'
    M = Matrix((u, v, n)).transposed().to_4x4()
    M.translation = Vector(origin) + u * w / 2 + v * h / 2 + n * front
    cam.matrix_world = M
    cam.data.clip_start, cam.data.clip_end = .0005, front + back
    sc.camera = cam
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = 'OPEN_EXR', 'RGBA', '32'
    out = {}
    with only(list(objs) + [cam]):
        for k in kinds:
            with flat(objs, k, {'normal': (tuple(u), tuple(v), tuple(n)), 'orm': ao, 'height': (tuple(origin), tuple(n))}.get(k)):
                r.filepath = f'{tmp}_{k}.exr'
                bpy.ops.render.render(write_still=True)
            out[k] = pixels(r.filepath).copy()
            if k == 'normal':
                q = out[k][..., :3]
                out[k][..., :3] = np.where(q[..., 2:3] < .5, 1 - q, q)
    bpy.data.objects.remove(cam)
    return out
