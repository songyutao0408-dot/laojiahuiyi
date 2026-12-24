"""人体：MakeHuman 的 CC0 底模 + 年龄、性别、胖瘦、脸型的变形，再摆姿势。

坐标：米，脚底 z=0，脸朝 -y，左手在 +x。数据用 tools/fetch_humans.py 下载。
"""
import pathlib
from functools import lru_cache

import numpy as np

DIR = pathlib.Path(__file__).resolve().parents[3] / 'textures' / 'human'
FINGERS = ('1', '2', '3', '4', '5')


@lru_cache(None)
def data():
    z = dict(np.load(DIR / 'human.npz'))
    off = np.r_[0, np.cumsum(z['t_len'])]
    z['T'] = {str(n): (off[i], off[i + 1]) for i, n in enumerate(z['t_name'])}
    z['B'] = {str(b): i for i, b in enumerate(z['bones'])}
    for q in ('head', 'tail'):
        o = np.r_[0, np.cumsum(z[f'{q}_n'])]
        z[q] = [z[f'{q}_i'][o[i]:o[i + 1]] for i in range(len(z['bones']))]
    kids = {}
    for i, p in enumerate(z['parent']):
        kids.setdefault(int(p), []).append(i)
    order, q = [], list(kids[-1])
    while q:
        i = q.pop(0)
        order.append(i)
        q += kids.get(i, [])
    z['order'] = order
    return z


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-9)


def rot(axis, deg):
    a, t = unit(axis), np.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K


