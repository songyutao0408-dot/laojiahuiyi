"""材质库。扫描贴图打底，程序节点叠旧痕。长度单位都是米。"""
import bpy

from core.util import image


def lin(r, g, b):
    """0-255 的 sRGB 颜色 → 线性"""
    f = lambda c: (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)
    return (f(r / 255), f(g / 255), f(b / 255), 1)


class M:
    """小型节点搭建器：每个方法返回一个输出接口。"""

    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.t = self.m.node_tree
        self.t.nodes.clear()
        self.out = self.n('ShaderNodeOutputMaterial')

    def n(self, kind, _i=None, **props):
        nd = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(nd, k, v)
        for k, v in (_i or {}).items():
            self.set(nd.inputs[k], v)
        return nd

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif v is not None:
            sock.default_value = v

    # 坐标
    def pos(self):
        return self.n('ShaderNodeNewGeometry').outputs['Position']

    def obj(self):
        return self.n('ShaderNodeTexCoord').outputs['Object']

    def uv(self):
        return self.n('ShaderNodeTexCoord').outputs['UV']

    def rand(self):
        return self.n('ShaderNodeObjectInfo').outputs['Random']

    def attr(self, name):
        return self.n('ShaderNodeAttribute', attribute_name=name).outputs['Fac']

    def sep(self, v):
        return self.n('ShaderNodeSeparateXYZ', {0: v}).outputs

    def map(self, v, scale=(1, 1, 1), loc=None, rot=None):
        if not isinstance(scale, (tuple, list)):
            scale = (scale,) * 3
        return self.n('ShaderNodeMapping', {'Vector': v, 'Scale': scale, 'Location': loc, 'Rotation': rot}).outputs[0]

    def vadd(self, a, b):
        return self.n('ShaderNodeVectorMath', {0: a, 1: b}, operation='ADD').outputs[0]

    def jitter(self, v, amount=37.0):
        """每个物体错开一点取样位置，免得纹理一样。"""
        r = self.n('ShaderNodeCombineXYZ', {0: self.math('MULTIPLY', self.rand(), amount),
                                            1: self.math('MULTIPLY', self.rand(), amount * 1.7),
                                            2: self.math('MULTIPLY', self.rand(), amount * .6)}).outputs[0]
        return self.vadd(v, r)

    # 数值
    def math(self, op, a, b=None, c=None, clamp=False):
        nd = self.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.set(nd.inputs[i], v)
        return nd.outputs[0]

    def ramp(self, v, *stops, mode='LINEAR'):
        """stops: (位置, 颜色或数值)"""
        nd = self.n('ShaderNodeValToRGB', {0: v})
        cr = nd.color_ramp
        cr.interpolation = mode
        while len(cr.elements) < len(stops):
            cr.elements.new(.5)
        for e, (p, c) in zip(cr.elements, stops):
            e.position = p
            e.color = c if isinstance(c, (tuple, list)) else (c, c, c, 1)
        return nd.outputs[0]

    def step(self, v, a, b):
        """a→b 之间从 0 平滑到 1（a > b 就反过来）"""
        nd = self.n('ShaderNodeMapRange', {0: v, 1: a, 2: b, 3: 0.0, 4: 1.0}, interpolation_type='SMOOTHSTEP')
        return nd.outputs[0]

    def noise(self, v, scale=5.0, detail=5.0, rough=.55, dist=0.0):
        return self.n('ShaderNodeTexNoise', {'Vector': v, 'Scale': scale, 'Detail': detail,
                                             'Roughness': rough, 'Distortion': dist}).outputs[0]

    def mix(self, f, a, b, mode='MIX'):
        nd = self.n('ShaderNodeMix', data_type='RGBA', blend_type=mode)
        for i, v in ((0, f), (6, a), (7, b)):
            self.set(nd.inputs[i], v)
        return nd.outputs[2]

    def hsv(self, c, h=.5, s=1.0, v=1.0):
        return self.n('ShaderNodeHueSaturation', {'Color': c, 'Hue': h, 'Saturation': s, 'Value': v}).outputs[0]

    def grey(self, c):
        return self.n('ShaderNodeRGBToBW', {0: c}).outputs[0]

    # 贴图
    def tex(self, name, vec, size=1.0, box=True, color=True):
        """size: 贴图铺一遍是多少米"""
        s = size if isinstance(size, (tuple, list)) else (size,) * 3
        v = self.map(vec, tuple(1 / k for k in s))
        world = box and self._world(vec)
        if world:
            v = self._facing(v)
        nd = self.n('ShaderNodeTexImage', {'Vector': v}, image=image(name, color))
        if box and not world:
            nd.projection = 'BOX'
            nd.projection_blend = .25
        return nd.outputs[0]

    def _world(self, sock):
        """这个坐标是不是从世界坐标来的"""
        nd = sock.node
        while nd.type in ('MAPPING', 'VECT_MATH') and nd.inputs[0].is_linked:
            nd = nd.inputs[0].links[0].from_node
        return nd.type == 'NEW_GEOMETRY'

    def _facing(self, v):
        """按世界里的朝向挑投影面。Blender 自带的方盒投影看的是物体自己的朝向，转过方向的墙会拉丝。"""
        if not hasattr(self, '_ax'):
            n = [self.math('ABSOLUTE', q) for q in self.sep(self.n('ShaderNodeNewGeometry').outputs['Normal'])]
            isx = self.math('GREATER_THAN', n[0], self.math('MAXIMUM', n[1], n[2]))
            isz = self.math('MULTIPLY', self.math('SUBTRACT', 1, isx), self.math('GREATER_THAN', n[2], n[1]))
            self._ax = isx, isz
        isx, isz = self._ax
        x, y, z = self.sep(v)
        pick = lambda k, a, b: self.math('ADD', self.math('MULTIPLY', a, self.math('SUBTRACT', 1, k)), self.math('MULTIPLY', b, k))
        return self.n('ShaderNodeCombineXYZ', {0: pick(isx, x, y), 1: pick(isz, z, y)}).outputs[0]

    def bump(self, h, dist=.002, strength=1.0, normal=None):
        return self.n('ShaderNodeBump', {'Height': h, 'Distance': dist, 'Strength': strength,
                                         'Normal': normal}).outputs[0]

    def bsdf(self, color, rough=.8, normal=None, **kw):
        i = {'Base Color': color, 'Roughness': rough, 'Normal': normal}
        i.update({k.replace('_', ' '): v for k, v in kw.items()})
        return self.n('ShaderNodeBsdfPrincipled', i).outputs[0]

    def done(self, shader):
        self.t.links.new(shader, self.out.inputs['Surface'])
        return self.m


P = 'polyhaven/'


