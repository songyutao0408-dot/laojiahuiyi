"""屋里用的材质。"""
from materials.lib import M, P, image, lin


def mul(m, *a):
    r = a[0]
    for b in a[1:]:
        r = m.math('MULTIPLY', r, b)
    return r


def picture(m, name, vec, box=False, clip=True):
    nd = m.n('ShaderNodeTexImage', {'Vector': vec}, image=image(name), extension='CLIP' if clip else 'REPEAT')
    return nd.outputs[0], nd.outputs[1]


def old_wash(name='屋里旧大白', floor=.45, soot=0.0):
    """刷了很多年的大白：发黄发灰，顶上漏雨的水印，人常蹭的地方发黑，一块块起皮露出泥底。soot 是做蜡烛熏的黑"""
    m = M(name)
    p = m.pos()
    z = m.math('SUBTRACT', m.sep(p)[2], floor)
    c = m.hsv(m.tex(P + 'white_plaster_02_diff.jpg', p, 2.0), s=.45, v=1.75)
    c = m.mix(.75, c, lin(244, 236, 216), 'MULTIPLY')
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, .9, 6, .62, .4), .36, .68), .34), c, lin(178, 154, 116))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 5, 7, .7), .5, .72), .30), c, lin(150, 130, 102))
    run = m.noise(m.map(p, (7, 7, .35)), 1.6, 6, .62)                                         # 从房顶淌下来的水印
    c = m.mix(mul(m, m.step(run, .52, .70), m.step(z, 1.3, 2.9), .55), c, lin(142, 108, 68))
    rub = mul(m, m.step(z, .5, .8), m.step(z, 1.6, 1.15), m.step(m.noise(p, 2.2, 6, .65), .40, .66))      # 蹭脏的
    c = m.mix(m.math('MULTIPLY', rub, .48), c, lin(112, 96, 78))
    f = m.math('ADD', m.noise(p, 2.1, 7, .62, .3), m.math('MULTIPLY', m.step(z, 1.2, .5), .055))
    peel = m.step(f, .715, .725)
    under = m.hsv(m.tex(P + 'clay_plaster_diff.jpg', p, 1.1), s=.7, v=1.0)
    c = m.mix(peel, c, under)
    c = m.mix(m.math('MULTIPLY', m.math('SUBTRACT', m.step(f, .69, .717), peel), .35), c, lin(120, 100, 76))
    v = m.n('ShaderNodeTexVoronoi', {'Vector': m.vadd(p, m.map(m.n('ShaderNodeTexNoise', {'Vector': p, 'Scale': 5.0}).outputs[1], .14)), 'Scale': 1.5}, feature='DISTANCE_TO_EDGE').outputs[0]
    crack = m.math('MULTIPLY', m.step(v, .006, .001), m.step(m.noise(p, 1.1, 3), .5, .58))
    c = m.mix(m.math('MULTIPLY', crack, .7), c, lin(84, 68, 52))
    if soot:
        k = m.math('ADD', m.step(z, .35, 2.0), m.math('MULTIPLY', m.math('SUBTRACT', m.noise(p, 1.6, 7, .66, .5), .5), 1.1))
        k = m.math('MULTIPLY', m.step(k, .08, .95), soot)
        c = m.mix(k, c, m.mix(m.noise(p, 9, 6, .7), lin(26, 22, 19), lin(62, 50, 40)))
        c = m.mix(mul(m, m.step(m.noise(m.map(p, (16, 16, .7)), 1.5, 5), .55, .7), k, .5), c, lin(18, 14, 11))
    h = m.math('ADD', m.math('MULTIPLY', m.tex(P + 'white_plaster_rough_01_disp.jpg', p, 1.2, color=False), .8), m.math('MULTIPLY', m.noise(p, 45, 6, .7), .4))
    h = m.math('SUBTRACT', h, m.math('ADD', m.math('MULTIPLY', peel, .7), m.math('MULTIPLY', crack, .6)))
    return m.done(m.bsdf(c, .92, m.bump(h, .004), **{'Specular_IOR_Level': .2}))


