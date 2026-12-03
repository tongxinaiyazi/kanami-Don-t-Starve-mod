# 香奈美三视图验收

目标版本为本机《饥荒联机版》765779。对照图第一排使用用户的正侧面和确认的新背面，第二排由编译后的游戏图集和站姿组装，第三排使用 Klei Mod Tools 随附的 `sample_build/build.scml` 与本机 Wilson 站姿。各角色等高并对齐脚底，方便比较头身比例与轮廓。

- 正面核对心形耳坠和发饰、蓝瞳、粉色左侧挑染、网袖与实色袖的分侧、白裙和粉色里衬。
- 右侧核对蓝色单眼、发饰位置、后发轮廓、网袖近臂、腿包和靴形。远脚向近脚收拢，延续原版侧向站姿。
- 背面核对心形发饰在画面左侧、长发遮住后颈与腰带、粉裙衬从发梢下露出、腿环在画面右侧。普通形态采用袖口直接衔接衣身的轮廓，无独立肩头、肘或脖子贴片。
- 使用 Klei 编译器生成角色图集，再从 ZIP 的 `build.bin` 和 KTEX 图集读回 17 个符号、270 张符号帧。读取 162 个动作片段的 3,077 帧，逐帧完成 46,302 处领口、肩、肘、腕、腰、髋、踝检查，未检出接缝失败。复活动作引用的 `headbase_hat/9` 是原版 Wilson 同样缺省的槽位，普通头部仍有对应帧。
- 修正侧面靴子与裙摆重叠、后发在转头时错位、脸部贴块的边框，以及制作动作使用原版矩阵时产生的后发横缝。常用动作抽样见编译包动作图。
- 使用纳西妲订阅版的编译贴图作同尺度对照，查看约 100 像素高的站姿和跑步。香奈美背面头发保留叠接，正背抬腿时把相应小腿与鞋靴提到裙前。此项鞋靴可见比例的数值属于前一版站姿，最新正面步幅见下文。[纳西妲工坊页](https://steamcommunity.com/sharedfiles/filedetails/?id=3520190450)
- 隔离专服完成加载、普通工具动作和死亡掉落测试。17 项中 16 项通过，巨型作物徒手采收在新旧贴图和动画代码两组都失败，报 `native PICK action did not harvest giant plant`。
- 558 项离线回归通过，覆盖普通形态的面部对齐和 3.0.0 的弦化、幽灵资源。本机开发副本的 127 个文件均与源码 SHA256 一致。
- 游戏客户端画面和远端联机视觉待实测。

## 背面遮挡与正面跑步

确认稿中的后发在背向动作里遮住身体、手臂和裙装。发梢在待机和跑步时摆动，头顶和发饰跟随头部。动态腿部使用动作轨道与髋位区分左右，进食、说话等全向片段按实际绘制朝向选图。3,014 个普通形态帧逐帧检查了双腿，一侧有腿环，另一侧为普通袜。

以用户截图对应的跑姿为基准，逐帧比对正面起跑、循环和收步共 28 帧。沿用原有弯膝贴图、靴子角度、抬脚高度、身体起伏及图层顺序。脚踝靠近同侧髋部时保持原位，向外甩到最远处时，水平距离从 45.61 收到 41.05 个动画单位，缩小 10%。[正面修改前后动图](kanami-front-run-compare.webp) · [三向跑步](kanami-turnaround-run.webp)

## 上一轮待机修正

- 隐藏手与袖子后，曾在侧面裙片及正面后发里看到原图的拳头。已补齐被手遮住的裙布和后发，去掉衣身上的肩块，正背待机时让活动的手显示在裙摆前。
- 小腿停止取样于靴口上方。袜子沿原图的腿轴对准活动鞋口，腿包只由腿部显示。普通待机正、侧、背各 66 帧，两只鞋的变换矩阵在每个循环中都保持不变。三向鞋底高度差均小于 0.1 个动画单位。借用待机姿势的枪弩射击沿用相同站姿，跑步和工具动作保留原有步幅。
- 弦化与幽灵的两个编译包及幽灵头像已按 Git 的 3.0.0 发布提交 `7e4679a` 逐字节还原。三个方向的九段弦化动作与发布版逐帧一致，每个方向的待机均为 1 帧。
- [三向待机局部动图](kanami-motion-preview/00-idle-detail.webp) 和 [修正前后截图](kanami-motion-preview/00-idle-compare.png) 来自游戏格式贴图与动作包的离线渲染。

## 后发补绘

内建 ImageGen 只用于补全三视图中被头、衣服和肢体遮住的后发内侧。原三视图的可见外轮廓和发饰进入拆件。补绘源图为 `art/klbq_kanami/body-turnaround/hair-underpaint.png`。

> Edit the attached exact character model sheet to extract and complete the three detached LONG REAR HAIR CURTAINS only, for 2D cutout animation of this exact character. Preserve the original clean black ink, angular cel highlights, pale silver-lavender hair and muted purple shadow palette. Three evenly spaced separate parts on one true transparent RGBA image, left to right matching the exact input front view, input profile facing right, input back view. Each part must be a single closed connected lavender hair silhouette, no gray background. Start each curtain at upper hidden scalp root, then the full long loose wavy curls all the way to the same curled tips at thigh level. Front has two full flowing wings as in the reference, side has volume trailing to the LEFT and none in front of the face, rear has two full flowing wings. Reconstruct the center region hidden behind the face, neck and clothes as uninterrupted lavender hair so moving sprite legs, clothing and arms may be layered in front. Completely erase all skin, face, head shape, bangs, top of head, ornament, ponytail hardware, body, limbs and clothing. Keep the pink-dyed dangly strand only where it passes below the head near the relevant side as in exact source. Match original external contours and accurately retain the reference's specific curl directions. Tightly matching original art, no reinterpretation, no text, no objects, no shadows/gradients in the backdrop.
