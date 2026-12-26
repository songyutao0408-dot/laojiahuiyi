"""四档时间：dawn 清晨 6:40、noon 正午、dusk 傍晚 17:00（默认）、night 夜里 21:00；炊烟。"""
import math

import bpy
from mathutils import Vector

from core.util import LAYOUT, collection, mesh, obj, yard
from lighting import dusk
from materials.lib import M


def dawn():
    """太阳刚上来，东南偏东，粉橙色；院子里一层薄雾"""
    dusk.build(azimuth=-66, elevation=17, sun=4.6, sky=.20, exposure=.60, color=(1.0, .60, .42))
    mist(*MIST['dawn'])


def noon():
    dusk.build(azimuth=0, elevation=48, sun=7.6, sky=.14, exposure=-.28, color=(1.0, .95, .88))


def night(stars=True):
    """月光从东南来，发蓝；满天星；外屋、东北屋、厨房的灯泡亮着"""
    dusk.build(azimuth=-45, elevation=40, sun=.36, sky=0, exposure=2.85, color=(.46, .64, 1.0))
    sc = bpy.context.scene
    w = sc.world
    t = w.node_tree
    t.nodes.clear()
    n = lambda k, i=None, **p: _node(t, k, i, **p)
    d = n('ShaderNodeTexCoord').outputs['Generated']
    s = n('ShaderNodeSeparateXYZ', {0: d}).outputs[2]
    grad = n('ShaderNodeMapRange', {0: s, 1: 0.0, 2: .7, 3: 1.0, 4: 0.0}).outputs[0]
    base = n('ShaderNodeMix', {0: grad, 6: (.0026, .0044, .0105, 1), 7: (.0085, .0120, .0215, 1)}, data_type='RGBA').outputs[2]
    out = base
    for sc_, thr, e in () if not stars else ((95, .11, .16), (210, .16, .055), (38, .055, .55)):              # 三种亮度的星
        v = n('ShaderNodeTexVoronoi', {'Vector': d, 'Scale': float(sc_)})
        star = n('ShaderNodeMapRange', {0: v.outputs['Distance'], 1: thr, 2: thr * .3, 3: 0.0, 4: 1.0}).outputs[0]
        r = n('ShaderNodeSeparateXYZ', {0: v.outputs['Color']}).outputs
        a = n('ShaderNodeMath', {0: r[0], 1: 3.0}, operation='POWER').outputs[0]
        c = n('ShaderNodeMix', {0: r[1], 6: (1, .84, .68, 1), 7: (.72, .84, 1, 1)}, data_type='RGBA').outputs[2]
        k = n('ShaderNodeMath', {0: n('ShaderNodeMath', {0: star, 1: a}, operation='MULTIPLY').outputs[0], 1: e}, operation='MULTIPLY').outputs[0]
        out = n('ShaderNodeMix', {0: 1.0, 6: out, 7: n('ShaderNodeMix', {0: k, 6: (0, 0, 0, 1), 7: c}, data_type='RGBA').outputs[2]}, data_type='RGBA', blend_type='ADD').outputs[2]
    bg = n('ShaderNodeBackground', {0: out, 1: 1.0})
    t.links.new(bg.outputs[0], n('ShaderNodeOutputWorld').inputs[0])
    lamps()


def _node(t, kind, inp=None, **props):
    nd = t.nodes.new(kind)
    for k, v in props.items():
        setattr(nd, k, v)
    for k, v in (inp or {}).items():
        if isinstance(v, bpy.types.NodeSocket):
            t.links.new(v, nd.inputs[k])
        else:
            nd.inputs[k].default_value = v
    return nd


def lamps(power=48):
    """灯泡亮起来：里屋的不亮（要自己拉开关）；厨房的暗一些"""
    bpy.context.view_layer.update()
    glow = M('亮着的灯丝')
    glow.done(glow.n('ShaderNodeEmission', {0: (1.0, .62, .28, 1), 1: 900.0}).outputs[0])
    for o in [o for o in bpy.data.objects if o.name.startswith('灯丝') and not o.name.startswith('灯丝架')]:
        c = o.matrix_world @ (sum((Vector(b) for b in o.bound_box), Vector()) / 8)
        x, z = c[0], -c[1]
        if -1.7 < x < 1.6 and z < -4:                                             # 里屋
            continue
        o.data.materials.clear()
        o.data.materials.append(glow.m)
        l = bpy.data.lights.new('灯泡光', 'POINT')
        l.energy, l.color, l.shadow_soft_size = power * (.45 if x < -4.4 and z > -3 else 1), (1.0, .66, .34), .018
        q = bpy.data.objects.new('灯泡光', l)
        q.location = c
        bpy.context.scene.collection.objects.link(q)