def dado(name='水泥墙裙', floor=.45):
    m = M(name)
    p = m.pos()
    z = m.math('SUBTRACT', m.sep(p)[2], floor)
    c = m.hsv(m.tex(P + 'dirty_concrete_diff.jpg', p, 1.3), s=.55, v=1.05)
    c = m.mix(.6, c, lin(188, 180, 164), 'MULTIPLY')
    c = m.mix(m.math('MULTIPLY', m.step(m.math('ADD', z, m.math('MULTIPLY', m.noise(p, 4, 6, .7), .3)), .32, .10), .65), c, lin(108, 92, 72))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 7, 6, .7), .55, .72), .5), c, lin(200, 188, 164))
    return m.done(m.bsdf(c, .82, m.bump(m.math('ADD', m.tex(P + 'dirty_concrete_disp.jpg', p, 1.0, color=False), m.noise(p, 60, 6, .7)), .003)))


def reed_mat(name='炕席'):
    m = M(name)
    p = m.pos()
    c = m.tex('painted/mat.png', p, .72, box=True)
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 1.6, 6, .65), .38, .7), .45), c, lin(120, 84, 44))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 2.4, 5, .6), .5, .75), .4), c, lin(222, 192, 134))
    return m.done(m.bsdf(m.hsv(c, v=1.25), .46, m.bump(m.tex('painted/mat_h.png', p, .72, color=False), .0022), **{'Specular_IOR_Level': .4}))


def satin(name, base, a, b):
    """缎子被面：底色 + 亮色织花；'tag' 是翻出来的白布里子"""
    m = M(name)
    p = m.jitter(m.obj(), 3)
    g = m.grey(m.tex('painted/satin.png', p, .62))
    c = m.ramp(g, (0, base), (.10, base), (.13, b), (.24, b), (.42, a), (.95, tuple(min(1, x * 1.35 + .03) for x in a[:3]) + (1,)))
    warp = m.noise(m.map(m.obj(), (900, 900, 60)), 1.0, 1)
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 3, 5, .6), .45, .75), .25), c, tuple(x * .5 for x in base[:3]) + (1,))
    t = m.step(m.attr('tag'), .45, .55)
    lining = m.mix(m.noise(p, 7, 5), lin(206, 192, 166), lin(228, 218, 196))
    c = m.mix(t, c, lining)
    ro = m.math('ADD', .30, m.math('MULTIPLY', t, .6))
    h = m.math('ADD', m.math('MULTIPLY', g, .3), m.math('MULTIPLY', m.noise(m.obj(), 24, 5, .6), .9))
    return m.done(m.bsdf(c, ro, m.bump(m.math('ADD', h, m.math('MULTIPLY', warp, .05)), .004), **{'Sheen_Weight': .35, 'Specular_IOR_Level': .55, 'Anisotropic': .5}))


def cotton(name, color, decal=None, scale=.3):
    """棉布，可以带一个绣花（物体坐标的 yz 平面）"""
    m = M(name)
    p = m.obj()
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 6, 6, .7), .42, .72), .35), color, tuple(x * .55 for x in color[:3]) + (1,))
    if decal:
        s = m.sep(p)
        v = m.n('ShaderNodeCombineXYZ', {0: m.math('ADD', m.math('DIVIDE', s[1], scale), .5), 1: m.math('ADD', m.math('DIVIDE', s[0], -scale), .5)}).outputs[0]
        k, a = picture(m, decal, v)
        up = m.step(m.sep(m.n('ShaderNodeTexCoord').outputs['Normal'])[2], .3, .6)
        c = m.mix(m.math('MULTIPLY', a, up), c, k)
    w = m.math('MULTIPLY', m.math('SINE', m.math('MULTIPLY', m.sep(p)[0], 5200)), m.math('SINE', m.math('MULTIPLY', m.sep(p)[1], 5200)))
    return m.done(m.bsdf(c, .92, m.bump(m.math('ADD', m.noise(p, 26, 5, .65), m.math('MULTIPLY', w, .04)), .004), **{'Sheen_Weight': .3}))


