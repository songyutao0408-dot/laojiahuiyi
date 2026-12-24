"""把人装起来：身体、眼睛（之后还有衣服、头发）。"""
import bpy
import numpy as np

from characters import cast
from characters.human import data, group
from core.shapes import frame, put
from core.util import collection, grid_faces, mesh
from materials import people

SKIN = {'father': dict(img='human/skin_old_male.png', tan=(.74, .66, .58), red=.26, old=.6, sat=.68, wrinkle=1.0), 'mother': dict(img='human/skin_mid_female.png', tan=(.86, .80, .74), red=.24, old=.12, sat=.9, wrinkle=.35),
        'girl': dict(img='human/skin_young_female.png', tan=(.88, .82, .76), red=.2, sat=.95), 'boy6': dict(img='human/skin_young_male.png', tan=(.84, .76, .68), red=.24, sat=.95),
        'boy8': dict(img='human/skin_young_male.png', tan=(.76, .67, .58), red=.22, sat=.95)}


def bare(sleeve, leg):
    """露在外面的地方：头脖子、袖口以下的胳膊、裤腿以下的腿。躯干、大腿一律不生成（衣服里头是空的）。
    sleeve / leg：袖子、裤腿盖到哪（0 肩/胯 … 1 手腕/脚踝），短袖里头的上臂留一截，免得袖口空着；大腿至少盖过一半"""
    z = data()
    sleeve, leg = max(sleeve - .06, .20), max(leg, .32)
    V, B = z['V'], z['B']
    lead = z['W_i'][np.arange(len(V)), z['W_w'].argmax(1)]
    H = np.array([V[i].mean(0) if len(i) else np.zeros(3) for i in z['head']])
    ok = (V[:, 1] > H[B['neck01']][1] - 1.0) & (np.abs(V[:, 0]) < 1.05)                # 领口里露出来的锁骨一带
    for i, n in enumerate(map(str, z['bones'])):
        m = lead == i
        if n.startswith(('head', 'neck', 'jaw', 'eye', 'oris', 'orbic', 'ocul', 'levat', 'special', 'tempor', 'risor', 'tongue', 'finger', 'metac', 'wrist', 'toe', 'foot')):
            ok |= m
        for part, (p, q), lim in (('arm', ('upperarm01', 'wrist'), sleeve), ('leg', ('upperleg01', 'foot'), leg)):
            if n.startswith(('upperarm', 'lowerarm') if part == 'arm' else ('upperleg', 'lowerleg')):
                a, b = H[B[f'{p}.{n[-1]}']], H[B[f'{q}.{n[-1]}']]
                ok |= m & (((V - a) @ (b - a)) / ((b - a) @ (b - a)) > lim - .06)
    return ok


def shod(h, name):
    """鞋里头的脚趾、脚背不要；父亲插在兜里的手指头也不要"""
    from characters.dress import foot_frame
    z = data()
    ok = np.ones(len(h.V), bool)
    if name != 'boy6':
        for s in 'LR':
            fr = foot_frame(h, s)
            q = (h.V - fr['o']) @ fr['M']
            ok &= ~((q[:, 0] > fr['L'] * (.50 if name == 'father' else .63)) & (q[:, 2] < .10) & (q[:, 2] > -.05) & (np.abs(q[:, 1]) < .12))
    if name == 'father':
        lead = z['W_i'][np.arange(len(h.V)), z['W_w'].argmax(1)]
        ok &= ~np.isin(lead, [i for n, i in z['B'].items() if n.startswith(('finger2', 'finger3', 'finger4', 'finger5')) and n.endswith('.L')])
    return ok


def body_mesh(name, V, sleeve, leg, ok, h):
    F, FU = group('body')
    k = (bare(sleeve, leg) & ok)[F].all(1)
    F, FU = F[k], FU[k]
    used, inv = np.unique(F, return_inverse=True)
    e = (h.j('eye.L') + h.j('eye.R')) / 2                                         # 脸上的位置：以两眼中间为原点、眼到眼的一半为 1
    q = (h.V[used] - e) / abs(h.j('eye.L')[0])
    me = mesh(name, V[used], inv.reshape(F.shape), attrs={'脸x': q[:, 0], '脸y': q[:, 1], '脸z': q[:, 2]})
    uv = me.uv_layers.new(name='UVMap') if not me.uv_layers else me.uv_layers[0]
    uv.data.foreach_set('uv', data()['UV'][FU].reshape(-1).astype('float32'))
    return me, h.V[used]


