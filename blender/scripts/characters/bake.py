"""给衣服做布料模拟，结果存到 blender/assets/people/*.npz（入库，平时建场景直接读）。

  python blender/scripts/characters/bake.py father [mother ...]
"""
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import bpy  # noqa: E402
import numpy as np  # noqa: E402

from characters import cast, garments as G  # noqa: E402
from characters.human import data, group  # noqa: E402
from characters.poses import set_pose  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[2] / 'assets' / 'people'
MOVE, REST = 36, 34                     # 摆姿势用多少帧、停下来垂多少帧


def wardrobe(name, h):
    """谁穿什么：名字 → (Cloth, 布料参数)"""
    cot = dict(mass=.16, tension=22, bending=.35, damping=6)
    thick = dict(mass=.32, tension=30, bending=2.2, damping=9)
    if name == 'father':
        h.period = .045                                                         # 毛背心格子的大小
        return {'裤子': (G.trousers(h, .985, .022, .14, taper=.55), dict(thick, goal=.04)), '衬衫': (G.top(h, .975, .03, .018, sleeve_ease=.018), dict(cot, goal=.04))}
    if name == 'mother':
        return {'裤子': (G.trousers(h, .95, .010, .16), dict(thick, goal=.42)), '衬衫': (G.top(h, .52, .07, .018, sleeve_ease=.008), dict(cot, goal=.34))}
    if name == 'girl':
        t = G.top(h, .24, -.135, .014, sleeve_ease=.034)
        return {'裙身': (t, dict(cot, goal=.04))}
    if name == 'boy6':
        return {'短裤': (G.trousers(h, .42, .028, .10), dict(thick, goal=.30)), '短袖': (G.top(h, .26, .06, .027, sleeve_ease=.024), cot)}
    return {'短裤': (G.trousers(h, .46, .028, .10), cot), '海魂衫': (G.top(h, .30, .07, .027, sleeve_ease=.024), cot)}


def keyed(name, V, F, steps):
    """带绝对形态键的网格：按时间从站直变到摆好"""
    me = bpy.data.meshes.new(name)
    me.from_pydata(V[0].tolist(), [], F.tolist())
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.shape_key_add(name='0', from_mix=False)
    for i in range(1, len(V)):
        k = o.shape_key_add(name=str(i), from_mix=False)
        k.data.foreach_set('co', V[i].astype('float32').ravel())
    K = me.shape_keys
    K.use_relative = False
    for i, k in enumerate(K.key_blocks):
        k.interpolation = 'KEY_LINEAR'
    a, b = K.key_blocks[0].frame, K.key_blocks[-1].frame
    for f, v in ((1, a), (1 + steps, b)):
        K.eval_time = v
        K.keyframe_insert('eval_time', frame=f)
    try:
        cu = K.animation_data.action.layers[0].strips[0].channelbags[0].fcurves[0]
    except AttributeError:
        cu = K.animation_data.action.fcurves[0]
    for p in cu.keyframe_points:
        p.interpolation = 'LINEAR'
    return o