def gauze(name='蚊帐纱', thin=.62):
    """棉纱：看得透，叠起来就发白"""
    m = M(name)
    p = m.pos()
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 1.4, 6, .65), .45, .7), .4), lin(236, 230, 214), lin(204, 186, 152))
    b = m.n('ShaderNodeMixShader', {0: .5, 1: m.n('ShaderNodeBsdfDiffuse', {0: c}).outputs[0], 2: m.n('ShaderNodeBsdfTranslucent', {0: c}).outputs[0]}).outputs[0]
    ly = m.n('ShaderNodeLayerWeight', {'Blend': .35}).outputs[1]
    t = m.math('MULTIPLY', m.math('SUBTRACT', 1, m.math('MULTIPLY', ly, .75)), thin)
    return m.done(m.n('ShaderNodeMixShader', {0: t, 1: b, 2: m.n('ShaderNodeBsdfTransparent').outputs[0]}).outputs[0])


def curtain(name='门帘布'):
    m = M(name)
    u = m.uv()
    c, _ = picture(m, 'painted/floral.png', m.map(u, (1 / .62, 1 / .62, 1)), clip=False)
    p = m.pos()
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 3, 6, .65), .45, .72), .35), c, lin(176, 154, 118))
    b = m.n('ShaderNodeMixShader', {0: .35, 1: m.bsdf(c, .9, m.bump(m.noise(p, 40, 4), .002), **{'Sheen_Weight': .2}), 2: m.n('ShaderNodeBsdfTranslucent', {0: c}).outputs[0]}).outputs[0]
    return m.done(b)


def enamel(name, color=None, img=None, axis='uv', chip=.5, rough=.10):
    """洋瓷：亮，磕掉的地方露黑铁、起锈"""
    m = M(name)
    q = m.obj()
    if img and axis == 'uv':
        c, _ = picture(m, img, m.uv(), clip=False)
    elif img:
        s = m.sep(q)
        c, _ = picture(m, img, m.n('ShaderNodeCombineXYZ', {0: m.math('ADD', m.math('DIVIDE', s[0], axis), .5), 1: m.math('ADD', m.math('DIVIDE', s[1], axis), .5)}).outputs[0])
    else:
        c = color
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 16, 6, .7), .5, .75), .25), c, lin(160, 140, 110))
    n = m.noise(m.jitter(q), 13, 4, .6)
    k = m.step(n, .75 - .05 * chip, .757 - .05 * chip)
    c = m.mix(m.math('MULTIPLY', m.step(n, .70 - .05 * chip, .75 - .05 * chip), .5), c, lin(150, 92, 54))
    c = m.mix(k, c, m.mix(m.noise(q, 90, 3), lin(26, 20, 18), lin(96, 52, 30)))
    return m.done(m.bsdf(c, m.math('ADD', rough, m.math('MULTIPLY', k, .6)), m.bump(m.math('SUBTRACT', 1, k), .0006), **{'Specular_IOR_Level': .6, 'Coat_Weight': .3, 'Coat_Roughness': .06}))


def printed(name, color, img, u0, u1, v0, v1, rough=.3, metal=0.0):
    """圆筒上印一朵花：u 绕一圈 0..1，v 是高度（UV 的第二个数）"""
    m = M(name)
    s = m.sep(m.uv())
    q = m.obj()
    v = m.n('ShaderNodeCombineXYZ', {0: m.math('DIVIDE', m.math('SUBTRACT', s[0], u0), u1 - u0), 1: m.math('DIVIDE', m.math('SUBTRACT', s[1], v0), v1 - v0)}).outputs[0]
    k, a = picture(m, img, v)
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 9, 5), .4, .7), .3), color, tuple(x * .55 for x in color[:3]) + (1,))
    c = m.mix(a, c, k)
    r = m.step(m.noise(m.jitter(q), 24, 6, .72), .69, .70)
    c = m.mix(r, c, m.mix(m.noise(q, 80, 3), lin(150, 146, 138), lin(110, 66, 40)))
    return m.done(m.bsdf(c, m.math('ADD', rough, m.math('MULTIPLY', m.noise(q, 14, 5), .2)), m.bump(m.math('SUBTRACT', 1, r), .0003), **{'Specular_IOR_Level': .55, 'Metallic': metal}))


