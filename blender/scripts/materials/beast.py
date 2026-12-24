"""动物的皮毛、羽毛、鼻头、蹄子。"""
from materials.lib import M, lin


def fur(name, rough=.42, sheen=.12):
    """毛：颜色读每根自己的“毛色”"""
    m = M(name)
    c = m.n('ShaderNodeAttribute', attribute_name='毛色').outputs['Color']
    b = m.n('ShaderNodeBsdfHairPrincipled', {'Color': c, 'Roughness': rough, 'Radial Roughness': .5, 'Random Roughness': .35, 'Coat': sheen}, parametrization='COLOR').outputs[0]
    return m.done(b)


def hide(name, attr='皮色', rough=.7, bump=.0006, scale=220.0, mud=0.0, spec=.3):
    """皮：颜色读顶点；mud 抹上泥"""
    m = M(name)
    q = m.obj()
    c = m.n('ShaderNodeAttribute', attribute_name=attr).outputs['Color']
    c = m.mix(m.math('MULTIPLY', m.step(m.noise(q, 40, 5, .7), .45, .7), .25), c, lin(30, 22, 18))
    r = rough
    if mud:
        z = m.sep(q)[2]
        f = m.math('MULTIPLY', m.step(m.math('ADD', m.noise(q, 7, 7, .72), m.math('MULTIPLY', m.step(z, .42, .0), .26)), .56, .82), mud)
        c = m.mix(f, c, m.mix(m.noise(q, 30, 5), lin(96, 80, 62), lin(138, 118, 92)))
        r = m.math('ADD', rough, m.math('MULTIPLY', f, .3))
    h = m.math('ADD', m.n('ShaderNodeTexVoronoi', {'Vector': q, 'Scale': scale}).outputs[0], m.math('MULTIPLY', m.noise(q, scale * .4, 5, .7), .9))
    return m.done(m.bsdf(c, r, m.bump(h, bump), **{'Specular_IOR_Level': spec}))


def nose(name='狗鼻头', color=(14, 12, 13), wet=.7):
    m = M(name)
    q = m.obj()
    v = m.n('ShaderNodeTexVoronoi', {'Vector': q, 'Scale': 700.0}).outputs[0]
    return m.done(m.bsdf(lin(*color), .38, m.bump(v, .0004), **{'Coat_Weight': wet, 'Coat_Roughness': .16}))


def eyeball(name, iris=(74, 40, 16), R=.011):
    """兽眼：几乎全是虹膜，外头一圈黑；-y 朝前"""
    m = M(name)
    s = m.sep(m.obj())
    r = m.math('DIVIDE', m.math('SQRT', m.math('ADD', m.math('MULTIPLY', s[0], s[0]), m.math('MULTIPLY', s[2], s[2]))), R)
    c = m.mix(m.step(r, .30, .45), lin(6, 4, 4), lin(*iris))
    c = m.mix(m.step(r, .72, .84), c, lin(12, 8, 7))
    return m.done(m.bsdf(c, .2, None, **{'Coat_Weight': 1.0, 'Coat_Roughness': .02}))