def bake(name):
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    h = cast.person(name)
    ts = np.linspace(0, 1, 19)
    set_pose(h, name)
    W = wardrobe(name, h)
    BF = group('helper-tights')[0]
    u, inv = np.unique(BF, return_inverse=True)
    body, cl = [], {k: [] for k in W}
    z = data()
    for t in ts:
        set_pose(h, name, t)
        body.append(h.skin()[u])
        for k, (c, _) in W.items():
            cl[k].append(h.skin(c.V, c.Wi, c.Ww))
    b = keyed('身体碰撞', body, inv.reshape(BF.shape), MOVE)
    m = b.modifiers.new('碰撞', 'COLLISION')
    b.collision.thickness_outer, b.collision.thickness_inner, b.collision.cloth_friction = .0035, .02, 12
    sc.frame_start, sc.frame_end = 1, 1 + MOVE + REST
    objs = {}
    for k, (c, p) in W.items():
        o = keyed(k, cl[k], c.F, MOVE)
        c.pin = np.maximum(c.pin, p.get('goal', 0))                              # 坐着的人：布轻轻拴在骨架上，腿抬起来才不会撕开
        g = o.vertex_groups.new(name='pin')
        for v in np.unique(np.round(c.pin, 2)):
            if v > 0:
                g.add(np.nonzero(np.round(c.pin, 2) == v)[0].tolist(), float(v), 'REPLACE')
        q = o.modifiers.new('布', 'CLOTH')
        s = q.settings
        s.quality, s.mass, s.air_damping = 7, p['mass'], 1.5
        s.tension_stiffness = s.compression_stiffness = p['tension']
        s.shear_stiffness, s.bending_stiffness = p['tension'] * .35, p['bending']
        s.tension_damping = s.compression_damping = s.shear_damping = p['damping']
        s.bending_damping = .5
        s.vertex_group_mass, s.pin_stiffness = 'pin', 2.0
        cs = q.collision_settings
        cs.collision_quality, cs.distance_min, cs.use_self_collision = 3, .003, False
        if len(objs) < len(W) - 1:                                             # 里头那件挡着外头那件
            o.modifiers.new('碰撞', 'COLLISION')
            o.collision.thickness_outer, o.collision.thickness_inner, o.collision.cloth_friction = .003, .01, 5
        q.point_cache.frame_start, q.point_cache.frame_end = 1, sc.frame_end
        objs[k] = o
    for f in range(1, sc.frame_end + 1):
        sc.frame_set(f)
        if f % 10 == 0:
            print(f'  {name} 第 {f} 帧 {time.time() - t0:.0f}s', flush=True)
    dg = bpy.context.evaluated_depsgraph_get()
    OUT.mkdir(parents=True, exist_ok=True)
    d = {}
    for k, o in objs.items():
        me = o.evaluated_get(dg).to_mesh()
        P = np.zeros(len(me.vertices) * 3, 'float32')
        me.vertices.foreach_get('co', P)
        P = P.reshape(-1, 3)
        c = W[k][0]
        w = cl[k][-1]
        far = np.linalg.norm(P - w, axis=1)
        print(f'  {k}: {len(P)} 点，离骨架位置最远 {far.max():.3f} 平均 {far.mean():.3f}', flush=True)
        d.update({f'{k}_P': P, f'{k}_R': c.V.astype('float32'), f'{k}_F': c.F.astype('int32'), f'{k}_UV': c.uv.astype('float32'), f'{k}_part': c.part.astype('int8')})
    if name == 'girl':
        d.update(lap(h, d))
    np.savez_compressed(OUT / f'{name}.npz', names=np.array(list(W) + ['裙摆'] * (name == 'girl')), **d)
    print(f'{name} 模拟 {time.time() - t0:.0f}s', flush=True)


def lap(h, d):
    """坐着的裙摆：人不动，裙子从撑开的样子落到腿上、板凳上"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    set_pose(h, 'girl')
    c = G.lap_skirt(h, d['裙身_P'].astype(float), d['裙身_R'], d['裙身_F'])
    BF = group('helper-tights')[0]
    u, inv = np.unique(BF, return_inverse=True)

    def solid(name, V, F, th=.0035):
        me = bpy.data.meshes.new(name)
        me.from_pydata(np.asarray(V).tolist(), [], np.asarray(F).tolist())
        o = bpy.data.objects.new(name, me)
        sc.collection.objects.link(o)
        o.modifiers.new('碰撞', 'COLLISION')
        o.collision.thickness_outer, o.collision.thickness_inner, o.collision.cloth_friction = th, .02, 14
    solid('身体', h.skin()[u], inv.reshape(BF.shape))
    x, y, z0, z1 = .17, .095, .0, .216                                          # 板凳
    B = [(sx * x, sy * y, z) for z in (z0, z1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    solid('板凳', B, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    solid('地', [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)])
    me = bpy.data.meshes.new('裙摆')
    me.from_pydata(c.V.tolist(), [], c.F.tolist())
    o = bpy.data.objects.new('裙摆', me)
    sc.collection.objects.link(o)
    g = o.vertex_groups.new(name='pin')
    g.add(np.nonzero(c.pin > .5)[0].tolist(), 1.0, 'REPLACE')
    q = o.modifiers.new('布', 'CLOTH')
    s = q.settings
    s.quality, s.mass, s.air_damping = 8, .15, 2.0
    s.tension_stiffness = s.compression_stiffness = 18
    s.shear_stiffness, s.bending_stiffness = 6, .25
    s.tension_damping = s.compression_damping = s.shear_damping = 6
    s.vertex_group_mass = 'pin'
    q.collision_settings.collision_quality, q.collision_settings.distance_min = 4, .003
    sc.frame_start, sc.frame_end = 1, 55
    q.point_cache.frame_start, q.point_cache.frame_end = 1, 55
    for f in range(1, 56):
        sc.frame_set(f)
    m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    P = np.zeros(len(m.vertices) * 3, 'float32')
    m.vertices.foreach_get('co', P)
    return {'裙摆_P': P.reshape(-1, 3), '裙摆_R': c.V.astype('float32'), '裙摆_F': c.F.astype('int32'), '裙摆_UV': c.uv.astype('float32'), '裙摆_part': c.part.astype('int8')}


if __name__ == '__main__':
    if sys.argv[1:] == ['裙摆']:                                                # 只重算裙摆
        d = dict(np.load(OUT / 'girl.npz'))
        d.update(lap(cast.person('girl'), d))
        d['names'] = np.array(['裙身', '裙摆'])
        np.savez_compressed(OUT / 'girl.npz', **d)
        sys.exit()
    for n in sys.argv[1:]:
        bake(n)
