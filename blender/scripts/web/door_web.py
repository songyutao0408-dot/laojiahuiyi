"""网页版的质感样板：西北屋门口，和 scenes/door_sample.py 是同一块地方。

  python blender/scripts/web/door_web.py --scale .5 --light 512 --out web/public/models      # 草稿
"""
import argparse
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import bpy  # noqa: E402
import numpy as np  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--scale', type=float, default=1)
ap.add_argument('--light', type=int, default=1024)
ap.add_argument('--samples', type=int, default=128)
ap.add_argument('--tmp', default='/tmp/yard_web')
ap.add_argument('--out', default='web/public/models')
ap.add_argument('--redo', default='', help='点名重拍哪几件，逗号隔开（按开头几个字认），「全部」就都重拍；没点名的用上回拍好的')
a = ap.parse_args()
t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
from buildings import north_house as nh, surroundings  # noqa: E402
from ground import yard_ground  # noqa: E402
from lighting import dusk  # noqa: E402
from materials.lib import lin  # noqa: E402
from rooms import west  # noqa: E402
from trees import paulownia  # noqa: E402
from web import flat, lowpoly  # noqa: E402
from web.pieces import Pieces  # noqa: E402
from yard import water_vat  # noqa: E402

nh.build()
west.build()
surroundings.build()
yard_ground.build()
paulownia.build(0, density=.75)
paulownia.build(1, fine=False, density=.75, fallen=0, seed=9)
water_vat.build()
dusk.build()
bpy.context.view_layer.update()
print(f'建好 {time.time() - t0:.0f}s，{len(bpy.data.objects)} 件', flush=True)

C = lambda n: list(bpy.data.collections[n].objects)
N = lambda L, *k: [o for o in L if o.name.split('.')[0] in k]
Y, FL = nh.FACE, nh.FLOOR
P = Pieces(a.tmp, a.scale, [r for r in a.redo.split(',') if r])
flat.stow()
X0, X1 = nh.H['rect']['x0'], 1.6                                                       # 样板只做到东北屋门口跟前
top = nh.H['height'] + nh.H['parapet']
ops = [o for o in nh.openings() if o[0] < X1]
T = [bpy.data.collections[q['name']] for q in paulownia.LAYOUT['TREES'][:2]]                    # 0 是跟前这棵
trees = [o for c in T for o in c.objects]


