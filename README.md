# 老家回忆 · Blender 版

用 **Blender 建模**重做“复刻老家院子”。这里先放好了全部资料：完整提示词、素材图、背景音乐、旧版截图；接下来的模型和渲染也做在这个仓库里。

**旧版**（用 Three.js 写代码生成，质感不好，所以重做）
- 资料包：[songyutao0408-dot/laojiahuiyi](https://github.com/songyutao0408-dot/laojiahuiyi)
- 3D 场景代码：[songyutao0408-dot/laojia-yuanzi](https://github.com/songyutao0408-dot/laojia-yuanzi)
- 在线访问：https://songyutao0408-dot.github.io/laojia-yuanzi/

## 这是什么

用 Blender 建模的一个**写实风格**的 3D 场景，复刻 1990 年代（我七八岁时）**河北邢台任县农村老家的院子**。
能俯视、绕着看，也能以小孩的视线高度（1.2 米）走进院子、走进屋里。
院子里有北屋两间、厨房、大门、影背墙、茅厕、猪圈，泡桐、石榴、枣树、菜地、压水井；屋里的陈设一件件按家人回忆和照片做。
院子里还有人：父亲和大黄狗、洗衣服的母亲、在厨房烧火的姐姐、荡秋千的两个男孩，还有猪、公鸡和小鸡。

## 怎么做

所有东西都在 Blender 里建模、上材质、打光，用 Cycles 渲染出成品图；再烘焙导出成网页版，可以在电脑和手机上走进去看。
网页只负责播放 Blender 的成品，不在代码里建模。细节见提示词的[第五节](prompt/full-prompt.md#五技术路线与工程结构)。

旧版的样子（只看布局，质感要比它好）：

<img src="screenshots/01-top.jpg" width="49%"> <img src="screenshots/02-orbit.jpg" width="49%">

## 目录

| 位置 | 内容 |
|---|---|
| [`prompt/full-prompt.md`](prompt/full-prompt.md) | **最终版完整提示词（最重要）**。院子的内容、尺寸、位置，加上 Blender 的做法和分步计划。文中的［附件］都链接到了下面的素材图 |
| [`prompt/full-prompt.pdf`](prompt/full-prompt.pdf) | 同一份提示词的 PDF 版，方便打印和发给家人看 |
| [`prompt/scene-spec.md`](prompt/scene-spec.md) | 场景的详细描述和**逐轮修改记录**：哪些家人已确认、哪些是 AI 补的（标【待确认】）、哪些改过（带删除线的是旧说法） |
| [`prompt/layout.py`](prompt/layout.py) | 所有物体的**精确坐标和尺寸**（纯数据，Blender 脚本可以直接读；数值和旧版完全一样） |
| [`prompt/plan.svg`](prompt/plan.svg) | 俯视平面图，上北下南 |
| [`assets/`](assets/README.md) | **素材图和背景音乐**，按西北屋外屋、里屋、厨房、院子、人物、音频分好。[素材清单](assets/README.md)里逐张写了它做成了什么、按图改了哪些 |
| [`assets/replaced/`](assets/README.md#已被替换的旧素材-replaced) | 中途用过、后来换掉的旧素材，只留着备查 |
| [`screenshots/`](screenshots/README.md) | **旧版的截图**，按位置编了号，每张配了说明，用来核对内容和摆放 |
| [`AGENTS.md`](AGENTS.md) | 写给 AI 工具看的使用说明 |

## 怎么交给 AI 做

1. 把这个仓库的链接或者整个文件夹给 AI。
2. 跟它说：“先读 `AGENTS.md`，然后按 `prompt/full-prompt.md` 做。”
3. 它需要看某样东西长什么样时，会按提示词里的链接去 `assets/` 找图；想核对东西放在哪儿，就看 `screenshots/`。

## 几条家人明确说过的要求

- 写实、温暖怀旧，**不要卡通、不要低多边形**，不要现代元素。
- 院子里是裸露的黄土地，**没有砖路**；所有的砖都是很淡的旧红色。
- 人物在 Blender 里建模、手画的脸。**不要把真人照片上的脸贴到 3D 人物上**，像不像无所谓。
- 有【待确认】标记的地方是 AI 按常理补的，可以改。