def eyes(h, V, col, f, name):
    """两只眼珠，跟着头转"""
    for s, g in (('L', 'helper-l-eye'), ('R', 'helper-r-eye')):
        i = np.unique(group(g)[0])
        c = V[i].mean(0)
        R = np.linalg.norm(V[i] - c, axis=1).max() * .985
        A, T = np.meshgrid(np.linspace(0, 2 * np.pi, 48), np.linspace(.001, np.pi - .001, 32), indexing='ij')
        P = np.stack([np.sin(T) * np.cos(A), -np.cos(T), np.sin(T) * np.sin(A)], -1)
        P = P * R * (1 + .10 * np.exp(-(T / .42) ** 4))[..., None]                 # 角膜鼓一点
        Q = h.R[data()['B']['eye.' + s]] if h.G is None and hasattr(h, 'R') else np.eye(3)
        o = put('眼珠', mesh('眼珠', P, grid_faces(48, 32, flip=True)), people.eye(f'眼珠{name}', R), col, f, tuple(c))
        import mathutils
        o.rotation_mode = 'QUATERNION'
        o.rotation_quaternion = mathutils.Matrix(Q.tolist()).to_quaternion()




FINE = int(__import__('os').environ.get('FINE', 0))                              # 1：近景用，衣服、皮肤再细分一次（多占两三 GB 内存）
ASSETS = __import__('pathlib').Path(__file__).resolve().parents[2] / 'assets' / 'people'
COVER = {'father': (.95, .95), 'mother': (.52, .90), 'girl': (.28, .40), 'boy6': (.28, .40), 'boy8': (.28, .42)}      # 袖子、裤腿盖到哪


def garment(name, d, k, mat, col, f, thick=.0016, levels=FINE, height=None):
    """读一件模拟好的衣服；uv 接缝处按面展开"""
    P, F, uv = d[f'{k}_P'], d[f'{k}_F'], d[f'{k}_UV']
    me = mesh(f'{name}{k}', P, F)
    L = uv[F]
    w = np.abs(L[:, :, 0].max(1) - L[:, :, 0].min(1)) > .22                       # 跨过后背缝的面
    if w.any():
        q = L[w]
        per = np.where(d[f'{k}_part'][F[w]].max(1) == 1, .055, np.where(d[f'{k}_part'][F[w]].max(1) == 2, .085, .165)) * 2 * np.pi * (height or cast.PEOPLE[name]['height']) / 1.7
        lo = q[:, :, 0] < q[:, :, 0].mean(1, keepdims=True)
        q[:, :, 0] += lo * per[:, None]
        L[w] = q
    pt = d[f'{k}_part'][F]
    for i in np.nonzero(pt.min(1) != pt.max(1))[0]:                               # 袖窿上的面：跟着多数的那一边
        j = pt[i] == np.bincount(pt[i]).argmax()
        L[i] = L[i][j].mean(0)
    lay = me.uv_layers.new(name='布面') if not me.uv_layers else me.uv_layers[0]
    lay.data.foreach_set('uv', L.reshape(-1).astype('float32'))
    o = put(f'{name}{k}', me, mat, col, f)
    if levels:
        s = o.modifiers.new('细分', 'SUBSURF')
        s.levels = s.render_levels = levels
    s = o.modifiers.new('厚', 'SOLIDIFY')
    s.thickness, s.offset = thick, 1
    return o


def person(name, f, col):
    from characters import wear
    from characters.hair import Head
    from characters.poses import set_pose
    h = cast.person(name)
    set_pose(h, name)
    V = h.skin()
    me, rest = body_mesh('身体' + name, V, *COVER[name], shod(h, name), h)
    Head(h).scalp(me, rest, wear.LINE[name])
    o = put('身体', me, people.skin('皮肤' + name, **SKIN[name]), col, f)
    s = o.modifiers.new('细分', 'SUBSURF')
    s.levels = s.render_levels = 1 + FINE
    eyes(h, V, col, f, name)
    from characters.garments import tidy
    d = dict(np.load(ASSETS / f'{name}.npz'))
    for k in [k[:-2] for k in d if k.endswith('_P')]:
        d[k + '_P'] = tidy(d[k + '_P'], d[k + '_F'], rest=d[k + '_R']).astype('float32')
    getattr(wear, name)(h, o, d, col, f)
    return h


def preview(name, loc, posed=True):
    col = collection('人_' + name)
    return person(name, frame('人_' + name, col, loc, 0), col)
