"""把一张张小图拼成几张大图，记下每块放在哪儿；存成 PNG。"""
import numpy as np
from PIL import Image


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= .0031308, a * 12.92, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - .055)


def fill(a, mask, n=10):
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


def blur(a, r):
    """方框平均，半径 r"""
    for ax in (0, 1):
        c = np.cumsum(np.concatenate([np.zeros_like(a.take([0], ax)), np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(2)], 'edge')], ax), ax)
        n = a.shape[ax]
        a = (c.take(range(2 * r + 1, n + 2 * r + 1), ax) - c.take(range(0, n), ax)) / (2 * r + 1)
    return a


def pack(boxes, W, H):
    """把长方形塞进尽量少的 W×H 大图：记着每张图里所有空着的长方形，大的先放，放进剩边最少的那块。返回 ({名: (页, x, y)}, 页数)"""
    free, spots = [], {}
    for key, (w, h) in sorted(boxes.items(), key=lambda i: (-max(i[1]), -min(i[1]))):
        best = None
        for g, L in enumerate(free):
            for x, y, a, b in L:
                if w <= a and h <= b:
                    q = (min(a - w, b - h), max(a - w, b - h), g, x, y)
                    best = q if best is None or q < best else best
        if best is None:
            free.append([(0, 0, W, H)])
            best = (0, 0, len(free) - 1, 0, 0)
        g, x, y = best[2:]
        spots[key] = (g, x, y)
        cut = []
        for a, b, c, d in free[g]:
            if x >= a + c or x + w <= a or y >= b + d or y + h <= b:
                cut.append((a, b, c, d))
                continue
            cut += [q for q in ((a, b, x - a, d), (x + w, b, a + c - x - w, d), (a, b, c, y - b), (a, y + h, c, b + d - y - h)) if q[2] > 0 and q[3] > 0]
        cut = list(dict.fromkeys(cut))
        free[g] = [p for p in cut if not any(p != q and p[0] >= q[0] and p[1] >= q[1] and p[0] + p[2] <= q[0] + q[2] and p[1] + p[3] <= q[1] + q[3] for q in cut)]
    return spots, len(free)


class Atlas:
    def __init__(self, size=4096, pad=8):
        self.size, self.pad, self.items = size, pad, []

    def add(self, key, maps):
        self.items.append((key, maps))

    def build(self):
        """返回 (每页 {kind: uint8 图}, {key: (页, x0, y0, w, h)})，坐标是 0..1，原点左上"""
        S = self.size
        size = {key: m['color'].shape[1::-1] for key, m in self.items}
        pads = {key: self.pad if max(q) + 2 * self.pad <= S else 0 for key, q in size.items()}      # 占满一整张的不用留边
        boxes = {key: (w + 2 * pads[key], h + 2 * pads[key]) for key, (w, h) in size.items()}
        spots, pages = pack(boxes, S, S)
        dims = [(S, S)] * pages
        last = {key: boxes[key] for key, q in spots.items() if q[0] == pages - 1}
        for W, H in ((S // 4, S // 4), (S // 2, S // 4), (S // 2, S // 2), (S, S // 2)):                # 最后一张装不满就裁小
            if all(w <= W and h <= H for w, h in last.values()):
                few, n = pack(last, W, H)
                if n == 1:
                    spots.update({key: (pages - 1, x, y) for key, (_, x, y) in few.items()})
                    dims[-1] = (W, H)
                    break
        spots = {key: (g, x + pads[key], y + pads[key], *size[key]) for key, (g, x, y) in spots.items()}
        out = [{} for _ in range(pages)]
        for k in ('color', 'orm', 'normal'):
            for i in range(pages):
                out[i][k] = np.zeros((*dims[i][::-1], 3 if k == 'orm' else 4), 'uint8')
        for key, m in self.items:
            soft = m.get('soft')                                                   # 半透明的：有一点颜色就算
            m = {k: a.astype('float32') for k, a in m.items() if k != 'soft'}
            pg, x, y, w, h = spots[key]
            p = pads[key]
            mask = (m['color'][..., 3] > (.03 if soft is not None else .5)) & (m['orm'][..., :3].max(-1) > 0)      # 没拍到的地方有时存成不透明的黑，粗糙度是 0 的就是
            for k in ('color', 'orm', 'normal'):
                a = fill(m[k][..., :3], mask) if not mask.all() else m[k][..., :3]
                a = np.concatenate([srgb(a), np.clip(m[k][..., 3:], 0, 1)], -1) if k == 'color' else np.concatenate([np.clip(a, 0, 1), np.clip(m[k][..., 3:], 0, 1)], -1) if k == 'normal' else np.clip(a, 0, 1)
                a = np.pad((a * 255 + .5).astype('uint8'), ((p, p), (p, p), (0, 0)), 'edge')
                out[pg][k][y - p:y + h + p, x - p:x + w + p] = a
        return out, {k: (pg, x / dims[pg][0], y / dims[pg][1], w / dims[pg][0], h / dims[pg][1]) for k, (pg, x, y, w, h) in spots.items()}


def save(pages, folder, name):
    import pathlib
    for f in pathlib.Path(folder).glob(f'{name}[0-9]*_*.png'):                                # 上回的页数可能更多，先清掉
        f.unlink()
    for i, p in enumerate(pages):
        for k, a in p.items():
            Image.fromarray(a).save(f'{folder}/{name}{i}_{k}.png', compress_level=2)
