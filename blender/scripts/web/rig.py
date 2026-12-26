"""给会动的东西装骨头：每件低模的点记下跟着哪几根骨头走、各跟几成。骨头和动作都交给网页（web/src/act.js）。

骨头全用世界坐标，静止时都不带转角，所以网页里转多少就是“比原来的姿势多转多少”。
只加两组属性，不动形状，也不动光照图的排布，烘好的光还能用。
"""
import re

import numpy as np

from core.util import LAYOUT

MAX = 4


def web(p):
    p = np.asarray(p, float)
    return np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1)


class Rig:
    """一个会动的东西。at：骨头的根在哪（自己的坐标），parent：接在谁上"""
    def __init__(self, name, frame):
        self.name, self.M = name, np.asarray(frame, float)
        self.bones, self.idx, self.info = [], {}, {}

    def bone(self, name, at, parent=None):
        self.idx[name] = len(self.bones)
        self.bones.append(dict(n=name, p=self.idx[parent] if parent else -1, at=[float(v) for v in np.asarray(at, float)]))
        return self

    def world(self, X):
        return np.asarray(X, float) @ self.M[:3, :3].T + self.M[:3, 3]

    def local(self, X):
        return (np.asarray(X, float) - self.M[:3, 3]) @ np.linalg.inv(self.M[:3, :3]).T

    def out(self):
        return dict(name=self.name, bones=[dict(n=b['n'], p=b['p'], at=[round(float(v), 5) for v in web(self.world(b['at']))]) for b in self.bones],
                    frame=dict(at=[round(float(v), 5) for v in web(self.M[:3, 3])], m=[[round(float(v), 6) for v in web(self.M[:3, i])] for i in range(3)]), **self.info)


def put(p, rig, W):
    """W：每个点跟每根骨头几成（n, 骨头数）→ 留最大的四根"""
    W = np.asarray(W, float)
    k = min(MAX, W.shape[1])
    i = np.argsort(-W, 1)[:, :k]
    w = np.take_along_axis(W, i, 1)
    w[w < .02 * w.max(1, keepdims=True)] = 0
    w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
    I, V = np.zeros((len(W), MAX)), np.zeros((len(W), MAX))
    I[:, :k], V[:, :k] = i * (w > 0), w
    p['bone'], p['weight'], p['actor'] = I, V, rig.name


def only(p, rig, name):
    W = np.zeros((len(p['V']), len(rig.bones)))
    W[:, rig.idx[name]] = 1
    put(p, rig, W)


def tree(X):
    from mathutils.kdtree import KDTree
    t = KDTree(len(X))
    for i, x in enumerate(X):
        t.insert(x.tolist(), i)
    t.balance()
    return t


def near(X, Q, W, k=5, soft=.004):
    """每个点取最近 k 个参照点的权重，近的多算"""
    t = tree(Q)
    out = np.zeros((len(X), W.shape[1]))
    for i, x in enumerate(X):
        r = t.find_n(x.tolist(), k)
        d = np.array([q[2] for q in r])
        a = 1 / (d - d[0] + soft)
        out[i] = a @ W[[q[1] for q in r]] / a.sum()
    return out


def lumps(p):
    """连在一起的算一块：返回每个点是第几块"""
    q, inv = np.unique(np.round(p['V'], 4), axis=0, return_inverse=True)
    inv = inv.ravel()
    F = inv[p['F']]
    lab = np.arange(len(q))
    while True:
        m = lab[F].min(1)
        new = lab.copy()
        for k in range(3):
            np.minimum.at(new, F[:, k], m)
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    return np.unique(lab, return_inverse=True)[1].ravel()[inv]


ease = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


# ------------------------------------------------------------------ 人
def mine(b):
    """MakeHuman 的一百多根骨头并成二十来根"""
    s = '.' + b[-1] if b[-2:] in ('.L', '.R') else ''
    n = b.split('.')[0]
    for heads, to in ((('root', 'pelvis', 'spine05'), 'root'), (('spine04', 'spine03'), 'spine'), (('spine02', 'spine01', 'breast', 'clavicle', 'shoulder'), 'chest'), (('neck',), 'neck'),
                      (('upperarm',), 'uarm'), (('lowerarm',), 'larm'), (('wrist', 'metacarpal', 'finger'), 'hand'), (('upperleg',), 'uleg'), (('lowerleg',), 'lleg'), (('foot', 'toe'), 'foot')):
        if n.startswith(heads):
            return to + (s if to in ('uarm', 'larm', 'hand', 'uleg', 'lleg', 'foot') else '')
    return 'head'


