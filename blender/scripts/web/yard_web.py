"""整个院子的网页版：把 capture.py 拍好的各部分合起来，烘光，导出。

  python blender/scripts/web/yard_web.py --tmp 临时夹 [--scale .25] [--light dusk,dawn,noon,night,fire,lamp,tv] [--light-only] [--out web/public/models] [--quick]
"""
import argparse
import json
import os
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import bpy  # noqa: E402
import numpy as np  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--tmp', required=True)
ap.add_argument('--scale', type=float, default=1)
ap.add_argument('--light', default='dusk', help='逗号隔开：dawn 清晨 noon 正午 dusk 傍晚 night 夜里；fire 灶火 lamp 里屋的灯 tv 电视（能开关的单独一层）')
ap.add_argument('--light-only', action='store_true', help='模型贴图没动，只烘光')
ap.add_argument('--out', default='web/public/models')
ap.add_argument('--parts', default='')
ap.add_argument('--quick', action='store_true', help='光照图小、采样少，只看对不对')
ap.add_argument('--keep', default='', help='这几个区的光不重烘，用上回的（几何没动、只是别的区改了）')
ap.add_argument('--ghost', default='', help='去掉的件:它原来排在谁后头。光照格子给它留着，别的件的位置才不变，才能 --keep 沿用旧光')
ap.add_argument('--air', default=None, help='全景（天、各屋四周、玻璃映的景）只重拍这几张：sky env_yard env_west env_east env_kitchen glass；不写就全拍')
ap.add_argument('--threads', type=int, default=0)
a = ap.parse_args()
t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
from core.util import LAYOUT  # noqa: E402
from ground import yard_ground  # noqa: E402
from lighting import dusk, times  # noqa: E402
from web import parts, rig  # noqa: E402
from web.finish import Yard, to_web  # noqa: E402

H, K = LAYOUT['NORTH_HOUSE'], LAYOUT['KITCHEN']
FLOOR = H['floor']
P = Yard(a.tmp, a.scale)
J = {p: json.loads(f.read_text()) for p in (a.parts.split(',') if a.parts else parts.ALL) if (f := P.tmp / 'parts' / f'{p}.json').exists()}
print('有', ' '.join(J), '；还缺', ' '.join(p for p in parts.ALL if p not in J), flush=True)
names = [tuple(n) for j in J.values() for n in j['names']]
ghosts = [g for g in a.ghost.split(',') if g]
for g in ghosts:
    k = next(i for i, n in enumerate(names) if n[0] == g.split(':')[1])
    names.insert(k + 1, (g.split(':')[0], *names[k][1:]))
