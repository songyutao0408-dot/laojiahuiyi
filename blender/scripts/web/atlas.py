"""把一张张小图拼成几张大图，记下每块放在哪儿；存成 PNG。"""
import numpy as np
from PIL import Image


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= .0031308, a * 12.92, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - .055)


def fill(a, mask, n=6):
    """没拍到的地方用旁边的颜色填上，免得边上露黑"""
    a, m = a.copy(), mask.copy()
    for _ in range(n):
        if m.all():
            break
        s, w = np.zeros_like(a), np.zeros(m.shape, 'float32')
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            q = np.roll(m, (dy, dx), (0, 1)).astype('float32')
            s += np.roll(a, (dy, dx), (0, 1)) * q[..., None]
            w += q
        k = ~m & (w > 0)
        a[k] = s[k] / w[k][:, None]
        m |= k
    if not m.all():
        a[~m] = a[mask].mean(0) if mask.any() else .5
    return a


class Atlas:
    def __init__(self, size=2048, pad=8):
        self.size, self.pad, self.items = size, pad, []

    def add(self, key, maps):
        self.items.append((key, maps))

    def build(self):
        """返回 (每页 {kind: uint8 图}, {key: (页, x0, y0, w, h)})，坐标是 0..1，原点左上"""
        S, pads = self.size, {}
        spots, pages, shelves = {}, 0, []
        for key, m in sorted(self.items, key=lambda i: -i[1]['color'].shape[0]):
            h, w = m['color'].shape[:2]
            p = self.pad if max(h, w) + 2 * self.pad <= S else 0                         # 占满一整张的不用留边
            pads[key] = p
            for s in shelves:
                if s['x'] + w + 2 * p <= S and h + 2 * p <= s['h']:
                    break
            else:
                y = max([q['y'] + q['h'] for q in shelves if q['page'] == pages - 1], default=S)
                if y + h + 2 * p > S:
                    pages, y = pages + 1, 0
                s = dict(page=pages - 1, x=0, y=y, h=h + 2 * p)
                shelves.append(s)
            spots[key] = (s['page'], s['x'] + p, s['y'] + p, w, h)
            s['x'] += w + 2 * p
        out = [{} for _ in range(pages)]
        for k in ('color', 'orm', 'normal'):
            for i in range(pages):
                out[i][k] = np.zeros((S, S, 3 if k == 'orm' else 4), 'uint8')
        for key, m in self.items:
            soft = m.get('soft')                                                   # 半透明的：有一点颜色就算
            m = {k: a.astype('float32') for k, a in m.items() if k != 'soft'}
            pg, x, y, w, h = spots[key]
            p = pads[key]
            mask = m['color'][..., 3] > (.03 if soft is not None else .5)
            for k in ('color', 'orm', 'normal'):
                a = fill(m[k][..., :3], mask) if not mask.all() else m[k][..., :3]
                a = np.concatenate([srgb(a), np.clip(m[k][..., 3:], 0, 1)], -1) if k == 'color' else np.concatenate([np.clip(a, 0, 1), np.clip(m[k][..., 3:], 0, 1)], -1) if k == 'normal' else np.clip(a, 0, 1)
                a = np.pad((a * 255 + .5).astype('uint8'), ((p, p), (p, p), (0, 0)), 'edge')
                out[pg][k][y - p:y + h + p, x - p:x + w + p] = a
        return out, {k: (pg, x / S, y / S, w / S, h / S) for k, (pg, x, y, w, h) in spots.items()}


def save(pages, folder, name):
    for i, p in enumerate(pages):
        for k, a in p.items():
            Image.fromarray(a).save(f'{folder}/{name}{i}_{k}.png', compress_level=2)
