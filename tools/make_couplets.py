"""画旧春联、福字：褪色的红纸 + 毛笔字，边上带破口（透明）。输出 textures/painted/*.png"""
import pathlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1] / 'textures'
FONT = str(ROOT / 'fonts' / 'MaShanZheng-Regular.ttf')


def cloud(w, h, cell, rng, octaves=4):
    """0..1 的云状噪声"""
    out = np.zeros((h, w))
    amp = 1.0
    for _ in range(octaves):
        gw, gh = max(2, int(w / cell) + 2), max(2, int(h / cell) + 2)
        g = Image.fromarray((rng.random((gh, gw)) * 255).astype('uint8')).resize((w, h), Image.BICUBIC)
        out += amp * np.asarray(g) / 255
        amp *= .5
        cell = max(cell / 2, 1.5)
    out -= out.min()
    return out / out.max()


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def paper(name, w, h, chars, vertical, seed, rot=0, diamond=False, size=.8, tear=1.0):
    rng = np.random.default_rng(seed)
    # 纸：大红褪成橘红、粉红，上半截晒得更厉害
    n1, n2, n3 = cloud(w, h, w * .9, rng), cloud(w, h, 60, rng), cloud(w, h, 9, rng, 3)
    y = np.linspace(0, 1, h)[:, None]
    fade = np.clip(.22 + .45 * n1 + .25 * (1 - y) + .25 * (n2 - .5), 0, 1)[..., None]
    c = np.array([146, 34, 28.]) * (1 - fade) + np.array([196, 112, 88.]) * fade
    c *= (.86 + .24 * n3)[..., None]
    drip = cloud(w, 8, 26, rng, 3)[:1].repeat(h, 0) * ss(.0, .8, cloud(w, h, h * .5, rng, 2))
    c = c * (1 - .22 * ss(.35, .7, drip))[..., None]
    c = c * (1 - .5 * ss(.62, .85, n2)[..., None]) + np.array([206, 160, 128.]) * .5 * ss(.62, .85, n2)[..., None]
    # 字
    ink = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(ink)
    k = len(chars)
    fs = int(min(w, h / k) * size) if vertical else int(min(h, w / k) * size)
    for i, ch in enumerate(chars):
        cx, cy = (w / 2, h * (i + .5) / k * .955 + h * .022) if vertical else (w * (i + .5) / k * .94 + w * .03, h / 2)
        t = Image.new('L', (fs * 2, fs * 2), 0)
        f = ImageFont.truetype(FONT, int(fs * rng.uniform(.96, 1.04)))
        ImageDraw.Draw(t).text((fs, fs), ch, 255, font=f, anchor='mm')
        t = t.filter(ImageFilter.MaxFilter(5)).rotate(rot + rng.uniform(-2.5, 2.5), Image.BICUBIC)
        ink.paste(255, (int(cx - fs + rng.uniform(-3, 3)), int(cy - fs + rng.uniform(-3, 3))), t)
    a = np.asarray(ink.filter(ImageFilter.GaussianBlur(1.2))) / 255.
    a = a * (.93 - .55 * ss(.5, .85, n1 * .5 + n3 * .5) - .25 * ss(.55, .8, n2))
    a = np.clip(a, 0, 1)[..., None]
    c = c * (1 - a) + np.array([34, 24, 22.]) * a
    # 破边、破洞
    X, Y = np.meshgrid(np.arange(w), np.arange(h))
    if diamond:
        e = (1 - (np.abs(X / w - .5) + np.abs(Y / h - .5)) * 2) * w * .36
    else:
        e = np.minimum(np.minimum(X, w - 1 - X), np.minimum(Y, h - 1 - Y)).astype(float)
    bite = cloud(w, h, 110, rng, 5)
    alpha = ss(0, 2, e - 3 - tear * 46 * ss(.6, .95, bite) - 5 * n3)
    hole = cloud(w, h, 90, rng, 5)
    if tear > .2:
        alpha *= 1 - ss(.9 - .05 * tear, .9 - .05 * tear + .015, hole)
    img = np.dstack([np.clip(c, 0, 255), alpha * 255]).astype('uint8')
    (ROOT / 'painted').mkdir(exist_ok=True)
    Image.fromarray(img, 'RGBA').save(ROOT / 'painted' / f'{name}.png')


if __name__ == '__main__':
    paper('west_right', 256 * 2, 2176 * 2, '春回大地千山秀', True, 3)
    paper('west_left', 256 * 2, 2176 * 2, '日暖神州万物荣', True, 8)
    paper('west_top', 1024 * 2, 280 * 2, '万象更新', False, 5)
    paper('fu_1', 900, 900, '福', True, 11, rot=180, diamond=True, size=.56, tear=.7)
    paper('fu_2', 900, 900, '福', True, 23, rot=180, diamond=True, size=.56, tear=.9)
    paper('east_right', 256 * 2, 2176 * 2, '天增岁月人增寿', True, 31)
    paper('east_left', 256 * 2, 2176 * 2, '春满乾坤福满门', True, 37)
    paper('east_top', 1024 * 2, 280 * 2, '四季平安', False, 41)
    paper('fu_3', 900, 900, '福', True, 53, rot=180, diamond=True, size=.56, tear=.8)
    paper('fu_4', 900, 900, '福', True, 59, rot=180, diamond=True, size=.56, tear=.8)
    for i, t in enumerate(('小麦', '花生', '玉米', '绿豆', '棉花', '黄豆', '芝麻', '谷子', '油菜籽', '高粱')):      # 粮缸上的红纸，次序同 layout.py
        paper(f'grain_{i}', 420, 420 * len(t) - (120 if len(t) == 3 else 0), t, True, 80 + i, tear=.35, size=.74)
    paper('shrine', 560, 1400, '天地神位', True, 64, tear=.1, size=.66)
