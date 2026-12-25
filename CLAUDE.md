# 老家院子 · Blender 版

先读 `AGENTS.md`，主指令是 `prompt/full-prompt.md`。这里只记做到哪了、怎么跑。

## 怎么跑

```bash
pip install "bpy==5.2.*" pillow numpy        # Python 3.13
python tools/fetch_textures.py               # 下载扫描贴图和字体
python tools/make_couplets.py                # 画春联、福字
python tools/fetch_humans.py                 # 下载人体底模和皮肤贴图（MakeHuman，CC0）
python blender/scripts/scenes/door_sample.py --shot hero --samples 20 --scale 40   # 快速看一眼，约 1 分钟
python blender/scripts/scenes/door_sample.py --shot hero,door,vat --samples 80 --scale 100 --out renders/door_sample
python blender/scripts/scenes/door_sample.py --save blender/samples/door_sample.blend
```

整个院子（总场景）：

```bash
python tools/make_mural.py                   # 画影背墙瓷砖画
python blender/scripts/scenes/whole_yard.py --shot kitchen --light morning --samples 20 --scale 40
GROUND=.03 python blender/scripts/scenes/whole_yard.py --shot gate_out --parts walls,south,ground --samples 12 --scale 35   # 只建几样，草图更快
python blender/scripts/scenes/whole_yard.py --shot night_house --light night   # dawn 清晨 / noon 正午 / dusk 傍晚 / night 夜里
python blender/scripts/characters/bake.py mother                              # 重算谁的衣服（布料模拟，一个人 5~12 分钟）
python tools/check_people.py                                                  # 查穿帮：胳膊穿腿、衣服离身、坐空；改完人必跑
FINE=1 python ...                                                             # 人物近景：衣服皮肤再细分一次，多占内存
```

网页版（第八阶段）：

```bash
pip install xatlas; python tools/fetch_ktx.py; (cd web && npm install)         # 头一回
python blender/scripts/web/look.py web/public/models                            # 颜色查找表（AgX），一次就行
python blender/scripts/web/door_web.py --scale 1 --light 2048 --samples 40 --tmp 临时夹 --out web/public/models   # 拍平、减面、烘光；--redo 水缸,门扇 只重拍这几样
python blender/scripts/web/ktx.py 临时夹 door web/public/models && node web/pack.mjs door    # 压贴图、压模型
(cd web && npx vite build) && node tools/web_shot.mjs "fov=38.9&cam=-.9,1.2,.9,-2.77,1.12,-4" 图.png 1920 1280
node tools/web_walk.mjs 录像.mp4 960 540 7
```

## 约定

- 坐标只在 `core/util.py` 的 `yard()` 里换算；尺寸位置只从 `prompt/layout.py` 读。
- 砖是真的一块块砌的（一顺一丁，24 × 11.5 × 5.3 cm），灰缝是单独一层；抹灰掉皮用网格陷下去露出底下的砖，不是画上去的。
- 材质都在 `materials/lib.py`；砖和灰缝共用 `weather()`，雨水印、泛碱才能连成一片。
- 造型工具在 `core/shapes.py`：`frame()` 局部坐标架、`Bricks` 砌墙（墙角咬槎用 toothed）、`skin` 残留的灰皮、`lathe` 旋转体、`tube` 管子、`Merge` 合并小件。
- 四档时间、星空、灯泡、薄雾、炊烟都在 `lighting/times.py`。
- 人：`characters/`。`cast` 五个人的体型，`poses` 姿势，`garments` 裁衣服，`bake` 布料模拟（结果存 `blender/assets/people/*.npz`，入库），`wear` 穿戴，`hair` 头发，`family` 摆进院子。**改了姿势或衣服要重新 bake**；衣服底下的身体不生成（短袖、挽袖的胳膊要一直长到肩膀，不然袖口里露断茬）；脸是调出来的，不贴照片；父亲三十六七岁、母亲三十出头（用户定的，照片是父亲快七十岁拍的，要往年轻里调）。
- **人改完一定要凑近、绕一圈看**（前后左右、胳膊肘、袖口、板凳），只看远景会漏：母亲就这样漏过胳膊穿腿、坐空、袖子和胳膊断开。
- 动物：`animals/`。`clay` 捏形体，毛是一根根的发丝，大黄是农村土狗（嘴短、粗、钝，别像狐狸），公鸡羽毛是一片片的。
- 光：`lighting/dusk.py`（`morning()` 是早晨，看朝东的厨房用）。灯的太阳高度 35°，天空里的太阳 16°。