def weather(m, c, p, ground=0.0):
    """整面墙的年头：深浅不匀、雨水印、浮土、墙根泛碱和泥点。砖和灰缝用同一套，痕迹才连得上。"""
    z = m.sep(p)[2]
    big = m.noise(p, 1.1, 7, .64, .4)
    c = m.mix(.85, c, m.ramp(m.noise(p, .8, 7, .62, .6), (.3, .62), (.5, .95), (.7, 1.14)), 'MULTIPLY')
    streak = m.noise(m.map(p, (6, 6, .3)), 1.7, 6, .62)
    c = m.mix(m.math('MULTIPLY', m.step(streak, .5, .72), .5), c, lin(98, 82, 70))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, .55, 6, .6), .42, .66), .42), c, lin(186, 158, 124))
    alk = m.math('MULTIPLY', m.step(z, ground + 1.35, ground + .4), m.step(big, .44, .62))
    c = m.mix(m.math('MULTIPLY', alk, .6), c, lin(212, 200, 184))
    mud = m.math('MULTIPLY', m.step(z, ground + .85, ground + .4), m.step(m.noise(p, 8, 7, .72), .42, .6))
    c = m.mix(m.math('MULTIPLY', mud, .65), c, lin(142, 116, 84))
    return m.mix(m.math('MULTIPLY', m.step(m.noise(p, 26, 5, .7), .6, .74), .45), c, lin(96, 78, 66))


def old_brick(name='旧红砖', ground=0.0, stain=True, pale=0.0, extra=None, tone=None):
    """很淡的旧红砖：每块颜色不一样，带泛碱、浮土、溅的泥点、起皮。"""
    m = M(name)
    p = m.pos()
    q = m.jitter(p)
    base = m.ramp(m.rand(), (0, lin(150, 106, 88)), (.18, lin(180, 132, 110)), (.38, lin(166, 114, 94)),
                  (.55, lin(190, 146, 122)), (.72, lin(170, 118, 98)), (.86, lin(202, 164, 140)),
                  (.94, lin(138, 96, 82)), (1, lin(108, 84, 76)))
    grain = m.grey(m.tex(P + 'cracked_red_ground_diff.jpg', q, .5))
    c = m.mix(.75, base, m.ramp(grain, (.02, .35), (.09, 1.0), (.2, 1.5)), 'MULTIPLY')
    blot = m.noise(q, 14, 5, .6)
    c = m.mix(m.step(blot, .5, .72), c, m.mix(.5, c, lin(208, 180, 160)))            # 磨白、起皮的浅块
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 60, 3), .6, .75), .6), c, lin(84, 58, 50))  # 黑点
    if stain:
        c = weather(m, c, p, ground)
    if pale:
        c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 2.4, 6, .65), .3, .65), pale), c, lin(206, 178, 152))
    if tone:
        c = m.mix(1.0, c, tone, 'MULTIPLY')
    if extra:
        c = extra(m, c, p)
    h = m.math('ADD', m.math('MULTIPLY', m.tex(P + 'cracked_red_ground_disp.jpg', q, .35, color=False), .7),
               m.math('MULTIPLY', m.noise(q, 90, 6, .7), .5))
    return m.done(m.bsdf(c, .92, m.bump(h, .0035, .9), **{'Specular_IOR_Level': .25}))


def mortar(name='砖缝灰', extra=None):
    m = M(name)
    p = m.pos()
    c = m.hsv(m.tex(P + 'scuffed_cement_diff.jpg', p, .8), s=.55, v=1.75)
    c = m.mix(m.step(m.noise(p, 2.2, 5), .42, .68), c, lin(150, 132, 112))
    c = weather(m, c, p)
    if extra:
        c = extra(m, c, p)
    h = m.math('ADD', m.tex(P + 'scuffed_cement_disp.jpg', p, .5, color=False), m.noise(p, 160, 4, .7))
    return m.done(m.bsdf(c, .95, m.bump(h, .003), **{'Specular_IOR_Level': .2}))


def lime(name='旧石灰', ground=0.0, dirt=1.0):
    """台阶上抹的石灰：发黄发灰，踩脏了；'chip' 属性是掉皮的地方，露出灰底。"""
    m = M(name)
    p = m.pos()
    c = m.hsv(m.tex(P + 'white_plaster_02_diff.jpg', p, 1.6), s=.6, v=1.9)
    c = m.mix(.7, c, lin(242, 230, 206), 'MULTIPLY')
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 1.7, 6, .65, .5), .4, .66), .55 * dirt), c, lin(150, 126, 96))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 8, 6, .7), .5, .72), .45 * dirt), c, lin(118, 98, 76))
    up = m.sep(m.n('ShaderNodeNewGeometry').outputs['Normal'])[2]
    c = m.mix(m.math('MULTIPLY', m.math('MULTIPLY', m.step(up, .5, .9), m.step(m.noise(p, 3, 6, .7), .3, .6)), .5 * dirt),
              c, lin(162, 134, 98))                                                               # 踏面上的土
    wear = m.attr('wear')
    c = m.mix(m.math('MULTIPLY', wear, .6), c, lin(128, 108, 84))
    chip = m.attr('chip')
    c = m.mix(m.step(chip, .12, .5), c, lin(142, 122, 98))
    c = m.mix(m.math('MULTIPLY', m.math('SUBTRACT', m.step(chip, .02, .14), m.step(chip, .14, .5)), .6), c, lin(88, 72, 58))
    crack = m.n('ShaderNodeTexVoronoi', {'Vector': m.vadd(p, m.map(m.n('ShaderNodeTexNoise', {'Vector': p, 'Scale': 6.0}).outputs[1], .12)),
                                         'Scale': 2.6}, feature='DISTANCE_TO_EDGE').outputs[0]
    line = m.math('MULTIPLY', m.step(crack, .012, .002), m.step(m.noise(p, 1.3, 3), .5, .6))
    c = m.mix(m.math('MULTIPLY', line, .75), c, lin(70, 58, 48))
    h = m.math('ADD', m.math('MULTIPLY', m.tex(P + 'white_plaster_rough_01_disp.jpg', p, .9, color=False), 1.0),
               m.math('MULTIPLY', m.noise(p, 70, 6, .7), .35))
    h = m.math('SUBTRACT', h, m.math('MULTIPLY', line, .8))
    return m.done(m.bsdf(c, .88, m.bump(h, .004), **{'Specular_IOR_Level': .3}))


def cement(name='旧水泥', v=1.0, ground=0.0):
    m = M(name)
    p = m.pos()
    c = m.hsv(m.tex(P + 'dirty_concrete_diff.jpg', p, 1.4), s=.6, v=.95 * v)
    c = m.mix(.6, c, lin(214, 200, 178), 'MULTIPLY')
    z = m.sep(p)[2]
    mud = m.math('MULTIPLY', m.step(z, ground + .3, ground), m.step(m.noise(p, 7, 6, .7), .32, .6))
    c = m.mix(m.math('MULTIPLY', mud, .75), c, lin(146, 118, 86))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(m.map(p, (6, 6, .5)), 2, 5), .52, .72), .4), c, lin(74, 64, 56))
    h = m.math('ADD', m.tex(P + 'dirty_concrete_disp.jpg', p, 1.0, color=False), m.math('MULTIPLY', m.noise(p, 80, 5, .7), .4))
    return m.done(m.bsdf(c, .9, m.bump(h, .004)))