def dial(name='座钟表盘', wood=None):
    m = M(name)
    s = m.sep(m.obj())
    v = m.n('ShaderNodeCombineXYZ', {0: m.math('ADD', m.math('DIVIDE', s[0], .148), .5), 1: m.math('ADD', m.math('DIVIDE', s[2], .148), .5)}).outputs[0]
    k, a = picture(m, 'painted/dial.png', v)
    w = m.mix(m.noise(m.map(m.obj(), (90, 1, 7)), 1.0, 6, .6), lin(168, 88, 40), lin(202, 124, 62))
    return m.done(m.bsdf(m.mix(a, w, k), .35, None, **{'Specular_IOR_Level': .5}))


def screen(name='电视屏幕'):
    m = M(name)
    p = m.obj()
    c = m.mix(m.step(m.noise(p, 6, 3), .3, .7), lin(66, 78, 74), lin(88, 100, 94))
    return m.done(m.bsdf(c, m.math('ADD', .06, m.math('MULTIPLY', m.step(m.noise(p, 9, 6, .7), .5, .75), .22)), None, **{'Specular_IOR_Level': .6, 'Coat_Weight': 1.0, 'Coat_Roughness': .04}))


def glass_cover(name='表蒙子', keep=.9):
    m = M(name)
    g = m.n('ShaderNodeBsdfGlossy', {0: (1, 1, 1, 1), 'Roughness': .03}).outputs[0]
    f = m.n('ShaderNodeFresnel', {0: 1.45}).outputs[0]
    return m.done(m.n('ShaderNodeMixShader', {0: f, 1: m.n('ShaderNodeBsdfTransparent').outputs[0], 2: g}).outputs[0])


def sewing_black(name='缝纫机黑漆'):
    m = M(name)
    u = m.sep(m.uv())
    v = m.n('ShaderNodeCombineXYZ', {0: m.math('DIVIDE', u[1], .19), 1: m.math('DIVIDE', m.math('SUBTRACT', m.math('FRACT', m.math('MULTIPLY', u[0], 1.0)), 0), .055)}).outputs[0]
    k, a = picture(m, 'painted/gold.png', v, clip=False)
    q = m.obj()
    c = m.mix(m.math('MULTIPLY', a, m.step(m.noise(q, 30, 4), .28, .45)), lin(16, 15, 15), k)
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 12, 6, .7), .55, .75), .3), c, lin(120, 104, 84))
    return m.done(m.bsdf(c, .2, None, **{'Specular_IOR_Level': .6, 'Coat_Weight': .5, 'Coat_Roughness': .08}))


def worn_top(name='斑驳桌面'):
    """圆桌面：漆磨掉一块块，碗底烫的白圈，刀划的道"""
    m = M(name)
    p = m.obj()
    g = m.grey(m.tex(P + 'rough_wood_diff.jpg', p, (.42, .9, .5), box=False))
    base = m.ramp(g, (.03, lin(74, 44, 24)), (.18, lin(118, 76, 42)), (.45, lin(154, 108, 64)))
    n = m.math('ADD', m.noise(p, 5.5, 8, .68, .4), m.math('MULTIPLY', g, .15))
    w = m.step(n, .56, .60)
    c = m.mix(w, base, m.mix(m.noise(p, 11, 6, .7), lin(176, 146, 104), lin(134, 104, 72)))
    s = m.sep(p)
    for x, y, r in ((.13, .09, .062), (-.16, .02, .07), (-.02, -.19, .058), (.2, -.11, .05), (-.08, .22, .066)):
        d = m.math('SQRT', m.math('ADD', m.math('POWER', m.math('SUBTRACT', s[0], x), 2), m.math('POWER', m.math('SUBTRACT', s[1], y), 2)))
        ring = m.math('MULTIPLY', m.step(m.math('ABSOLUTE', m.math('SUBTRACT', d, r)), .0045, .0015), m.step(m.noise(p, 14, 4), .35, .55))
        c = m.mix(m.math('MULTIPLY', ring, .7), c, lin(206, 190, 160))
    sc = m.step(m.noise(m.map(p, (3, 190, 1), rot=(0, 0, .5)), 1.0, 3), .69, .71)
    c = m.mix(m.math('MULTIPLY', sc, .6), c, lin(58, 38, 24))
    return m.done(m.bsdf(c, m.math('ADD', .30, m.math('MULTIPLY', w, .45)), m.bump(m.math('SUBTRACT', m.noise(p, 40, 5), m.math('ADD', w, sc)), .0008), **{'Specular_IOR_Level': .45}))


