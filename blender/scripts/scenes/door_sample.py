"""质感样板：西北屋门口，傍晚。

  python blender/scripts/scenes/door_sample.py --shot hero --samples 64 --scale 50
  python blender/scripts/scenes/door_sample.py --save blender/samples/door.blend
用 Blender 自带的 Python 跑也行：blender -b -P blender/scripts/scenes/door_sample.py -- --shot hero
"""
import argparse
import math
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

# 机位：院子坐标 (x, y, z) → 看向；焦距 mm；画幅；光圈
SHOTS = {
    'hero': ((-.9, 1.2, .9), (-2.77, 1.12, -4.0), 34, (1920, 1280), 8),
    'door': ((-2.35, 1.45, -1.75), (-3.72, 1.5, -4.0), 36, (1200, 1500), 5.6),
    'vat': ((-.75, .95, -.95), (-2.1, .5, -2.75), 40, (1600, 1067), 4),
}


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument('--shot', default='hero')
    ap.add_argument('--samples', type=int, default=64)
    ap.add_argument('--scale', type=int, default=50)
    ap.add_argument('--out')
    ap.add_argument('--save')
    ap.add_argument('--threads', type=int, default=0)
    a = ap.parse_args(argv)
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from core.util import yard
    from buildings import north_house, surroundings
    from ground import yard_ground
    from trees import paulownia
    from yard import water_vat
    from lighting import dusk
    from rooms import east, west
    north_house.build()
    west.build()
    east.build()
    surroundings.build()
    yard_ground.build()
    paulownia.build(0, density=.75)
    paulownia.build(1, fine=False, density=.75, fallen=0, seed=9)
    water_vat.build()
    dusk.build()
    sc = bpy.context.scene
    r = sc.render
    r.engine = 'CYCLES'
    c = sc.cycles
    c.device = 'CPU'
    c.samples = a.samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = .015
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 7, 4, 3
    c.transparent_max_bounces = 12
    c.sample_clamp_indirect = 6
    if a.threads:
        r.threads_mode, r.threads = 'FIXED', a.threads
    cams = {}
    for n, (p, t, f, res, stop) in SHOTS.items():
        cam = bpy.data.objects.new('机位_' + n, bpy.data.cameras.new(n))
        p, t = Vector(yard(*p)), Vector(yard(*t))
        cam.location = p
        cam.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = f
        cam.data.clip_start = .05
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = (t - p).length * (.85 if n == 'hero' else 1)
        cam.data.dof.aperture_fstop = stop
        sc.collection.objects.link(cam)
        cams[n] = cam
    print(f'建模 {time.time() - t0:.0f}s，物体 {len(sc.objects)}')
    sc.camera = cams[a.shot.split(',')[0]]
    if a.save:
        p = pathlib.Path(a.save).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p), compress=True, relative_remap=True)
        print('存好', p)
        return
    for s in a.shot.split(','):
        sc.camera = cams[s]
        r.resolution_x, r.resolution_y = SHOTS[s][3]
        r.resolution_percentage = a.scale
        r.filepath = str(pathlib.Path(a.out or f'renders/{s}.png').resolve()) if a.out is None or ',' not in a.shot else str(pathlib.Path(a.out).resolve() / f'{s}.png')
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f'{s} 渲染 {time.time() - t1:.0f}s')


main()