def person(name, frame, extra=None):
    from characters import build, cast
    from characters.human import data
    from characters.poses import set_pose
    h = set_pose(cast.person(name), name)
    z = data()
    R = Rig(name, frame)
    R.bone('root', h.at('root')).bone('spine', h.at('spine04'), 'root').bone('chest', h.at('spine02'), 'spine').bone('neck', h.at('neck01'), 'chest').bone('head', h.at('head'), 'neck')
    for s in 'LR':
        R.bone(f'uarm.{s}', h.at(f'upperarm01.{s}'), 'chest').bone(f'larm.{s}', h.at(f'lowerarm01.{s}'), f'uarm.{s}').bone(f'hand.{s}', h.at(f'wrist.{s}'), f'larm.{s}')
        R.bone(f'uleg.{s}', h.at(f'upperleg01.{s}'), 'root').bone(f'lleg.{s}', h.at(f'lowerleg01.{s}'), f'uleg.{s}').bone(f'foot.{s}', h.at(f'foot.{s}'), f'lleg.{s}')
    to = np.array([R.idx[mine(str(b))] for b in z['bones']])
    B = np.zeros((len(h.V), len(R.bones)))
    for k in range(z['W_i'].shape[1]):
        np.add.at(B, (np.arange(len(B)), to[z['W_i'][:, k]]), z['W_w'][:, k])
    X = h.skin()
    d = np.load(build.ASSETS / f'{name}.npz')
    cp, cw = [], []
    from characters.human import group
    tight = np.unique(np.concatenate([group('body')[0].ravel(), group('helper-tights')[0].ravel()]))
    for k in [k[:-2] for k in d if k.endswith('_P')]:                                  # 衣服：按没摆姿势之前（胳膊张着）离哪儿近算，胳膊贴着身子也不会串
        w = near(d[k + '_R'][::2], h.V[tight], B[tight], 6)
        if k == '裙摆':                                                                # 裙摆盖在两腿上，跟着胯走
            w = np.zeros_like(w)
            w[:, 0] = 1
        cp.append(d[k + '_P'][::2])
        cw.append(w)
    body = np.unique(group('body')[0])
    sole = np.isin(B[body].argmax(1), [R.idx[f'{q}.{s}'] for q in ('foot', 'lleg') for s in 'LR'])
    R.skin = X[body], B[body]
    R.cloth = np.concatenate(cp + [X[body][sole]]), np.concatenate(cw + [B[body][sole]])
    R.h = h
    R.info['kind'] = '人'
    return R


def tucked(p, R, V):
    """减面以后袖子头的尖角戳到袖口外面，看着像锯齿：把塞在袖口里的那一截往里收"""
    lab, out = lumps(p), V.copy()
    for s in 'LR':
        o, e = (np.array(R.world(R.bones[R.idx[f'{q}.{s}']]['at'])) for q in ('hand', 'larm'))
        a = (e - o) / np.linalg.norm(e - o)
        t = (V - o) @ a
        r = V - o - t[:, None] * a
        near_ = (np.linalg.norm(r, axis=1) < .075) & (np.abs(t) < .06)
        big = [c for c in np.unique(lab[near_]) if (lab == c).sum() > 200]
        cuffs = [c for c in np.unique(lab[near_]) if (lab == c).sum() <= 200]
        if not big or not cuffs:
            continue
        top = max(t[lab == c].max() for c in cuffs)
        k = near_ & np.isin(lab, big) & (t < top + .004)
        out[k] -= r[k] * .24
        k = near_ & np.isin(lab, cuffs) & (t > .012)
        out[k] += r[k] * .05
        print(f'  袖口 {s}：收了 {int((near_ & np.isin(lab, big) & (t < top + .004)).sum())} 个点', flush=True)
    return out


HAIR = ('发壳', '发', '刘海', '睫毛', '头绳', '红头绳', '红头绳结')