def bulb_glass(name='灯泡玻璃', on=0.0):
    m = M(name)
    g = m.n('ShaderNodeBsdfGlossy', {0: (1, 1, 1, 1), 'Roughness': .02}).outputs[0]
    f = m.math('ADD', m.n('ShaderNodeFresnel', {0: 1.5}).outputs[0], .05)
    s = m.n('ShaderNodeMixShader', {0: f, 1: m.n('ShaderNodeBsdfTransparent', {0: lin(250, 246, 232)}).outputs[0], 2: g}).outputs[0]
    return m.done(s)


# ---------------------------------------------------------------- 里屋
def green_lacquer(name='豆绿漆', decal=None, box=(0, 0, 1, 1)):
    """豆绿色的亮漆：磕掉的地方先露白底子，再露铁锈。decal 画在物体坐标 xz 平面的 box (x0, z0, 宽, 高) 里"""
    m = M(name)
    p = m.pos()
    q = m.obj()
    c = m.mix(m.step(m.noise(p, 1.6, 6, .6), .35, .7), lin(150, 186, 154), lin(128, 166, 136))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 6, 6, .7), .5, .75), .35), c, lin(160, 158, 118))
    if decal:
        s = m.sep(q)
        k, a = picture(m, decal, m.n('ShaderNodeCombineXYZ', {0: m.math('DIVIDE', m.math('SUBTRACT', s[0], box[0]), box[2]), 1: m.math('DIVIDE', m.math('SUBTRACT', s[2], box[1]), box[3])}).outputs[0])
        front = m.step(m.sep(m.n('ShaderNodeTexCoord').outputs['Normal'])[1], -.5, -.8)
        c = m.mix(m.math('MULTIPLY', a, front), c, k)
    n = m.noise(m.jitter(q, 7), 9, 7, .72)
    w, r = m.step(n, .660, .668), m.step(n, .690, .700)
    c = m.mix(w, c, lin(220, 214, 198))
    c = m.mix(r, c, m.mix(m.noise(q, 70, 4), lin(92, 50, 28), lin(146, 88, 48)))
    ro = m.math('ADD', .15, m.math('ADD', m.math('MULTIPLY', w, .5), m.math('MULTIPLY', m.noise(p, 5, 6, .7), .14)))
    return m.done(m.bsdf(c, ro, m.bump(m.math('SUBTRACT', m.math('MULTIPLY', m.noise(p, 14, 4), .5), w), .0010), **{'Specular_IOR_Level': .55, 'Coat_Weight': .4, 'Coat_Roughness': .08}))


def waxed_brass(name='蜡糊的铜皮'):
    """做蜡烛的铁皮槽子：黄铜色，糊满一道道淌下来的蜡"""
    m = M(name)
    q = m.obj()
    s = m.sep(q)
    base = m.mix(m.step(m.noise(q, 5, 7, .7), .35, .7), lin(148, 108, 40), lin(88, 62, 26))
    base = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 13, 6, .7), .55, .7), .7), base, lin(46, 38, 24))
    v = m.n('ShaderNodeCombineXYZ', {0: m.math('MULTIPLY', s[0], 34), 1: m.math('MULTIPLY', s[1], 34), 2: m.math('MULTIPLY', s[2], 2.2)}).outputs[0]
    n = m.math('ADD', m.noise(v, 1.0, 5, .6, .4), m.math('MULTIPLY', m.step(s[2], .0, .46), .16))
    w = m.step(n, .56, .62)
    c = m.mix(w, base, m.mix(m.noise(q, 11, 5, .6), lin(214, 182, 96), lin(232, 216, 164)))
    b = m.bsdf(c, m.math('ADD', .30, m.math('MULTIPLY', m.noise(q, 20, 5), .25)), m.bump(m.math('ADD', w, m.math('MULTIPLY', m.noise(q, 40, 5), .3)), .0022), **{'Specular_IOR_Level': .5})
    m.set(b.node.inputs['Metallic'], m.math('MULTIPLY', m.math('SUBTRACT', 1, w), .55))
    return m.done(b)


