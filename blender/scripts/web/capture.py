"""把院子的一个部分拍平、减面、存盘，给 yard_web.py 合起来用。一个部分一个进程，省内存，可以几份并行。

  python blender/scripts/web/capture.py west --tmp 临时夹 [--scale .5] [--redo 电视,圆桌] [--threads 2]
"""
import argparse
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import bpy  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('part')
ap.add_argument('--tmp', required=True)
ap.add_argument('--scale', type=float, default=1)
ap.add_argument('--redo', default='')
ap.add_argument('--threads', type=int, default=0)
a = ap.parse_args()
t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
src = (pathlib.Path(__file__).resolve().parents[1] / 'scenes' / 'whole_yard.py').read_text().split('\ndef setup(a)')[0].replace('    times.build(light)', '    return')
scene = {'__file__': str(pathlib.Path(__file__).resolve().parents[1] / 'scenes' / 'whole_yard.py'), '__name__': '总场景'}
exec(compile(src, 'whole_yard', 'exec'), scene)
from web import flat, parts  # noqa: E402

scene['build'](parts.NEED.get(a.part, [a.part]))
bpy.context.view_layer.update()
if a.threads:
    bpy.context.scene.render.threads_mode, bpy.context.scene.render.threads = 'FIXED', a.threads
bpy.context.scene.view_settings.view_transform = 'Standard'
print(f'建好 {a.part} {time.time() - t0:.0f}s，{len(bpy.data.objects)} 件', flush=True)
P = parts.Pieces(a.tmp, a.scale, [r for r in a.redo.split(',') if r])
P.region, P.hold, P.tag = 'yard', True, '_' + a.part
lights = [dict(name=o.name, kind=o.data.type, at=list(o.matrix_world.translation), energy=o.data.energy, color=list(o.data.color), size=getattr(o.data, 'shadow_soft_size', 0)) for o in bpy.data.objects if o.type == 'LIGHT']
wires = [o for o in bpy.data.objects if o.type == 'MESH' and parts.base(o) == '灯丝']
lamps = [[float(v) for v in o.matrix_world @ (sum((__import__('mathutils').Vector(b) for b in o.bound_box), __import__('mathutils').Vector()) / 8)] for o in wires]
pivots = [[o.name, *[float(v) for v in o.matrix_world.translation]] for o in bpy.data.objects if o.type == 'EMPTY' and parts.base(o).endswith('门轴')]
glass = [[[float(v) for v in o.matrix_world @ __import__('mathutils').Vector(b)] for b in o.bound_box] for o in bpy.data.objects if o.type == 'MESH' and parts.base(o) in ('玻璃', '推拉玻璃')]
spots = {o.name: [list(map(float, r)) for r in o.matrix_world] for o in bpy.data.objects if o.type == 'EMPTY'}      # 各样东西自己的坐标架，配骨头、找转轴用
flat.stow()
getattr(parts, a.part)(P)
(P.tmp / 'parts').mkdir(exist_ok=True)
(P.tmp / 'parts' / f'{a.part}.json').write_text(json.dumps(dict(names=P.names, lights=lights, lamps=lamps, glass=glass, pivots=pivots, spots=spots), ensure_ascii=False))
print(f'拍完 {a.part} {time.time() - t0:.0f}s，{len(P.names)} 件', flush=True)
