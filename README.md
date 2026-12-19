# 香奈美 · 谢幕曲

《饥荒联机版》角色模组，当前工程版本为 **3.3.5**，房主与加入者均需安装。

3.3.5 新增超弦奇点、快速采集与制作，调整弦能装甲和拓印终端，并改善模组兼容性。[3.3.5 更新清单](发布资料/klbq_kanami_v3_3_5/更新清单.md)

3.3.0 新增香奈美的吊坠，重绘演出领域并更新谢幕曲三种弹药特效。[3.3.0 更新清单](发布资料/klbq_kanami_v3_3_0/更新清单.md)

3.2.0 调整弦能栽培床配方，改用便便和草并减少石砖用量。[3.2.0 更新清单](发布资料/klbq_kanami_v3_2_0/更新清单.md)

3.1.3 修复记忆序列的制作栏显示，已记住且可随身制作的配方会出现在香奈美的个人物品栏。[3.1.3 更新清单](发布资料/klbq_kanami_v3_1_3/更新清单.md)

3.1.2 新增弦能栽培床，可自动浇水、采后留根并在局内切换布局。[3.1.2 更新清单](发布资料/klbq_kanami_v3_1_2/更新清单.md)

3.1.1 新增演出群伤开关，记忆序列记录亲手做成的配方。[3.1.1 更新清单](发布资料/klbq_kanami_v3_1_1/更新清单.md)

3.1.0 重绘普通形态三视图、立绘和头像，修正双手与双腿在动作中的拼接，保留 3.0.0 弦化和幽灵。[3.1.0 更新清单](发布资料/klbq_kanami_v3_1_0/更新清单.md)

2.6.0 新增火力大喵、防弹护窗和弦能装甲，扩充 Boss 掉落、晶体配方和装备成长。详见 [2.6.0 更新清单](发布资料/klbq_kanami_v2_6_0/更新清单.md)。玩法与配方见 [模组说明](mods/klbq_kanami/README.md) 与 [玩家介绍](docs/香奈美模组介绍.md)。

## 工程目录

- `mods/klbq_kanami` 为可部署的角色模组，根目录包含 `modinfo.lua` 和 `modmain.lua`。
- `mods/klbq_resources` 为配套资源包源码，供资源集成与回归验证使用。
- `art/klbq_kanami` 包含当前美术工程、Spriter 文件、注册数据和导出资源。
- `tools` 包含资源构建、检查、测试世界和打包工具。
- `tests` 包含 Lua 5.1 玩法回归和引擎测试夹具。
- `发布资料` 包含各版本介绍、更新说明、标题与预览图。
- `dist` 中的 Git 文件记录版本清单和发布校验结果，生成的 ZIP 保存在本机。

## 安装与开发

将 `mods/klbq_kanami` 放入 DST 安装目录的 `mods` 中，在世界的服务器模组菜单启用。地面和洞穴使用相同版本，更新后完整重启游戏与世界。

开发使用 Python 3、Pillow、Lupa 和本机安装的 DST 脚本。资源编译使用 Don't Starve Mod Tools。测试入口如下，其他机器的游戏路径需按 [构建说明](docs/BUILDING.md) 调整。

```powershell
python -m unittest discover -s tests/gameplay -q
```

## 发布与 GitHub 同步

根据版本更新元信息、发布资料并完成相应验证，随后运行打包工具。

```powershell
python tools/package_kanami.py
git add --all
git commit -m "Release X.Y.Z"
git push origin main
```

运行包与工程 ZIP 位于项目 `dist`。工坊上传器使用约定目录 `D:\SOFTWARE\DSTWorkshop\klbq_kanami`，发布文案同步到其上级目录。每次用户要求准备发布包，都应完成对应 Git 提交、推送并核对远端提交。具体约定见 [AGENTS.md](AGENTS.md)，当前版本验证见 [3.3.5 发布记录](docs/reports/release-3.3.5.md)。
