# TASK-239 黑林隘道竖切片

> 这里记录初版配方。新作遵循[桌面美术预算](../../../../docs/ASSET_PIPELINE.md#桌面美术预算)，不把初版面数、采样和变体数量当作上限。

圣盾王国用双山墙、高钟楼、深木构和中性板岩。苍穹汗国用高台、扎绳毡顶、低圆民居和大檐布棚。同用途建筑用体块、屋顶和构件区分。玻璃、墙石、瓦片、毡布和文明固定强调色各自保留，阵营色落在独立的挂旗或门帘上。

- [v2 清单](../../../client/public/assets/models/v2/manifest.json)记录 32 座建筑、10 个单位、15 个自然与资源模型和 6 件道具。城镇中心三个时代各有独立模型，两种城门各以内容包的 1×1 基段导出。
- 脚本从内容包读取建筑占地。几何合并后对比实际尺寸，再检查 GLB 的落地原点、真实阵营色图元和三角面。UV0 铺设共享表面，UV1 烘焙模型自己的 AO 与曲率。 [逐件数据](../../../client/public/assets/models/v2/reports.json)
- 人体按轻重甲共用骨架和体块，村民外露五官简化，肩胸、膝肘、握持和衣摆保留结构。两类马按不同背长、肩高和颈胸比例建模。罩袍、适用盾面和队旗各是独立图元，纹章另挂透明贴花。 [结构参考与制作稿](../../../../docs/art/civs/blackwood-unit-structure.md)
- 橡树、松树、白桦各三个变体，叶片采用独立的 alpha 裁切插片。石块使用 Rico Cilliers 的 *Boulder 01*，悬崖沿用 Dario Barresi、Rico Cilliers 的 *Rock Face 02*，均为 CC0。保留扫描的正面和 UV，降面后补悬崖背面以便独立摆放。 [Boulder 01](https://polyhaven.com/a/boulder_01) · [Rock Face 02](https://polyhaven.com/a/rock_face_02)

## 桌面新作：八邦先遣与军械

两套开局三视稿在 [vanguard](../../concepts/vanguard/) 和 [outworks](../../concepts/outworks/Outworks.svg)。玩法配对见[文明开局](../../../../docs/CIVS.md#31-桌面开局第一座特色据点)。以下入口产出**作者件**，不是旧版切片重导；在仓库根运行，给每个脚本独立的临时输出目录。

| 对象 | 制作入口和交付要点 |
| --- | --- |
| 8 名先遣兵 | [form-vanguard](authoring/sources/form-vanguard/) 做 Form 绑定与四级网格；随角色交付 VAT、姿态参考，重算 [出招轨迹](authoring/sources/form-guard/combat-tracks.mjs) 及 `--edges`，核对持具离手与蹄底。新角色清单见 [vanguard.json](../../src/v2/vanguard.json)。 |
| 8 座训练据点 | [outworks](authoring/sources/outworks/issue.py) 先查占地，再烘建筑图集。同步清单，不把队色写死在基础纹理里。 |
| 8 座文明奇观 | [monument-workshop](authoring/sources/monument-workshop/issue.py) 在 Blender 后台执行，参数 `-- --out <临时目录> all`。核对 7×7 边界、红蓝队色与反向入口。 |
| 41 件攻城器械 | `python -B packages/assets-gen/blender/v2/authoring/sources/engine-yard/issue.py --output <临时目录> --blender <Blender.exe> [资产ID...]`。保留骨架和时钟，重造轮组、牵引、投臂和炮膛；UV0 对应材质，UV1 取接触遮蔽曲线。只用 `--proof` 的预览件不可发布。 |
| 17 件车船 | [convoy-workshop](authoring/sources/convoy-workshop/issue.py) 用 `--out <临时目录> --bake`。16 套运动件，另有一座苍穹迁营牛车静态后备，不能拿后备替换运动件。 |

动态件从 `authoring/desktop/` 连同 `vat/<ID>/` 一起交付，建筑和牛车后备从 `authoring/building-atlases/` 交付。用 `pnpm assets:desktop --models-only --only <逗号分隔的ID>` 发布，再加 `--validate` 做只读比对；另跑全资产检查和桌面实机。不要用离线白模或固定灯光图代替游戏摄像机。

## 构建与审片

在仓库根目录运行。Blender 默认占两条 CPU 线程。单位随构建自动生成 TASK-228 的 30 fps VAT，并同步至桌面资产目录。`vat.json` 记录每个图元的 `isTeamColor` 和对应区域。

```powershell
pnpm assets:build --only v2_town_center_west_europe_dark,v2_town_center_steppe_nomad_dark --skip-previews
pnpm assets:inspect --id v2_town_center_west_europe_dark,v2_town_center_steppe_nomad_dark
pnpm assets:validate --only v2_town_center_west_europe_dark,v2_town_center_steppe_nomad_dark
```

`previews/` 收录默认镜头审片卡、24 px 八席位对照和同尺寸运动对照。默认镜头卡沿用资产检查器的 45° 方位、约 37° 俯角和 16.5 瓦片正交视野。

[63 件模型总览](previews/asset-overview.jpg) · [逐件审片数据](previews/inspection.json) · [建筑八席位](previews/building-seats.png) · [单位八席位](previews/unit-seats.png) · [初版与精修版的同尺寸运动](previews/unit-motion.png) · [VAT 与蒙皮抽检](previews/unit-vat-audit.json)
