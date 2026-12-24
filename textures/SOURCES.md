# 贴图和字体来源

| 位置 | 来源 | 许可 | 用在哪 |
|---|---|---|---|
| `polyhaven/`（不进仓库） | [Poly Haven](https://polyhaven.com/textures)：dirt_floor、brown_mud_dry、cracked_red_ground、scuffed_cement、white_plaster_02、white_plaster_rough_01、dirty_concrete、rough_wood、brown_planks_09、bark_brown_01、excavated_soil_wall、clay_plaster、brown_mud_02、rusty_metal_03、rock_surface、hessian_230，2K | CC0 | 黄土、砖面、灰缝、石灰、水泥、木头、树皮 |
| `fonts/MaShanZheng-Regular.ttf`（不进仓库） | [Google Fonts：马善政毛笔楷书](https://fonts.google.com/specimen/Ma+Shan+Zheng) | SIL OFL 1.1 | 春联、福字 |
| `painted/` | 本项目自己画的，`tools/make_couplets.py` 生成 | 本项目 | 春联、横批、倒福、神位红纸 |
| `painted/mural.png` | 本项目自己画的，`tools/make_mural.py` 生成 | 本项目 | 影背墙瓷砖画 |

重新下载：`python tools/fetch_textures.py`；重新画春联：`python tools/make_couplets.py`
| `fonts/NotoSansSC.ttf`（不进仓库） | Google Fonts，思源黑体 | SIL OFL 1.1 | 三马车上的字、印刷字 |
| `painted/shifeng.png` | 本项目自己画的，`tools/make_prints.py` 生成 | 本项目 | 三马车栏板 |

`tools/make_prints.py` 画的（自己画的，没有版权问题）：炕席 mat、缎子被面 satin、印花布 floral、搪瓷盆 basin_*、钟面 dial、喜鹊登梅 magpie、牡丹 peony、喜字 xi、描金 gold、面粉袋 flour、栏板字 shifeng。
`tools/make_couplets.py` 画的：春联、福字、天地神位、粮缸红纸 grain_0…9。
里屋的三张挂历直接用 `assets/west-room-inner/calendars/` 里的照片（用户提供）。

人体（`human/`，不进仓库，用 `python tools/fetch_humans.py` 下载）：MakeHuman 的人体底模 hm08、变形目标、骨架权重、五张皮肤贴图，MakeHuman 官方以 CC0 发布；取自 PyPI `makehuman` 1.3.2 和 npm `makehuman-data` 0.0.2（这个旧 npm 包的底模文件里还写着更早的 AGPL3 说明，同一份底模官方后来改成了 CC0）。第三方署名的衣服、头发都没有用。
脸是用变形目标调出来的，不照着谁的照片；衣服、头发、鞋、大黄、猪、鸡都是本项目自己做的。
`blender/assets/people/*.npz` 是 `characters/bake.py` 布料模拟的结果。
