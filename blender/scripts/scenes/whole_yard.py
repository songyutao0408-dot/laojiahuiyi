"""整个院子的总场景。

  python blender/scripts/scenes/whole_yard.py --shot kitchen --samples 20 --scale 40
  python blender/scripts/scenes/whole_yard.py --shot kitchen --parts kitchen,ground      # 只建一部分，看得快
  python blender/scripts/scenes/whole_yard.py --save blender/samples/yard.blend
"""
import argparse
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

# 机位：院子坐标 (x, y, z) → 看向；焦距 mm；画幅；光圈（0 = 不虚）
SHOTS = {
    'overview': ((15.5, 13.5, 18.5), (-.2, .4, .6), 42, (1920, 1280), 0),
    'kitchen': ((-.55, 1.35, 2.3), (-4.5, 1.12, .55), 30, (1920, 1280), 8),
    'kitchen_wall': ((-2.45, 1.2, 2.75), (-4.45, .82, 1.95), 34, (1600, 1200), 5.6),
    'gate_in': ((-6.85, 1.3, 6.5), (-3.45, 1.22, 6.5), 21, (1920, 1280), 8),
    'gate_out': ((-10.5, 1.42, 7.35), (-5.2, 1.18, 6.35), 27, (1920, 1280), 8),
    'mural': ((-5.35, 1.3, 7.15), (-3.45, 1.32, 6.55), 32, (1600, 1200), 5.6),
    'gate': ((-3.9, 1.45, 4.55), (-7.2, 1.02, 6.75), 26, (1920, 1280), 8),
    'pigpen': ((3.55, 2.0, 2.75), (6.3, .55, 4.75), 28, (1920, 1280), 8),
    'shrine': ((2.05, 1.35, -2.1), (1.5, 1.02, -4.0), 40, (1200, 1500), 5.6),
    'well': ((2.75, 1.3, 1.25), (1.5, .62, -.75), 34, (1600, 1200), 5.6),
    'pomegranate': ((1.0, 1.55, .35), (1.65, 1.75, -1.7), 45, (1200, 1500), 4),
    'jujube': ((.2, 1.5, 2.6), (3.7, 2.25, 4.75), 24, (1600, 1600), 8),
    'swing': ((1.35, 1.0, 5.35), (3.0, .95, 3.9), 34, (1200, 1500), 5.6),
    'garden': ((3.2, 1.55, 1.9), (6.0, 1.05, -1.2), 28, (1920, 1280), 8),
    'backyard': ((-1.9, 1.45, 3.5), (.4, .95, 7.0), 25, (1920, 1280), 8),
    'impatiens': ((4.75, .85, -2.2), (5.3, .42, -3.7), 48, (1200, 1500), 4),
    'yard_east': ((-3.1, 1.6, 2.9), (1.0, 1.25, -1.6), 24, (1920, 1280), 0),
    'smoke': ((1.2, 1.5, 4.6), (-5.2, 3.4, -1.2), 26, (1600, 1200), 0),
    'night_house': ((-.6, 1.5, 1.95), (-3.9, 1.6, -4.3), 24, (1920, 1280), 0),
    'father': ((-1.75, 1.35, 2.15), (-1.28, .95, -.28), 50, (1200, 1500), 4),
    'father_face': ((-1.75, 1.42, 1.15), (-1.20, 1.40, -.25), 75, (1200, 1500), 4),
    'dog': ((-1.02, .86, 1.35), (-1.45, .52, -.25), 50, (1500, 1200), 4),
    'father_side': ((-3.25, 1.2, .95), (-1.20, .92, -.25), 36, (1600, 1200), 5.6),
    'mother': ((1.55, 1.05, 1.35), (.33, .48, -.05), 45, (1600, 1200), 5.6),
    'mother_face': ((.98, .98, 1.15), (.35, .69, -.08), 62, (1200, 1500), 4),
    'mother_side': ((2.15, .74, -.10), (.30, .40, -.10), 46, (1600, 1200), 5.6),
    'mother_back': ((-.95, .95, -1.75), (.30, .40, -.25), 45, (1600, 1200), 5.6),
    'girl': ((-5.0, 1.32, .38), (-5.9, .64, -.92), 26, (1600, 1200), 5.6, 5.7),
    'swing_boys': ((.95, 1.05, 5.65), (3.05, .82, 3.75), 40, (1600, 1200), 5.6),
    'pigs': ((5.56, 1.2, 3.66), (6.0, .34, 4.55), 19, (1600, 1200), 8, 1.5),
    'rooster': ((-3.4, 1.35, 4.9), (-1.5, 1.32, 3.52), 85, (1200, 1200), 5.6, .7),
    'chicks': ((1.25, .42, 1.95), (.95, .08, 1.05), 45, (1600, 1200), 4),
    'tricycle': ((1.55, 1.45, 6.1), (-.75, .72, 2.85), 38, (1920, 1280), 8),
    'tricycle_front': ((2.75, 1.25, 4.3), (.1, .75, 2.9), 40, (1600, 1200), 5.6),
    'tricycle_wheel': ((.75, .75, 4.6), (.45, .5, 2.9), 50, (1200, 1000), 5.6),
    'bicycle': ((-4.75, 1.05, 5.35), (-5.85, .55, 3.25), 34, (1600, 1200), 5.6),
    'outer': ((-3.1, 1.95, -4.45), (-4.75, 1.22, -8.2), 20, (1920, 1280), 0, 5.0),
    'outer_table': ((-3.75, 1.75, -5.7), (-3.95, 1.32, -8.6), 34, (1600, 1200), 8, 5.0),
    'outer_kang': ((-3.0, 1.95, -6.9), (-6.9, 1.35, -7.2), 24, (1920, 1280), 0, 5.0),
    'outer_east': ((-5.1, 1.95, -6.9), (-1.7, 1.2, -6.5), 24, (1920, 1280), 0, 5.0),
    'basin': ((-2.75, 1.75, -5.55), (-1.95, 1.12, -4.75), 38, (1200, 1500), 5.6, 5.0),
    'sewing': ((-3.3, 1.75, -6.6), (-1.95, 1.2, -7.6), 38, (1600, 1200), 5.6, 5.0),
    'east': ((6.55, 1.95, -4.75), (2.6, 1.05, -8.0), 21, (1920, 1280), 0, 5.0),
    'east_vats': ((3.55, 1.95, -6.3), (2.15, 1.18, -7.3), 26, (1600, 1200), 0, 5.2),
    'east_bed': ((3.0, 1.95, -7.3), (5.9, .95, -4.9), 24, (1600, 1200), 0, 5.2),
    'gecko': ((5.3, 2.35, -8.0), (5.28, 2.65, -8.82), 60, (1200, 900), 0, 5.2),
    'k_stove': ((-5.05, 1.72, 1.75), (-6.75, .92, -1.05), 24, (1920, 1280), 0, 4.8),
    'k_fire': ((-5.05, 1.05, -.15), (-6.2, .55, -.72), 32, (1600, 1200), 5.6, 5.0),
    'k_shelf': ((-6.95, 1.62, .35), (-4.75, .78, 1.05), 24, (1920, 1280), 0, 5.4),
    'k_wok': ((-5.55, 1.75, -.25), (-6.65, .82, -1.0), 28, (1600, 1200), 0, 5.2),
    'inner': ((-1.1, 2.0, -4.6), (.25, 1.15, -8.0), 19, (1600, 1200), 0, 5.4),
    'inner_candles': ((-.75, 1.75, -7.0), (.0, .82, -4.4), 21, (1600, 1200), 0, 6.1),
    'inner_cabinets': ((-1.05, 1.75, -6.0), (1.2, 1.32, -6.15), 23, (1600, 1200), 0, 5.9),
    'inner_wall': ((.62, 1.85, -5.35), (-1.5, 1.72, -7.0), 20, (1600, 1200), 0, 5.9),
    'candle_top': ((-.05, 1.95, -5.55), (.05, 1.02, -4.45), 34, (1600, 1200), 4, 6.2),
    'toilet': ((2.7, 1.7, 5.2), (5.6, .7, 6.9), 28, (1600, 1067), 8),
}
PARTS = ('house', 'west', 'east', 'kitchen', 'hearth', 'walls', 'south', 'ground', 'trees', 'vat', 'pomegranate', 'jujube', 'well', 'garden', 'backyard', 'outside', 'cars', 'family', 'animals')


