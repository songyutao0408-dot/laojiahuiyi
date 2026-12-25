"""查人物有没有穿帮：胳膊穿腿、衣服离身、皮肤顶破袖子、坐空。

  python tools/check_people.py [mother ...]      有一项不过就退出码 1
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'blender' / 'scripts'))
import numpy as np  # noqa: E402

from characters import bake, build, cast  # noqa: E402
from characters.human import data  # noqa: E402
from characters.poses import SEAT, set_pose  # noqa: E402


def gap(a0, a1, b0, b1, n=60):
    """两节肢体中轴线的最近距离"""
    t = np.linspace(0, 1, n)[:, None]
    A, B = a0 + (a1 - a0) * t, b0 + (b1 - b0) * t
    return np.linalg.norm(A[:, None] - B[None], axis=2).min()


def check(name):
    h = cast.person(name)
    set_pose(h, name)
    bad = []

    def say(what, v, ok):
        print(f"  {'✓' if ok else '✗'} {what}：{v}", flush=True)
        if not ok:
            bad.append(what)
    print(name)
    s = h.height / 1.7
    z = data()
    lead = z['W_i'][np.arange(len(h.V)), z['W_w'].argmax(1)]

    def thick(b, q):
        """这节肢体有多粗（半径）"""
        i = lead == z['B'][f'{b}.{q}']
        a, c = h.j(f'{b}.{q}'), h.T[z['B'][f'{b}.{q}']]
        d = (c - a) / np.linalg.norm(c - a)
        x = h.V[i] - a
        return np.percentile(np.linalg.norm(x - (x @ d)[:, None] * d, axis=1), 70)
    W, free = 1.0, ('L',) if name == 'father' else ()                             # 父亲左手插在兜里，本来就挨着腿
    for q in [q for q in 'LR' if q not in free]:
        arm = [('upperarm01', 'lowerarm01'), ('lowerarm01', 'wrist')]
        for r in 'LR':
            for a, b in arm:
                for c, d in (('upperleg01', 'lowerleg01'), ('lowerleg01', 'foot')):
                    g = gap(h.at(f'{a}.{q}'), h.at(f'{b}.{q}'), h.at(f'{c}.{r}'), h.at(f'{d}.{r}')) - thick(a.replace('01', '02'), q) - thick(c.replace('01', '02'), r)
                    W = min(W, g)
    say('胳膊离腿最近（米，衣服里头算）', round(W, 3), W > 0)
    D = dict(np.load(build.ASSETS / f'{name}.npz'))
    for k, (c, _) in bake.wardrobe(name, h).items():
        P = build.settled(name, D, k)
        w = h.skin(c.V, c.Wi, c.Ww)
        if len(w) != len(P):                                                 # 体型后来微调过：换最近的点比
            from mathutils.kdtree import KDTree
            kd = KDTree(len(w))
            for i, v in enumerate(c.V):
                kd.insert(v, i)
            kd.balance()
            q = [kd.find(v) for v in D[f'{k}_R'].astype(float)]
            j = np.array([i[1] for i in q])
            say(f'{k} 和体型差多少', round(max(i[2] for i in q), 4), max(i[2] for i in q) < .012)
            w, c.part = w[j], c.part[j]
        e = np.linalg.norm(P - w, axis=1)
        for a, nm in ((0, '身子'), (1, '胳膊'), (2, '腿')):
            m = c.part == a
            if m.any() and not (a == 2 and '裤' not in k):                       # 上衣的下摆本来就是垂着的
                say(f'{k}·{nm} 离身体', f'平均 {e[m].mean():.3f}，九成五 {np.percentile(e[m], 95):.3f}', e[m].mean() < .040 and np.percentile(e[m], 95) < .11)
    for k in [k[:-2] for k in D if k.endswith('_P')]:
        D[k + '_P'] = build.settled(name, D, k)
    V, n = build.under(name, h, h.skin(), D)
    m = build.under(name, h, V, D)[1]
    say(f'皮肤顶破衣服 5 毫米以上的点（收之前 {n}，收之后）', m, m <= 2)
    if name in SEAT and name != 'girl':
        k = [k for k in bake.wardrobe(name, h) if '裤' in k][0]
        P = D[k + '_P']
        b = build.STOOL[name]
        x = P[(np.abs(P[:, 2] - SEAT[name]) < .006) & (np.abs(P[:, 0] - b[0]) < b[2] + .01) & (np.abs(P[:, 1] - b[1]) < b[3] + .01)]
        say('坐在板面上的布（宽 × 深，米）', f'{np.ptp(x[:, 0]):.2f} × {np.ptp(x[:, 1]):.2f}' if len(x) else '没挨着', len(x) > 60 and np.ptp(x[:, 0]) > .12 and np.ptp(x[:, 1]) > .06)
    return bad


if __name__ == '__main__':
    r = {n: check(n) for n in (sys.argv[1:] or list(cast.PEOPLE))}
    sys.exit(any(r.values()))
