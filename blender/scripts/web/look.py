"""把 Blender 的颜色处理（AgX + 对比）做成一张查找表，网页照着查，颜色才一致；再拍一张四周的天光图给反光用。

  python blender/scripts/web/look.py web/public/models
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import bpy
import numpy as np

N, LO, HI = 48, -10.0, 6.5                                                             # 每边几格；亮度范围（2 的几次方，相对 0.18）


def lut(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.view_settings.view_transform, sc.view_settings.look = 'AgX', 'AgX - Medium High Contrast'
    sc.view_settings.exposure, sc.view_settings.gamma = 0, 1
    x = .18 * 2 ** (LO + (HI - LO) * np.arange(N) / (N - 1))
    x[0] = 0
    b, g, r = np.meshgrid(x, x, x, indexing='ij')
    a = np.stack([r, g, b, np.ones_like(r)], -1).reshape(N, N * N, 4)                  # 一行是一层蓝；宽 N*N
    im = bpy.data.images.new('表', N * N, N, alpha=False, float_buffer=True)
    im.colorspace_settings.name = 'Linear Rec.709'
    im.pixels.foreach_set(a.astype('float32').ravel())
    s = sc.render.image_settings
    s.file_format, s.color_mode, s.color_depth = 'PNG', 'RGB', '16'
    p = pathlib.Path(folder).resolve() / '_lut.png'
    im.save_render(str(p), scene=sc)
    q = bpy.data.images.load(str(p))
    q.colorspace_settings.name = 'Non-Color'
    o = np.empty(N * N * N * 4, 'float32')
    q.pixels.foreach_get(o)
    o = o.reshape(N, N * N, 4)[..., :3].reshape(N, N, N, 3)                             # [蓝][绿][红]
    p.unlink()
    (p.parent / 'look.bin').write_bytes((np.clip(o, 0, 1) * 255 + .5).astype('uint8').tobytes())
    print('查找表', N, 'grey .18 →', o[int(round(-LO / (HI - LO) * (N - 1)))][int(round(-LO / (HI - LO) * (N - 1)))][int(round(-LO / (HI - LO) * (N - 1)))])


if __name__ == '__main__':
    lut(sys.argv[1])
