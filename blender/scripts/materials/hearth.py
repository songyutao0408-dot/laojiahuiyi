"""厨房里头的材质：洋灰墙、泥灶台、炭火、火苗、风箱旧木头、蜂窝煤、面粉袋。"""
from core.util import image
from materials.indoor import mul, picture
from materials.lib import M, P, lin

STOVE = (-6.75, 1.05)                    # 烟熏最重的地方（Blender 坐标 x, y）


def smoke(m, p, z, reach=1.9):
    """灶台上方一大片黑：越靠灶越黑，边上一丝丝散开"""
    s = m.sep(p)
    dx, dy = m.math('SUBTRACT', s[0], STOVE[0]), m.math('SUBTRACT', s[1], STOVE[1])
    d = m.math('SQRT', m.math('ADD', m.math('MULTIPLY', dx, dx), m.math('MULTIPLY', dy, dy)))
    d = m.math('ADD', d, m.math('MULTIPLY', m.math('SUBTRACT', m.noise(p, 2.6, 7, .66, .6), .5), 1.5))
    d = m.math('SUBTRACT', d, m.math('MULTIPLY', m.step(z, .9, 2.1), .55))
    return m.math('MULTIPLY', m.step(d, reach, .85), m.step(m.math('ADD', z, m.math('MULTIPLY', m.noise(p, 6, 5), .2)), .82, 1.02))


def cement_wall(name='厨房洋灰墙', floor=.05, ceiling=False):
    """洋灰墙：上头浅灰、墙根一米深灰，熏得发黄发黑；peel 是掉皮边上露的底灰"""
    m = M(name)
    p = m.pos()
    z = m.math('SUBTRACT', m.sep(p)[2], floor)
    a = m.hsv(m.tex(P + 'white_plaster_02_diff.jpg', p, 1.7), s=.35, v=1.25)
    a = m.mix(.75, a, lin(206, 194, 172), 'MULTIPLY')
    a = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 1.6, 7, .66, .4), .38, .68), .55), a, lin(128, 112, 92))
    b = m.hsv(m.tex(P + 'dirty_concrete_diff.jpg', p, 1.2), s=.5, v=.85)
    b = m.mix(.6, b, lin(150, 142, 128), 'MULTIPLY')
    line = m.math('ADD', z, m.math('MULTIPLY', m.math('SUBTRACT', m.noise(p, 7, 5, .6), .5), .035))
    c = a if ceiling else m.mix(m.step(line, 1.004, .996), a, b)
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 6, 7, .72), .52, .72), .4), c, lin(112, 96, 76))
    run = m.noise(m.map(p, (8, 8, .4)), 1.6, 6, .62)
    c = m.mix(mul(m, m.step(run, .52, .70), m.step(z, .9, 2.0), .5), c, lin(92, 72, 50))
    c = m.mix(m.math('MULTIPLY', m.step(m.math('ADD', z, m.math('MULTIPLY', m.noise(p, 5, 6, .7), .25)), .30, .10), .6), c, lin(96, 78, 58))
    under = m.hsv(m.tex(P + 'clay_plaster_diff.jpg', p, 1.0), s=.75, v=.95)
    c = m.mix(m.attr('peel'), c, under)
    v = m.n('ShaderNodeTexVoronoi', {'Vector': m.vadd(p, m.map(m.n('ShaderNodeTexNoise', {'Vector': p, 'Scale': 5.0}).outputs[1], .14)), 'Scale': 1.9}, feature='DISTANCE_TO_EDGE').outputs[0]
    crack = m.math('MULTIPLY', m.step(v, .007, .001), m.step(m.noise(p, 1.3, 3), .47, .56))
    c = m.mix(m.math('MULTIPLY', crack, .75), c, lin(58, 48, 38))
    k = smoke(m, p, z, 2.3 if ceiling else 1.9)
    c = m.mix(m.math('MULTIPLY', k, .97), c, m.mix(m.step(m.noise(p, 9, 7, .72), .35, .7), lin(17, 14, 12), lin(58, 45, 35)))
    if ceiling:
        c = m.mix(.45, c, lin(150, 116, 78), 'MULTIPLY')
    h = m.math('ADD', m.tex(P + 'white_plaster_rough_01_disp.jpg', p, 1.0, color=False), m.math('MULTIPLY', m.noise(p, 50, 6, .7), .5))
    h = m.math('SUBTRACT', h, m.math('MULTIPLY', crack, .7))
    return m.done(m.bsdf(c, .92, m.bump(h, .005), **{'Specular_IOR_Level': .2}))


def soot_brick(m, c, p):
    """掉皮露出的砖也熏过"""
    return m.mix(m.math('MULTIPLY', smoke(m, p, m.math('SUBTRACT', m.sep(p)[2], .05)), .85), c, lin(30, 24, 20))