def capture():
    brick = [o for o in C('北屋_砖墙') if not o.name.startswith('墙心')]
    wall = brick
    P.panel('南墙', wall, (X0, Y, 0), (1, 0, 0), (0, 0, 1), X1 - X0, top, .0024, holes=[(p[0] - X0, p[1] - X0, p[2], p[3]) for p in ops], front=.06, back=.1)
    P.panel('勒脚', C('北屋_勒脚'), (X0, Y - .02, 0), (1, 0, 0), (0, 0, 1), nh.H['steps']['x0'] - X0, nh.H['plinth'] + .02, .003, front=.05, back=.1, cut=True)
    brick0 = brick + [o for o in bpy.data.objects if o.name.startswith(('门洞侧', '门洞顶'))]
    for i, (x0, x1, z0, z1, k) in enumerate(ops):
        d = .4 if k == 'door' else .14
        sides = [o for o in brick0 if o.name.startswith('灰缝') or (x0 - .3 < o.matrix_world.translation.x < x1 + .3 and z0 - .2 < o.matrix_world.translation.z < z1 + .3)]
        P.panel(f'洞左{i}', sides, (x0, Y, z0), (0, 1, 0), (0, 0, 1), d, z1 - z0, .003, front=.1, back=.06)
        P.panel(f'洞右{i}', sides, (x1, Y + d, z0), (0, -1, 0), (0, 0, 1), d, z1 - z0, .003, front=.1, back=.06)
        P.panel(f'洞上{i}', sides, (x0, Y + d, z1), (1, 0, 0), (0, -1, 0), x1 - x0, d, .004, front=.1, back=.06)
        if k == 'window':
            P.panel(f'洞下{i}', sides, (x0, Y, z0), (1, 0, 0), (0, 1, 0), x1 - x0, d, .004, front=.1, back=.06)
    S = C('北屋_台阶')
    shell = [o for o in S if o.name.startswith('台阶石灰')]
    P.prop('台阶', [o for o in S if not o.name.startswith('台阶心')], 9000, 2048, out=.02, dist=.06, low=lambda: lowpoly.reduce('台阶_低', shell, 9000))
    D = C('西北屋_门')
    P.prop('门框', N(D, '门框', '门框上', '门槛'), 900, 1024)
    for k, n in enumerate(('左门轴', '右门轴')):
        piv = bpy.data.objects[n]
        kids = [o for o in piv.children if not o.name.startswith('倒福')]
        P.prop(f'门扇{k}', kids, 2600, 1024)
        P.sheet(f'福{k}', next(o for o in piv.children if o.name.startswith('倒福')), 5, .30, .30)
    for o in C('西北屋_春联'):
        if o.type == 'MESH':
            L = np.array([v.co for v in o.data.vertices])
            P.sheet(o.name, o, 5, np.ptp(L[:, 0]) + .02, np.ptp(L[:, 2]) + .03)
    for i, p in enumerate(q for q in ops if q[4] == 'window'):
        w = [o for o in C('北屋_窗') if p[0] < o.location.x < p[1] and not o.name.startswith('玻璃')]
        P.prop(f'窗{i}', w, 1500, 1024)
        P.prop(f'窗台{i}', [o for o in C('北屋_砖墙') if o.name.startswith('窗台砖') and p[0] - .1 < o.matrix_world.translation.x < p[1] + .1], 700, 512, out=.01)
    for i, c in enumerate(T):
        k = N(list(c.objects), '树干')
        P.prop(f'树干{i}', k, 0, 2048 if i == 0 else 512, out=.05, dist=.13, low=lambda: lowpoly.tube('树干_低', k[0], 40 if i == 0 else 20, 56 if i == 0 else 20), keep_uv=True)
        P.prop(f'枝{i}', N(list(c.objects), '枝干'), 7000, 1024, out=.02, dist=.05)
    W = C('大水缸')
    P.prop('水缸', N(W, '水缸'), 10000, 1024, out=.006, dist=.03)
    P.prop('缸水', N(W, '水'), 60, 64)
    for n in ('缸盖半块', '靠着的半块'):
        P.prop(n, bpy.data.objects[n].children, 900, 1024)
    G = C('地面')
    near = [o for o in G if o.name.startswith(('黄土地', '麦秸'))]
    gx0, gx1, gy0, gy1 = -7.5, 4.2, -5.0, Y
    h = lambda q: yard_ground.height(q[:, 0], q[:, 1])
    P.panel('地', near, (gx0, gy0, 0), (1, 0, 0), (0, 1, 0), gx1 - gx0, gy1 - gy0, .003, front=.3, back=.4, step=.08, shape=h)
    R = [o for o in bpy.data.objects if o.name.startswith(('地砖', '砖缝土')) and o.matrix_world.translation.x < -1.4]
    P.panel('外屋地', R, (X0 + .37, Y + .3, FL), (1, 0, 0), (0, 1, 0), 5.5, 4.4, .004, front=.2, back=.2)
    K = C('临时_厨房和院墙')
    P.plain('厨房影', N(K, '厨房'), lin(166, 122, 100))
    P.plain('厨房顶影', N(K, '厨房顶'), lin(150, 146, 138))
    P.plain('土墙影', N(K, '土墙'), lin(176, 142, 100))
    P.plain('屋顶影', N(C('北屋_其余'), '屋顶'), lin(120, 112, 100))
    P.plain('山墙影', [o for o in C('北屋_山墙屋顶') if o.name.startswith('墙心')] + [o for o in C('北屋_砖墙') if o.name.startswith('墙心')], lin(150, 128, 108))
    P.leaves('泡桐叶', N(trees, '叶'), 44, 256, sway=1)
    P.leaves('落叶', N(trees, '落叶'), 60, 256, through=.2, sway=0)
    P.leaves('蒴果', N(trees, '蒴果'), 24, 64, through=0, sway=.6)
    P.leaves('土粒', N(G, '土粒'), 14, 64, through=0, sway=0)
    print(f'拍完烘完 {time.time() - t0:.0f}s', flush=True)
    P.pack('door')


capture()
print('大图', len(P.pages), '张；面数', sum(len(p['F']) for p in P.list), '；叶子面数', sum(len(p['F']) * len(p['M']) for p in P.inst), flush=True)
P.merge(a.light)
glass = [o for o in C('北屋_窗') if o.name.startswith('玻璃')]
cast = N(trees, '叶', '落叶', '蒴果')
P.bake_light('dusk', cast, a.samples)
panes = []
for o in glass:
    q = np.array([o.matrix_world @ __import__('mathutils').Vector(b) for b in o.bound_box])
    c, d = (q.max(0) + q.min(0)) / 2, np.ptp(q, axis=0)
    if c[0] < X1:
        panes.append(dict(at=[float(c[0]), float(c[2]), float(-c[1])], w=float(d[0]), h=float(d[2])))
P.save_light(a.out, 'door', 'dusk', (-2.2, 1.8, 1.4), (-1.6, .6, 1.2), 11, cast, panes=panes)
P.export(a.out, 'door', panes)
print(f'全部 {time.time() - t0:.0f}s', flush=True)