def between(a, b):
    """把方向 a 转到 b 的最小旋转"""
    a, b = unit(a), unit(b)
    c = np.cross(a, b)
    s, d = np.linalg.norm(c), a @ b
    if s < 1e-7:
        return np.eye(3) if d > 0 else rot([1, 0, 0] if abs(a[0]) < .9 else [0, 1, 0], 180)
    return rot(c, np.degrees(np.arctan2(s, d)))


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Human:
    def __init__(self, age, male, height, muscle=.5, weight=.5, feats=None):
        z = data()
        V = z['V'].astype(float).copy()

        def add(name, w):
            if abs(w) > 1e-4 and name in z['T']:
                a, b = z['T'][name]
                V[z['t_idx'][a:b]] += w * z['t_vec'][a:b] * 1e-3
        a = .5 * (age - 1) / 24 if age < 25 else .5 + .5 * (age - 25) / 65
        if a < .5:
            baby, young = max(1 - a * 5.333, 0), max((a - .1875) * 3.2, 0)
            ages = {'baby': baby, 'young': young, 'child': max(min(1, 5.333 * a) - young, 0)}
        else:
            ages = {'old': 2 * a - 1, 'young': 2 - 2 * a}
        lvl = lambda v, lo, hi, mid: {lo: max(0, 1 - 2 * v), hi: max(0, 2 * v - 1), mid: 1 - abs(2 * v - 1)}
        mus, wei = lvl(muscle, 'minmuscle', 'maxmuscle', 'averagemuscle'), lvl(weight, 'minweight', 'maxweight', 'averageweight')
        for g, gw in (('male', male), ('female', 1 - male)):
            for ag, aw in ages.items():
                add(f'macrodetails/asian-{g}-{ag}', gw * aw)
                for m, mw in mus.items():
                    for w, ww in wei.items():
                        add(f'macrodetails/universal-{g}-{ag}-{m}-{w}', gw * aw * mw * ww)
        for k, w in (feats or {}).items():
            if '|' in k:                                                      # 左右一起：'eyes/|-eye-scale-incr'
                for s in 'lr':
                    add(k.replace('|', s), w)
            else:
                add(k, w)
        self.scale(V, height)
        self.G = None

    def scale(self, V, height):
        z = data()
        body = np.unique(z['F'][z['G'] == 0])
        P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], -1)
        lo, hi = P[body, 2].min(), P[body, 2].max()
        self.k = height / (hi - lo)
        self.V = (P - [0, 0, lo]) * self.k
        self.H = np.array([self.V[i].mean(0) if len(i) else [0, 0, 0] for i in z['head']])
        self.T = np.array([self.V[i].mean(0) if len(i) else [0, 0, 0] for i in z['tail']])
        self.height = height

    def j(self, name):
        return self.H[data()['B'][name]]

    # ------------------------------------------------------------ 姿势
    def pose(self, turn=None, aim=None, hand=None, curl=None, move=(0, 0, 0), t=1.0):
        """turn：骨头 → 绕 (x, y, z) 轴转多少度，顺序 x、y、z（x 正：往前低头弯腰）；
        aim：'arm.L'/'leg.R' → (上段方向, 下段方向)；hand：'L' → (手指方向, 手心朝向)；curl：'L' → 五指弯曲；t：0..1 从站着到摆好"""
        z = data()
        B, par = z['B'], z['parent']
        turn, aim, hand, curl = turn or {}, aim or {}, hand or {}, curl or {}
        n = len(z['bones'])
        R, O = np.zeros((n, 3, 3)), np.zeros((n, 3))                             # 全局：x' = R (x - H) + O
        seg = {}
        for s in 'LR':
            if f'arm.{s}' in aim:
                u, l = aim[f'arm.{s}']
                seg[B[f'upperarm01.{s}']] = (self.j(f'lowerarm01.{s}') - self.j(f'upperarm01.{s}'), u)
                seg[B[f'lowerarm01.{s}']] = (self.j(f'wrist.{s}') - self.j(f'lowerarm01.{s}'), l)
            if f'leg.{s}' in aim:
                u, l = aim[f'leg.{s}'][:2]
                seg[B[f'upperleg01.{s}']] = (self.j(f'lowerleg01.{s}') - self.j(f'upperleg01.{s}'), u)
                seg[B[f'lowerleg01.{s}']] = (self.j(f'foot.{s}') - self.j(f'lowerleg01.{s}'), l)
                if len(aim[f'leg.{s}']) > 2:
                    az, up = aim[f'leg.{s}'][2]                                 # 脚尖朝哪（0 正前、往外为正）、翘多高
                    d = self.T[B[f'foot.{s}']] - self.j(f'foot.{s}')
                    a = np.radians(az)
                    e = np.arctan2(d[2], np.hypot(d[0], d[1])) + np.radians(up)
                    seg[B[f'foot.{s}']] = (d, (np.sin(a) * (1 if s == 'L' else -1) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)))
        for i in z['order']:
            p, name = par[i], str(z['bones'][i])
            Rp = R[p] if p >= 0 else np.eye(3)
            O[i] = Rp @ (self.H[i] - self.H[p]) + O[p] if p >= 0 else self.H[i] + np.array(move) * t
            Q = Rp
            if name in turn:
                x, y, zz = np.array(turn[name], float) * t
                Q = Rp @ rot([0, 0, 1], zz) @ rot([0, 1, 0], y) @ rot([1, 0, 0], x)
            if i in seg:
                d0, d1 = seg[i]
                cur = Q @ unit(d0)
                rest = cur if t >= 1 else unit(d0)
                goal = unit(d1) if t >= 1 else unit(between(rest, d1) @ rest if t <= 0 else self._slerp(unit(cur), unit(d1), t))
                Q = between(cur, goal) @ Q
            s = name[-1]
            if name.startswith('wrist') and s in hand:
                d, pn = hand[s]
                fd, nn = self.hand_axes(s)
                A = lambda f, u: np.stack([unit(f), unit(u - (u @ unit(f)) * unit(f)), np.cross(unit(f), unit(u - (u @ unit(f)) * unit(f)))], -1)
                goal = A(np.array(d, float), np.array(pn, float)) @ A(fd, nn).T
                Q = self._mid(Q, goal, t)
                k = B[f'lowerarm02.{s}']                                          # 前臂跟着手拧一半
                ax = unit(O[i] - O[B[f'lowerarm01.{s}']])
                D = Q @ R[k].T
                tw = np.degrees(2 * np.arctan2(np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]]) @ ax, 1 + np.trace(D)))
                R[k] = rot(ax, np.clip(tw, -150, 150) * .5) @ R[k]
            if name.startswith('finger') and s in curl:
                f, k = name[6], int(name[8])
                c = curl[s][int(f) - 1] if hasattr(curl[s], '__len__') else curl[s]
                fd, nn = self.hand_axes(s)
                di = unit(self.T[i] - self.H[i])
                if f == '1':
                    ax, amt = np.cross(di, unit(nn * .5 + fd * .2 + self.thumb_side(s) * -.8)), (.35, .6, .8)[k - 1]
                else:
                    ax, amt = np.cross(di, nn), (.75, 1.0, .7)[k - 1]
                Q = Q @ rot(ax, c * amt * t)
            R[i] = Q
        self.R, self.O = R, O
        return self

    @staticmethod
    def _slerp(a, b, t):
        w = np.arccos(np.clip(a @ b, -1, 1))
        return a if w < 1e-5 else (np.sin((1 - t) * w) * a + np.sin(t * w) * b) / np.sin(w)

    @staticmethod
    def _mid(A, Bm, t):
        D = Bm @ A.T
        an = np.degrees(np.arccos(np.clip((np.trace(D) - 1) / 2, -1, 1)))
        if an < 1e-4:
            return A
        ax = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]])
        return rot(ax if np.linalg.norm(ax) > 1e-6 else [0, 0, 1], an * t) @ A

    def hand_axes(self, s):
        """站直时的手指方向、手心朝向"""
        w, m, i, l = self.j(f'wrist.{s}'), self.j(f'finger3-1.{s}'), self.j(f'finger2-1.{s}'), self.j(f'finger5-1.{s}')
        fd = unit(m - w)
        n = unit(np.cross(i - l, fd))
        n = n if s == 'L' else -n
        return fd, -n if n @ (self.j(f'finger3-3.{s}') - m - ((self.j(f'finger3-3.{s}') - m) @ fd) * fd) < 0 else n

    def thumb_side(self, s):
        return unit(self.j(f'finger2-1.{s}') - self.j(f'finger5-1.{s}'))

    def at(self, name, tail=False):
        """摆好姿势以后某个关节在哪"""
        i = data()['B'][name]
        return self.O[i] if not tail else self.R[i] @ (self.T[i] - self.H[i]) + self.O[i]

    def skin(self, V=None, Wi=None, Ww=None):
        """线性蒙皮：默认整个底模；也可以给别的点和权重（衣服、头发）"""
        z = data()
        V, Wi, Ww = (self.V, z['W_i'], z['W_w']) if V is None else (V, Wi, Ww)
        out = np.zeros_like(V)
        for k in range(Wi.shape[1]):
            i = Wi[:, k]
            out += Ww[:, k, None] * (np.einsum('nij,nj->ni', self.R[i], V - self.H[i]) + self.O[i])
        return out

    def solve(self, root, goal, l1, l2, pole):
        """两节骨头够到一个点：返回 (上段方向, 下段方向)"""
        d = np.asarray(goal, float) - root
        L = min(np.linalg.norm(d), (l1 + l2) * .999)
        d = unit(d)
        c = np.clip((l1 ** 2 + L ** 2 - l2 ** 2) / (2 * l1 * L), -1, 1)
        p = unit(np.asarray(pole, float) - (np.asarray(pole, float) @ d) * d)
        up = d * c + p * np.sqrt(1 - c * c)
        return up, unit(root + d * L - (root + up * l1))

    def reach(self, spec, limbs):
        """limbs：{'arm.L': (目标点, 肘朝哪)}，按已经弯好的腰算肩膀的位置，补进 spec['aim']"""
        self.pose(**{**spec, 'aim': {k: v for k, v in spec.get('aim', {}).items() if k not in limbs}})
        aim = dict(spec.get('aim', {}))
        for k, (goal, pole, *foot) in limbs.items():
            a, s = k.split('.')
            q = (('upperarm01', 'lowerarm01', 'wrist') if a == 'arm' else ('upperleg01', 'lowerleg01', 'foot'))
            J = [self.j(f'{b}.{s}') for b in q]
            aim[k] = (*self.solve(self.at(f'{q[0]}.{s}'), goal, np.linalg.norm(J[1] - J[0]), np.linalg.norm(J[2] - J[1]), pole), *foot)
        return {**spec, 'aim': aim}


def group(name):
    """底模里某一组的面"""
    z = data()
    g = [i for i, x in enumerate(z['groups']) if str(x) == name][0]
    return z['F'][z['G'] == g], z['FU'][z['G'] == g]