def build(parts, light='dusk'):
    from characters import family
    from buildings import earth_walls, kitchen, north_house, south_side
    from ground import yard_ground
    from garden import backyard, vegetables
    from rooms import east, west
    from rooms import kitchen as hearth
    from scenery import outside
    from trees import jujube, paulownia, pomegranate
    from yard import water_vat, well
    from lighting import dusk, times
    from vehicles import bicycle, tricycle
    jobs = {
        'house': north_house.build, 'west': west.build, 'east': east.build, 'hearth': hearth.build, 'kitchen': kitchen.build, 'walls': earth_walls.build, 'south': south_side.build,
        'ground': yard_ground.build_yard, 'vat': water_vat.build,
        'pomegranate': pomegranate.build, 'jujube': jujube.build, 'well': well.build, 'garden': vegetables.build,
        'backyard': backyard.build, 'outside': outside.build,
        'cars': lambda: (tricycle.build(), bicycle.build()),
        'family': family.people, 'animals': family.animals,
        'trees': lambda: (paulownia.build(0, density=1.1), paulownia.build(1, fine=False, density=1.1, fallen=0, seed=9)),
    }
    for p in parts:
        t = time.time()
        jobs[p]()
        print(f'  {p} {time.time() - t:.0f}s', flush=True)
    times.build(light)
    import ctypes
    import gc
    bpy.data.orphans_purge()
    gc.collect()
    ctypes.CDLL('libc.so.6').malloc_trim(0)                                     # 建模用过的内存还回去，留给渲染
    dusk.portals()