def wax(name, color, glow=.5):
    m = M(name)
    q = m.obj()
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 14, 6, .7), .45, .75), .4), color, tuple(x * .6 for x in color[:3]) + (1,))
    return m.done(m.bsdf(c, .38, m.bump(m.noise(q, 60, 4), .001), **{'Subsurface_Weight': glow, 'Subsurface_Radius': (.014, .009, .004), 'Specular_IOR_Level': .45}))


def calendar(name, img):
    """挂历：铜版纸，发黄、有点反光"""
    m = M(name)
    c, _ = picture(m, img, m.uv())
    p = m.pos()
    c = m.mix(.30, c, lin(226, 196, 140), 'MULTIPLY')
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 5, 6, .7), .5, .75), .22), c, lin(176, 146, 96))
    return m.done(m.bsdf(c, .42, m.bump(m.noise(p, 7, 3), .003), **{'Specular_IOR_Level': .4}))


def sheet_glass(name='推拉玻璃'):
    m = M(name)
    d = m.math('MULTIPLY', m.step(m.noise(m.pos(), 6, 6, .7), .45, .75), .14)
    g = m.n('ShaderNodeBsdfGlossy', {0: (1, 1, 1, 1), 'Roughness': .03}).outputs[0]
    s = m.n('ShaderNodeMixShader', {0: m.n('ShaderNodeFresnel', {0: 1.5}).outputs[0], 1: m.n('ShaderNodeBsdfTransparent', {0: lin(232, 244, 236)}).outputs[0], 2: g}).outputs[0]
    return m.done(m.n('ShaderNodeMixShader', {0: d, 1: s, 2: m.n('ShaderNodeBsdfDiffuse', {0: lin(176, 160, 132)}).outputs[0]}).outputs[0])


# ---------------------------------------------------------------- 东北屋
def lime_vat(name='石灰大缸', floor=.45):
    """石灰抹的大缸：灰白、粗糙，淌着水渍，缸底一圈泥"""
    m = M(name)
    p = m.pos()
    z = m.math('SUBTRACT', m.sep(p)[2], floor)
    c = m.hsv(m.tex(P + 'white_plaster_rough_01_diff.jpg', p, .9), s=.4, v=1.9)
    c = m.mix(.6, c, lin(240, 234, 218), 'MULTIPLY')
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 3.4, 7, .66, .4), .42, .66), .32), c, lin(168, 156, 134))
    run = m.noise(m.map(p, (11, 11, .7)), 1.4, 6, .62)
    c = m.mix(m.math('MULTIPLY', m.step(run, .54, .68), .42), c, lin(118, 100, 76))
    c = m.mix(m.math('MULTIPLY', m.step(m.math('ADD', z, m.math('MULTIPLY', m.noise(p, 6, 6, .7), .22)), .27, .10), .8), c, lin(112, 88, 62))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 9, 7, .72), .62, .66), .7), c, lin(168, 158, 140))
    h = m.math('ADD', m.tex(P + 'white_plaster_rough_01_disp.jpg', p, .7, color=False), m.math('MULTIPLY', m.noise(p, 55, 6, .7), .5))
    return m.done(m.bsdf(c, .93, m.bump(h, .006), **{'Specular_IOR_Level': .2}))


