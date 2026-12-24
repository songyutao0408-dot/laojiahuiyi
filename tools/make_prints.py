"""画印刷、喷漆的字：三马车栏板上的“时 风”和两道白线。输出 textures/painted/"""
import pathlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from make_couplets import cloud, ss

ROOT = pathlib.Path(__file__).resolve().parents[1] / 'textures'


def black(size, weight=900):
    f = ImageFont.truetype(str(ROOT / 'fonts' / 'NotoSansSC.ttf'), size)
    f.set_variation_by_axes([weight])
    return f


def shifeng():
    w, h = 2560, 600                                     # 1.64 × .385 m
    a = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(a)
    for y in (118, 478):
        d.rectangle((60, y - 8, w - 60, y + 8), fill=255)
    for ch, cx in (('时', 470), ('风', 2040)):
        t = Image.new('L', (400, 400), 0)
        ImageDraw.Draw(t).text((200, 200), ch, 255, font=black(300), anchor='mm')
        t = t.transform((400, 400), Image.AFFINE, (1, .10, -20, 0, 1, 0), Image.BICUBIC)       # 喷漆的字，微微斜
        a.paste(255, (cx - 200, 298 - 200), t)
    rng = np.random.default_rng(12)
    m = np.asarray(a.filter(ImageFilter.GaussianBlur(1.3))) / 255.
    n = cloud(w, h, 70, rng, 6)
    n2 = cloud(w, h, 14, rng, 3)
    m = m * (1 - ss(.60, .68, n * .72 + n2 * .28)) * (.82 + .18 * n2)
    c = np.array([226, 222, 210.]) * (.86 + .18 * n)[..., None]
    Image.fromarray(np.dstack([np.clip(c, 0, 255), m * 255]).astype('uint8'), 'RGBA').save(ROOT / 'painted' / 'shifeng.png')



def flour():
    """面粉袋上的红字"""
    w, h = 800, 1160
    a = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(a)
    d.text((w / 2, 440), '面 粉', 255, font=black(250), anchor='mm')
    d.text((w / 2, 760), '25公斤', 255, font=black(130, 700), anchor='mm')
    for y in (250, 640):
        d.rectangle((90, y - 6, w - 90, y + 6), fill=255)
    rng = np.random.default_rng(5)
    m = np.asarray(a.filter(ImageFilter.GaussianBlur(1.6))) / 255.
    m = m * (.55 + .4 * cloud(w, h, 90, rng, 5)) * (1 - ss(.66, .74, cloud(w, h, 40, rng, 5)))
    c = np.array([184, 58, 48.]) * np.ones((h, w, 1))
    Image.fromarray(np.dstack([c, m * 255]).astype('uint8'), 'RGBA').save(ROOT / 'painted' / 'flour.png')


def blue_rim():
    """厨房那个盆：同样的花，口沿改蓝的"""
    for n in ('basin_in', 'basin_out'):
        p = np.asarray(Image.open(ROOT / 'painted' / f'{n}.png').convert('RGBA')).copy()
        k = p.shape[0] // 7
        q = p[:k].astype(int)
        red = (q[..., 0] - q[..., 2] > 60) & (q[..., 0] - q[..., 1] > 60)
        q[red] = q[red][:, [2, 1, 0, 3]] * [1, 1, .62, 1] + [12, 28, 0, 0]
        p[:k] = np.clip(q, 0, 255)
        Image.fromarray(p).save(ROOT / 'painted' / f'{n}_blue.png')


SS = 3                                                    # 先画大三倍再缩，边才细


def canvas(w, h, bg=(0, 0, 0, 0)):
    im = Image.new('RGBA', (w * SS, h * SS), bg)
    return im, ImageDraw.Draw(im)


def save(im, name, w, h):
    im.resize((w, h), Image.LANCZOS).save(ROOT / 'painted' / name)


