"""把人装起来：身体、眼睛（之后还有衣服、头发）。"""
import bpy
import numpy as np

from characters import cast
from characters.human import data, group
from core.shapes import frame, put
from core.util import collection, grid_faces, mesh
from materials import people

SKIN = {'father': dict(img='human/skin_young_male.png', tan=(.66, .535, .42), red=.28, sat=.80), 'mother': dict(img='human/skin_young_female.png', tan=(.90, .84, .78), red=.18, sat=.95),
        'girl': dict(img='human/skin_young_female.png', tan=(.88, .82, .76), red=.2, sat=.95), 'boy6': dict(img='human/skin_young_male.png', tan=(.84, .76, .68), red=.24, sat=.95),
        'boy8': dict(img='human/skin_young_male.png', tan=(.76, .67, .58), red=.22, sat=.95)}


def bare(sleeve, leg):
    """露在外面的地方：头脖子、袖口以下的胳膊、裤腿以下的腿。躯干、大腿一律不生成（衣服里头是空的）。
    sleeve / leg：袖子、裤腿盖到哪（0 肩/胯 … 1 手腕/脚踝），短袖、挽袖的胳膊一直长到肩膀，袖口里才不会看见断茬；大腿至少盖过一半"""
    z = data()
    sleeve, leg = (sleeve - .06 if sleeve > .9 else .07), max(leg, .32)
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
COVER = {'father': (.95, .95), 'mother': (.30, .90), 'girl': (.28, .40), 'boy6': (.28, .40), 'boy8': (.28, .42)}      # 袖子、裤腿盖到哪


def garment(name, d, k, mat, col, f, thick=.0016, levels=FINE, height=None):
    """读一件模拟好的衣服；uv 接缝处按面展开"""
    P, F, uv = d[f'{k}_P'], d[f'{k}_F'], d[f'{k}_UV']
    me = mesh(f'{name}{k}', P, F)
    L = uv[F]
    w = np.abs(L[:, :, 0].max(1) - L[:, :, 0].min(1)) > .22                       # 跨过后背缝的面
    if w.any():
        q = L[w]
        per = np.where(d[f'{k}_part'][F[w]].max(1) == 1, .055, np.where(d[f'{k}_part'][F[w]].max(1) == 2, .085, .165)) * 2 * np.pi * (height or cast.PEOPLE[name]['height']) / 1.7
        if k == '裙摆':                                                          # 裙摆比腰围大，按它自己一圈有多长
            per = np.full(len(q), uv[:, 0].max() - uv[:, 0].min() + np.median(np.ptp(L[~w][:, :, 0], axis=1)))
        lo = q[:, :, 0] < q[:, :, 0].mean(1, keepdims=True)
        q[:, :, 0] += lo * per[:, None]
        L[w] = q
    pt = d[f'{k}_part'][F]
    j = (np.ptp(L[:, :, 1], axis=1) > .1) & (pt.max(1) == 0)                      # 前后片接缝（腋下到下摆）：按高度接上
    L[j, :, 1] = d[f'{k}_R'][F[j]][:, :, 2]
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


STOOL = {'mother': (0, .045, .170, .095), 'boy6': (0, 0, .23, .10)}                  # 坐的板面：中心 x、y，半宽、半深


def settled(name, d, k):
    """模拟好的布：理平碎褶；坐着的人，屁股底下的布压平在板面上"""
    from characters.garments import hem, tidy
    from characters.poses import SEAT
    P = tidy(d[k + '_P'], d[k + '_F'], rest=d[k + '_R'])
    if (name, k) == ('mother', '衬衫'):
        P = hem(P, d[k + '_R'], d[k + '_F'], d[k + '_part'], (d['裤子_P'], d['裤子_F']))
    if name in STOOL:
        x, y, a, b = STOOL[name]
        top = SEAT[name] + .0015
        q = np.maximum(np.abs(P[:, 0] - x) - a, np.abs(P[:, 1] - y) - b)             # 板面外头负得越多越靠里
        sink = top - P[:, 2]
        m = (sink > 0) & (sink < .07) & (q < .03)
        P[m, 2] += sink[m] * np.clip(1 - np.maximum(q[m], 0) / .03, 0, 1)
    return P


HIDE = {'father': (.90, .88), 'mother': (.45, .86), 'girl': (.20, 0), 'boy6': (.22, .36), 'boy8': (.25, .40)}      # 到哪儿为止皮肤全在布底下