def dress(P, R):
    """一个人身上的各件"""
    n = R.name
    for p in P.list + P.inst:
        if not p['name'].startswith(n) or p['name'].endswith('凳'):
            continue
        k = p['name'][len(n):]
        V = p['V'] if not len(p.get('M', ())) else p['V'] @ p['M'][0][:3, :3].T + p['M'][0][:3, 3]
        X = R.local(V)
        if k in HAIR:
            only(p, R, 'head')
        elif k == '身':
            put(p, R, near(X, *R.skin, 4))
        elif k in ('衣', '扣'):
            W = near(X, *R.cloth, 6)
            put(p, R, W)
            if n == 'father' and k == '衣':
                p['show'] = tucked(p, R, V)
        elif '手里的柴' in k:
            only(p, R, 'hand.R')
        elif '搓着的衣服' in k:                                                         # 上半截攥在手里跟着手走，下半截泡在水里不动
            z = np.clip((X[:, 2] - .150) / .13, 0, 1)
            W = np.zeros((len(X), len(R.bones)))
            W[:, R.idx['cloth']], W[:, 0] = ease(z, 0, 1), 1 - ease(z, 0, 1)
            put(p, R, W)


# ------------------------------------------------------------------ 动物
def dog(frame):
    from animals.dog import HC, head
    R = Rig('大黄', frame)
    R.bone('body', (0, .1, .1)).bone('chest', (0, 0, .33), 'body').bone('neck', (0, -.022, .470), 'body').bone('head', HC, 'neck')
    for s, x in (('L', 1), ('R', -1)):
        R.bone(f'ear.{s}', head((x * .046, .012, .055)), 'head').bone(f'lid.{s}', (0, 0, 0), 'head').bone(f'low.{s}', (0, 0, 0), 'head').bone(f'eye.{s}', (0, 0, 0), 'head').bone(f'ball.{s}', (0, 0, 0), f'eye.{s}')
    a = np.linspace(0, 1, 13)
    th = -1.9 + a * 5.0
    T = np.stack([.035 * a, .285 + .070 * np.cos(th) * (1 - .30 * a) - .02 + .02 * a, .165 + .078 * np.sin(th) * (1 - .25 * a)], -1)
    T = np.r_[[(0, .215, .105)], T]                                                    # 和 dog.py 的尾巴一条线
    R.tail = T
    for i, k in enumerate((0, 3, 6, 9)):
        R.bone(f'tail{i}', T[k], f'tail{i - 1}' if i else 'body')
    import animals.dog as D
    c = D.clay()
    for s, x in (('L', 1), ('R', -1)):
        for q in ('lid', 'low', 'eye', 'ball'):
            R.bones[R.idx[f'{q}.{s}']]['at'] = [float(v) for v in D.EYE * [x, 1, 1]]
    R.eye = D.EYE
    R.info.update(kind='狗', eye=[round(float(v), 5) for v in web(R.world(D.EYE))], top=[round(float(v), 5) for v in web(R.world(head((0, .01, .085))))])
    R.clay = c
    return R