## 总计划（用户让自己规划步骤）

每个阶段做完都要：渲染 → 和 `renders/door_sample/` 比质感 → 提交推送 → 发图给用户核对位置和样子。

- [x] 样板：西北屋门口，用户认可，定为最低标准
- [x] 一、院子里的房和墙：总场景、北屋四面、天地神位、厨房外观和墙根的东西、土墙、大门、影背墙瓷砖画、茅厕、猪圈
- [x] 二、树、井、菜地：石榴、枣树和秋千、压水井、丝瓜豆角架、洋姜、青石板、指甲桃、墙头草、院外杨树林
- [x] 三、院子里的车：三马车、二八自行车
- [x] 四、西北屋：外屋、里屋
- [x] 五、东北屋、厨房里头
- [x] 六、人和动物：父亲和大黄、母亲、小女孩、两个男孩、黑猪、公鸡、小鸡
- [x] 七、四档时间、夜里的灯、炊烟、灶火；整个院子的成品图
- [ ] 八、动作、烘焙、网页版：走进去、互动、音乐、单文件 HTML

第八阶段分五步，每步做完给用户看：① 门口样板搬进网页（做好了，对比图在 `renders/web/`，等用户确认）→ ② 整个院子和三间屋，三种视角、手机能走 → ③ 四档时间 → ④ 动作、互动、音乐 → ⑤ 单文件。

## 网页版怎么做的

- 墙、地：正对着拍平成 颜色 / 遮挡·粗糙·金属 / 法线+高低（法线图第四格是高低 ±2.5 cm，网页拿它给每块砖算影子）；大的自动切块，每页 2048
- 圆的、小的东西：减面 + xatlas + 烘；树干用 `lowpoly.tube` 绕一圈展平；叶子烘小图、成千上万份实例，每片带一个“看得见多少天”
- 天光和反弹光烘进光照图（sqrt 8 位），太阳直射网页实时算（越远越虚的影子）；几何没变就不重算光
- 每件拍完存在 `临时夹/pieces/`，断了接着跑；提示“里外反了”的要把网格翻过来，网页只画正面
- 粗糙度那张不能用 basis-lz 压，会串色（树皮发紫发绿）；三维软件里两棵树的次序按 `LAYOUT` 取，别按集合名字
- 整院拍平和渲成品图不能同时跑，内存不够会被系统杀掉
- `web/public/models/` 不入库，用上面的命令重做
- 门口样板还差一点的：水缸沿右边有几道小黑茬（低模破面）、砖缝影子偏碎偏黑、门槛外那条石灰边偏亮；真手机、真显卡上的流畅度还没测（云端没有显卡）

## 下次注意

- 成品图在 `renders/family`、`renders/yard`、`renders/inside`（1536 × 1024 左右，72~80 采样，一张 6~10 分钟）；等用户核对。第八阶段烘焙要在用户核对之后做，内容一改就得重烘
- 屋里的图：北屋用 `--light noon --ev .75`，厨房用 `--light morning --ev .8`；傍晚的光进不了屋
- 夜里的图里父亲、母亲还在院子里原样站着，网页版要想好夜里人在哪儿

- 屋里机位的曝光写在 `SHOTS` 第 6 项；屋里太黑先看这个，再看“天光口”
- 粮食粒、草籽这类成千上万的小东西用 `core/shapes.scatter()`

- 整个院子一份场景要占十二三 GB 内存，**同时只能渲染一份**；草图用 `--parts` 只建要看的几样，可以几份并行

- 主镜头改用 `yard_east`（父亲、大黄、母亲同框）；`door_sample.py` 的 hero 只当质感标准
- 门板的开合角度（左 62°、右 15°）是为了能看见倒福定的，可改