def grain(name, a, b, rough=.5, size=0.0, vein=0.0):
    """粮食粒：每粒颜色不一样。size > 0 时是细粒（芝麻、油菜籽），用凹凸做出一粒一粒"""
    m = M(name)
    q = m.obj()
    if size:
        v = m.n('ShaderNodeTexVoronoi', {'Vector': q, 'Scale': 1 / size})
        w = m.n('ShaderNodeTexVoronoi', {'Vector': q, 'Scale': 1 / size}, feature='DISTANCE_TO_EDGE').outputs[0]
        c = m.mix(m.sep(v.outputs[1])[0], a, b)
        c = m.mix(m.step(w, .16, .0), c, tuple(x * .22 for x in a[:3]) + (1,))
        return m.done(m.bsdf(c, rough, m.bump(m.step(w, .0, .45), size * .9), **{'Specular_IOR_Level': .4}))
    c = m.mix(m.attr('tag'), a, b)
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 160, 3), .5, .7), .25), c, tuple(x * .5 for x in a[:3]) + (1,))
    return m.done(m.bsdf(c, rough, None, **{'Specular_IOR_Level': .45, 'Subsurface_Weight': .08, 'Subsurface_Radius': (.004, .002, .001)}))


def homespun(name='老粗布床单'):
    """自家织的老粗布：白底，红、蓝、绿的条子格子"""
    m = M(name)
    s = m.sep(m.obj())

    def bands(x, period, spec):
        f = m.math('FRACT', m.math('DIVIDE', m.math('ADD', x, 10.0), period))
        return [(m.math('MULTIPLY', m.step(f, a, a + .012), m.step(f, b + .012, b)), k) for a, b, k in spec]
    c = lin(222, 210, 184)
    red, blue, green = lin(164, 48, 44), lin(56, 74, 128), lin(74, 116, 82)
    for x, per in ((s[0], .21), (s[1], .21)):
        for k, col in bands(x, per, ((.05, .24, red), (.29, .33, blue), (.52, .66, blue), (.70, .73, red), (.84, .92, green))):
            c = m.mix(m.math('MULTIPLY', k, .55), c, col)
    q = m.obj()
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 4, 6, .7), .42, .72), .35), c, lin(142, 122, 96))
    w = m.math('MULTIPLY', m.math('SINE', m.math('MULTIPLY', s[0], 3600)), m.math('SINE', m.math('MULTIPLY', s[1], 3600)))
    return m.done(m.bsdf(c, .95, m.bump(m.math('ADD', m.noise(q, 22, 5, .65), m.math('MULTIPLY', w, .07)), .004), **{'Sheen_Weight': .3}))


def cobweb(name='蛛网'):
    """挂着灰的蛛丝"""
    m = M(name)
    b = m.bsdf(lin(176, 166, 148), .9)
    return m.done(m.n('ShaderNodeMixShader', {0: .72, 1: m.n('ShaderNodeBsdfTransparent').outputs[0], 2: b}).outputs[0])


def gecko(name='壁虎皮'):
    m = M(name)
    q = m.obj()
    c = m.mix(m.step(m.noise(q, 70, 5, .65), .40, .62), lin(128, 110, 90), lin(168, 150, 126))
    band = m.math('SINE', m.math('ADD', m.math('MULTIPLY', m.sep(q)[0], 380), m.math('MULTIPLY', m.noise(q, 60, 3), 5)))
    c = m.mix(m.math('MULTIPLY', m.step(band, .25, .8), .6), c, lin(76, 62, 50))
    v = m.n('ShaderNodeTexVoronoi', {'Vector': q, 'Scale': 900.0}).outputs[0]
    return m.done(m.bsdf(c, .55, m.bump(v, .0004), **{'Specular_IOR_Level': .35, 'Subsurface_Weight': .15, 'Subsurface_Radius': (.004, .002, .001)}))


def fluff(name='棉花'):
    m = M(name)
    q = m.obj()
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 30, 5, .7), .5, .8), .3), lin(244, 240, 230), lin(206, 194, 168))
    return m.done(m.bsdf(c, 1.0, m.bump(m.noise(m.map(q, (1, 1, 1)), 130, 6, .75, 1.5), .004), **{'Sheen_Weight': .8, 'Subsurface_Weight': .4, 'Subsurface_Radius': (.02, .018, .015), 'Specular_IOR_Level': .1}))