def under(name, h, V, d, gap=.004):
    """袖子、裤腿里头的皮肤往里收，别从布上顶出来。返回 (收好的点, 原来顶出来多少个点)"""
    from mathutils.bvhtree import BVHTree

    from characters.garments import limb
    V, z = V.copy(), data()
    lead = z['W_i'][np.arange(len(V)), z['W_w'].argmax(1)]
    bone = np.array([str(b).split('0')[0] for b in z['bones']])[lead]
    body = np.zeros(len(V), bool)
    body[np.unique(group('body')[0])] = True
    body &= bare(*COVER[name])                                                    # 只管真生成出来的皮肤
    out = 0
    for part, lim, names in (('arm', HIDE[name][0], ('upperarm', 'lowerarm')), ('leg', HIDE[name][1], ('upperleg', 'lowerleg'))):
        ks = [k[:-2] for k in d if k.endswith('_P') and (part == 'arm') == ('裤' not in k) and k[:2] != '裙摆']
        if not lim or not ks:
            continue
        t = limb(h, h.V, part)[0]
        tree = {k: BVHTree.FromPolygons(d[k + '_P'].tolist(), d[k + '_F'].tolist()) for k in ks}
        for i in np.nonzero(body & np.isin(bone, names) & (t < lim))[0]:
            for k in ks:
                q, n, _, g = tree[k].find_nearest(V[i], .05)
                if q is None:
                    continue
                s = (V[i] - np.array(q)) @ np.array(n)
                out += s > .005
                for _ in range(4):                                             # 皱褶里要多收几回
                    if s <= -gap * .9:
                        break
                    V[i] -= np.array(n) * (s + gap)
                    q, n, _, g = tree[k].find_nearest(V[i])
                    s = (V[i] - np.array(q)) @ np.array(n)
    return V, out


SLIT = ((.135, .030), (.196, -.085))                                              # 左裤兜口：两头的（横向位置，比胯高多少），站直时量


def pocket(h, V, d, side='L'):
    """左手插兜：兜口斜线前头的手收到裤子底下，裤子在手背那儿鼓起来一点"""
    from mathutils.bvhtree import BVHTree

    from characters.garments import normals
    P, R, F = d['裤子_P'].astype(float), d['裤子_R'], d['裤子_F']
    z = data()
    lead = z['W_i'][np.arange(len(V)), z['W_w'].argmax(1)]
    hand = np.nonzero(np.isin(lead, [i for b, i in z['B'].items() if b.endswith('.' + side) and b.startswith(('wrist', 'metac', 'finger'))]))[0]
    zj = h.j('upperleg01.L')[2]
    (x0, z0), (x1, z1) = SLIT
    front = lambda x, y: (x < np.interp(y, [z1, z0], [x1, x0]) + .003) | (y < z1)                  # 兜口斜线朝前、朝下那边
    k = (h.at(f'finger2-1.{side}') + h.at(f'finger4-1.{side}') + h.at(f'wrist.{side}')) / 3
    N = normals(P, F)
    g = np.exp(-(np.linalg.norm(P - k, axis=1) / .055) ** 2) * front(R[:, 0] - .004, R[:, 2] - zj) * (R[:, 0] > 0)
    P = P + N * (.026 * g)[:, None]
    d['裤子_P'] = P.astype('float32')
    T = BVHTree.FromPolygons(P.tolist(), F.tolist())
    for i in hand:
        for _ in range(4):
            q, n, f, _ = T.find_nearest(V[i])
            s = (V[i] - np.array(q)) @ np.array(n)
            if s < -.004 or not front(R[F[f], 0].mean(), R[F[f], 2].mean() - zj):
                break
            V[i] -= np.array(n) * (s + .005)
    return V


def person(name, f, col):
    from characters import wear
    from characters.hair import Head
    from characters.poses import set_pose
    h = cast.person(name)
    set_pose(h, name)
    d = dict(np.load(ASSETS / f'{name}.npz'))
    for k in [k[:-2] for k in d if k.endswith('_P')]:
        d[k + '_P'] = settled(name, d, k).astype('float32')
    V, _ = under(name, h, h.skin(), d)
    if name == 'father':
        V = pocket(h, V, d)
    me, rest = body_mesh('身体' + name, V, *COVER[name], shod(h, name), h)
    Head(h).scalp(me, rest, wear.LINE[name])
    o = put('身体', me, people.skin('皮肤' + name, **SKIN[name]), col, f)
    s = o.modifiers.new('细分', 'SUBSURF')
    s.levels = s.render_levels = 1 + FINE
    eyes(h, V, col, f, name)
    getattr(wear, name)(h, o, d, col, f)
    return h


def preview(name, loc, posed=True):
    col = collection('人_' + name)
    return person(name, frame('人_' + name, col, loc, 0), col)
