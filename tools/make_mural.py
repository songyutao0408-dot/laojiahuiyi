"""画影背墙的瓷砖画：公园、湖面、盛开的荷花（九十年代烧制瓷砖壁画的样子）。
画面 11 × 8 块 20 cm 方砖 = 2.2 × 1.6 m。输出 textures/painted/mural.png
"""
import math
import pathlib

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from make_couplets import cloud, ss

ROOT = pathlib.Path(__file__).resolve().parents[1] / 'textures' / 'painted'
W, H = 2750, 2000
HOR = 860                      # 水天交界
rng = np.random.default_rng(1988)
Y, X = np.mgrid[0:H, 0:W].astype(np.float32)


def mix(a, b, t):
    return a * (1 - t[..., None]) + np.asarray(b, np.float32) * t[..., None]


def layer():
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def over(base, im, blur=0, wobble=0):
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(im)


def jit(c, k=10):
    return tuple(int(np.clip(v + rng.normal(0, k), 0, 255)) for v in c)


def blob(cx, cy, rx, ry, n=40, k=.06, rot=0):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ph = rng.uniform(0, 6.28, 3)
    r = 1 + k * (np.sin(a * 3 + ph[0]) + .6 * np.sin(a * 5 + ph[1]) + .4 * np.sin(a * 8 + ph[2]))
    x, y = rx * r * np.cos(a), ry * r * np.sin(a)
    c, s = math.cos(rot), math.sin(rot)
    return [(cx + p * c - q * s, cy + p * s + q * c) for p, q in zip(x, y)]