def wood(name, tint, dark, contrast=1.0, rough=.6, grime=None, paint=None, scale=(.42, .9), gloss=0.0):
    """木头。UV 以米为单位、顺着 v 方向走纹。grime: (低处变黑的高度 z0, z1)；paint: 旧漆颜色"""
    m = M(name)
    p = m.pos()
    u = m.jitter(m.uv(), 9.0)
    g = m.grey(m.tex(P + 'rough_wood_diff.jpg', u, (scale[0], scale[1], 1), box=False))
    c = m.ramp(g, (.03, dark), (.16, tint), (.42, tuple(min(1, x * 1.45) for x in tint[:3]) + (1,)))
    pl = m.grey(m.tex(P + 'brown_planks_09_diff.jpg', m.map(u, rot=(0, 0, 1.5708)), 1.7, box=False))
    c = m.mix(.45, c, m.ramp(pl, (.08, .55), (.3, 1.0), (.55, 1.35)), 'MULTIPLY')
    r = m.math('SUBTRACT', m.math('MULTIPLY', m.rand(), .45), .1)
    c = m.mix(r, c, dark)                                                                         # 每块板深浅不同
    streak = m.noise(m.map(u, (28, 1.3, 1)), 2.0, 6, .65)
    c = m.mix(m.math('MULTIPLY', m.step(streak, .5, .72), .5 * contrast), c, dark)
    disp = m.tex(P + 'rough_wood_disp.jpg', u, (scale[0], scale[1], 1), box=False, color=False)
    ro = m.math('ADD', rough - .1, m.math('MULTIPLY', m.noise(p, 12, 4), .3))
    if paint is not None:
        flake = m.math('ADD', m.noise(m.map(u, (3.0, 1, 1)), 9, 7, .7), m.math('MULTIPLY', g, -.35))
        f = m.step(flake, .53, .42)
        pc = m.mix(m.step(m.noise(p, 3.5, 4), .35, .7), paint, tuple(min(1, x * 1.6 + .02) for x in paint[:3]) + (1,))
        c = m.mix(f, c, pc)
        disp = m.math('ADD', disp, m.math('MULTIPLY', f, .5))
    if grime:
        z = m.sep(p)[2]
        k = m.math('MULTIPLY', m.step(z, grime[1], grime[0]), m.math('ADD', .45, m.math('MULTIPLY', m.noise(p, 6, 5, .7), .8)))
        c = m.mix(m.math('MULTIPLY', k, .85, clamp=True), c, lin(42, 30, 22))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 5, 5, .7), .5, .8), .3), c, lin(160, 134, 100))     # 浮土
    h = m.math('ADD', disp, m.math('MULTIPLY', m.noise(m.map(u, (60, 4, 1)), 3, 4), .25))
    kw = {'Coat_Weight': gloss, 'Coat_Roughness': .35} if gloss else {}
    return m.done(m.bsdf(c, ro, m.bump(h, .003), **kw))


def paper(name, img):
    """贴在墙上、门上的红纸：图片自带褪色和字，边上破了的地方透明。"""
    m = M(name)
    u = m.uv()
    nd = m.n('ShaderNodeTexImage', {'Vector': u}, image=image(img), extension='CLIP')
    p = m.pos()
    h = m.math('ADD', m.noise(p, 38, 5, .6), m.math('MULTIPLY', m.noise(p, 300, 3), .15))
    b = m.bsdf(nd.outputs[0], .78, m.bump(h, .003, .7), **{'Specular_IOR_Level': .25})
    tr = m.n('ShaderNodeBsdfTransparent').outputs[0]
    mx = m.n('ShaderNodeMixShader', {0: nd.outputs[1], 1: tr, 2: b})
    return m.done(mx.outputs[0])


def ground(name='黄土地'):
    m = M(name)
    p = m.pos()
    ga = m.grey(m.tex(P + 'dirt_floor_diff.jpg', p, 1.9))
    a = m.ramp(ga, (.12, lin(120, 98, 68)), (.3, lin(178, 152, 112)), (.42, lin(200, 174, 132)), (.6, lin(222, 200, 160)))
    gb = m.grey(m.tex(P + 'brown_mud_dry_diff.jpg', p, 1.5))
    b = m.ramp(gb, (.02, lin(92, 74, 50)), (.1, lin(158, 132, 94)), (.22, lin(192, 166, 124)), (.45, lin(216, 194, 154)))
    f = m.attr('loose')
    c = m.mix(f, a, b)
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, .9, 6, .6, .3), .42, .68), .35), c, lin(146, 120, 84))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 2.3, 6, .65), .5, .75), .4), c, lin(196, 166, 122))
    wet = m.attr('wet')
    c = m.mix(m.math('MULTIPLY', wet, .85), c, m.mix(.8, c, lin(120, 96, 72), 'MULTIPLY'))
    h = m.math('ADD', m.tex(P + 'dirt_floor_disp.jpg', p, .95, color=False),
               m.math('ADD', m.math('MULTIPLY', m.noise(p, 45, 7, .72), .8),
                      m.math('MULTIPLY', m.noise(p, 220, 4, .7), .25)))
    ro = m.math('SUBTRACT', .95, m.math('MULTIPLY', wet, .35))
    return m.done(m.bsdf(c, ro, m.bump(h, .006), **{'Specular_IOR_Level': .25}))


def plain(name, color, rough=.9, **kw):
    m = M(name)
    p = m.pos()
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 3, 5), .4, .7), .35), color, tuple(x * .55 for x in color[:3]) + (1,))
    return m.done(m.bsdf(c, rough, m.bump(m.noise(p, 60, 5, .7), .002), **kw))


def bark(name='泡桐树皮', tone=None):
    m = M(name)
    p = m.pos()
    u = m.uv()
    s = (.95, 1.25, 1)
    g = m.grey(m.tex(P + 'bark_brown_01_diff.jpg', u, s, box=False))
    c = m.ramp(g, (.02, lin(52, 44, 38)), (.12, lin(112, 98, 84)), (.35, lin(158, 142, 122)), (.6, lin(182, 168, 148)))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 4, 6, .65), .5, .72), .4), c, lin(134, 132, 108))      # 地衣
    z = m.sep(p)[2]
    c = m.mix(m.math('MULTIPLY', m.step(z, .35, 0), .6), c, lin(140, 112, 80))                          # 根上的土
    if tone:
        c = m.mix(1.0, c, tone, 'MULTIPLY')
    h = m.math('ADD', m.tex(P + 'bark_brown_01_disp.jpg', u, s, box=False, color=False), m.math('MULTIPLY', m.noise(p, 90, 5, .7), .2))
    return m.done(m.bsdf(c, .9, m.bump(h, .008), **{'Specular_IOR_Level': .25}))


