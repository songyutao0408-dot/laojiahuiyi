"""皮肤、眼睛、头发、布料。"""
from core.util import image
from materials.lib import M, lin


def skin(name, img, tan=(1, 1, 1), red=.25, old=0.0, dirt=0.0, sat=.72, val=1.0, wrinkle=0.0):
    """皮肤：贴图打底，次表面透光，加毛孔、细纹、晒斑"""
    m = M(name)
    q = m.obj()
    c = m.n('ShaderNodeTexImage', {'Vector': m.uv()}, image=image(img)).outputs[0]
    c = m.n('ShaderNodeHueSaturation', {'Color': c, 'Saturation': sat, 'Value': val, 'Hue': .507}).outputs[0]
    c = m.mix(1.0, c, (*tan, 1), 'MULTIPLY')
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 14, 5, .6), .45, .75), red), c, lin(190, 96, 74))
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 120, 4, .7), .5, .72), .14), c, lin(120, 70, 50))
    if old:
        c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 60, 3, .6), .66, .72), old * .5), c, lin(118, 76, 52))
    if dirt:
        c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 9, 6, .7), .45, .7), dirt), c, lin(128, 96, 68))
    c = m.mix(m.math('MULTIPLY', m.attr('头皮'), .86), c, lin(20, 16, 14))
    v = m.n('ShaderNodeTexVoronoi', {'Vector': q, 'Scale': 950.0}).outputs[0]
    fine = m.noise(m.map(q, (60, 60, 210)), 1.0, 5, .65)
    h = m.math('ADD', m.math('MULTIPLY', v, .5), m.math('ADD', m.math('MULTIPLY', fine, .5 + old), m.math('MULTIPLY', m.noise(q, 260, 4), .6)))
    if wrinkle:                                                           # 抬头纹、鱼尾纹、眼袋下、法令纹旁
        x, y, z = m.math('ABSOLUTE', m.attr('脸x')), m.attr('脸y'), m.attr('脸z')
        nz = lambda s, k: m.math('MULTIPLY', m.math('SUBTRACT', m.noise(q, s, 3), .5), k)
        ln = lambda t, sharp: m.math('POWER', m.math('SUBTRACT', 1, m.math('ABSOLUTE', m.math('SINE', t))), sharp)
        fore = m.math('MULTIPLY', ln(m.math('ADD', m.math('MULTIPLY', m.math('ADD', z, m.math('MULTIPLY', m.math('MULTIPLY', x, x), .06)), 8.2), nz(35, 3.0)), 3), m.math('MULTIPLY', m.math('MULTIPLY', m.step(z, 1.15, 1.45), m.step(z, 2.75, 2.35)), m.math('MULTIPLY', m.step(x, 1.9, 1.2), m.step(m.noise(q, 55, 2), .32, .55))))
        dx, dz = m.math('SUBTRACT', x, 1.38), m.math('ADD', z, .02)
        an, rr = m.math('ARCTAN2', dz, dx), m.math('SQRT', m.math('ADD', m.math('MULTIPLY', dx, dx), m.math('MULTIPLY', dz, dz)))
        crow = m.math('MULTIPLY', ln(m.math('ADD', m.math('MULTIPLY', an, 4.0), nz(60, 1.2)), 3), m.math('MULTIPLY', m.math('MULTIPLY', m.step(rr, .22, .42), m.step(rr, .85, .45)), m.math('MULTIPLY', m.step(dx, -.02, .12), m.step(y, 2.6, 2.0))))
        w = m.math('MULTIPLY', m.math('MAXIMUM', fore, crow), wrinkle)
        h = m.math('SUBTRACT', h, m.math('MULTIPLY', w, 1.7))
        c = m.mix(m.math('MULTIPLY', w, .16), c, lin(120, 66, 46))
    r = m.math('ADD', .40, m.math('MULTIPLY', m.noise(q, 30, 5), .16))
    return m.done(m.bsdf(c, r, m.bump(h, .0006), **{'Subsurface_Weight': .22, 'Subsurface_Radius': (.011, .0045, .002), 'Subsurface_Scale': 1.0, 'Specular_IOR_Level': .42}))