def sky_water():
    t = np.clip(Y / HOR, 0, 1)
    c = mix(np.broadcast_to(np.array([104, 160, 204], np.float32), (H, W, 3)), [214, 226, 218], t ** 1.2)
    n = cloud(W, H, 520, rng, 5)
    n2 = np.asarray(Image.fromarray((n * 255).astype('uint8')).resize((W, H // 3)).resize((W, H))) / 255.
    c = mix(c, [246, 244, 236], ss(.52, .74, n) * .85 * (Y < HOR) * ss(1.0, .55, t))
    w = np.clip((Y - HOR) / (H - HOR), 0, 1)
    wat = mix(np.broadcast_to(np.array([168, 200, 200], np.float32), (H, W, 3)), [44, 104, 122], w ** .7)
    rip = np.sin(Y * (.55 - .38 * w) + 5 * np.sin(X * .006 + Y * .02)) * .5 + .5
    rn = np.asarray(Image.fromarray((cloud(W // 6, H, 60, rng, 3) * 255).astype('uint8')).resize((W, H))) / 255.
    wat = mix(wat, [206, 224, 220], ss(.62, .95, rip * .5 + rn * .6) * .42 * (1 - .5 * w))
    c = np.where((Y >= HOR)[..., None], wat, c)
    return Image.fromarray(np.clip(c, 0, 255).astype('uint8')).convert('RGBA')


def ridge(base, y0, amp, col, seed, haze):
    r = np.random.default_rng(seed)
    x = np.arange(W)
    y = sum(amp / (k ** 1.1) * np.sin(x / W * k * 6.28 * 1.1 + r.uniform(0, 6.28)) for k in range(1, 9))
    y = y0 - np.abs(y) - amp * .3
    im, d = layer()
    d.polygon([(0, HOR + 2)] + list(zip(x.tolist(), y.tolist())) + [(W, HOR + 2)], fill=col + (255,))
    a = np.asarray(im).copy()
    k = np.clip((Y - y[None]) / 170, 0, 1) * haze
    a[..., :3] = np.clip(mix(a[..., :3].astype(np.float32), [208, 220, 212], k), 0, 255)
    over(base, Image.fromarray(a), 1.5)


def shore(base):
    """对岸的树线和倒影"""
    im, d = layer()
    for i in range(900):
        x = rng.uniform(-20, W + 20)
        h = 26 + 34 * (.5 + .5 * math.sin(x * .004 + 1)) + 16 * math.sin(x * .017)
        y = HOR - rng.uniform(0, 1) ** .8 * h
        r = rng.uniform(9, 24)
        g = jit((70, 112, 74) if rng.random() < .7 else (112, 142, 82), 12)
        d.polygon(blob(x, y, r, r * .8, 14, .1), fill=g + (235,))
    d.rectangle((0, HOR - 6, W, HOR + 4), fill=(126, 132, 96, 255))
    over(base, im, 1.6)
    ref = im.transpose(Image.FLIP_TOP_BOTTOM)
    ref = ImageChops.offset(ref, 0, 2 * HOR - H)
    a = np.asarray(ref.filter(ImageFilter.GaussianBlur(7))).copy()
    a[..., 3] = (a[..., 3] * .5 * (Y > HOR) * (Y < HOR + 160)).astype('uint8')
    over(base, Image.fromarray(a))


def pagoda(d, x, y, s, a=255):
    """宝塔：七层密檐"""
    for i in range(7):
        w = (46 - i * 4.6) * s
        h = 30 * s
        yy = y - i * h
        d.rectangle((x - w * .62, yy - h, x + w * .62, yy), fill=(178, 142, 112, a))
        d.rectangle((x - w * .10, yy - h * .72, x + w * .10, yy - h * .05), fill=(92, 72, 66, a))
        d.polygon([(x - w, yy - h + 4 * s), (x - w * .86, yy - h - 3 * s), (x - w * .5, yy - h - 9 * s), (x + w * .5, yy - h - 9 * s),
                   (x + w * .86, yy - h - 3 * s), (x + w, yy - h + 4 * s), (x + w * .5, yy - h + 2 * s), (x - w * .5, yy - h + 2 * s)],
                  fill=(84, 96, 92, a))
    top = y - 7 * 30 * s
    d.polygon([(x - 12 * s, top), (x, top - 50 * s), (x + 12 * s, top)], fill=(84, 96, 92, a))
    d.line((x, top - 44 * s, x, top - 78 * s), fill=(150, 120, 60, a), width=max(2, int(3 * s)))


def pavilion(d, x, y, s):
    """湖心亭：六角攒尖、红柱、石台、小曲桥"""
    st = (176, 172, 158, 255)
    d.polygon([(x - 150 * s, y), (x + 150 * s, y), (x + 132 * s, y + 34 * s), (x - 132 * s, y + 34 * s)], fill=st)
    d.line((x - 150 * s, y, x + 150 * s, y), fill=(222, 218, 202, 255), width=int(7 * s))
    d.rectangle((x - 108 * s, y - 128 * s, x + 108 * s, y - 118 * s), fill=(60, 110, 104, 255))
    for k in (-104, -56, 56, 104):
        d.rectangle((x + (k - 6) * s, y - 128 * s, x + (k + 6) * s, y), fill=(176, 46, 36, 255))
        d.line((x + (k - 4) * s, y - 126 * s, x + (k - 4) * s, y), fill=(214, 92, 70, 255), width=max(1, int(3 * s)))
    for k in range(-100, 101, 12):
        d.line((x + k * s, y - 30 * s, x + k * s, y - 3 * s), fill=(150, 44, 36, 255), width=max(1, int(3 * s)))
    d.line((x - 104 * s, y - 32 * s, x + 104 * s, y - 32 * s), fill=(196, 74, 56, 255), width=int(5 * s))
    pts = []
    for t in np.linspace(-1, 1, 41):
        e = abs(t)
        pts.append((x + t * 172 * s, y - (128 + 104 * (1 - e) ** 1.7 - 16 * e ** 6 * 1 + 16 * e ** 8) * s))
    d.polygon(pts + [(x + 150 * s, y - 118 * s), (x - 150 * s, y - 118 * s)], fill=(198, 142, 52, 255))
    for t in np.linspace(-.9, .9, 15):
        d.line((x + t * 158 * s, y - 122 * s, x + t * 14 * s, y - 226 * s), fill=(150, 98, 36, 255), width=max(1, int(3 * s)))
    d.polygon([(x - 176 * s, y - 138 * s), (x - 150 * s, y - 124 * s), (x + 150 * s, y - 124 * s), (x + 176 * s, y - 138 * s), (x + 150 * s, y - 114 * s), (x - 150 * s, y - 114 * s)], fill=(74, 118, 92, 255))
    d.ellipse((x - 11 * s, y - 262 * s, x + 11 * s, y - 236 * s), fill=(214, 168, 66, 255))
    d.line((x, y - 262 * s, x, y - 284 * s), fill=(214, 168, 66, 255), width=int(5 * s))


def bridge(d, x0, x1, y, s):
    n = 6
    xs = np.linspace(x0, x1, n + 1)
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        dy = (i % 2) * 14 * s
        d.polygon([(a, y + dy), (b, y + dy), (b, y + dy + 11 * s), (a, y + dy + 11 * s)], fill=(188, 182, 166, 255))
        for k in np.linspace(a, b, 5):
            d.line((k, y + dy - 26 * s, k, y + dy), fill=(206, 200, 184, 255), width=max(2, int(4 * s)))
        d.line((a, y + dy - 24 * s, b, y + dy - 24 * s), fill=(222, 216, 200, 255), width=max(2, int(4 * s)))
        d.line((a, y + dy + 14 * s, a, y + dy + 46 * s), fill=(140, 136, 122, 255), width=int(8 * s))


def willow(base, x, y, h, lean, seed):
    r = np.random.default_rng(seed)
    im, d = layer()
    p = [(x + lean * t ** 1.6 * h * .3 + 14 * math.sin(t * 5), y - t * h) for t in np.linspace(0, 1, 40)]
    for i in range(39):
        w = int(46 * (1 - .62 * i / 39))
        d.line((*p[i], *p[i + 1]), fill=(84, 70, 54, 255), width=w)
        d.line((p[i][0] - w * .22, p[i][1], p[i + 1][0] - w * .22, p[i + 1][1]), fill=(136, 116, 88, 255), width=max(2, w // 5))
    tops = []
    for k in range(20):
        f = r.uniform(.62, 1)
        q = p[int(f * 39)]
        a = r.uniform(-2.7, -.4)
        L = r.uniform(120, 420)
        e = (q[0] + L * math.cos(a), q[1] + L * .62 * math.sin(a))
        d.line((*q, *e), fill=(92, 78, 58, 255), width=int(r.uniform(6, 14)))
        tops += [((q[0] * (1 - u) + e[0] * u), (q[1] * (1 - u) + e[1] * u)) for u in np.linspace(.2, 1.1, 9)]
    over(base, im, .8)
    im, d = layer()
    for tx, ty in tops:
        for _ in range(4):
            px, py = tx + r.normal(0, 34), ty + r.normal(0, 14)
            L = r.uniform(180, 620)
            sw = r.uniform(-26, 40)
            col = jit([(92, 134, 58), (130, 164, 74), (70, 108, 52), (166, 186, 98)][r.integers(4)], 8)
            n = int(L / 13)
            pr = (px, py)
            for i in range(1, n + 1):
                u = i / n
                q = (px + sw * u ** 1.7 + 4 * math.sin(u * 9), py + L * u)
                d.line((*pr, *q), fill=(110, 124, 62, 220), width=2)
                s = 1 if i % 2 else -1
                d.line((*q, q[0] + s * r.uniform(6, 13), q[1] + r.uniform(12, 24)), fill=col + (235,), width=int(r.uniform(4, 7)))
                pr = q
    over(base, im, .7)


def goose(d, x, y, s, f=1):
    sh = (206, 214, 214, 255)
    d.polygon([(x + f * a * s, y + b * s) for a, b in ((-92, -18), (-70, 14), (-20, 30), (44, 26), (78, 2), (70, -26), (30, -36), (-30, -34), (-74, -34), (-108, -44))], fill=(248, 248, 242, 255))
    d.polygon([(x + f * a * s, y + b * s) for a, b in ((-80, 4), (-20, 30), (44, 26), (74, 6), (30, 14), (-30, 14))], fill=sh)
    d.arc((x - 44 * s, y - 40 * s, x + 30 * s, y + 20 * s), 20, 170, fill=(190, 200, 202, 255), width=max(2, int(4 * s)))
    nk = [(62, -14), (84, -50), (82, -92), (74, -118), (86, -138)]
    for (a, b), (c, e) in zip(nk, nk[1:]):
        d.line((x + f * a * s, y + b * s, x + f * c * s, y + e * s), fill=(250, 250, 244, 255), width=int(21 * s))
        d.ellipse((x + f * c * s - 10 * s, y + e * s - 10 * s, x + f * c * s + 10 * s, y + e * s + 10 * s), fill=(250, 250, 244, 255))
    hx, hy = x + f * 92 * s, y - 142 * s
    d.ellipse((hx - 17 * s, hy - 14 * s, hx + 17 * s, hy + 14 * s), fill=(250, 250, 244, 255))
    d.polygon([(hx + f * 12 * s, hy - 8 * s), (hx + f * 44 * s, hy + 6 * s), (hx + f * 12 * s, hy + 10 * s)], fill=(232, 138, 44, 255))
    d.ellipse((hx + f * 6 * s - 8 * s, hy - 20 * s, hx + f * 6 * s + 8 * s, hy - 6 * s), fill=(232, 138, 44, 255))
    d.ellipse((hx + f * 4 * s - 3 * s, hy - 6 * s, hx + f * 4 * s + 3 * s, hy), fill=(30, 30, 30, 255))


def pad(base, x, y, rx, tilt=.36, up=False):
    """荷叶：圆叶子、放射的叶脉、一道亮边；up 是挺出水面的"""
    s = int(rx * 1.3)
    im = Image.new('RGBA', (2 * s, 2 * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ry = rx * tilt
    c0 = jit([(62, 118, 66), (78, 138, 74), (48, 100, 66), (104, 150, 78)][rng.integers(4)], 8)
    pts = blob(s, s, rx, ry, 60, .035)
    d.polygon([(a + 3, b + 8) for a, b in pts], fill=(26, 62, 60, 170))
    d.polygon(pts, fill=c0 + (255,))
    inner = [(s + (a - s) * .8 - rx * .05, s + (b - s) * .74 - ry * .1) for a, b in pts]
    d.polygon(inner, fill=tuple(min(255, int(v * 1.17 + 6)) for v in c0) + (255,))
    im = im.filter(ImageFilter.GaussianBlur(1.6))
    d = ImageDraw.Draw(im)
    cx, cy = s - rx * .04, s - ry * .08
    for k in range(0, 60, 4):
        a, b = pts[k]
        d.line((cx, cy, cx + (a - cx) * .95, cy + (b - cy) * .95), fill=tuple(min(255, v + 50) for v in c0) + (255,), width=3)
    d.line(pts + pts[:1], fill=tuple(min(255, v + 64) for v in c0) + (255,), width=4)
    d.ellipse((cx - 9, cy - 5, cx + 9, cy + 5), fill=(206, 214, 140, 255))
    if not up and rng.random() < .6:                      # 缺口
        a = rng.uniform(0, 6.28)
        d.polygon([(cx, cy), (s + rx * 1.1 * math.cos(a), s + ry * 1.1 * math.sin(a)), (s + rx * 1.1 * math.cos(a + .2), s + ry * 1.1 * math.sin(a + .2))], fill=(58, 116, 126, 255))
    if up:
        l, dd = layer()
        dd.line((x, y, x + rng.uniform(-24, 24), y + rng.uniform(150, 260)), fill=(86, 124, 66, 255), width=12)
        over(base, l, .8)
    base.alpha_composite(im, (max(0, int(x - s)), max(0, int(y - s)))) if x - s >= 0 and y - s >= 0 else \
        base.alpha_composite(im.crop((max(0, int(s - x)), max(0, int(s - y)), 2 * s, 2 * s)), (max(0, int(x - s)), max(0, int(y - s))))


def petal(d, cx, cy, L, w, a, c):
    n = 16
    t = np.linspace(0, 1, n)
    hw = w * np.sin(np.pi * t ** .8) ** .9
    ca, sa = math.cos(a), math.sin(a)
    P = [(cx + L * u * ca - h * sa, cy + L * u * sa + h * ca) for u, h in zip(t, hw)]
    Q = [(cx + L * u * ca + h * sa, cy + L * u * sa - h * ca) for u, h in zip(t, hw)][::-1]
    d.polygon(P + Q, fill=c)
    tip = tuple(int(v * k) for v, k in zip(c[:3], (.93, .62, .74)))
    k = int(n * .62)
    half = tuple(int(v * .45 + u * .55) for v, u in zip(c[:3], tip))
    d.polygon(P[k:] + Q[:n - k], fill=half + (255,))
    for h in (-.45, 0, .45):
        d.line([(cx + L * u * ca - h * e * sa, cy + L * u * sa + h * e * ca) for u, e in zip(t[2:-1], hw[2:-1])], fill=tuple(int(v * .7 + u * .3) for v, u in zip(c[:3], tip)) + (255,), width=2)
    d.line(P + Q, fill=(212, 128, 156, 255), width=2)


def lotus(base, x, y, s, bud=False):
    im, d = layer()
    d.line((x, y, x + rng.uniform(-20, 20), y + 300 * s), fill=(96, 132, 70, 255), width=int(11 * s))
    pk = lambda: jit((250, 208, 220) if rng.random() < .5 else (244, 180, 202), 5) + (255,)
    if bud:
        for a in (-1.9, -1.25, -1.57):
            petal(d, x, y + 8 * s, 118 * s, 25 * s, a, pk())
    else:
        for a in np.linspace(-3.3, .16, 9):
            petal(d, x, y, (128 + 10 * math.sin(a * 5)) * s, 31 * s, a, pk())
        for a in np.linspace(-2.75, -.4, 7):
            petal(d, x, y, 122 * s, 32 * s, a + .08, pk())
        d.ellipse((x - 27 * s, y - 56 * s, x + 27 * s, y - 22 * s), fill=(222, 196, 84, 255))
        for k in range(9):
            d.ellipse((x + (-20 + k * 5) * s - 3, y - (44 + 5 * math.sin(k * 2)) * s - 3, x + (-20 + k * 5) * s + 3, y - (44 + 5 * math.sin(k * 2)) * s + 3), fill=(140, 134, 58, 255))
        for a in (-2.95, -2.2, -1.57, -.95, -.2):
            petal(d, x, y + 12 * s, (88 if abs(a + 1.57) < 1 else 112) * s, 34 * s, a, pk())
    over(base, im, .7)


def main():
    b = sky_water()
    ridge(b, HOR - 40, 180, (150, 178, 186), 4, .75)
    ridge(b, HOR - 10, 120, (120, 154, 152), 9, .6)
    im, d = layer()
    pagoda(d, 1890, HOR - 40, 1.25)
    over(b, im, 1.2)
    shore(b)
    im, d = layer()
    bridge(d, 1560, 2760, HOR + 128, 1.0)
    pavilion(d, 1420, HOR + 112, 1.28)
    over(b, im, .9)
    ref = ImageChops.offset(im.transpose(Image.FLIP_TOP_BOTTOM), 0, 2 * (HOR + 156) - H)     # 亭子的倒影
    a = np.asarray(ref.filter(ImageFilter.GaussianBlur(6))).copy()
    a[..., 3] = (a[..., 3] * .42 * (Y > HOR + 156) * (.6 + .4 * np.sin(Y * .35))).astype('uint8')
    b.alpha_composite(Image.fromarray(a))
    im, d = layer()
    for gx, gy, gs, f in ((980, 1190, 1.02, 1), (760, 1236, 1.14, -1)):
        d.ellipse((gx - 150 * gs, gy + 16 * gs, gx + 150 * gs, gy + 46 * gs), outline=(206, 226, 226, 200), width=4)
        d.ellipse((gx - 90 * gs, gy + 12 * gs, gx + 90 * gs, gy + 56 * gs), fill=(222, 234, 232, 110))
        goose(d, gx, gy, gs, f)
    over(b, im, .8)
    willow(b, 150, 1330, 1130, .5, 3)
    willow(b, 2660, 1050, 900, -.6, 8)
    # 荷叶从远到近
    ps = sorted((rng.uniform(1230, 2010), rng.uniform(-40, W + 40)) for _ in range(120))
    ps = [q for q in ps if not (q[0] < 1330 and 560 < q[1] < 1180)]
    fl = [(1330, 1880, .55), (1420, 2380, .7), (1440, 420, .74), (1500, 1330, .86), (1590, 1990, 1.05), (1640, 760, 1.2), (1700, 2480, 1.15), (1760, 1540, 1.32), (1800, 250, 1.2)]
    items = [(y, 0, x, 0) for y, x in ps] + [(y, 1, x, s) for y, x, s in fl] + [(1560, 2, 560, .8), (1660, 2, 1760, .95), (1480, 2, 2160, .7), (1730, 2, 1060, 1.0)]
    for y, k, x, s in sorted(items, key=lambda i: (i[0], i[1])):
        z = (y - 1150) / 850
        if k == 0:
            pad(b, x, y, 50 + 175 * z * rng.uniform(.8, 1.15), .33 + .1 * z, up=rng.random() < .3 * z + .1)
        else:
            lotus(b, x, y - 90 * s, s * 1.05, bud=k == 2)
    im = b.convert('RGB').filter(ImageFilter.GaussianBlur(.8))
    # 烧瓷的颗粒感，颜色偏蓝绿、微微褪
    c = np.asarray(im, np.float32)
    c = c * (.965 + .07 * cloud(W, H, 5, rng, 2))[..., None]
    g = c.mean(-1, keepdims=True)
    c = g + (c - g) * .92
    c = c * .93 + np.array([12, 13, 11])
    Image.fromarray(np.clip(c, 0, 255).astype('uint8')).save(ROOT / 'mural.png')


if __name__ == '__main__':
    main()
