"""本地黑猪：膘肥肚子坠，大耳朵耷拉着盖住眼，长嘴、粉灰鼻盘，细尾巴打卷，腿上糊泥。eat 低头拱食，lie 趴着。"""
import numpy as np

from animals.clay import Clay, fur, sample
from animals.dog import ball
from core.shapes import put, tube
from core.util import fbm, grid_faces, mesh
from materials import beast
from materials.lib import lin


def clay(lie):
    c = Clay(.09)
    z = -.150 if lie else 0
    w = 1.12 if lie else 1.0
    c.blob((0, -.215, .425 + z), (.150 * w, .200, .185), -6)                              # 前胸肩膀
    c.blob((0, .050, .372 + z), (.186 * w, .300, .190), 0)                                # 肚子
    c.blob((0, .085, .300 + z + (.02 if lie else 0)), (.150 * w, .230, .140), 0)
    c.blob((0, .060, .455 + z), (.120 * w, .300, .128), 0)
    c.blob((0, .300, .420 + z), (.158 * w, .190, .182), 14)                               # 后臀
    c.blob((.075, .345, .395 + z), (.100, .150, .180), 10, both=True)
    hd = np.array([0, -.500, .200 if lie else .400])
    tilt = 8 if lie else 34
    t = np.radians(tilt)
    M = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
    H = lambda *p: tuple(M @ np.array(p) + hd)
    c.bone([(0, -.320, .430 + z), H(0, .040, .010)], [.168, .120], .08)                    # 粗脖子
    c.blob(H(0, 0, 0), (.094, .120, .100), tilt, k=.05, tag=1)
    c.blob(H(.052, .005, -.055), (.050, .085, .058), tilt, both=True, k=.05, tag=1)        # 腮帮子
    c.bone([H(0, -.080, -.030), H(0, -.155, -.047), H(0, -.232, -.052)], [.066, .050, .044], .05, tag=1)
    c.bone([H(0, -.060, -.075), H(0, -.140, -.086), H(0, -.196, -.082)], [.048, .030, .022], .02, tag=1)
    c.bone([H(0, -.230, -.050), H(0, -.243, -.050)], [.0465, .0455], .010, tag=2)           # 鼻盘
    c.blob(H(.040, -.055, .036), (.026, .032, .018), tilt, both=True, k=.03, tag=1)
    for i, y in enumerate((-.045, -.080, -.112)):                                          # 脸上的褶子
        c.cut([H(-.045 + i * .006, y, .080 - i * .026), H(0, y - .014, .092 - i * .031), H(.045 - i * .006, y, .080 - i * .026)], [.005, .0065, .005], .02)
    c.cut([H(.040, -.090, -.070), H(.034, -.160, -.070), H(.014, -.222, -.074)], [.0045, .005, .004], .010, both=True)     # 嘴缝
    c.cut([H(.0165, -.225, -.047), H(.0165, -.262, -.047)], [.0085, .0095], .005, both=True)                          # 鼻孔
    c.cut([H(.058, -.078, .012)] * 2, [.011] * 2, .010, both=True)
    if lie:                                                                          # 前腿往前伸着，后腿压在身子边上
        c.bone([(.100, -.270, .170), (.128, -.330, .075), (.112, -.460, .038), (.108, -.530, .030)], [.080, .052, .032, .030], .05, both=True, tag=3)
        c.bone([(.165, .300, .200), (.215, .150, .100), (.215, .300, .050), (.210, .180, .035)], [.120, .070, .038, .032], .05, both=True, tag=3)
        feet = [(.106, -.545, .024), (.208, .150, .026)]
    else:
        c.bone([(.098, -.250, .360), (.102, -.235, .215), (.100, -.255, .110), (.100, -.258, .060)], [.085, .050, .031, .030], .05, both=True, tag=3)
        c.bone([(.110, .300, .380), (.118, .270, .240), (.112, .375, .150), (.110, .345, .060)], [.120, .070, .034, .030], .05, both=True, tag=3)
        feet = [(.100, -.270, .030), (.110, .332, .030)]
    for x, y, zz in feet:
        for d in (-.0145, .0145):
            c.bone([(x + d, y + .006, zz + .012), (x + d * 1.15, y - .026, zz - .012)], [.0185, .0155], .008, both=True, tag=4)
            c.bone([(x + d * 1.1, y + .044, zz + .036), (x + d * 1.3, y + .046, zz + .018)], [.009, .007], .008, both=True, tag=4)
    if not lie:                                                                     # 奶头
        for y in np.linspace(-.12, .22, 5):
            c.bone([(.062, y, .185), (.064, y, .160)], [.013, .0065], .015, both=True)
    return c, H


def ear(H, s, lie):
    """耷拉着往前盖住眼的大耳朵"""
    n, m = 22, 13
    u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(-1, 1, m), indexing='ij')
    L = .185
    w = .066 * np.sin(np.clip(u * .88 + .16, 0, 1) * np.pi) ** .62 * (1 - .18 * u) + .001
    a = .45 - 1.95 * u ** .85                                                        # 先平着出来再垂下去
    du = 1 / (n - 1)
    y, z = -np.cumsum(np.cos(a), 0) * L * du * .82, np.cumsum(np.sin(a), 0) * L * du
    X = np.stack([.064 + v * w * .92 + .055 * u, y + .010 * (1 - u) * v - .004, z + .070 - .022 * v ** 2 - .030 * np.maximum(v, 0) * u + .004 * np.sin(u * 9 + v * 3)], -1)
    P = np.array([H(*p) for p in (X * [s, 1, 1]).reshape(-1, 3)])
    return P, grid_faces(n, m, flip=s < 0)