def eye(name='眼珠', R=.0125):
    """眼珠：-y 是前面。深棕虹膜、黑瞳孔，白眼球发一点黄、有血丝"""
    m = M(name)
    s = m.sep(m.obj())
    r = m.math('DIVIDE', m.math('SQRT', m.math('ADD', m.math('MULTIPLY', s[0], s[0]), m.math('MULTIPLY', s[2], s[2]))), R)
    front = m.step(s[1], 0, -.002)
    r = m.math('ADD', r, m.math('MULTIPLY', m.math('SUBTRACT', 1, front), 9))
    c = m.mix(m.math('MULTIPLY', m.step(r, .55, 1.0), .5), lin(226, 218, 206), lin(206, 150, 128))
    ir = m.mix(m.noise(m.map(m.obj(), (900, 60, 900)), 1, 3), lin(34, 17, 9), lin(78, 42, 20))
    c = m.mix(m.step(r, .50, .455), c, ir)
    c = m.mix(m.math('MULTIPLY', m.step(r, .40, .47), m.step(r, .52, .48)), c, lin(16, 10, 8))
    c = m.mix(m.step(r, .20, .17), c, lin(4, 3, 3))
    return m.done(m.bsdf(c, .25, None, **{'Coat_Weight': .55, 'Coat_Roughness': .02, 'Specular_IOR_Level': .15}))


def hair(name, color=(.012, .009, .008), rough=.32, grey=0.0):
    m = M(name)
    c = (*color, 1)
    if grey:
        c = m.mix(m.step(m.n('ShaderNodeHairInfo').outputs['Random'], 1 - grey, 1 - grey + .02), c, (.32, .30, .28, 1))
    b = m.n('ShaderNodeBsdfHairPrincipled', {'Color': c, 'Roughness': rough, 'Radial Roughness': .45, 'Random Roughness': .3, 'Coat': .1}, parametrization='COLOR').outputs[0]
    return m.done(b)


def fabric(name, color, pattern=None, sheen=.25, rough=.85, weave=1500.0, thick=.003, knit=False, worn=.2, crease=.0):
    """布：uv 就是布面上的米数。pattern(m, u, v, c) 返回花色；crease：穿皱了的细褶子有多深（米）"""
    m = M(name)
    s = m.sep(m.uv())
    c = color
    if pattern:
        c = pattern(m, s[0], s[1], c)
    q = m.obj()
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 9, 6, .7), .42, .72), worn), c, m.mix(.5, c, lin(120, 100, 78)))
    if knit:
        w = m.math('MULTIPLY', m.math('ABSOLUTE', m.math('SINE', m.math('MULTIPLY', s[0], 700))), m.math('ADD', .6, m.math('MULTIPLY', m.math('SINE', m.math('ADD', m.math('MULTIPLY', s[1], 1300), m.math('MULTIPLY', m.math('ABSOLUTE', m.math('SINE', m.math('MULTIPLY', s[0], 700))), 1.4))), .4)))
    else:
        w = m.math('MULTIPLY', m.math('SINE', m.math('MULTIPLY', s[0], weave * 2)), m.math('SINE', m.math('MULTIPLY', s[1], weave * 2)))
    h = m.math('ADD', m.math('MULTIPLY', w, .35 if knit else .10), m.math('MULTIPLY', m.noise(q, 45, 5, .65), .5))
    n = None
    if crease:
        p = m.n('ShaderNodeCombineXYZ', {'X': m.math('MULTIPLY', s[0], 9), 'Y': m.math('MULTIPLY', s[1], 20)}).outputs[0]
        a = m.math('SUBTRACT', 1, m.math('MULTIPLY', m.math('ABSOLUTE', m.math('SUBTRACT', m.noise(p, 1.0, 2, .45, 1.1), .5)), 5))
        b = m.noise(p, .55, 3, .5, .8)
        f = m.math('ADD', m.math('MULTIPLY', m.math('POWER', m.math('MAXIMUM', a, 0), 1.6), m.step(m.noise(q, 6, 2), .42, .68)), m.math('MULTIPLY', b, 1.6))
        n = m.bump(f, crease)
        c = m.mix(m.math('MULTIPLY', m.math('SUBTRACT', 1, m.math('MAXIMUM', a, 0)), .10), c, m.mix(.5, c, lin(60, 52, 48)))
    return m.done(m.bsdf(c, rough, m.bump(h, thick, 1.0, n), **{'Sheen_Weight': sheen, 'Specular_IOR_Level': .25}))


def plain(name, color, rough=.6, dust=0.0):
    m = M(name)
    q = m.obj()
    c = color
    if dust:
        c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 22, 6, .7), .38, .66), dust), c, lin(168, 138, 98))
    return m.done(m.bsdf(c, rough, m.bump(m.noise(q, 160, 5), .0006)))
