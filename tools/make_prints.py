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


if __name__ == '__main__':
    shifeng()