def setup(a):
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    r.engine, r.use_persistent_data = 'CYCLES', True
    c.device, c.samples = 'CPU', a.samples
    c.use_adaptive_sampling, c.adaptive_threshold = True, .035
    c.use_denoising, c.denoiser = True, 'OPENIMAGEDENOISE'
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 7, 4, 3
    c.transparent_max_bounces, c.sample_clamp_indirect, c.volume_bounces = 12, 6, 2
    if a.threads:
        r.threads_mode, r.threads = 'FIXED', a.threads
    from core.util import yard
    cams = {}
    for n, (p, t, f, res, stop, *_) in SHOTS.items():
        cam = bpy.data.objects.new('机位_' + n, bpy.data.cameras.new(n))
        p, t = Vector(yard(*p)), Vector(yard(*t))
        cam.location = p
        cam.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens, cam.data.clip_start, cam.data.clip_end = f, .05, 400
        if stop:
            cam.data.dof.use_dof = True
            cam.data.dof.focus_distance = (t - p).length
            cam.data.dof.aperture_fstop = stop
        sc.collection.objects.link(cam)
        cams[n] = cam
    return cams


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument('--shot', default='kitchen')
    ap.add_argument('--parts', default='all')
    ap.add_argument('--samples', type=int, default=64)
    ap.add_argument('--scale', type=int, default=50)
    ap.add_argument('--out', default='renders/draft')
    ap.add_argument('--light', default='dusk', help='dawn 清晨 / morning 早晨 / noon 正午 / dusk 傍晚 / night 夜里')
    ap.add_argument('--ev', type=float, default=0, help='这一批再亮 / 暗几档')
    ap.add_argument('--save')
    ap.add_argument('--threads', type=int, default=0)
    a = ap.parse_args(argv)
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build(PARTS if a.parts == 'all' else a.parts.split(','), a.light)
    cams = setup(a)
    sc = bpy.context.scene
    print(f'建模 {time.time() - t0:.0f}s，物体 {len(sc.objects)}', flush=True)
    if a.save:
        sc.camera = cams[a.shot.split(',')[0]]
        p = pathlib.Path(a.save).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p), compress=True, relative_remap=True)
        print('存好', p)
        return
    base = sc.view_settings.exposure + a.ev
    for s in a.shot.split(','):
        sc.camera = cams[s]
        sc.view_settings.exposure = base + (SHOTS[s][5] if len(SHOTS[s]) > 5 else 0)      # 屋里暗，单独加曝光
        for o in sc.objects:
            if o.name.startswith('天光口'):
                o.hide_render = len(SHOTS[s]) < 6
        sc.render.resolution_x, sc.render.resolution_y = SHOTS[s][3]
        sc.render.resolution_percentage = a.scale
        sc.render.filepath = str(pathlib.Path(a.out).resolve() / f'{s}.png')
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f'{s} 渲染 {time.time() - t1:.0f}s', flush=True)


main()