def leaf(name, a, b, dry=False, gloss=.35, rough=.5, through=.42, tag=False):
    """a/b: 深浅两种颜色；UV：u 横向 0..1（.5 是主脉），v 从叶柄到叶尖"""
    m = M(name)
    uv = m.sep(m.uv())
    r = m.math('FRACT', m.math('ADD', m.rand(), m.attr('tag'))) if tag else m.rand()
    x = m.math('ABSOLUTE', m.math('SUBTRACT', uv[0], .5))
    c = m.mix(r, a, b)
    p = m.jitter(m.obj(), 5)
    c = m.mix(m.step(m.noise(p, 9, 5, .6), .4, .7), c, m.hsv(c, v=.72))
    side = m.math('ABSOLUTE', m.math('SUBTRACT', m.math('FRACT', m.math('MULTIPLY', m.math('SUBTRACT', uv[1], m.math('MULTIPLY', x, .75)), 6.0)), .5))
    vein = m.math('MAXIMUM', m.step(x, .02, .006), m.math('MULTIPLY', m.step(side, .05, .015), .7))
    vein = m.math('MAXIMUM', vein, m.attr('vein')) if not tag else m.attr('vein') if tag == 'vein' else vein
    c = m.mix(m.math('MULTIPLY', vein, .6), c, m.hsv(c, h=.49, s=.75, v=1.7))
    spot = m.step(m.noise(p, 16, 4, .7), .66 if not dry else .5, .74)
    c = m.mix(m.math('MULTIPLY', spot, .8), c, lin(112, 82, 44))
    n = m.bump(m.math('ADD', m.math('MULTIPLY', vein, -.6), m.noise(p, 40, 3)), .004, .8)
    b1 = m.bsdf(c, rough if not dry else .8, n, **{'Specular_IOR_Level': gloss})
    tl = m.n('ShaderNodeBsdfTranslucent', {'Color': m.hsv(c, h=.485, s=1.15, v=1.9 if not dry else 1.1), 'Normal': n}).outputs[0]
    q = m.done(m.n('ShaderNodeMixShader', {0: through if not dry else .2, 1: b1, 2: tl}).outputs[0])
    q['两色'] = [*a[:3], *b[:3]]                                                       # 网页版照这个给每片叶子调深浅
    return q


def glazed_jar(name='粗陶水缸', dark=None, mid=None, rough=.2):
    """'glaze' 属性：1 挂釉、0 露胎。"""
    m = M(name)
    p = m.pos()
    q = m.obj()
    gl = m.step(m.attr('glaze'), .42, .58)
    g = m.mix(m.step(m.noise(q, 7, 6, .65), .35, .7), dark or lin(34, 20, 14), mid or lin(84, 48, 28))
    g = m.mix(m.math('MULTIPLY', m.step(m.noise(m.map(q, (10, 10, 1.1)), 2.4, 5), .5, .7), .6), g, lin(128, 82, 44))
    g = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 55, 4), .62, .7), .5), g, lin(150, 112, 72))
    cl = m.hsv(m.tex(P + 'cracked_red_ground_diff.jpg', q, .5), s=.6, v=2.1)
    cl = m.mix(.65, cl, lin(172, 132, 92))
    c = m.mix(gl, cl, g)
    dust = m.math('MULTIPLY', m.step(m.noise(p, 4, 7, .7), .42, .72), .5)
    c = m.mix(dust, c, lin(158, 130, 96))
    c = m.mix(m.math('MULTIPLY', m.step(m.sep(p)[2], .16, .0), .7), c, lin(138, 110, 78))
    ro = m.math('ADD', m.mix(gl, (.92,) * 3 + (1,), (rough,) * 3 + (1,)), m.math('MULTIPLY', dust, .7))
    h = m.math('ADD', m.math('MULTIPLY', gl, .5), m.math('MULTIPLY', m.noise(q, 40, 5, .65), .5))
    return m.done(m.bsdf(c, ro, m.bump(h, .003, .8)))


def water(name='缸里的水'):
    m = M(name)
    h = m.noise(m.pos(), 14, 2)
    return m.done(m.bsdf(lin(30, 32, 26), .03, m.bump(h, .002, .25), **{'Specular_IOR_Level': .6}))


def dusty_glass(name='旧玻璃'):
    m = M(name)
    p = m.pos()
    n = m.bump(m.noise(p, 3.5, 2), .004, .5)
    gls = m.n('ShaderNodeBsdfGlossy', {'Color': (.9, .92, .9, 1), 'Roughness': .04, 'Normal': n}).outputs[0]
    tr = m.n('ShaderNodeBsdfTransparent', {0: (.8, .84, .8, 1)}).outputs[0]
    fr = m.n('ShaderNodeFresnel', {'IOR': 1.6, 'Normal': n}).outputs[0]
    s = m.n('ShaderNodeMixShader', {0: fr, 1: tr, 2: gls}).outputs[0]
    d = m.n('ShaderNodeBsdfDiffuse', {'Color': lin(176, 160, 132)}).outputs[0]
    f = m.math('MULTIPLY', m.step(m.noise(p, 5, 7, .7), .4, .75), .4)
    return m.done(m.n('ShaderNodeMixShader', {0: f, 1: s, 2: d}).outputs[0])


def cloth(name, color, satin=False, thin=0.0):
    m = M(name)
    p = m.pos()
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 6, 5), .4, .7), .3), color, tuple(x * .6 for x in color[:3]) + (1,))
    b = m.bsdf(c, .38 if satin else .9, m.bump(m.noise(p, 30, 4), .004), **{'Sheen_Weight': .4})
    if thin:
        b = m.n('ShaderNodeMixShader', {0: thin, 1: b, 2: m.n('ShaderNodeBsdfTransparent').outputs[0]}).outputs[0]
    return m.done(b)


def limewash(name='旧大白', dado=None):
    """屋里的旧大白：发黄发灰、有水渍；dado: 墙裙顶的高度（绝对 z）"""
    m = M(name)
    p = m.pos()
    c = m.hsv(m.tex(P + 'white_plaster_02_diff.jpg', p, 2.2), s=.5, v=1.35)
    c = m.mix(.7, c, lin(238, 224, 196), 'MULTIPLY')
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(m.map(p, (3, 3, .6)), 1.5, 6, .65), .48, .72), .4), c, lin(150, 128, 98))
    if dado is not None:
        z = m.sep(p)[2]
        c = m.mix(m.step(z, dado + .004, dado - .004), c, lin(118, 112, 104))
    return m.done(m.bsdf(c, .92, m.bump(m.noise(p, 25, 6), .004)))


