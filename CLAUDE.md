# 老家院子 · Blender 版

先读 `AGENTS.md`，主指令是 `prompt/full-prompt.md`。这里只记做到哪了、怎么跑。

## 怎么跑

```bash
pip install "bpy==5.2.*" pillow numpy        # Python 3.13
python tools/fetch_textures.py               # 下载扫描贴图和字体
python tools/make_couplets.py                # 画春联、福字
python blender/scripts/scenes/door_sample.py --shot hero --samples 20 --scale 40   # 快速看一眼，约 1 分钟
python blender/scripts/scenes/door_sample.py --shot hero,door,vat --samples 80 --scale 100 --out renders/door_sample
python blender/scripts/scenes/door_sample.py --save blender/samples/door_sample.blend
```

## 约定

- 坐标只在 `core/util.py` 的 `yard()` 里换算；尺寸位置只从 `prompt/layout.py` 读。
- 砖是真的一块块砌的（一顺一丁，24 × 11.5 × 5.3 cm），灰缝是单独一层；抹灰掉皮用网格陷下去露出底下的砖，不是画上去的。
- 材质都在 `materials/lib.py`；砖和灰缝共用 `weather()`，雨水印、泛碱才能连成一片。
- 光：`lighting/dusk.py`。灯的太阳高度 35°，天空里的太阳 16°。

## 进度

- [x] 质感样板：西北屋门口（`scenes/door_sample.py`），**等用户确认**
  - 用户要求先跳过第 1、2 步，挑一个场景看质感
  - 样板里厨房和院墙只是挡光的大形（`buildings/surroundings.py`），外屋只做了从门口能瞥见的炕、被子、蚊帐
- [ ] 第 1 步：`tools/gen_plan.py`、总场景 `yard.blend`、Git LFS
- [ ] 其余见 `prompt/full-prompt.md` 第七节

## 下次注意

- 按 `layout.py`，父亲和大黄就站在主镜头正前方，这次先没放，人物到第 10 步做；那时主镜头要重新选位置
- 门板的开合角度（左 62°、右 15°）是为了能看见倒福定的，可改