P.load(names)
sizes = dict(yard=4096, west=2048, east=2048, kitchen=2048, far=1024)
if a.quick:
    sizes = {k: v // 2 for k, v in sizes.items()}
pivots = [q for j in J.values() for q in j.get('pivots', [])]


def hinge(name, x, y, inward):
    """门扇绕哪根轴转，往哪边开（院子坐标）"""
    q = min(pivots, key=lambda q: np.hypot(q[1] - x, q[2] - y)) if pivots else [0, x, y, 0]
    return dict(name=name, at=[q[1], 0, -q[2]], inward=inward)


moving = []
for tag, r in (('西北屋', H['rooms'][0]['door']), ('东北屋', H['rooms'][1]['door'])):
    for s, k in (('左', -1), ('右', 1)):
        for n in (f'{tag}{s}扇', f'{tag}福{s}'):
            moving.append(hinge(n, r['x'] + k * r['width'] / 2, -H['rect']['z1'], [0, -1]))
spots = {k: v for j in J.values() for k, v in j.get('spots', {}).items()}
rigs = rig.build(P, spots) if '大黄' in spots else []
P.merge(sizes, [m['name'] for m in moving], [g.split(':')[0] for g in ghosts])
cast = P.leaves_in()
lamps = []


def lamp(name, kind, at, energy, color, size):
    l = bpy.data.lights.new(name, kind)
    l.energy, l.color = energy, color
    if kind == 'POINT':
        l.shadow_soft_size = size
    o = bpy.data.objects.new(name, l)
    o.location = at
    bpy.context.scene.collection.objects.link(o)
    lamps.append(o)
    return o


def sky(name):
    """换一档时间：太阳、天空、夜里的灯"""
    global doors
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT' or o.name.startswith('薄雾')]:
        bpy.data.objects.remove(o)
    lamps.clear()
    {'dusk': dusk.build, 'dawn': times.dawn, 'noon': times.noon, 'night': lambda: times.night(False)}[name]()         # 星星网页里自己画，拍全景会糊
    for o in [o for o in bpy.data.objects if o.name.startswith('薄雾')]:
        bpy.data.objects.remove(o)
    dusk.portals()
    doors = [o for o in bpy.data.objects if o.name.startswith('天光口')]
    if name == 'night':
        for c in bulbs:
            if not inner(c):                                                           # 里屋的灯要自己拉
                lamp('灯泡光', 'POINT', c, 48 * (.45 if c[0] < -4.4 and c[1] < 3 else 1), (1.0, .66, .34), .018)


bulbs = [list(c) for c in sorted({tuple(np.round(c, 4)) for j in J.values() for c in j['lamps']})]
inner = lambda c: -1.7 < c[0] < 1.6 and c[1] > 4


def layer(name):
    """能开关的光，单独一层：灶火、里屋的灯、电视。返回照得到哪几个区"""
    sky('noon')
    if name == 'fire':
        for l in {l['name']: l for j in J.values() for l in j['lights'] if l['name'].startswith('灶')}.values():
            lamp(l['name'], l['kind'], l['at'], l['energy'], l['color'], l['size'])
        return ['kitchen', 'yard']                                                     # 厨房的门洞算在院子里
    if name == 'lamp':
        lamp('灯泡光', 'POINT', next(c for c in bulbs if inner(c)), 48, (1.0, .66, .34), .018)
        return ['west', 'yard']
    V = next(p['V'] for p in P.list if p['name'] == '外_电视')                         # 电视朝南
    lo, hi = V.min(0), V.max(0)
    l = lamp('电视光', 'AREA', ((lo[0] * .6 + hi[0] * .4), lo[1] - .03, (lo[2] + hi[2]) / 2), 5, (.62, .78, 1.0), 0)
    l.data.shape, l.data.size, l.data.size_y = 'RECTANGLE', .30, .23
    l.rotation_euler = (-np.pi / 2, 0, 0)                                               # 灯朝自己的 -Z 照，转过来朝南，照进屋里；反了就全照在电视壳上
    return ['west']


if a.threads:
    bpy.context.scene.render.threads_mode, bpy.context.scene.render.threads = 'FIXED', a.threads
if os.environ.get('UV2'):                                                               # 只要展开数据，离线查光照图用
    import pickle
    pickle.dump([{k: p[k] for k in ('name', 'region', 'rect', 'cut', 'V', 'F', 'uv2')} for p in P.list], open(os.environ['UV2'], 'wb'))
    sys.exit()
print(f'合好 {time.time() - t0:.0f}s，挡光的叶子 {len(cast)}', flush=True)

def ground(x, z):
    """脚底下多高（院子坐标）"""
    r, k = H['rect'], K['rect']
    if r['x0'] < x < r['x1'] and z < r['z1']:
        return FLOOR
    if k['x0'] < x < k['x1'] and k['z0'] < z < k['z1']:
        return K['floor']
    return float(yard_ground.height(np.array([x]), np.array([-z]))[0])


def rect(name, x0, x1, z0, z1, y0=0, y1=3):
    return [name, round((x0 + x1) / 2, 3), round((z0 + z1) / 2, 3), round((x1 - x0) / 2, 3), round((z1 - z0) / 2, 3), 0]


def house_walls():
    """墙和门洞：门洞那段空着"""
    r, w, out = H['rect'], H['wall'], []
    cut = sorted((d['x'] - d['width'] / 2, d['x'] + d['width'] / 2) for d in (q['door'] for q in H['rooms']))
    x = r['x0']
    for c, d in cut + [(r['x1'], None)]:
        out.append(rect('南墙', x, c, r['z1'] - w, r['z1']))
        x = d
    out += [rect('后墙', r['x0'], r['x1'], r['z0'], r['z0'] + w), rect('西山墙', r['x0'], r['x0'] + w, r['z0'], r['z1']), rect('东山墙', r['x1'] - w, r['x1'], r['z0'], r['z1'])]
    out.append(rect('两屋隔墙', H['partitionX'] - .12, H['partitionX'] + .12, r['z0'], r['z1']))
    n = LAYOUT['WEST_ROOM']
    c = n['origin']['z'] + n['innerDoor']['z']
    out += [rect('里外屋隔墙', -1.62, -1.38, r['z0'], c - .4), rect('里外屋隔墙', -1.62, -1.38, c + .4, r['z1'])]
    r, d = K['rect'], K['door']
    out += [rect('厨房东墙', r['x1'] - w, r['x1'], r['z0'], d['z'] - d['width'] / 2), rect('厨房东墙', r['x1'] - w, r['x1'], d['z'] + d['width'] / 2, r['z1']),
            rect('厨房西墙', r['x0'], r['x0'] + w, r['z0'], r['z1']), rect('厨房北墙', r['x0'], r['x1'], r['z0'], r['z0'] + w), rect('厨房南墙', r['x0'], r['x1'], r['z1'] - w, r['z1'])]
    return out


out = pathlib.Path(a.out)
out.mkdir(parents=True, exist_ok=True)
stage = {}                                                                              # 座钟的针绕哪儿转、朝哪；电视的屏幕在哪；灶膛的火在哪
if '钟面' in spots:
    m = np.array(spots['钟面'])
    stage['clock'] = dict(at=to_web(m[:3, 3]), out=to_web(-m[:3, 1]), up=to_web(m[:3, 2]), was=[17, 6])
if '电视' in spots:
    m = np.array(spots['电视'])
    stage['tv'] = dict(at=to_web(m @ [-.062, 0, .365 / 2 + .014, 1]), out=to_web(-m[:3, 1]), right=to_web(m[:3, 0]), size=[.305, .245], bulge=[.016, .018], knob=to_web(m @ [.178, 0, .28, 1]))
stage['fire'] = [to_web(l['at']) for l in {l['name']: l for j in J.values() for l in j['lights'] if l['name'].startswith('灶')}.values()]
panes = []
for j in J.values():
    for b in j['glass']:
        c = np.array(b)
        lo, hi = c.min(0), c.max(0)
        d, m = hi - lo, (hi + lo) / 2
        ew = d[0] < d[1]                                                               # 面朝东西的（碗柜的推拉玻璃）
        front = [0, -1, 0] if not ew else [-1, 0, 0]
        panes.append(dict(at=to_web(m), w=float(max(d[0], d[1])), h=float(d[2]), rot=-np.pi / 2 if ew else 0, c=[float(v) for v in m], n=front, region='yard' if not ew else 'west'))
moving = [m for m in moving if any(p['name'] == m['name'] for p in P.list)]
walk = dict(solids=house_walls() + P.rects(ground) + [['影背墙', -3.3, 6.5, .215, 1.365, 0]], steps=dict(H['steps'], z=H['rect']['z1'], top=FLOOR),
            doors=[[q['door']['x'], H['rect']['z1'] - .12, 'z', q['door']['width']] for q in H['rooms']] + [[K['rect']['x1'] - .12, K['door']['z'], 'x', K['door']['width']], [-1.5, H['rect']['z0'] + .24 + LAYOUT['WEST_ROOM']['innerDoor']['z'], 'x', .8]])
where = [dict(at=to_web(c), inner=bool(inner(c))) for c in bulbs]
chimney = [K['chimney'][k] for k in ('x', 'top', 'z')]
w_, r_, k_, px = H['wall'], H['rect'], K['rect'], H['partitionX']                      # 几间屋里头的边界（x、z、y），网页拿来堵墙缝
boxes = [[x0, x1, r_['z0'] + w_, r_['z1'] - w_, FLOOR, H['height'] - .15] for x0, x1 in ((r_['x0'] + w_, -1.62), (-1.38, px - w_ / 2), (px + w_ / 2, r_['x1'] - w_))]
boxes.append([k_['x0'] + K['wall'], k_['x1'] - K['wall'], k_['z0'] + K['wall'], k_['z1'] - K['wall'], K['floor'], K['height'] - .12])
if a.light_only:
    info = json.loads((out / 'yard.json').read_text()) | dict(bulbs=where, chimney=chimney, rooms=boxes)
else:                                                                    # 形状、贴图没动，只烘光的时候不用再导出
    info = dict(regions=P.export(out), glass=[{k: v for k, v in p.items() if k not in 'cn'} for p in panes], walk=walk, moving=moving, bulbs=where, chimney=chimney, rooms=boxes, rigs=[r.out() for r in rigs], stage=stage)
(out / 'yard.json').write_text(json.dumps(info, ensure_ascii=False))
rooms = dict(west=(-3.4, 6.2, 1.9), east=(4.2, 6.2, 1.9), kitchen=(-5.5, .0, 1.5))
q = 2 if a.quick else 1
for name in a.light.split(','):
    per = {k: max(v // q, 8) for k, v in dict(yard=20 if name == 'night' else 14, west=160, east=96, kitchen=96, far=16).items()}
    if name in ('fire', 'lamp', 'tv'):
        rs = layer(name)
        P.bake_light(name, cast, per, lamps, (), a.keep.split(','), only=rs)
        P.save_layer(out, name, rs)
        continue
    sky(name)
    P.bake_light(name, cast, per, lamps, doors, a.keep.split(','))
    H_, k = times.HAZE[name]
    more = dict(haze=[c * k for c in H_], mist=times.MIST.get(name, [0, [1, 1, 1]]), smoke=times.SMOKE[name], bulbs=[to_web(o.location) for o in lamps])
    P.save_light(out, name, (-2.6, .8, 1.5), rooms, cast, lamps, panes, more=more, air=a.air and a.air.split(','))
print(f'全部 {time.time() - t0:.0f}s', flush=True)