# ---------------------------------------------------------------- 第一阶段：厨房、土墙、大门、影背墙、猪圈
def kitchen_soot(m, c, p):
    """厨房外墙：檐下被雨水和烟熏黑，一道道往下流；门头上最黑。"""
    s = m.sep(p)
    run = m.noise(m.map(p, (5, 5, .45)), 2.0, 6, .65)
    k1 = m.math('MULTIPLY', m.math('MULTIPLY', m.step(s[2], 1.35, 2.2), m.step(run, .42, .66)), .72)
    dy = m.math('ABSOLUTE', m.math('SUBTRACT', s[1], .8))
    k2 = m.math('MULTIPLY', m.math('MULTIPLY', m.step(dy, 1.15, .15), m.step(s[2], 1.55, 2.0)), m.step(m.noise(p, 3.2, 6, .65), .28, .55))
    k2 = m.math('MULTIPLY', k2, m.step(s[0], -4.75, -4.6))
    return m.mix(m.math('MAXIMUM', k1, m.math('MULTIPLY', k2, .85)), c, lin(44, 35, 29))


def chimney_soot(m, c, p):
    z = m.sep(p)[2]
    k = m.math('MULTIPLY', m.step(z, 2.7, 3.35), m.step(m.noise(p, 5, 6, .65), .2, .55))
    return m.mix(m.math('MULTIPLY', k, .93), c, lin(26, 22, 20))


def mud_plaster(name='泥灰皮', extra=None):
    """抹的泥灰：灰黄、夹着麦秸、有裂纹；边上破口颜色浅。"""
    m = M(name)
    p = m.pos()
    g = m.grey(m.tex(P + 'clay_plaster_diff.jpg', p, 1.3))
    c = m.ramp(g, (.08, lin(118, 95, 66)), (.16, lin(160, 133, 97)), (.26, lin(184, 158, 120)))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 1.8, 7, .65, .4), .4, .66), .55), c, lin(112, 88, 62))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 7, 6, .7), .5, .72), .4), c, lin(194, 172, 136))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 19, 8, .76), .46, .66), .55), c, lin(98, 76, 53))
    fib = m.noise(m.map(p, (60, 60, 9), rot=(.5, .3, .8)), 2.2, 3, .5)
    c = m.mix(m.math('MULTIPLY', m.step(fib, .68, .74), .6), c, lin(222, 198, 146))
    c = weather(m, c, p)
    c = m.mix(m.math('MULTIPLY', m.attr('edge'), .45), c, lin(212, 190, 156))
    c = m.mix(m.math('MULTIPLY', m.attr('crack'), .85), c, lin(62, 48, 36))
    if extra:
        c = extra(m, c, p)
    h = m.math('ADD', m.tex(P + 'clay_plaster_disp.jpg', p, .8, color=False),
               m.math('ADD', m.math('MULTIPLY', m.noise(p, 26, 9, .78), 1.4), m.math('MULTIPLY', fib, .25)))
    return m.done(m.bsdf(c, .94, m.bump(h, .010), **{'Specular_IOR_Level': .2}))


def rammed_earth(name='夯土墙'):
    m = M(name)
    p = m.pos()
    z = m.sep(p)[2]
    g = m.grey(m.tex(P + 'excavated_soil_wall_diff.jpg', p, 2.1))
    c = m.ramp(g, (.03, lin(96, 72, 46)), (.10, lin(142, 111, 73)), (.18, lin(168, 136, 94)), (.3, lin(190, 160, 116)))
    lay = m.noise(m.map(p, (.35, .35, 7.2)), 1.0, 4, .6)                     # 一版一版土，深浅不同
    c = m.mix(.6, c, m.ramp(lay, (.32, .72), (.5, 1.0), (.68, 1.2)), 'MULTIPLY')
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(m.map(p, (4, 4, .35)), 1.8, 6, .62), .5, .7), .45), c, lin(130, 100, 66))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 1.3, 7, .62), .45, .7), .4), c, lin(184, 156, 114))
    alk = m.math('MULTIPLY', m.step(z, .75, .15), m.step(m.noise(p, 2, 6, .65), .4, .62))
    c = m.mix(m.math('MULTIPLY', alk, .32), c, lin(204, 186, 156))
    c = m.mix(m.math('MULTIPLY', m.attr('deep'), .75), c, lin(96, 72, 48))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 22, 8, .75), .46, .66), .5), c, lin(108, 82, 54))
    bits = m.step(m.noise(p, 85, 3, .5), .68, .74)
    c = m.mix(m.math('MULTIPLY', bits, .55), c, lin(224, 206, 168))
    h = m.math('ADD', m.tex(P + 'excavated_soil_wall_disp.jpg', p, 1.1, color=False),
               m.math('ADD', m.math('MULTIPLY', m.noise(p, 30, 9, .78), 1.7), m.math('MULTIPLY', bits, .15)))
    return m.done(m.bsdf(c, .96, m.bump(h, .013), **{'Specular_IOR_Level': .15}))


def painted_rust(name='旧铁门', paint=None, keep=.5, decal=None, dust=.35, gloss=0.0, local=False):
    """铁皮上的漆大片掉了，露出锈，锈水往下淌。keep 越大漆剩得越多。"""
    paint = paint or lin(38, 62, 48)
    m = M(name)
    p = m.pos() if not local else m.jitter(m.obj(), 7)
    g = m.grey(m.tex(P + 'rusty_metal_03_diff.jpg', p, .9))
    rust = m.ramp(g, (.03, lin(48, 28, 20)), (.12, lin(98, 52, 30)), (.25, lin(140, 80, 44)), (.45, lin(170, 112, 70)))
    rust = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 9, 6, .7), .45, .7), .6), rust, lin(70, 40, 30))
    n = m.math('ADD', m.math('MULTIPLY', m.noise(p, 3.1, 8, .68, .6), .75), m.math('MULTIPLY', m.noise(p, 17, 6, .7), .25))
    z = m.sep(p)[2]
    n = m.math('ADD', n, m.math('MULTIPLY', m.step(z, .6, 0), .09))
    e0 = .36 + .3 * keep
    f = m.step(n, e0 + .012, e0 - .004)                                       # 1 = 还有漆
    rim = m.math('SUBTRACT', m.step(n, e0 + .05, e0), m.step(n, e0, e0 - .03))
    pc = m.mix(m.step(m.noise(p, 2.2, 6), .35, .7), paint, tuple(min(1, x * 1.7 + .012) for x in paint[:3]) + (1,))
    if decal:                                                               # 印在漆上的白字
        nd = m.n('ShaderNodeTexImage', {'Vector': m.uv()}, image=image(decal), extension='CLIP')
        pc = m.mix(m.math('MULTIPLY', nd.outputs[1], .95), pc, nd.outputs[0])
    run = m.math('MULTIPLY', m.step(m.noise(m.map(p, (16, 16, .7)), 2, 5, .6), .54, .7), .6)
    pc = m.mix(run, pc, lin(104, 62, 38))
    pc = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 5, 7, .7), .5, .75), dust), pc, lin(158, 134, 102))
    up = m.sep(m.n('ShaderNodeNewGeometry').outputs['Normal'])[2]
    pc = m.mix(m.math('MULTIPLY', m.math('MULTIPLY', m.step(up, .5, .95), m.step(m.noise(p, 7, 6, .7), .25, .6)), dust * 1.6, clamp=True), pc, lin(172, 146, 110))      # 平面上落的浮土
    c = m.mix(f, rust, pc)
    c = m.mix(m.math('MULTIPLY', m.step(rim, .1, .8), .4), c, lin(176, 120, 76))
    ro = m.mix(f, (.9,) * 3 + (1,), m.ramp(m.noise(p, 8, 4), (.3, .38 - gloss), (.7, .62 - gloss)))
    h = m.math('ADD', m.math('MULTIPLY', f, .8), m.math('MULTIPLY', m.noise(p, 70, 6, .7), .45))
    return m.done(m.bsdf(c, ro, m.bump(h, .0016), **{'Specular_IOR_Level': .4}))


