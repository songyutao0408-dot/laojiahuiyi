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

网页版（第八阶段）。`夹` 是随便一个临时夹，贴图、低模都存在里头，别删，断了接着跑：

```bash
pip install xatlas; python tools/fetch_ktx.py; (cd web && npm install)         # 头一回
python blender/scripts/web/look.py web/public/models                            # 颜色查找表（AgX），一次就行
python blender/scripts/web/capture.py walls --tmp 夹 --scale 1                  # 拍一个部分（共 19 个，名字见 parts.ALL）；--redo 大门扇 只重拍这几件
python blender/scripts/web/peek.py 夹 1 图.png "mother*" 1.55,1.05,1.35,.33,.48,-.05 45    # 不烘光先看拍得对不对，半分钟
python blender/scripts/web/yard_web.py --tmp 夹 --scale 1 --out web/public/models   # 只改了一个区，别的加 --keep yard,west,far 沿用旧光（那几个区的形状不能动过）； 拼大图、烘光、导出；--quick 看个大概
python blender/scripts/web/yard_web.py --tmp 夹 --scale 1 --out web/public/models --light fire,lamp,tv,night,dawn,noon,dusk --light-only   # 只烘光不重导形状；fire 灶火、lamp 里屋灯、tv 电视是单独的层；光已烘过的会沿用，要重烘先删 夹/{档}_{区}_light.*
python blender/scripts/web/ktx.py 夹 yard,far,west,east,kitchen web/public/models   # 压贴图（等上一步说“全部”再跑，不然新模型配旧光）
node web/pack.mjs web/public/models yard,far,west,east,kitchen                  # 压模型
(cd web && npx vite build) && node tools/web_shots.mjs 图夹 yard_east,gate_out 3   # 按成品图的机位连拍，并排对比
node tools/walk_test.mjs web/public/models/yard.json                            # 走路自检：每间屋都进得去、不穿墙
node tools/web_views.mjs 图夹                                                     # 三种视角、手机竖屏带界面各截一张，手机真按摇杆走
node tools/web_walk.mjs 出.mp4 960 540 进门                                     # 录走路视频：进门 / 里屋 / 厨房 / 东边；`一天 time=dawn` 边走边从清晨换到夜里
node web/single.mjs web/public/models 出.html [高清] && node tools/single_test.mjs 出.html 图夹 [手机]    # 打单文件，再断网双击打开自检。打两份：小的 114 MB（_s 贴图，手机、传微信），高清 240 MB（电脑）；都不入库
node web/site.mjs web/public/models docs && node tools/site_test.mjs docs 图夹 [手机]    # 打放到网上的那份（docs/，入库，GitHub Pages 从这个分支的 /docs 发布），再自检；docs/ 不走 LFS（Pages 读不了）；每更新一次仓库就大两百来 MB，攒够了改动再打
node tools/film.mjs 夹 样；录；声；合 出.mp4                                        # 录成片：镜头路线在 tools/film_route.js（一句一个动作），先“样”出小样看快慢，再“录”正片（1080p 30 帧，五六个小时，断了重跑接着录），“声”算声音，“合”接起来配乐；成片不入库
# 网址参数：?time=dawn|noon|dusk|night  ?lamp=on  ?tv=on  ?quality=low；截图、录像工具最后一个参数可以带这些
node tools/web_measure.mjs 机位 焦距 "名:x0,x1,y0,y1"                            # 量线性亮度，和三维软件对数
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
- [ ] 八、动作、烘焙、网页版：走进去、互动、音乐、单文件 HTML（五步都做完了，等用户看过 ④⑤）

第八阶段分五步，每步做完给用户看：① 门口样板搬进网页（用户认可）→ ② 整个院子和三间屋，三种视角、手机能走（做好了，对比图和走路视频在 `renders/web/`，用户认可）→ ③ 四档时间（做好了，对比图 `renders/web/07~09`、视频 `一天.mp4`，用户认可）→ ④ 动作、互动、音乐（做好了，视频在 `renders/web/`）→ ⑤ 单文件（做好了）。④⑤ 用户说做完一起看，等用户确认。已经放到 GitHub Pages：https://songyutao0408-dot.github.io/laojiahuiyi/ ，从这个分支的 /docs 发布，推上去一两分钟自动更新，**这个分支不能删**。用户在手机上走了一圈（“整体做的非常棒了”），提的四条改在 v41：厨房去门、让出路，公鸡上三马车，西北屋提亮、座钟看得清，荡秋千不闪。Release 还没问过。

## 网页版怎么做的

- 19 个部分各开一个进程拍，互不影响；`parts.py` 写每件怎么拍：平的 `panel`（正对着拍，带起伏）、立体的 `prop`（减面 + 烘）、叶子 `greens.cards`、头发和毛 `greens.hair / fur`、纱 `gauze`
- 五个区各自一套大图和光照图：yard、far（远处）、west、east、kitchen；大图 4096，最后一张按需裁小
- 天光和反弹光烘进光照图，太阳直射网页实时算；法线图第四格是高低 ±2.5 cm，拿它给每块砖算影子；粗糙度那张不能用 basis-lz 压，会串色
- 网页只画正面：`lowpoly.outward()` 把面翻朝外，两边都看得见的薄片补一层背面，往里错开 0.8 毫米
- 四档时间：每档一套基础光（`{档}_{区}.webp`，**不含灶火**）+ 三个能开关的层（`layers.json`）；换档只换贴图和 uniform，不重编材质（`main.js` 的 setTime）；雾、星星月亮、炊烟、灯泡都在 `air.js`，网页自己画
- 会动的（人、动物、压水井、风箱、门帘、灯绳）：`web/rig.py` 配骨头，每点最多跟 4 根，存成点属性 `_BONE/_WEIGHT` 随 glb 走；网页 `act.js` 换成 SkinnedMesh，动作和手的 IK 都在网页里算，不用动画片段。骨头静止时没有转角、用世界坐标
- 取文件只走 `files.js`：网站按网址取，单文件从页面里拆（`web/box.js`，由 `web/single.mjs` 塞进去）；新加的文件别自己 fetch，不然单文件里会缺
- 点了才动的在 `play.js`（`things` 一条就是一件能做的事：在哪儿、多近、做什么）；声音在 `sound.js`，音效现场合成，背景音乐是文件
- 会动的件上颗粒要用静止时的位置（`lit` 的 boned），不然花纹在身上爬
- 看动作：`node tools/web_acts.mjs 图夹 机位.json quality=low` 连拍拼条；`node tools/web_walk.mjs 出.mp4 960 540 动手`（或 `屋里`）模拟按键走一圈，声音一起录；`node tools/play_test.mjs [手机]` 八样互动挨个真按一遍，改了互动必跑
- 秋千：静止姿势是“刚推完”，手离背 18 厘米，摆幅不到 0.17 就碰不着；打枣不打秋千头顶那一片
- 座钟的针没有自己的光照格子，网页里借最近邻居的光（`main.js` 的 `small`）；钟面有自己的格子，**别再去借**，借到钟圈缝里就一团黑
- 影子分两层（`shadow.js` 的 `layered`）：房子树木隔几帧画一次存底，人和动物每帧补画；不能再改回一起隔帧画，人的影子会慢半拍，衣服一闪一闪
- 屋里的反光按这屋平常的亮度比（`seenK`），不然铁的、瓷的、上漆的全是黑的；木头、布这类粗的再压到四分之一，不然发白、露方块
- `units(split=…)`：套在别的架子底下、但要凑近看的（座钟、暖水壶、茶盘）单独算一件，不然跟条几合用一张贴图，又糊又有棱角
- 去掉一件、别的都没动，又不想重烘整个院子：`yard_web.py --ghost 去掉的件:排它前头的件 --keep yard,far,east --air env_kitchen`，先用 `UV2=` 导一份核对格子没挪
- 只想挪几个点的样子、不想重烘光：给件加 `show`（`finish.merge`），光照还按原来的算
- 画质两档：页面上的「高清 / 流畅」当场换（`main.js` 的 `setQuality`）。流畅省的是影子取点（看影子图多大定，不重编材质）、抗锯齿、画的大小（最后一遍放大再收边）；电脑上两档用的都是大贴图，手机平时用小的，点高清才换大的（只换颜色那张，省内存）。没挑过的电脑跑不动会自己换成流畅；没用上显卡会提示开硬件加速
- 电脑上先画一遍远近（`front`），挡住的不算颜色，画面一个点都不差；只放实心、不会动的件
- 各档的亮度在 `main.js` 的 `EV()`：站在哪屋、那屋光有多亮（mean）就给多少曝光
- 减面日志里带“！”的是走样了，加面数或者拆开
- `web/public/models/` 不入库，用上面的命令重做

踩过的坑（都修了，别再犯）：

- 衣服只取一层（`thin`），两层减面以后里层会戳出来；人的光照图不能用六面平投，衣襟袖口会串到里层变黑
- 烘光时金属没有漫反射，要先把金属度关掉，不然铝盆、轮毂全黑
- 院外杨树林要一起挡光，不然西墙亮三倍
- 原模型朝里的面，遮挡会量成 0，网页里全黑：`lowpoly.bake` 会往反方向再量一遍
- 头发 = `greens.cap` 发壳（真发丝烘在一层壳上）+ 少量碎发；眉毛 `ink` 直接画进脸的贴图；狗身子 `puff` 按毛的厚度鼓起来再烘；衣服盖着的皮肤 `tuck` 往里收
- 羽毛这种比光照格子还碎的，`prop(..., feather=True)`，不走光照图
- 面光源朝自己的 -Z 照：电视光曾经转反了，全照在电视壳上
- 单独的光层（灶火、灯、电视）烘的时候太阳要关掉，不然正午的树影混进去，夜里一开灯院子像白天；烘完看一眼 `layers.json`，院子那几张的 mean 应该比夜里的基础光还小
- 烘光时最多再开一个 `quality=low` 的浏览器，开两个加压贴图就会爆内存，烘光白跑
- 压在别的东西底下的光照点用 8 毫米的遮挡判断（`_near.npy`），不能拿“是不是 0”判断，屋里采样少时噪点也是 0
- 重拍（capture）同一个部分不能同时开两遍，会互相覆盖
- 皮肤、衣服的起伏在网页里要压淡（`greens.calm`，皮肤三成、布四成），不然斜着照像砂纸、像撕破
- 几层衣服互相陷进去的地方遮挡量成 0，露在外头就是黑斑：`greens.unbury`
- 圆乎乎的东西（人、动物、被褥）光照要收到顶点上抹匀：`finish.soft`
- 走近了的马赛克是压缩留下的方块，`materials.js` 里的 grain 按真尺寸打散；只打散土墙这类粗贴图，布的花纹不能动
- 材质用了 TexCoord 的 Normal（喜鹊、面粉袋的字），看的是自己的朝向，改过以后要重拍
- 打散的颗粒必须一直是两三个像素大，比错开的幅度大了就连成一条条虫子（`materials.js` 的 oct）
- 走路时各屋各有各的亮度（`expose` 里的 gain）：站在外头往黑屋里看、站在屋里往外看，都往当前亮度上靠一半；厨房太黑太亮，光照再往中间收一收（even）
- 门环这种小圆件要用 `prop(..., fine={'门环': 260})` 单独减面，不然成了六边形；门上贴的福字要和门板转同一个角度
- 量“谁挡人”只看包围框会把散开的草梢也算上，改了东西要跑 walk_test，再录一段走路看顺不顺
- **高画质的浏览器截图不能和烘光同时跑**，内存会爆，烘光被系统杀掉；烘光时只开 `quality=low`
- 沿用旧光时灯没进过渲染，取太阳方向前要 `view_layer.update()`，不然树影全朝正下方
- 墙角接缝会漏进天光（夜里、正午屋里一道白），`main.js` 的 `plug()` 在墙芯里塞黑条挡住
- 去亮噪点不能“比周围中位数亮就删”：黑屋子四成的点是 0，会把仅有的光全删掉，变暗又起花斑；用 `finish.share_out` 把多出来的摊给周围，总光量不变
- 又暗又要凑近看的件（厨房门洞、外屋那套家具）跟着整区一起烘采样不够，一半格子是 0，去噪后成一块块黑斑：放进 `finish.py` 的 `CLOSE`，单独多采样补烘
- 拉灯、开电视后眼睛的适应要跳一下（`expose` 的 blink，灯亮那一步当场再算一次，不然有一帧全白），不然白成一片；厨房门洞算在院子区，亮度另给（`doorGain`），不然在屋里看太亮
- 屋里看不见雾：站在屋里时 3.5 米内不算雾（`mistNear`），不然清晨门窗白成一片
- 毛发、叶子的贴图缩小级数要限制，不然会混进图集里旁边东西的颜色（头发发红、狗发白）

## 下次注意

- 公鸡打鸣只做了动作，没有声音（合成的不像真的，要就找录音）
- 成品图在 `renders/family`、`renders/yard`、`renders/inside`（1536 × 1024 左右，72~80 采样，一张 6~10 分钟）；等用户核对。第八阶段烘焙要在用户核对之后做，内容一改就得重烘
- 屋里的图：北屋用 `--light noon --ev .75`，厨房用 `--light morning --ev .8`；傍晚的光进不了屋
- **人物位置都不动**（用户定的）：不管清晨还是夜里，每个人始终在各自的位置做各自的动作

- 屋里机位的曝光写在 `SHOTS` 第 6 项；屋里太黑先看这个，再看“天光口”
- 粮食粒、草籽这类成千上万的小东西用 `core/shapes.scatter()`

- 整个院子一份场景要占十二三 GB 内存，**同时只能渲染一份**；草图用 `--parts` 只建要看的几样，可以几份并行

- 主镜头改用 `yard_east`（父亲、大黄、母亲同框）；`door_sample.py` 的 hero 只当质感标准
- 门板的开合角度（左 62°、右 15°）是为了能看见倒福定的，可改