def build(f, col, pose='eat', seed=0, n=26000):
    rng = np.random.default_rng(seed + 5)
    lie = pose == 'lie'
    c, H = clay(lie)
    V, F = c.mesh(.0085, .0035, 17, seed)
    if lie:
        V[:, 2] = np.where(V[:, 2] < .02, .02 - (.02 - V[:, 2]) * .15, V[:, 2])               # 贴着地压扁
    i, _, _ = c.owner(V)
    tag = np.array([p[6] for p in c.prims])[i]
    C = np.tile(np.array(lin(47, 43, 43)[:3]), (len(V), 1)) * (.8 + .5 * fbm(V * 9, 4)[:, None])
    e = np.where((tag == 2) & (np.linalg.norm(V - H(0, -.247, -.050), axis=1) < .050) & (((V - H(0, -.236, -.050)) @ (np.array(H(0, -1, 0)) - H(0, 0, 0))) > 0), .85, 0) + np.where(tag == 1, .16, 0)
    C = C * (1 - e[:, None]) + np.array(lin(158, 122, 114)[:3]) * e[:, None]
    C = np.where((tag == 4)[:, None], np.array(lin(70, 62, 54)[:3]), C)
    me = mesh('黑猪', V, F)
    me.color_attributes.new('皮色', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.c_[C, np.ones(len(V))].astype('float32').ravel())
    skin = beast.hide('猪皮', rough=.62, bump=.0022, scale=120, mud=.8, spec=.35)
    o = put('黑猪', me, skin, col, f)
    q = o.modifiers.new('细分', 'SUBSURF')
    q.levels = q.render_levels = 1
    P, _ = sample(V, F, n, rng, lambda X: np.where(X[:, 2] > .3 if not lie else X[:, 2] > .16, 1.0, .55))
    N = c.grad(P)
    i, _, _ = c.owner(P)
    tag = np.array([p[6] for p in c.prims])[i]
    fl = np.tile([0, 1.0, -.35], (n, 1))
    cr = np.exp(-(P[:, 0] / .035) ** 2) * (P[:, 1] < .05) * (P[:, 1] > -.52) * (N[:, 2] > .3)                          # 脊梁上的鬃毛
    k = ~np.isin(tag, (2, 4)) & (P[:, 2] > .035)
    L = (.017 + .022 * rng.random(n)) * np.where(tag == 1, .7, 1) + cr * .030
    g = (.45 + .8 * rng.random((n, 1))) * np.array(lin(40, 36, 34)[:3])
    hm = beast.fur('猪毛', .38)
    fur('猪毛', P[k], N[k], fl[k], L[k], (.22 + .35 * cr)[k], hm, col, f, rng, g[k], .00026, droop=.2, mess=.25)
    for s in (1, -1):
        E, FE = ear(H, s, lie)
        me = mesh('猪耳朵', E, FE)
        me.color_attributes.new('皮色', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.tile([*np.array(lin(56, 48, 48)[:3]), 1], (len(E), 1)).astype('float32').ravel())
        o = put('猪耳朵', me, skin, col, f)
        q = o.modifiers.new('厚', 'SOLIDIFY')
        q.thickness, q.offset = .007, 0
        q = o.modifiers.new('细分', 'SUBSURF')
        q.levels = q.render_levels = 1
        P, N = sample(E, FE, 1500, rng)
        N = N * np.sign((N @ [0, -.2, 1]))[:, None]
        fur('猪耳毛', P, N, np.tile([0, -1.0, -1.0], (1500, 1)), .008 + .012 * rng.random(1500), .2, hm, col, f, rng, g[:1500], .0002, droop=.2)
        ball('猪眼', H(s * .0555, -.0745, .0125), .0100, beast.eyeball('猪眼珠', (44, 26, 14), .010), col, f, (s * .7, -.7, 0))
    a = np.linspace(0, 1, 40)                                                          # 打卷的细尾巴
    z0 = .52 - (.15 if lie else 0)
    th = a * 9.5
    T = np.stack([.026 * np.sin(th) * np.minimum(a * 4, 1), .470 + .030 * np.minimum(a * 3, 1) + .022 * a, z0 - .055 * a - .026 * (np.cos(th) - 1) * np.minimum(a * 4, 1) - .03], -1)
    me = mesh('猪尾巴', *tube(T, np.interp(a, [0, .15, 1], [.0135, .0085, .0040]), 10))
    me.color_attributes.new('皮色', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.tile([*np.array(lin(56, 48, 48)[:3]), 1], (len(me.vertices), 1)).astype('float32').ravel())
    put('猪尾巴', me, skin, col, f)


def lie(f, col):
    build(f, col, 'lie', 3)