def roof_slab(name='水泥顶板', dark=1.0):
    m = M(name)
    p = m.pos()
    c = m.mix(.6, m.hsv(m.tex(P + 'dirty_concrete_diff.jpg', p, 1.7), s=.5, v=.9), lin(206, 190, 166), 'MULTIPLY')
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 2.2, 7, .68), .38, .6), .85 * dark), c, lin(50, 45, 39))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(m.map(p, (9, 9, 1.2)), 1.6, 6, .65), .46, .62), .6 * dark), c, lin(38, 34, 30))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 6, 7, .7), .54, .68), .6), c, lin(172, 158, 134))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 3.4, 7, .7), .56, .68), .6), c, lin(92, 96, 52))       # 青苔
    h = m.math('ADD', m.tex(P + 'dirty_concrete_disp.jpg', p, 1.0, color=False), m.noise(p, 36, 8, .74))
    return m.done(m.bsdf(c, .94, m.bump(h, .009), **{'Specular_IOR_Level': .2}))


def asbestos(name='石棉瓦'):
    m = M(name)
    p = m.pos()
    c = m.ramp(m.noise(p, 3, 7, .65), (.3, lin(112, 108, 100)), (.55, lin(150, 146, 136)), (.72, lin(172, 168, 156)))
    c = m.mix(m.math('MULTIPLY', m.attr('low'), .55), c, lin(74, 68, 58))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 9, 7, .72), .52, .7), .6), c, lin(84, 80, 66))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 30, 4), .62, .7), .6), c, lin(188, 180, 140))          # 地衣点子
    return m.done(m.bsdf(c, .92, m.bump(m.noise(p, 70, 7, .72), .003), **{'Specular_IOR_Level': .2}))


def bluestone(name='老青石'):
    m = M(name)
    p = m.pos()
    g = m.grey(m.tex(P + 'rock_surface_diff.jpg', p, .9))
    c = m.ramp(g, (.03, lin(62, 61, 55)), (.12, lin(104, 102, 92)), (.25, lin(142, 138, 124)))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 3, 7, .68), .46, .68), .5), c, lin(152, 132, 102))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 11, 6, .7), .56, .7), .45), c, lin(62, 64, 62))
    pit = m.noise(m.map(p, (1, 1, 1), rot=(0, 0, .6)), 60, 6, .72)
    h = m.math('ADD', m.tex(P + 'rock_surface_disp.jpg', p, .6, color=False), pit)
    return m.done(m.bsdf(c, .78, m.bump(h, .004), **{'Specular_IOR_Level': .35}))


def tile_picture(name='瓷砖画', img='painted/mural.png'):
    m = M(name)
    p = m.pos()
    c = m.tex(img, m.uv(), 1.0, box=False)
    n = m.noise(p, 3, 7, .7)
    c = m.hsv(c, s=1.22, v=.74)
    c = m.mix(m.math('MULTIPLY', m.step(n, .5, .78), .26), c, lin(176, 156, 124))                       # 浮土
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(m.map(p, (9, 9, .6)), 2, 5, .6), .55, .75), .3), c, lin(112, 96, 74))
    ro = m.math('ADD', .07, m.math('MULTIPLY', m.step(n, .4, .75), .5))
    nm = m.bump(m.noise(p, 9, 3), .004, .25)
    return m.done(m.bsdf(c, ro, nm, **{'Specular_IOR_Level': .55, 'Coat_Weight': .2, 'Coat_Roughness': .05}))


def grout(name='白灰缝'):
    m = M(name)
    p = m.pos()
    c = m.mix(m.step(m.noise(p, 6, 6, .7), .35, .7), lin(216, 208, 190), lin(150, 132, 106))
    return m.done(m.bsdf(c, .9, m.bump(m.noise(p, 90, 5, .7), .002)))


def fiber(name, a, b, rough=.75, shine=.25, through=0.0):
    """麦秸、竹篾、高粱苗、干叶子：'tag' 属性让每根深浅不同。"""
    m = M(name)
    p = m.pos()
    c = m.mix(m.attr('tag'), a, b)
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 25, 5, .7), .5, .75), .45), c, tuple(x * .45 for x in a[:3]) + (1,))
    s = m.bsdf(c, rough, m.bump(m.noise(p, 180, 4, .7), .001), **{'Specular_IOR_Level': shine})
    if through:
        s = m.n('ShaderNodeMixShader', {0: through, 1: s, 2: m.n('ShaderNodeBsdfTranslucent', {'Color': c}).outputs[0]}).outputs[0]
    return m.done(s)


def corn(name='玉米棒子'):
    m = M(name)
    q = m.jitter(m.obj(), 3)
    c = m.mix(m.noise(q, 60, 2), lin(222, 146, 26), lin(240, 184, 62))
    c = m.mix(m.attr('gap'), c, lin(128, 74, 18))
    b = m.bsdf(c, .38, None, **{'Subsurface_Weight': .12, 'Subsurface_Radius': (.01, .005, .002), 'Specular_IOR_Level': .45})
    return m.done(b)


def chili(name='干辣椒'):
    m = M(name)
    q = m.jitter(m.obj(), 3)
    c = m.mix(m.rand(), lin(92, 14, 12), lin(158, 28, 20))
    return m.done(m.bsdf(c, .28, m.bump(m.noise(q, 1.8, 5, .6), .1, .7), **{'Coat_Weight': .3, 'Coat_Roughness': .2}))


