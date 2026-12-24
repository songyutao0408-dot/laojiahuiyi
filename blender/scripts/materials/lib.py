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
        nd = self.n('ShaderNodeTexImage', {'Vector': v}, image=image(name, color))
        if box:
            nd.projection = 'BOX'
            nd.projection_blend = .25
        return nd.outputs[0]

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


def old_brick(name='旧红砖', ground=0.0, stain=True):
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
    h = m.math('ADD', m.math('MULTIPLY', m.tex(P + 'cracked_red_ground_disp.jpg', q, .35, color=False), .7),
               m.math('MULTIPLY', m.noise(q, 90, 6, .7), .5))
    return m.done(m.bsdf(c, .92, m.bump(h, .0035, .9), **{'Specular_IOR_Level': .25}))


def mortar(name='砖缝灰'):
    m = M(name)
    p = m.pos()
    c = m.hsv(m.tex(P + 'scuffed_cement_diff.jpg', p, .8), s=.55, v=1.75)
    c = m.mix(m.step(m.noise(p, 2.2, 5), .42, .68), c, lin(150, 132, 112))
    c = weather(m, c, p)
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


def bark(name='泡桐树皮'):
    m = M(name)
    p = m.pos()
    u = m.uv()
    s = (.95, 1.25, 1)
    g = m.grey(m.tex(P + 'bark_brown_01_diff.jpg', u, s, box=False))
    c = m.ramp(g, (.02, lin(52, 44, 38)), (.12, lin(112, 98, 84)), (.35, lin(158, 142, 122)), (.6, lin(182, 168, 148)))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 4, 6, .65), .5, .72), .4), c, lin(134, 132, 108))      # 地衣
    z = m.sep(p)[2]
    c = m.mix(m.math('MULTIPLY', m.step(z, .35, 0), .6), c, lin(140, 112, 80))                          # 根上的土
    h = m.math('ADD', m.tex(P + 'bark_brown_01_disp.jpg', u, s, box=False, color=False), m.math('MULTIPLY', m.noise(p, 90, 5, .7), .2))
    return m.done(m.bsdf(c, .9, m.bump(h, .008), **{'Specular_IOR_Level': .25}))


def leaf(name, a, b, dry=False):
    """a/b: 深浅两种颜色；UV：u 横向 0..1（.5 是主脉），v 从叶柄到叶尖"""
    m = M(name)
    uv = m.sep(m.uv())
    r = m.rand()
    x = m.math('ABSOLUTE', m.math('SUBTRACT', uv[0], .5))
    c = m.mix(r, a, b)
    p = m.jitter(m.obj(), 5)
    c = m.mix(m.step(m.noise(p, 9, 5, .6), .4, .7), c, m.hsv(c, v=.72))
    side = m.math('ABSOLUTE', m.math('SUBTRACT', m.math('FRACT', m.math('MULTIPLY', m.math('SUBTRACT', uv[1], m.math('MULTIPLY', x, .75)), 6.0)), .5))
    vein = m.math('MAXIMUM', m.step(x, .02, .006), m.math('MULTIPLY', m.step(side, .05, .015), .7))
    c = m.mix(m.math('MULTIPLY', vein, .6), c, m.hsv(c, h=.49, s=.75, v=1.7))
    spot = m.step(m.noise(p, 16, 4, .7), .66 if not dry else .5, .74)
    c = m.mix(m.math('MULTIPLY', spot, .8), c, lin(112, 82, 44))
    n = m.bump(m.math('ADD', m.math('MULTIPLY', vein, -.6), m.noise(p, 40, 3)), .004, .8)
    b1 = m.bsdf(c, .5 if not dry else .8, n, **{'Specular_IOR_Level': .35})
    tl = m.n('ShaderNodeBsdfTranslucent', {'Color': m.hsv(c, h=.485, s=1.15, v=1.9 if not dry else 1.1), 'Normal': n}).outputs[0]
    return m.done(m.n('ShaderNodeMixShader', {0: .42 if not dry else .2, 1: b1, 2: tl}).outputs[0])


def glazed_jar(name='粗陶水缸'):
    """'glaze' 属性：1 挂釉、0 露胎。"""
    m = M(name)
    p = m.pos()
    q = m.obj()
    gl = m.step(m.attr('glaze'), .42, .58)
    g = m.mix(m.step(m.noise(q, 7, 6, .65), .35, .7), lin(34, 20, 14), lin(84, 48, 28))
    g = m.mix(m.math('MULTIPLY', m.step(m.noise(m.map(q, (10, 10, 1.1)), 2.4, 5), .5, .7), .6), g, lin(128, 82, 44))
    g = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 55, 4), .62, .7), .5), g, lin(150, 112, 72))
    cl = m.hsv(m.tex(P + 'cracked_red_ground_diff.jpg', q, .5), s=.6, v=2.1)
    cl = m.mix(.65, cl, lin(172, 132, 92))
    c = m.mix(gl, cl, g)
    dust = m.math('MULTIPLY', m.step(m.noise(p, 4, 7, .7), .42, .72), .5)
    c = m.mix(dust, c, lin(158, 130, 96))
    c = m.mix(m.math('MULTIPLY', m.step(m.sep(p)[2], .16, .0), .7), c, lin(138, 110, 78))
    ro = m.math('ADD', m.mix(gl, (.92,) * 3 + (1,), (.2,) * 3 + (1,)), m.math('MULTIPLY', dust, .7))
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