def mist(density, color):
    """贴着地面的薄雾"""
    m = M('薄雾')
    z = m.sep(m.pos())[2]
    d = m.math('MULTIPLY', m.math('EXPONENT', m.math('MULTIPLY', z, -.42)), m.math('ADD', .6, m.math('MULTIPLY', m.noise(m.pos(), .22, 3), .8)))
    v = m.n('ShaderNodeVolumeScatter', {'Color': (*color, 1), 'Density': m.math('MULTIPLY', d, density), 'Anisotropy': .55}).outputs[0]
    m.t.links.new(v, _out(m).inputs['Volume'])
    box('薄雾', (-45, -45, -.2), (45, 45, 11), m)


def _out(m):
    return next((n for n in m.t.nodes if n.type == 'OUTPUT_MATERIAL'), None) or m.t.nodes.new('ShaderNodeOutputMaterial')


def box(name, a, b, m):
    V = [(x, y, z) for z in (a[2], b[2]) for x, y in ((a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1]))]
    F = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = obj(name, mesh(name, V, F, smooth_shade=False), m.m, collection('炊烟和雾'))
    return o


def smoke(amount=1.0):
    """厨房烟囱里冒出来的炊烟，被西北风吹向东南，越高越散"""
    if amount <= 0:
        return
    c = LAYOUT['KITCHEN']['chimney']
    x0, y0, z0 = yard(c['x'], c['top'], c['z'])
    H = 4.6
    m = M('炊烟')
    s = m.sep(m.pos())
    t = m.math('DIVIDE', m.math('SUBTRACT', s[2], z0 - .06), H)
    tt = m.math('MAXIMUM', t, .0001)
    w = m.sep(m.n('ShaderNodeTexNoise', {'Vector': m.n('ShaderNodeCombineXYZ', {'Z': m.math('MULTIPLY', s[2], .9)}).outputs[0], 'Scale': 1.0, 'Detail': 2.0}).outputs['Color'])
    dr = m.math('POWER', tt, 1.35)
    sway = lambda i: m.math('MULTIPLY', m.math('MULTIPLY', m.math('SUBTRACT', w[i], .5), 1.3), m.math('MINIMUM', m.math('MULTIPLY', tt, 3), 1))
    dx = m.math('SUBTRACT', m.math('SUBTRACT', s[0], x0), m.math('ADD', m.math('MULTIPLY', dr, 3.1), sway(0)))
    dy = m.math('SUBTRACT', m.math('SUBTRACT', s[1], y0), m.math('ADD', m.math('MULTIPLY', dr, -2.6), sway(1)))
    r = m.math('SQRT', m.math('ADD', m.math('MULTIPLY', dx, dx), m.math('MULTIPLY', dy, dy)))
    R = m.math('ADD', .15, m.math('MULTIPLY', m.math('POWER', tt, .75), 1.0))
    n1 = m.noise(m.pos(), 2.3, 6, .62, 1.2)
    e = m.math('SUBTRACT', 1.0, m.math('DIVIDE', r, R))
    d = m.step(m.math('ADD', e, m.math('MULTIPLY', m.math('SUBTRACT', n1, .5), 2.2)), .18, .95)
    fade = m.math('MULTIPLY', m.step(t, 0, .01), m.math('POWER', m.math('MAXIMUM', m.math('SUBTRACT', 1, t), .0), 1.6))
    d = m.math('MULTIPLY', m.math('MULTIPLY', d, fade), m.math('DIVIDE', 2.9 * amount, m.math('ADD', .16, tt)))
    v = m.n('ShaderNodeVolumeScatter', {'Color': (.95, .955, .97, 1), 'Density': d, 'Anisotropy': .25}).outputs[0]
    m.t.links.new(v, _out(m).inputs['Volume'])
    box('炊烟', (x0 - .9, y0 - 4.6, z0 - .05), (x0 + 5.0, y0 + .9, z0 + H), m)


MIST = {'dawn': (.024, (1.0, .90, .84))}
HAZE = {'dusk': ((.80, .70, .56), .62), 'dawn': ((.90, .70, .62), .52), 'morning': ((.78, .76, .70), .62), 'noon': ((.70, .78, .88), .80), 'night': ((.0060, .0085, .0150), 1.0)}
SMOKE = {'dawn': 1.0, 'dusk': .8, 'morning': .9, 'noon': .25, 'night': 0}


def build(name):
    {'dawn': dawn, 'noon': noon, 'dusk': dusk.build, 'night': night, 'morning': dusk.morning}[name]()
    smoke(SMOKE[name])
    for m in bpy.data.materials:                                              # 远处树林的雾气跟着天色走
        e = m.node_tree and m.node_tree.nodes.get('远雾')
        if e and name in HAZE:
            e.inputs['Color'].default_value = (*HAZE[name][0], 1)
            e.inputs['Strength'].default_value = HAZE[name][1]