def plastic_sheet(name='发白的塑料布'):
    m = M(name)
    p = m.pos()
    nm = m.bump(m.noise(p, 9, 5, .6, 1.2), .012, .8)
    c = m.mix(m.step(m.noise(p, 5, 6, .7), .4, .7), lin(206, 202, 188), lin(160, 144, 116))
    g = m.bsdf(c, .32, nm, **{'Specular_IOR_Level': .5})
    tl = m.n('ShaderNodeBsdfTranslucent', {'Color': c}).outputs[0]
    a = m.n('ShaderNodeMixShader', {0: .4, 1: g, 2: tl}).outputs[0]
    tr = m.n('ShaderNodeBsdfTransparent').outputs[0]
    return m.done(m.n('ShaderNodeMixShader', {0: .22, 1: a, 2: tr}).outputs[0])


def rag(name, color, size=.35):
    """粗布、麻袋片"""
    m = M(name)
    p = m.obj()
    g = m.grey(m.tex(P + 'hessian_230_diff.jpg', p, size))
    c = m.mix(.8, color, m.ramp(g, (.05, .45), (.25, 1.0), (.5, 1.3)), 'MULTIPLY')
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 7, 6, .7), .45, .7), .5), c, lin(120, 98, 70))
    return m.done(m.bsdf(c, .95, m.bump(m.tex(P + 'hessian_230_disp.jpg', p, size, color=False), .003), **{'Sheen_Weight': .2}))


def grass(name='墙头草', a=None, b=None):
    m = M(name)
    c = m.mix(m.attr('tag'), a or lin(150, 134, 78), b or lin(108, 116, 56))
    c = m.mix(m.math('MULTIPLY', m.sep(m.uv())[1], .5), c, lin(196, 172, 112))
    s = m.bsdf(c, .7, None, **{'Specular_IOR_Level': .25})
    return m.done(m.n('ShaderNodeMixShader', {0: .35, 1: s, 2: m.n('ShaderNodeBsdfTranslucent', {'Color': c}).outputs[0]}).outputs[0])


def sty_mud(name='猪圈烂泥'):
    m = M(name)
    p = m.pos()
    g = m.grey(m.tex(P + 'brown_mud_02_diff.jpg', p, 1.2))
    c = m.ramp(g, (.02, lin(28, 22, 17)), (.08, lin(60, 48, 36)), (.2, lin(98, 80, 60)))
    wet = m.attr('wet')
    c = m.mix(m.math('MULTIPLY', wet, .6), c, lin(24, 19, 14))
    ro = m.math('SUBTRACT', .82, m.math('MULTIPLY', wet, .74))
    h = m.math('ADD', m.tex(P + 'brown_mud_02_disp.jpg', p, .8, color=False), m.math('MULTIPLY', m.noise(p, 40, 6, .7), .5))
    st = m.math('SUBTRACT', 1, m.math('MULTIPLY', wet, .92))
    return m.done(m.bsdf(c, ro, m.bump(h, .008, st), **{'Specular_IOR_Level': .5}))


# ---------------------------------------------------------------- 第二阶段：花、果、井
def petal(name, a, b, center=None):
    """花瓣：从花心（UV v=0）到边上（v=1）变色，透光"""
    m = M(name)
    v = m.sep(m.uv())[1]
    c = m.mix(m.math('FRACT', m.math('ADD', m.rand(), m.attr('tag'))), a, b)
    if center:
        c = m.mix(m.step(v, .45, .0), c, center)
    n = m.bump(m.noise(m.map(m.uv(), (26, 1.5, 1)), 1.0, 3), .002, .6)
    s = m.bsdf(c, .55, n, **{'Specular_IOR_Level': .25, 'Sheen_Weight': .15})
    return m.done(m.n('ShaderNodeMixShader', {0: .35, 1: s, 2: m.n('ShaderNodeBsdfTranslucent', {'Color': c}).outputs[0]}).outputs[0])


def pomegranate_skin(name='石榴皮'):
    m = M(name)
    q = m.jitter(m.obj(), 7)
    z = m.sep(m.obj())[2]
    c = m.mix(m.step(m.noise(q, 22, 5, .6), .35, .68), lin(158, 34, 26), lin(204, 92, 44))
    c = m.mix(m.math('MULTIPLY', m.step(m.math('ADD', z, m.math('MULTIPLY', m.noise(q, 30, 3), .02)), .0, -.03), m.rand()), c, lin(206, 160, 72))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 260, 3), .6, .7), .5), c, lin(108, 60, 34))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 46, 6, .7), .6, .7), .6), c, lin(104, 66, 40))
    c = m.mix(m.attr('open'), c, lin(226, 196, 132))
    return m.done(m.bsdf(c, .34, m.bump(m.noise(q, 150, 4), .0008), **{'Specular_IOR_Level': .45, 'Subsurface_Weight': .05, 'Subsurface_Radius': (.01, .004, .002)}))


def jujube_skin(name='枣皮'):
    """每颗熟的程度不一样：青、半红、全红"""
    m = M(name)
    q = m.jitter(m.obj(), 7)
    z = m.sep(m.obj())[2]
    ripe = m.math('ADD', m.math('MULTIPLY', m.math('SUBTRACT', m.rand(), .42), 4), m.math('ADD', m.math('MULTIPLY', z, 45), m.math('MULTIPLY', m.math('SUBTRACT', m.noise(q, 75, 4), .5), 3.4)))
    c = m.mix(m.step(ripe, -.2, .35), m.mix(m.noise(q, 60, 3), lin(142, 158, 62), lin(178, 180, 92)), m.mix(m.noise(q, 50, 3), lin(110, 26, 16), lin(158, 48, 26)))
    return m.done(m.bsdf(c, .22, None, **{'Specular_IOR_Level': .5}))


def galvanized(name='镀锌铁皮'):
    m = M(name)
    p = m.obj()
    v = m.n('ShaderNodeTexVoronoi', {'Vector': p, 'Scale': 48.0}).outputs[1]
    g = m.grey(v)
    c = m.mix(g, lin(126, 128, 126), lin(172, 174, 170))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 14, 7, .7), .5, .72), .7), c, lin(116, 102, 84))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 9, 7, .72), .62, .7), .8), c, lin(120, 68, 40))
    ro = m.math('ADD', .34, m.math('MULTIPLY', m.noise(p, 12, 6, .7), .35))
    return m.done(m.bsdf(c, ro, m.bump(m.noise(p, 30, 5, .6), .001), Metallic=.8))