def stove_mud(name='灶台泥'):
    """泥和水泥抹的灶台：灰黄、坑坑洼洼；soot 是灶口熏的黑，crack 是裂缝"""
    m = M(name)
    p = m.pos()
    c = m.hsv(m.tex(P + 'clay_plaster_diff.jpg', p, .8), s=.62, v=1.05)
    c = m.mix(m.step(m.noise(p, 3.2, 7, .66, .4), .42, .62), c, m.hsv(m.tex(P + 'dirty_concrete_diff.jpg', p, .9), s=.6, v=1.0))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(p, 9, 7, .72), .52, .72), .4), c, lin(86, 68, 50))
    c = m.mix(m.math('MULTIPLY', m.attr('crack'), .8), c, lin(40, 32, 25))
    s = m.math('MULTIPLY', m.attr('soot'), m.step(m.noise(p, 7, 7, .7), .05, .42))
    c = m.mix(m.math('MULTIPLY', s, .97), c, m.mix(m.noise(p, 30, 5, .7), lin(16, 13, 11), lin(46, 36, 28)))
    h = m.math('ADD', m.tex(P + 'clay_plaster_disp.jpg', p, .6, color=False), m.math('MULTIPLY', m.noise(p, 60, 6, .7), .6))
    return m.done(m.bsdf(c, .93, m.bump(h, .007), **{'Specular_IOR_Level': .2}))


def iron_wok(name='大铁锅'):
    m = M(name)
    q = m.obj()
    c = m.mix(m.noise(q, 14, 6, .7), lin(20, 18, 17), lin(48, 43, 39))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 9, 6, .7), .60, .72), .6), c, lin(92, 58, 38))
    b = m.bsdf(c, m.math('ADD', .26, m.math('MULTIPLY', m.noise(q, 18, 5, .65), .3)), m.bump(m.noise(q, 90, 5, .6), .0008), **{'Specular_IOR_Level': .6})
    b.node.inputs['Metallic'].default_value = .55
    return m.done(b)


def ember(name='炭火', power=3.0):
    m = M(name)
    q = m.jitter(m.obj(), 4)
    n = m.noise(q, 38, 6, .72)
    c = m.mix(m.step(n, .3, .7), lin(24, 20, 19), lin(150, 142, 134))
    b = m.bsdf(c, .95)
    e = m.step(m.noise(q, 16, 5, .7), .44, .66)
    m.set(b.node.inputs['Emission Color'], m.mix(e, lin(200, 24, 4), lin(255, 128, 30)))
    m.set(b.node.inputs['Emission Strength'], m.math('MULTIPLY', e, power))
    return m.done(b)


def flame(name='火苗', power=4.5):
    """一片火苗：中间亮黄、边上橙红、往上散没了"""
    m = M(name)
    s = m.sep(m.uv())
    u, v = m.math('ABSOLUTE', m.math('SUBTRACT', m.math('MULTIPLY', s[0], 2), 1)), s[1]
    n = m.math('MULTIPLY', m.math('SUBTRACT', m.noise(m.map(m.jitter(m.obj(), 9), (26, 26, 9)), 1.0, 4, .6), .5), .9)
    r = m.math('ADD', u, n)
    a = m.math('MULTIPLY', m.step(r, .92, .25), m.math('MULTIPLY', m.step(v, 1.0, .45), m.step(v, .0, .12)))
    hot = m.math('MULTIPLY', m.step(r, .62, .1), m.step(v, .85, .2))
    e = m.n('ShaderNodeEmission', {0: m.mix(hot, lin(255, 72, 8), lin(255, 190, 84)), 1: m.math('MULTIPLY', m.math('ADD', .35, hot), power)}).outputs[0]
    return m.done(m.n('ShaderNodeMixShader', {0: m.math('MULTIPLY', a, .72), 1: m.n('ShaderNodeBsdfTransparent').outputs[0], 2: e}).outputs[0])


def briquette(name='蜂窝煤'):
    m = M(name)
    q = m.jitter(m.obj(), 4)
    c = m.mix(m.noise(q, 60, 5, .7), lin(24, 23, 23), lin(56, 53, 50))
    c = m.mix(m.attr('hole'), c, lin(5, 5, 5))
    return m.done(m.bsdf(c, .85, m.bump(m.noise(q, 220, 5, .7), .0012), **{'Specular_IOR_Level': .35}))


def flour_bag(name='面粉袋', w=.40):
    """白编织袋，正面印红字"""
    m = M(name)
    q = m.obj()
    s = m.sep(q)
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 6, 6, .7), .4, .7), .45), lin(222, 214, 198), lin(168, 150, 122))
    k, a = picture(m, 'painted/flour.png', m.n('ShaderNodeCombineXYZ', {0: m.math('ADD', m.math('DIVIDE', s[0], w), .5), 1: m.math('DIVIDE', s[2], w * 1.45)}).outputs[0])
    front = m.step(m.sep(m.n('ShaderNodeTexCoord').outputs['Normal'])[1], -.15, -.5)
    c = m.mix(m.math('MULTIPLY', a, front), c, k)
    wv = m.math('MULTIPLY', m.math('SINE', m.math('MULTIPLY', s[0], 2100)), m.math('SINE', m.math('MULTIPLY', s[2], 2100)))
    return m.done(m.bsdf(c, .6, m.bump(m.math('ADD', m.noise(q, 16, 5, .65), m.math('MULTIPLY', wv, .09)), .004), **{'Specular_IOR_Level': .35}))


def ash(name='草木灰'):
    m = M(name)
    q = m.pos()
    c = m.mix(m.noise(q, 26, 6, .7), lin(96, 90, 84), lin(186, 180, 170))
    c = m.mix(m.step(m.noise(q, 70, 4, .7), .62, .7), c, lin(30, 27, 25))
    return m.done(m.bsdf(c, 1.0, m.bump(m.noise(q, 90, 6, .75), .003), **{'Specular_IOR_Level': .1}))