def furry(P, R):
    from animals.dog import HC, PITCH
    t = np.radians(PITCH)
    Q = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    D = [np.linalg.norm(b - a) for a, b in zip(R.tail[:-1], R.tail[1:])]
    along = np.r_[0, np.cumsum(D)]
    for p in P.list + P.inst:
        if not p['name'].startswith(('大黄', '狗胡子')):
            continue
        X = R.local(p['V'])
        n = len(X)
        W = np.zeros((n, len(R.bones)))
        q = (X - HC) @ Q.T                                                              # 头自己的坐标（平视）
        # 头和脖子：沿脖子那条线过渡
        s = (X - [0, -.022, .470]) @ (HC - [0, -.022, .470]) / np.linalg.norm(HC - [0, -.022, .470])
        front = (X[:, 1] < .10) & (X[:, 2] > .33)
        kn = ease(s, -.045, .065) * front
        kh = np.maximum(ease(s, .055, .135), ease(-q[:, 1], .02, .07) * ease(q[:, 2], -.09, -.05)) * front
        W[:, R.idx['head']] = kh
        W[:, R.idx['neck']] = kn * (1 - kh)
        # 尾巴
        d, u = np.full(n, 9.0), np.zeros(n)
        for i in range(len(R.tail) - 1):
            a, b = R.tail[i], R.tail[i + 1]
            f = np.clip((X - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            g = np.linalg.norm(X - a - f[:, None] * (b - a), axis=1)
            m = g < d
            d[m], u[m] = g[m], (along[i] + f * D[i])[m]
        kt = (1 - ease(d, .046, .062)) * ease(u, .0, .07) * (X[:, 1] > .16) * (X[:, 2] < .32)
        at = along[[0, 3, 6, 9]]
        lap = np.stack([ease(u, a - .02, a + .05) for a in at], -1)
        lap[:, 0] = 1
        for i in range(4):
            W[:, R.idx[f'tail{i}']] = kt * lap[:, i] * (1 - (lap[:, i + 1] if i < 3 else 0))
        rest = np.clip(1 - W.sum(1), 0, 1)
        ch = rest * ease(X[:, 2], .16, .30) * (1 - ease(X[:, 1], .04, .16))
        W[:, R.idx['chest']], W[:, R.idx['body']] = ch, rest - ch
        # 耳朵、眼皮：从头上分出来
        lab = lumps(p) if p in P.list else None
        for k, x in (('L', 1), ('R', -1)):
            e = ease(q[:, 2], .058, .080) * (q[:, 0] * x > .018) * (np.abs(q[:, 1]) < .05)
            for name, w in ((f'ear.{k}', e),):
                j = W[:, R.idx['head']] * w
                W[:, R.idx['head']] -= j
                W[:, R.idx[name]] += j
            E = X - R.eye * [x, 1, 1]
            r = np.linalg.norm(E, axis=1)
            up = E @ (Q.T @ [0, 0, 1])
            ball = np.zeros(n, bool)
            if lab is not None:                                                          # 眼珠是单独一块，不跟着眼皮
                for c in np.unique(lab[r < .016]):
                    ball |= (lab == c) if (r[lab == c] < .0145).all() else False
            W[ball] = 0                                                                  # 眯眼的时候眼珠压扁成一条缝
            W[ball, R.idx[f'ball.{k}']] = 1
            w = np.exp(-(np.maximum(r - .012, 0) / .008) ** 2) * ~ball
            for name, ww in ((f'lid.{k}', w * ease(up, -.001, .005)), (f'low.{k}', w * ease(-up, -.001, .005))):
                j = W[:, R.idx['head']] * ww
                W[:, R.idx['head']] -= j
                W[:, R.idx[name]] += j
        put(p, R, W)


def pig(name, frame, lie):
    R = Rig(name, frame)
    z = -.150 if lie else 0
    hd = np.array([0, -.500, .200 if lie else .400])
    t = np.radians(8 if lie else 34)
    M = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    R.H = lambda *p: M @ np.array(p) + hd
    R.hd, R.m, R.lie = hd, M, lie
    R.bone('body', (0, .1, .2)).bone('belly', (0, .05, .36 + z), 'body').bone('neck', (0, -.330, .430 + z), 'body').bone('head', R.H(0, .05, .02), 'neck')
    for s, x in (('L', 1), ('R', -1)):
        R.bone(f'ear.{s}', R.H(x * .064, 0, .070), 'head')
    R.bone('tail', (0, .470, .49 - (.15 if lie else 0)), 'body')
    R.info['kind'] = '猪'
    return R


def porky(P, R, i):
    from animals.pig import ear
    E = np.concatenate([ear(R.H, s, R.lie)[0] for s in (1, -1)])
    T = tree(E)
    for p in P.list + P.inst:
        if p['name'] not in (f'猪{i}', f'猪毛{i}') and not re.fullmatch(f'猪毛{i}\\d*', p['name']):
            continue
        X = R.local(p['V'])
        W = np.zeros((len(X), len(R.bones)))
        q = (X - R.hd) @ R.m
        low = 1 if not R.lie else ease(X[:, 2], .05, .12)                                # 趴着的，前腿伸到头底下，不能跟着头走
        h = ease(-q[:, 1], -.075, .005) * low
        nk = ease(-X[:, 1], .27, .43) * low * (ease(X[:, 2], .26, .36) if not R.lie else 1)
        de = np.array([T.find(x.tolist())[2] for x in X])
        u = q[:, 1] + .02
        e = (de < .009) * ease(-u, .01, .07)
        W[:, R.idx['head']] = h * (1 - e)
        for s, x in (('L', 1), ('R', -1)):
            W[:, R.idx[f'ear.{s}']] = h * e * (q[:, 0] * x > 0)
        W[:, R.idx['neck']] = nk * (1 - h)
        rest = np.clip(1 - W.sum(1), 0, 1)
        t = rest * ease(X[:, 1], .474, .492) * (np.abs(X[:, 0]) < .05)
        W[:, R.idx['tail']] = t
        rest = rest - t
        r = np.linalg.norm((X - [0, .05, .36 + (-.15 if R.lie else 0)]) / [.22, .34, .26], axis=1)
        b = rest * (1 - ease(r, .75, 1.25)) * ease(X[:, 2], .12, .26)
        W[:, R.idx['belly']], W[:, R.idx['body']] = b, rest - b
        put(p, R, W)


def rooster(frame):
    R = Rig('大公鸡', frame)
    R.bone('foot', (0, .01, .0)).bone('body', (0, .012, .215), 'foot').bone('neck0', (0, -.070, .360), 'body').bone('neck1', (0, -.105, .440), 'neck0').bone('head', (0, -.118, .530), 'neck1').bone('tail', (0, .130, .360), 'body')
    for s, x in (('L', 1), ('R', -1)):
        R.bone(f'wing.{s}', (x * .062, -.055, .335), 'body')
    R.info['kind'] = '公鸡'
    return R


def cocky(P, R):
    for p in P.list + P.inst:
        if p['name'] != '大公鸡':
            continue
        X = R.local(p['V'])
        W = np.zeros((len(X), len(R.bones)))
        x, y, z = X.T
        head = ease(z, .518, .545) * (y < .0)
        n1 = ease(z, .425, .475) * (y < .02) * (1 - head)
        s = (X - [0, -.040, .330]) @ np.array([0, -.35, .94])
        n0 = ease(s, .0, .075) * (y < .05) * (1 - head - n1)
        leg = 1 - ease(z, .150, .215)
        lab = lumps(p)
        w = np.zeros((len(X), 2))
        for c in np.unique(lab):                                                        # 翅膀上的羽毛：一片一片整片算
            m = lab == c
            a = X[m]
            if len(a) < 200 and abs(a[:, 0]).min() > .055 and a[:, 2].min() > .24 and a[:, 1].min() > -.075 and a[:, 2].mean() < .36:
                w[m, 0 if a[0, 0] > 0 else 1] = 1
        tail = ease(y, .135, .20) * ease(z, .28, .34)
        rest = np.clip(1 - head - n1 - n0 - leg - tail, 0, 1)
        for i, k in enumerate('LR'):
            W[:, R.idx[f'wing.{k}']] = rest * w[:, i]
        for k, v in (('head', head), ('neck1', n1), ('neck0', n0), ('foot', leg), ('tail', tail), ('body', rest * (1 - w.sum(1)))):
            W[:, R.idx[k]] = v
        put(p, R, W)


def chick(name, frame, peck):
    from ground import yard_ground
    R = Rig(name, frame)
    hd = np.array([0, -.047, .034]) if peck else np.array([0, -.026, .0805])
    R.bone('root', (0, 0, 0)).bone('body', (0, .004, .034), 'root').bone('neck', (0, -.018, .055), 'body')
    for s, x in (('L', 1), ('R', -1)):
        R.bone(f'leg.{s}', (x * .0105, .004, .032), 'root')
    R.hd, R.peck = hd, peck
    c = R.M[:3, 3]
    g = np.linspace(-.3, .3, 7)
    X, Y = np.meshgrid(c[0] + g, c[1] + g, indexing='ij')
    z = yard_ground.height(X.ravel(), Y.ravel()).reshape(7, 7)
    R.info.update(kind='小鸡', peck=bool(peck), ground=[[round(float(v - z[3, 3]), 4) for v in r] for r in z])
    return R


def chicky(P, R, i):
    for p in P.list + P.inst:
        if p['name'] != f'小鸡{i}' and not re.fullmatch(f'小鸡绒{i}', p['name']):
            continue
        X = R.local(p['V'])
        W = np.zeros((len(X), len(R.bones)))
        a = np.array([0, -.018, .055])
        s = (X - a) @ (R.hd - a) / np.linalg.norm(R.hd - a)
        nk = ease(s, -.004, .012) * (np.linalg.norm(X - R.hd, axis=1) < .045)
        leg = 1 - ease(X[:, 2], .020, .029)
        leg = leg * (1 - nk) * (np.abs(X[:, 0]) < .03)
        W[:, R.idx['neck']] = nk
        W[:, R.idx['leg.L']], W[:, R.idx['leg.R']] = leg * (X[:, 0] > 0), leg * (X[:, 0] <= 0)
        W[:, R.idx['body']] = np.clip(1 - nk - leg, 0, 1)
        put(p, R, W)


# ------------------------------------------------------------------ 东西
def things(P, spots, out):
    by = {p['name']: p for p in P.list}

    def weigh(p, R, **k):
        W = np.zeros((len(p['V']), len(R.bones)))
        for n, w in k.items():
            W[:, R.idx[n]] = w
        put(p, R, W)
    E = np.eye(4)
    if '压杆' in by:
        W, h = LAYOUT['WELL'], LAYOUT['WELL']['platform']['height']
        c = np.array([W['x'], -W['z'], 0])
        R = Rig('压水井', E)
        R.bone('still', c).bone('lever', c + [.105, 0, h + .735]).bone('rod', c + [.012, 0, h + .697]).bone('water', c + [W['bucket']['x'] - W['x'], -(W['bucket']['z'] - W['z']), h + .150])
        p = by['压杆']
        lab, rod = lumps(p), np.zeros(len(p['V']), bool)
        for k in np.unique(lab):                                                        # 活塞杆是直上直下的一根
            X = p['V'][lab == k] - c
            rod[lab == k] = np.hypot(X[:, 0] - .012, X[:, 1]).max() < .016
        weigh(p, R, rod=rod, lever=~rod)
        only(by['桶里的水'], R, 'water')
        R.info.update(kind='井', spout=[round(float(v), 5) for v in web(c + [0, -.197, h + .455 + .012 * np.sin(3) - .085 * .45 ** 1.3 * 2.4])], pump=[round(float(v), 5) for v in web(c + [.6, 0, h + .95])])
        print('  压杆', int(rod.sum()), '/', len(rod), '点是活塞杆', flush=True)
        out.append(R)
    if '秋千板' in by:                                                                   # 秋千：绳子、板、坐着的弟弟一起绕着枝子转
        X = by['秋千绳']['V']
        SW = LAYOUT['SWING']
        d = np.array([SW['dir'][0], -SW['dir'][1], 0.0])
        d /= np.linalg.norm(d)
        s = X @ d
        top = X[X[:, 2] > X[:, 2].max() - .05]
        k = top @ d > np.median(s)
        a, b = top[~k].mean(0), top[k].mean(0)
        a[2], b[2] = X[(s < np.median(s)), 2].max() - .06, X[(s > np.median(s)), 2].max() - .06
        c = (a + b) / 2
        ax = (b - a) / np.linalg.norm(b - a)
        R = next(r for r in out if r.name == 'boy6')
        for b_ in R.bones:
            b_['p'] += 1
        R.bones.insert(0, dict(n='swing', p=-1, at=[float(v) for v in R.local(c)]))
        R.idx = {b_['n']: i for i, b_ in enumerate(R.bones)}
        for p in P.list + P.inst:
            if p.get('actor') == 'boy6':
                p['bone'] = p['bone'] + (p['weight'] > 0)
        only(by['秋千绳'], R, 'swing')
        only(by['秋千板'], R, 'swing')
        R.info.update(axis=[round(float(v), 6) for v in web(ax)], length=round(float(c[2] - .45), 4))
        print('  秋千转轴', c.round(3), ax.round(3), flush=True)
    if '厨_风箱' in by:                                                                  # 把手和两根拉杆：现在是拉出来的样子，往里推 17 厘米
        M = np.array(spots['风箱'])
        R = Rig('风箱', M)
        b = LAYOUT['KITCHEN']['bellows']
        ln = b['x1'] - b['x0']
        R.bone('still', (0, 0, 0)).bone('pull', (ln / 2 + .19, 0, .36))
        p = by['厨_风箱']
        X, lab, m = R.local(p['V']), lumps(p), np.zeros(len(p['V']), bool)
        for k in np.unique(lab):
            q = X[lab == k]
            m[lab == k] = q[:, 0].max() > ln / 2 + .12 and np.abs(q[:, 1]).max() < .05
        weigh(p, R, pull=m, still=~m)
        R.info.update(kind='风箱', dir=[round(float(v), 6) for v in web(M[:3, 0])])
        print('  风箱拉杆', int(m.sum()), '点', flush=True)
        out.append(R)
    if '外_门帘' in by:
        p = by['外_门帘']
        z1, z0 = 2.335, p['V'][:, 2].min()
        lo, hi = p['V'].min(0), p['V'].max(0)
        R = Rig('门帘', E)
        c = (lo + hi) / 2
        L = z1 - z0
        R.bone('rod', (c[0], c[1], z1))
        for i in range(4):
            R.bone(f'c{i}', (c[0], c[1], z1 - L * i / 4), f'c{i - 1}' if i else 'rod')
        u = np.clip((z1 - p['V'][:, 2]) / L, 0, 1) * 4
        W = np.zeros((len(u), 5))
        k = np.clip(np.floor(u - .5), -1, 3).astype(int)                                 # 每节中间最硬，接头处平着过渡
        f = np.clip(u - .5 - k, 0, 1)
        W[np.arange(len(u)), k + 1] += 1 - f
        W[np.arange(len(u)), np.minimum(k + 2, 4)] += f
        W[p['V'][:, 2] > z1] = [1, 0, 0, 0, 0]
        put(p, R, W)
        R.info.update(kind='门帘', width=float(hi[1] - lo[1]))
        out.append(R)
    if '里_灯绳' in by:
        p = by['里_灯绳']
        lo, hi = p['V'].min(0), p['V'].max(0)
        R = Rig('灯绳', E)
        R.bone('still', (lo + hi) / 2).bone('pull', (*((lo + hi) / 2)[:2], lo[2]))
        f = 1 - (p['V'][:, 2] - lo[2]) / (hi[2] - lo[2])
        weigh(p, R, pull=f, still=1 - f)
        R.info['kind'] = '灯绳'
        out.append(R)
    if '盆里水' in by:                                                                   # 只记在哪，水面的波纹在材质里
        V = by['盆里水']['V']
        out[0].info['basin'] = [round(float(v), 4) for v in web((V.min(0) + V.max(0)) / 2)] + [round(float(np.ptp(V[:, 0]) / 2), 4)]


def build(P, spots):
    """给 P 里会动的件装上骨头，返回每个会动的东西（mother 排第一）"""
    out = []
    for n in ('mother', 'father', 'girl', 'boy6', 'boy8'):
        if n not in spots:
            continue
        R = person(n, spots[n])
        if n == 'mother':
            c = (R.h.at('wrist.L') + R.h.at('wrist.R')) / 2
            R.bone('cloth', c, 'root')
            y0, r = -.78, .310                                                           # 搓衣板往上的方向（和 family.py 一样）
            u = np.array([0, r + .006 - .085, .222 - .025])
            R.info['board'] = [round(float(v), 6) for v in web(R.M[:3, :3] @ (u / np.linalg.norm(u)))]
        dress(P, R)
        out.append(R)
    if '大黄' in spots:
        R = dog(spots['大黄'])
        furry(P, R)
        out.append(R)
    mid = {p['name']: p['V'].mean(0) for p in P.list + P.inst if p['name'].startswith(('猪', '小鸡')) and '毛' not in p['name'] and '绒' not in p['name']}
    for i in (0, 1):
        k = min((k for k in spots if k.split('.')[0] == '黑猪'), key=lambda k: np.hypot(*(np.array(spots[k])[:2, 3] - mid[f'猪{i}'][:2])))
        R = pig(f'猪{i}', spots[k], k != '黑猪')
        porky(P, R, i)
        out.append(R)
    R = rooster(spots['大公鸡'])
    cocky(P, R)
    out.append(R)
    for q in [q for q in mid if q.startswith('小鸡')]:
        k = min((k for k in spots if k.split('.')[0] == '小鸡'), key=lambda k: np.hypot(*(np.array(spots[k])[:2, 3] - mid[q][:2])))
        j = int(k.split('.')[1]) if '.' in k else 0
        R = chick(q, spots[k], j % 3 == 1)
        chicky(P, R, int(q[2:]))
        out.append(R)
    things(P, spots, out)
    n = sum('bone' in p for p in P.list + P.inst)
    print(f'装好骨头：{len(out)} 个会动的，{n} 件，{sum(len(r.bones) for r in out)} 根骨头', flush=True)
    return out