def gourd(name='葫芦瓢'):
    m = M(name)
    p = m.obj()
    c = m.mix(m.step(m.noise(p, 12, 7, .7), .35, .7), lin(186, 142, 78), lin(136, 92, 48))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 40, 5, .7), .58, .7), .6), c, lin(92, 60, 34))
    return m.done(m.bsdf(c, .42, m.bump(m.noise(p, 60, 5), .001), **{'Specular_IOR_Level': .4}))


def haze(m, shader, far=95.0, color=(.80, .70, .56)):
    """远处的东西被雾气吃掉：按离镜头的距离往天边的颜色上靠"""
    d = m.n('ShaderNodeCameraData').outputs['View Distance']
    f = m.math('SUBTRACT', 1, m.math('EXPONENT', m.math('DIVIDE', d, -far)))
    e = m.n('ShaderNodeEmission', {'Color': (*color, 1), 'Strength': .62})
    e.name = '远雾'                                                            # 换时间时按名字改它的颜色
    e = e.outputs[0]
    ray = m.n('ShaderNodeLightPath').outputs['Is Camera Ray']
    return m.n('ShaderNodeMixShader', {0: m.math('MULTIPLY', f, ray), 1: shader, 2: e}).outputs[0]


def far_leaf(name, a, b):
    m = M(name)
    c = m.mix(m.math('FRACT', m.math('ADD', m.rand(), m.attr('tag'))), a, b)
    s = m.n('ShaderNodeMixShader', {0: .4, 1: m.bsdf(c, .6), 2: m.n('ShaderNodeBsdfTranslucent', {'Color': m.hsv(c, v=1.5)}).outputs[0]}).outputs[0]
    return m.done(haze(m, s))


def far_plain(name, color, rough=.9):
    m = M(name)
    p = m.pos()
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 1.5, 6), .4, .7), .4), color, tuple(x * .6 for x in color[:3]) + (1,))
    return m.done(haze(m, m.bsdf(c, rough)))


def field(name='院外的地'):
    """院外：收过秋的庄稼地，一垄垄的茬子；门口一条土路"""
    m = M(name)
    p = m.pos()
    s = m.sep(p)
    soil = m.mix(m.step(m.noise(p, .35, 7, .65), .35, .7), lin(166, 134, 92), lin(134, 106, 72))
    row = m.math('SINE', m.math('ADD', m.math('MULTIPLY', s[1], 10.5), m.math('MULTIPLY', m.noise(p, .4, 3), 5)))
    st = m.math('MULTIPLY', m.step(row, .1, .8), m.step(m.noise(p, 7, 6, .7), .4, .62))
    f = m.mix(st, soil, m.mix(m.noise(p, 1.3, 5), lin(178, 152, 88), lin(116, 122, 60)))
    grass = m.math('MULTIPLY', m.step(m.noise(p, .16, 6, .6), .5, .62), m.step(m.noise(p, 5, 6, .7), .35, .6))
    f = m.mix(m.math('MULTIPLY', grass, .8), f, lin(98, 108, 48))
    rd = m.math('ADD', m.math('ABSOLUTE', m.math('ADD', s[0], 11.2)), m.math('MULTIPLY', m.math('SUBTRACT', m.noise(p, .5, 5), .5), 2.2))
    road = m.math('MAXIMUM', m.step(rd, 2.6, 1.7), m.step(m.math('ADD', m.math('MAXIMUM', m.math('SUBTRACT', m.math('ABSOLUTE', s[0]), 8), m.math('SUBTRACT', m.math('ABSOLUTE', s[1]), 9.5)), m.math('MULTIPLY', m.noise(p, 1.2, 5), 1.5)), 2.6, 1.6))
    c = m.mix(road, f, m.mix(m.noise(p, 2, 6, .65), lin(196, 162, 114), lin(164, 130, 88)))
    return m.done(haze(m, m.bsdf(c, .95, m.bump(m.noise(p, 9, 8, .75), .03), **{'Specular_IOR_Level': .15})))


# ---------------------------------------------------------------- 第三阶段：车
def rubber(name='车胎'):
    m = M(name)
    p = m.obj()
    c = m.mix(m.step(m.noise(p, 9, 6, .7), .4, .7), lin(34, 32, 30), lin(74, 66, 56))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 22, 6, .7), .5, .66), .7), c, lin(150, 126, 94))
    return m.done(m.bsdf(c, .85, m.bump(m.noise(p, 90, 5, .7), .0012), **{'Specular_IOR_Level': .25}))


def chrome(name='旧镀铬', rust=.3):
    """镀铬起了锈点"""
    m = M(name)
    p = m.obj()
    k = m.step(m.noise(p, 42, 7, .75), .74 - .3 * rust, .80 - .3 * rust)
    c = m.mix(k, lin(196, 194, 188), lin(110, 66, 40))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 11, 5, .7), .45, .75), .35), c, lin(140, 122, 98))
    ro = m.math('ADD', .16, m.math('ADD', m.math('MULTIPLY', k, .6), m.math('MULTIPLY', m.noise(p, 15, 5, .7), .22)))
    b = m.bsdf(c, ro, m.bump(k, .0004))
    b.node.inputs['Metallic'].default_value = 1
    m.set(b.node.inputs['Metallic'], m.math('SUBTRACT', 1, m.math('MULTIPLY', k, .8)))
    return m.done(b)


def leather(name='旧黑皮', color=None):
    """磨旧的人造革：皱纹、裂口、磨白的棱"""
    m = M(name)
    p = m.obj()
    v = m.n('ShaderNodeTexVoronoi', {'Vector': m.vadd(p, m.map(m.n('ShaderNodeTexNoise', {'Vector': p, 'Scale': 14.0}).outputs[1], .02)), 'Scale': 120.0}, feature='DISTANCE_TO_EDGE').outputs[0]
    c = m.mix(m.step(m.noise(p, 7, 6, .7), .35, .7), color or lin(30, 27, 25), lin(66, 58, 50))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 18, 6, .7), .56, .7), .7), c, lin(138, 118, 92))
    h = m.math('ADD', m.math('MULTIPLY', m.step(v, 0, .06), .4), m.noise(p, 20, 6, .7))
    return m.done(m.bsdf(c, m.math('ADD', .38, m.math('MULTIPLY', m.noise(p, 9, 5), .35)), m.bump(h, .003), **{'Specular_IOR_Level': .4}))


def lamp_glass(name='车灯玻璃'):
    m = M(name)
    u = m.obj()
    rib = m.math('SINE', m.math('MULTIPLY', m.sep(u)[0], 420))
    return m.done(m.bsdf(lin(206, 204, 190), .08, m.bump(rib, .001, .6), **{'Specular_IOR_Level': .7, 'Coat_Weight': 1.0, 'Coat_Roughness': .03}))


def bsdf_simple(name, color, rough=.4, metal=0.0, **kw):
    """一种颜色、干干净净的小件"""
    m = M(name)
    return m.done(m.bsdf(color, rough, None, Metallic=metal, **kw))