def blob(cx, cy, r, k, amp, rng, rot=0.0, n=90):
    """花瓣一圈的外轮廓"""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    q = r * (1 - amp + amp * np.abs(np.cos((a + rot) * k / 2)) ** .6) * (1 + .04 * np.sin(a * 5 + rng.uniform(0, 6)))
    return [(cx + x, cy + y) for x, y in zip(q * np.cos(a), q * np.sin(a))]


def leaf_poly(x, y, a, L, W, bend=.15):
    t = np.linspace(0, 1, 24)
    w = W * np.sin(np.pi * t ** .8)
    cx, cy = L * t, bend * L * np.sin(np.pi * t)
    p = np.r_[np.c_[cx, cy + w], np.c_[cx, cy - w][::-1]]
    c, s = np.cos(a), np.sin(a)
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in p]


def peony(d, x, y, r, rng, cols, leaf=None):
    """一朵牡丹：一层层花瓣由深到浅；cols 从外到里"""
    if leaf:
        for a in np.linspace(0, 6.283, 7)[:-1] + rng.uniform(0, 1):
            d.polygon(leaf_poly(x + r * .5 * np.cos(a), y + r * .5 * np.sin(a), a + rng.normal(0, .25), r * .95, r * .2), fill=leaf[0])
            d.line([(x + r * .6 * np.cos(a), y + r * .6 * np.sin(a)), (x + r * 1.35 * np.cos(a), y + r * 1.35 * np.sin(a))], fill=leaf[1], width=max(2, int(r * .025)))
    n = len(cols)
    for i, c in enumerate(cols):
        q = r * (1 - .80 * i / n)
        for a in np.linspace(0, 6.283, 7 - i // 2)[:-1] + i * .5:
            rr = q * .52
            px, py = x + q * .52 * np.cos(a), y + q * .52 * np.sin(a)
            d.polygon(blob(px, py, rr, 5, .14, rng, a), fill=c)
            d.line(blob(px, py, rr, 5, .14, rng, a) , fill=tuple(int(v * .82) for v in c[:3]) + (c[3] if len(c) > 3 else 255,), width=max(1, int(r * .014)))


def mat():
    """炕席：苇篾编的人字纹。RGB 是颜色，A 是高低"""
    n, w = 1024, 1024 / 48
    y, x = np.mgrid[0:n, 0:n].astype(float)
    i, j = (x // w).astype(int), (y // w).astype(int)
    z = np.abs((i % 24) - 12)
    over = ((j + z) // 2) % 2 == 0
    fx, fy = x / w - i, y / w - j
    rng = np.random.default_rng(3)
    vc, hc = rng.random(48), rng.random(48)
    tone = np.where(over, vc[i % 48], hc[j % 48])
    f = np.where(over, fx, fy)
    fib = np.where(over, cloud(n, n, 3, rng, 2), cloud(n, n, 3, rng, 2).T)
    st = np.where(over, rng.random((1, n)).repeat(n, 0), rng.random((n, 1)).repeat(n, 1))
    edge = np.clip(np.minimum(f, 1 - f) / .16, 0, 1)
    c = np.array([178, 142, 82.]) * (.72 + .34 * tone + .16 * (st - .5) + .10 * (fib - .5))[..., None]
    c *= (.45 + .55 * edge)[..., None]
    h = (.45 + .4 * np.sin(np.pi * np.clip(f, 0, 1)) * np.where(over, .75 + .25 * np.sin(np.pi * ((fy + (j + z) % 2) / 2)), .75 + .25 * np.sin(np.pi * ((fx + (j + z) % 2) / 2))))
    Image.fromarray(np.dstack([np.clip(c, 0, 255), np.clip(h * 255, 1, 255)]).astype('uint8'), 'RGBA').convert('RGB').save(ROOT / 'painted' / 'mat.png')
    Image.fromarray(np.clip(h * 255, 0, 255).astype('uint8')).save(ROOT / 'painted' / 'mat_h.png')


def tiled(draw, n):
    """四边能接上：画九遍"""
    for dx in (-n, 0, n):
        for dy in (-n, 0, n):
            draw(dx * SS, dy * SS)


def satin():
    """缎子被面的织花：灰度图，亮的是花、中间调是叶子和缠枝"""
    n = 1024
    im = Image.new('RGBA', (n * SS, n * SS), (0, 0, 0, 255))
    d = ImageDraw.Draw(im)

    def one(dx, dy):
        rng = np.random.default_rng(8)
        for k, (x, y, r) in enumerate(((260, 270, 150), (770, 760, 165), (760, 250, 95), (250, 770, 100))):
            x, y, r = x * SS + dx, y * SS + dy, r * SS
            for a in rng.uniform(0, 6.283, 3):
                t = np.linspace(0, 1, 50)
                pt = [(x + r * (1 + 1.3 * u) * np.cos(a + u * 1.6), y + r * (1 + 1.3 * u) * np.sin(a + u * 1.6)) for u in t]
                d.line(pt, fill=(105, 105, 105, 255), width=5 * SS)
                for q in (18, 30, 42):
                    d.polygon(leaf_poly(*pt[q], a + 2 + rng.normal(0, .5), 52 * SS, 15 * SS), fill=(120, 120, 120, 255))
            peony(d, x, y, r, rng, [(v, v, v, 255) for v in (190, 225, 205, 245, 215)], ((112, 112, 112, 255), (70, 70, 70, 255)))
    tiled(one, n)
    save(im.convert('RGB'), 'satin.png', n, n)


def floral():
    """门帘的布：白底织着一朵朵小红花"""
    n = 1024
    im = Image.new('RGBA', (n * SS, n * SS), (232, 226, 210, 255))
    d = ImageDraw.Draw(im)

    def one(dx, dy):
        rng = np.random.default_rng(4)
        for i in range(6):
            for j in range(6):
                x, y = ((i + .5 * (j % 2)) * n / 6 + rng.normal(0, 5)) * SS + dx, (j * n / 6 + rng.normal(0, 5)) * SS + dy
                r = 26 * SS
                a0 = rng.uniform(0, 6)
                for a in (a0, a0 + 2.4):
                    d.polygon(leaf_poly(x + r * .6 * np.cos(a), y + r * .6 * np.sin(a), a, r * 1.15, r * .26), fill=(96, 122, 74, 255))
                for a in np.linspace(0, 6.283, 6)[:-1] + a0:
                    d.polygon(blob(x + r * .52 * np.cos(a), y + r * .52 * np.sin(a), r * .5, 3, .12, rng, a), fill=(190, 34, 38, 255))
                d.ellipse((x - r * .22, y - r * .22, x + r * .22, y + r * .22), fill=(232, 190, 96, 255))
    tiled(one, n)
    a = np.asarray(im.resize((n, n), Image.LANCZOS).convert('RGB')).astype(float)
    y, x = np.mgrid[0:n, 0:n]
    a *= (.93 + .07 * (np.sin(x * 2 * np.pi / 4) * np.sin(y * 2 * np.pi / 4)))[..., None]
    Image.fromarray(np.clip(a, 0, 255).astype('uint8')).save(ROOT / 'painted' / 'floral.png')


def basin():
    """洋瓷盆。in：内壁展开（横是绕一圈，下边是盆底、上边是盆口）；out：外壁展开；fish：盆底金鱼"""
    w, h = 3072, 512
    red, wht = (186, 22, 30, 255), (236, 232, 222, 255)
    im = Image.new('RGBA', (w, h), wht)
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(1)
    band = Image.new('L', (w, h), 0)
    b = ImageDraw.Draw(band)
    f = black(150, 900)
    for i in range(8):
        cx = (i + .5) * w / 8
        for s in (-1, 1):                                  # 双喜：两个喜并起来
            b.text((cx + s * 47, 175), '喜', 255, font=black(118, 900), anchor='mm')
        b.rectangle((cx - 92, 158, cx + 92, 168), fill=255)
        q = cx + w / 16
        for s in (-1, 1):                                  # 两边的剪纸花
            for k in range(3):
                b.polygon(leaf_poly(q + s * 8, 200, -np.pi / 2 + s * (.35 + .5 * k), 105 - 14 * k, 16), fill=255)
        for a in np.linspace(0, 6.283, 6)[:-1]:
            b.ellipse((q + 24 * np.cos(a) - 17, 205 + 24 * np.sin(a) - 17, q + 24 * np.cos(a) + 17, 205 + 24 * np.sin(a) + 17), fill=255)
    for x in range(0, w, 32):
        b.ellipse((x + 4, 268, x + 28, 292), fill=255)
    d.rectangle((0, 0, w, 74), fill=red)
    im.paste(red, (0, 0), band)
    im.filter(ImageFilter.GaussianBlur(1)).convert('RGB').save(ROOT / 'painted' / 'basin_in.png')
    im = Image.new('RGBA', (w, h), wht)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, 60), fill=red)
    for i in range(6):
        cx, cy = (i + .5) * w / 6, 250
        for s in (-1, 1):
            for k in range(5):
                d.polygon(leaf_poly(cx + s * (14 + 38 * k), cy + (k % 2) * 16 - 8, (0 if s > 0 else np.pi) + s * (-.7 if k % 2 else .7), 78 - 6 * k, 13), fill=red)
        for a in np.linspace(0, 6.283, 6)[:-1]:
            d.ellipse((cx + 26 * np.cos(a) - 18, cy + 26 * np.sin(a) - 18, cx + 26 * np.cos(a) + 18, cy + 26 * np.sin(a) + 18), fill=red)
    im.filter(ImageFilter.GaussianBlur(1)).convert('RGB').save(ROOT / 'painted' / 'basin_out.png')
    n = 1024
    im, d = canvas(n, n, (236, 232, 222, 255))
    c = n * SS / 2
    for k in range(9):
        r = c * (.96 - .02 * k)
        v = 236 - 9 * (8 - k)
        d.ellipse((c - r, c - r, c + r, c + r), fill=(v - 16, v, v + 4, 255))
    for a in np.linspace(0, 6.283, 9)[:-1]:                 # 水草
        for k in range(4):
            d.polygon(leaf_poly(c + .72 * c * np.cos(a), c + .72 * c * np.sin(a), a + np.pi + (k - 1.5) * .45, 210 * SS / 2, 11 * SS), fill=(70, 128, 84, 255))
    for s in (1, -1):                                       # 一对金鱼，头尾相对
        def T(p, s=s):
            return [(c + s * x * SS, c + s * y * SS) for x, y in p]
        body = [(q[0] / 1, q[1] / 1) for q in leaf_poly(-40, 150, -.25, 270, 74, .10)]
        for a, L, W in ((2.6, 210, 46), (3.1, 230, 52), (3.65, 200, 44)):
            d.polygon(T(leaf_poly(-20, 150, a, L, W, .22)), fill=(236, 116, 40, 255))
            d.line(T([(-20, 150), (-20 + L * .85 * np.cos(a), 150 + L * .85 * np.sin(a))]), fill=(250, 190, 110, 255), width=3 * SS)
        d.polygon(T(body), fill=(214, 44, 26, 255))
        for i in range(6):
            for j in range(3):
                x, y = 15 + i * 26, 150 - i * 4 + (j - 1) * 28 + (i % 2) * 10 - 18
                d.arc((*T([(x - 14, y - 14)] if s > 0 else [(x + 14, y + 14)])[0], *T([(x + 14, y + 14)] if s > 0 else [(x - 14, y - 14)])[0]), 90, 270, fill=(250, 170, 90, 255), width=3 * SS)
        for a, L in ((-1.9, 95), (1.7, 90)):
            d.polygon(T(leaf_poly(90, 118 if a < 0 else 166, a, L, 24)), fill=(240, 136, 60, 255))
        x, y = T([(196, 100)])[0]
        d.ellipse((x - 15 * SS, y - 15 * SS, x + 15 * SS, y + 15 * SS), fill=(248, 240, 220, 255))
        d.ellipse((x - 8 * SS, y - 8 * SS, x + 8 * SS, y + 8 * SS), fill=(20, 16, 16, 255))
    save(im.convert('RGB'), 'basin_fish.png', n, n)


def dial():
    """座钟表盘：银白一圈、黑阿拉伯数字，中间透出木头（透明）"""
    n = 1024
    im, d = canvas(n, n)
    c = n * SS / 2
    d.ellipse((0, 0, 2 * c, 2 * c), fill=(212, 208, 196, 255))
    for i in range(60):
        a = i * np.pi / 30
        r0, w = (.90, 7) if i % 5 == 0 else (.93, 3)
        d.line([(c + c * r0 * np.sin(a), c - c * r0 * np.cos(a)), (c + c * .975 * np.sin(a), c - c * .975 * np.cos(a))], fill=(26, 24, 22, 255), width=w * SS)
    for i in range(1, 13):
        a = i * np.pi / 6
        d.text((c + c * .765 * np.sin(a), c - c * .765 * np.cos(a)), str(i), (22, 20, 20, 255), font=black(112 * SS, 500), anchor='mm')
    q = c * .60
    d.ellipse((c - q, c - q, c + q, c + q), fill=(150, 142, 126, 255))
    q = c * .585
    d.ellipse((c - q, c - q, c + q, c + q), fill=(0, 0, 0, 0))
    for s in (-1, 1):
        x, y = c + s * .36 * c, c + .20 * c
        for r, v in ((.085, (170, 164, 150, 255)), (.06, (18, 16, 15, 255)), (.03, (120, 112, 98, 255))):
            d.ellipse((x - r * c, y - r * c, x + r * c, y + r * c), fill=v)
    for dx, dy in ((-.06, -.22), (.06, -.22), (0, -.32)):   # 小红商标
        d.ellipse((c + (dx - .055) * c, c + (dy - .055) * c, c + (dx + .055) * c, c + (dy + .055) * c), outline=(170, 30, 26, 255), width=5 * SS)
    save(im, 'dial.png', n, n)


def magpie():
    """大衣柜小门上的漆画：一枝红白梅花，一只喜鹊"""
    n = 1024
    im, d = canvas(n, n)
    rng = np.random.default_rng(5)

    def branch(p, a, L, w, lv):
        pts = [p]
        for _ in range(12):
            a += rng.normal(0, .17)
            p = (p[0] + L / 12 * np.cos(a), p[1] - L / 12 * np.sin(a))
            pts.append(p)
        for i in range(12):
            d.line(pts[i:i + 2], fill=(74, 46, 34, 255), width=int(max(2, w * (1 - i / 15)) * SS))
        tips.extend(pts[3:])
        if lv < 2:
            for i in (4, 7, 9):
                branch(pts[i], a + rng.choice([-1, 1]) * rng.uniform(.5, 1.0), L * .5, w * .5, lv + 1)
    tips = []
    branch((330 * SS, 930 * SS), 1.45, 780 * SS, 26, 0)
    branch((350 * SS, 700 * SS), .55, 420 * SS, 15, 1)
    for i in rng.choice(len(tips), min(56, len(tips)), replace=False):
        x, y = tips[i]
        x, y, r = x + rng.normal(0, 12) * SS, y + rng.normal(0, 12) * SS, rng.uniform(17, 31) * SS
        c = [(196, 30, 42, 255), (216, 66, 76, 255), (240, 226, 222, 255)][rng.choice(3, p=[.45, .3, .25])]
        for a in np.linspace(0, 6.283, 6)[:-1] + rng.uniform(0, 1):
            q = r * .56
            d.ellipse((x + r * .55 * np.cos(a) - q, y + r * .55 * np.sin(a) - q, x + r * .55 * np.cos(a) + q, y + r * .55 * np.sin(a) + q), fill=c, outline=(120, 20, 30, 255), width=SS)
        d.ellipse((x - r * .2, y - r * .2, x + r * .2, y + r * .2), fill=(236, 190, 80, 255))
    k, w, b = (24, 28, 34, 255), (238, 236, 228, 255), (44, 74, 108, 255)
    P = lambda *a: leaf_poly(a[0] * SS, a[1] * SS, a[2], a[3] * SS, a[4] * SS, a[5] if len(a) > 5 else .1)
    d.polygon(P(690, 470, .50, 270, 17, .02), fill=k)       # 尾巴
    d.polygon(P(690, 462, .36, 235, 14, .02), fill=b)
    d.polygon(P(720, 480, 3.40, 250, 50), fill=k)           # 身子
    d.polygon(P(690, 492, 3.30, 165, 34, -.1), fill=w)
    d.polygon(P(640, 440, -.95, 200, 40, .2), fill=k)       # 张开的翅膀
    d.polygon(P(650, 425, -.80, 160, 24, .2), fill=b)
    d.polygon(P(640, 440, -.60, 120, 22, .2), fill=w)
    d.polygon(P(625, 470, .95, 165, 34, -.2), fill=k)
    d.ellipse((452 * SS, 392 * SS, 524 * SS, 456 * SS), fill=k)
    d.polygon([(456 * SS, 412 * SS), (402 * SS, 420 * SS), (458 * SS, 430 * SS)], fill=k)
    d.ellipse((474 * SS, 410 * SS, 486 * SS, 422 * SS), fill=w)
    save(im, 'magpie.png', n, n)


def flowers():
    """暖壶、茶盘上的印花；枕头上的喜字；缝纫机的金花"""
    n = 768
    im, d = canvas(n, n)
    rng = np.random.default_rng(2)
    g = ((58, 104, 60, 255), (150, 176, 110, 255))
    peony(d, 330 * SS, 330 * SS, 190 * SS, rng, [(206, 40, 60, 255), (224, 84, 98, 255), (236, 130, 138, 255), (244, 176, 176, 255), (250, 214, 160, 255)], g)
    peony(d, 540 * SS, 560 * SS, 115 * SS, rng, [(236, 196, 90, 255), (244, 216, 130, 255), (250, 234, 178, 255)], g)
    save(im, 'peony.png', n, n)
    im = Image.new('RGBA', (512, 512), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((256, 256), '喜', (206, 160, 60, 255), font=black(400, 800), anchor='mm')
    a = np.asarray(im).copy()
    y, x = np.mgrid[0:512, 0:512]
    a[..., 3] = (a[..., 3] * (.72 + .28 * np.sin((x + y) * .9))).astype('uint8')       # 绣线
    Image.fromarray(a).save(ROOT / 'painted' / 'xi.png')
    im, d = canvas(1024, 256)
    for i in range(8):
        x, s = (64 + i * 128) * SS, 1 if i % 2 else -1
        t = np.linspace(0, 1, 60)
        for q in (1, -1):
            d.line([(x + 44 * SS * (1 - u) * np.cos(u * 8 * q), 128 * SS + s * 60 * SS * (1 - u) * np.sin(u * 8)) for u in t], fill=(204, 162, 74, 255), width=6 * SS)
        for a in (.6, 2.5, 4.0):
            d.polygon(leaf_poly(x, 128 * SS, a, 70 * SS, 9 * SS), fill=(204, 162, 74, 255))
    for y in (20, 236):
        d.line([(0, y * SS), (1024 * SS, y * SS)], fill=(204, 162, 74, 255), width=6 * SS)
    save(im, 'gold.png', 1024, 256)


if __name__ == '__main__':
    for f in (shifeng, mat, satin, floral, basin, dial, magpie, flowers, flour, blue_rim):
        f()
        print(f.__name__)
