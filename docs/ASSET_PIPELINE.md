# 桌面资产管线 · Blender 5.3.0、glTF 与 VAT

**先分清在改哪一份。** 方向以[美术圣经](./ART_DIRECTION.md)为准。下面的桌面增量入口和街区合同优先；文中 WebGL、Draco、旧 PBR 库等描述的是共享旧资产或浏览器管线，不能拿浏览器的模型数量或帧率验收桌面。

| 层 | 入口 | 检查 |
| --- | --- | --- |
| 作者源 | [v2 制作说明](../packages/assets-gen/blender/v2/README.md) · [作者目录](../packages/assets-gen/blender/v2/authoring/) | 同步模型、贴图和动作源，区分样稿与正式发布；先核引用再动文件 |
| 运行副本 | [转码](../tools/desktop-assets/src/convert.ts) → `crates/empire-client/assets/` | 新克隆见[首次准备](../README.md#首次准备)；日常只更新目标 ID。检查阵营色、包围盒、纹理格式和 VAT |
| 实机与发行 | [原生审片](../tools/desktop-review/README.md) · [发行清单](../tools/desktop-package/package.py) | 用实际机位核对轮廓、通道、邻接与动作；打包再从源码树外启动，不能用审片目录代替游戏资源 |

## 桌面美术预算

**先定镜头要看见什么，再选交付成本。** 桌面美术没有统一的面数、贴图尺寸、采样率或变体数量上限。旧工单里的数字是当时的交付规格，表中的数量不是配额。超过参考值不需要特批，也不要求自动减面；低于参考值同样不能代替实机验收。

| 层次 | 允许放开的内容 | 交付时看什么 |
| --- | --- | --- |
| 母版与烘焙 | 高模雕刻、4K–8K 或更高源图、高帧率动作、遮蔽采样、试色和变体 | 按最终像素筛选；母版、试烘和运行副本分开。高精度源可以投射到原图集与顶点色，动作可重采样到原 VAT 时钟 |
| 运行资产 | 近景轮廓和材质按角色独立分配；建筑按出场频率、体量与遮挡分配；地貌、衣饰、街区、图标、拟音按需扩充 | 统计实际绘制档位和重复实例，不把四档索引相加。检查批次、共享贴图、显存、冷加载和包体变化；拟音变体数与同时混音声部数分开 |
| 实机 | 相同内容、种子、机位、画质和分辨率下交替测旧新版本；按改动选密集城区、林缘推拉、接战、连续下令、近景或全景 | 平均帧时增加 2%、P95 增加 3% 是**复核参考**，不是自动否决线。看每轮差异、明显新卡顿、进场和推进速度；有退化先定位，再按收益调整或保留原版。不能只报平均 FPS |

**校验不混用。** `[art-review]` 报实际值与参考值；单纯超出参考值不会使校验失败。空网格、越界、非法 UV、错绑、丢失阵营色、足迹或可通行净空错误仍是缺陷。保留运行格式、LOD、设备兼容和发行验收；旧版脚本的默认简化、图集尺寸和 30 Hz 烘焙是可复现配方，不是新作品的统一上限。浏览器 M15 及历史归档按原口径解释。入口：[帧时对照](../tools/desktop-review/README.md#美术改动的帧时对照)。

## 桌面版增量出片（2026-12-12）

**先选制作路径。** `pnpm assets:build --list` 查 ID。生成器有改动才重烘对应源件；已发布源件只需转码。验证已有模型不用先重建全库。

| 工作 | 从仓库根目录执行 |
| --- | --- |
| 修改生成器或指定拼件 | `pnpm assets:build --only <id1,id2> --skip-previews`，注意下方各类作者源的发布步骤 |
| 仅更新已发布源件的桌面副本 | `pnpm assets:desktop --models-only --only <id1,id2>`；强制更新加 `--force`，随后再加 `--validate` 执行第二遍回读。已有运行副本时，`--force --validate` 校验它，不会先覆盖它 |
| 快查与交付 | `pnpm assets:validate --only <id1,id2>` 定位问题；新 GLB 交付前跑完整 `pnpm assets:validate`，`pnpm verify` 已调用同一全套入口，通过后不用重复跑；仍需桌面审片 |
| 游戏内验收 | 用已编客户端对照默认机位、不同队色和实际行走路线。检查轮廓、邻接、选取、动作衔接与穿插；截图只证明该帧 |

**工作树原图复用。** 标准桌面目录仅对字节不变的 `vat/v2_*/{positions,normals}.png`、共享材质和饰条 PNG 使用[只读引用](../tools/desktop-assets/src/checkout-png.ts)。模型、VAT 布局、KTX2 和实际导出仍是独立文件。运行时先查实体文件，再按固定路径与长度、纳秒时间戳读源；打包选入时还核验 SHA-256。改原图后先同步对应 ID（材质用 `--materials-only`），再启动客户端；热改运行文件前先用 `EMPIRE_DESKTOP_COPY_PNG=1` 生成独立副本。禁止将运行文件硬链接到作者源。[旧树迁移与恢复](./DEV_TOOLKIT.md#单树-png-去重)。

### 阵营色按交付形态区分

旧工单中的“阵营色区域”首先指设计中允许染色的部分。**检查交付物实际使用的材质和绑定**，不要为了让名称一致而拆开已经合批的图集。

| 交付形态 | 阵营色合同 | 核对位置 |
| --- | --- | --- |
| 分材质模型 | 可染部件用精确槽名 `MAT_TEAM_COLOR`，不把全身或整片屋顶染成纯色 | [旧模型校验](../tools/asset-validator/src/cli.ts) |
| 桌面建筑图集 | `MAT_BUILDING_ATLAS`，每个建筑网格一个 primitive，`COLOR_0.r` 是阵营遮罩；不要再加独立槽 | [建筑校验](../packages/assets-gen/qa/validate-assets.mjs) · [桌面材质](../crates/empire-render/src/building_atlas.rs) |
| 单网格 VAT 图集单位 | 一个 `MAT_VAT_ATLAS` primitive，GLB 和 `vat.json` 的绑定均指向 `COLOR_0.r`。GLB、位置图、法线图和元数据同源发布 | [单位合同](../tools/desktop-assets/src/slice-unit-contract.ts) · [VAT 检查](../packages/assets-gen/qa/vat-bounds.mjs) |
| 风磨渡街区拼件 | 保留 `MAT_FORD` 系列材质与共享贴图，按件区分队色槽。例如 `lot-baker` 有独立队色槽，`cross-2` 没有。不要套用建筑图集的通道 | [实战清单](../packages/assets-gen/blender/v2/authoring/ward/assets/manifest.json) · [拼件同步](../tools/desktop-assets/src/ward.ts) |

### 街区、建筑与人物

**圣盾公共建筑**：先按实战选模查源。同一市场在不同地块可能是 `lot-market`（树庭）、`lot-weigh`（秤厅）、`v2_market_west_europe_arcade`（廊棚），跨街版为 `v2_market_west_europe_through`。前两者与 `lot-blacksmith`、六款 `lot-hall-*` 由 `ford_bake.py` 烘焙；后两者和 `v2_barracks_west_europe` 由 `boroughs/publish.py` 制作，母版放在 `authoring/building-atlases/`，运行版需折叠顶点通道。不能用展厅里的独立兵营替代实战图集，也不要把图集母版直接复制进客户端。

**瓦面与接缝**：兵营、廊棚和跨街廊市先按逻辑色格投影，再由 [guild_glaze.py](../packages/assets-gen/blender/v2/boroughs/guild_glaze.py) 同步重排 UV、底色、法线和 ORM。小五金与零星点色可四合一，队色、墙木和布面保留整格；连续大格给主瓦面，瓦头、搭口和磨损共用同一条缝。改动后检查各级缩放下是否串色。共享页建筑由 [ford_courses.py](../packages/assets-gen/blender/v2/ford_courses.py) 沿共边划分坡面；天窗与主坡各按实际坡度排瓦，屋脊方向与切线一起校正。柱脚、梁端、炉口的收边以真实接触面定位，配合局部遮蔽，避免以整片涂黑代替接合。

屋面附属件先延续主坡瓦色和尺度，再用木压边、泛水或托臂交代两面如何相接；小件避免使用与屋顶强对比的整片亮色。用 `civic` 同机位核对钟楼与主厅、秤厅篷布与环梁、廊棚二层花箱与垂布的间距、炉身与工棚、兵营盾架与墙肩。另看跨街净空、队色和后期城镇中心，固定布景不代表每种地块和时代都出现。

**圣盾住宅**：十种实战地块的配色与构件见 [ford_guild.py](../packages/assets-gen/blender/v2/ford_guild.py)。瓦行按整坡连续投影，灰泥、木架与檐下湿痕烘进顶点色，沿用街区四张共享页。天窗、压脊和布篷收边在地块缩放前成形。遮蔽烘完后才剔除完全埋在同一实心梁柱或墙块内的三角面，不动队色和花叶。改动后核对原点、外包框、店铺预留带、门位与烟囱，避免装饰件改变整栋的缩放。

按下方单件流程烘焙 `lot-malt lot-flax lot-baker lot-weaver lot-inn lot-oriel lot-potter lot-thatcher lot-vintner lot-grower`；用 [ward 街巷](../tools/desktop-review/README.md#美术改动的帧时对照) 看密集街景，单体另看全套，不能假定一个住宅等级会出现所有行当。

**圣盾街区**：正式母版位于 `packages/assets-gen/blender/v2/authoring/ward/assets`。其 manifest 只登记实战拼件；没有预摆场景、相机或展厅依赖。普通桌面启动无需设置 `EMPIRE_WARDS`。例如 `pnpm assets:build --only lot-baker,lot-granary,cross-2 --skip-previews` 后运行 `pnpm assets:validate --only lot-baker,lot-granary,cross-2`。全套 ID 可用 PowerShell 读取：

```powershell
$kit = Get-Content -Raw packages/assets-gen/blender/v2/authoring/ward/assets/manifest.json | ConvertFrom-Json
$ids = $kit.models.id -join ','
pnpm assets:build --only $ids --skip-previews
pnpm assets:validate --only $ids
```

拼件保留相对 URI，共用四张材质图；石拱桥仍走 `models/props`。打包按同一份实战清单及 GLB 的依赖收集。民居回退图集和人物仍从 `building-atlases`、`desktop` 读取，替换村民或骑士时同步更新同 ID 的 VAT 三件套。只更新展示目录不会更新正式客户端。

**仓廊与水岸**：`ford_bake.py` 的 `--` 后可传空格分隔的单件 ID，例如 `-- cross-bell-2 cross-arbor-2 lot-linen lot-tally lot-herbal barley-ferry`。默认输出在 `tmp/saint/candidate/ward/assets`（`EMPIRE_HEARTHFORD_STAGE` 可替换 `tmp/saint/candidate`）。烘焙不会更新展厅或正式母版，审片后仅将选定 GLB 与相应 manifest 条目同步至上述正式母版，再按逗号分隔的 ID 执行构建与验证。不要用展厅清单覆盖实战清单。

仓廊拼件后缀 1～3 是净跨格数，不是时代；同跨的铜顶、挂钟与藤架共用承托线，不得在可通行的拱下增设落地构件。钟跨跟随桥头通路或市集，河岸泊位按可用水面和邻近建筑选择。验收时连续点建两座、拆除一座，检查断开的跨段与对应摊位是否撤回，未改变的河岸是否复用。

**切石与石桥**：`ford_masonry.py` 的柱脚与拱券直接使用切石纹理，不在一块石头上再绘一层小砖。若复用旧展厅，首次烘焙带上 `-- atlas lot-granary cross-2` 以填充 6×6 图集第 31–33 格（从 0 计数）；更新母版时同步 `oak-and-stone.png`、`relief.png`、`weather.png`，不重排旧 UV。石桥用 `aegis_bridge.py` 独立烘焙，默认暂存为 `tmp/saint/candidate/bridge/prop_stone_arch_bridge.glb`，正式部署后三张图内嵌在 `models/props/prop_stone_arch_bridge.glb`。审片对比桥面、桥头地表、柱脚三处的石材尺度与接缝，不以单体模型代替默认桌面实机。

以下入口在 `packages/assets-gen/blender/v2/`。用 Blender 5.3.0 后台运行 `-b --factory-startup -t 2 --python-exit-code 1 -P <脚本> -- <参数>`，先看单件，勿用全库重烘代替增量转码。

* 民居和城镇中心：`artisan_civic.py -- v2_house_west_europe` 生成单件样稿；`--all` 发布这一族。以 Git 版本 `63efc820` 的原始图集为底，不叠加雕饰。重复制作需要该版本的历史对象。
* 伐木场、采矿营和农田：`artisan_production.py -- --output tmp/proof v2_farm_east_asia`。去掉输出目录才写回源图集；`--check --all` 只读复查。根节点后缀 `__fitted` 表示本体含全套附属物，运行时不再加旧棚架；不要改 mesh ID。
* 市场与粮仓：`build_slice_atlases.py -- --source-root tmp/exchange v2_market_east_asia v2_granary_east_asia`，源件留在临时目录，**成品直接写入** `authoring/building-atlases`。新件自带货架、货品、粮斗和吊袋，沿用 `__fitted`。检查门前净空、队旗以及棚布与压杆的交界。
* 兵营与马厩：`artisan_quarters.py -- v2_barracks_west_europe v2_stable_west_europe` 在 `tmp/living-quarters/output` 出样，`--all` 才发整组 15 件。基线为 Git `fa1c93b8`，保留原材质和队色掩码；勿用旧通用生成器覆盖。八文明同机位检查用 `EMPIRE_SCENE=lab EMPIRE_ARCH_REVIEW=barracks`，也可换成 `stable`、`granary` 或 `market`。
* 磨坊：`build_slice_atlases.py -- --source-root tmp/mill v2_mill_east_asia v2_mill_desert_oasis`。水轮、风斗、风帆分别用 `MillWaterwheel`、`MillWindcatcher`、`WindmillRotor` 子节点，局部 X/Y/Z 轴过轴承；共享图集。主机只按可见状态驱动，工作暂停、施工或失去视野不转。审片用 `EMPIRE_SCENE=lab EMPIRE_ARCH_REVIEW=mill`。
* 赤铁高炉：`task280_build.py -- v2_bellows_foundry_ironforge_guild v2_bellows_foundry_ironforge_guild_cold`。热、冷态共用砖墙、铁箍和烟道，包围盒高度均为 2.1115；冷态保留焦渣，不得发光。转码后注意两份桌面 GLB 也在 Git 内，须一并核对。
* 人物、坐骑：`artisan_people.py -- <ID...>` 从同一基线制作并重烘 30 fps VAT。复核连续动作后 `--publish <ID...>` 一起发布 GLB、positions、normals 和 vat.json。打包不能把村民、弓手再交给旧生成器。
* **皮肩衣、盔沿与劳作动作**：[field_kit.py](../packages/assets-gen/blender/v2/field_kit.py) 以 `94f53a5b` 的桌面母版为起点，覆盖 `v2_militia_west_europe`、`v2_spearman_nordic_viking`、`v2_villager_west_europe`。西欧长枪兵已转 §4.2，不再从此处发布。这些 ID 不再用上条旧入口覆盖。Blender 参数示例：`-P packages/assets-gen/blender/v2/field_kit.py -- --work tmp/field-kit v2_militia_west_europe`。在 `current` 复核 30 fps 动画、握柄和衣片，传同一工作目录与 `--publish` 发布；替换另一个样稿时 `--previous` 指定其完整四件套目录。执行 `pnpm assets:build --only <逗号分隔的实际ID> --skip-previews` 和 `pnpm assets:validate`。检查实机侧视和普通俯视，不能只验静止模型。
* 骑士和侦骑改用 `artisan_rider.py -- v2_knight_east_asia --proof comparison`（基线 `fa1c93b8`），检查转头、跑动、倒地时马裙与缰带，复核所有动作后再传 `--publish <ID...>`。源 GLB 与三份 VAT 文件必须同批更新；不得跳过退化法线检查。
* **人物成套发布**：当前工序见 §4.3–4.5。先按设计稿在 [作者源](../packages/assets-gen/blender/v2/authoring/sources/) 对应系列制版，连同四档索引、动作图和作者帧记录一起验收。两套圣盾男女专用劳动者使用各自的制作入口。不要用旧的 `army_issue.py`、`army_work.py` 或旧切片生成器覆盖新角色。用 `pnpm assets:build --only <逗号分隔的 ID> --skip-previews` 按 ID 构建，桌面转换检查 `pnpm assets:desktop --models-only --only <相同 ID> --validate`，另跑 `pnpm assets:validate` 和实机对照。
* **握持与武器**：`Hand` 仍是武器挂点；需限腕的手另以同级 `Palm` 驱动手掌和手指。步态和骑乘须对两者应用相同的携带偏移。枪杆按连接面拟合。17 套步战枪戟用 [army_gauntlet.py](../packages/assets-gen/blender/v2/army_gauntlet.py) 在原手部顶点槽内重建拇指、四指与腕口，前手滑握，后手送杆。发布时按 30 fps 复采挂点和掌心，校验送刺段双手与枪杆的距离、折腕角度。握拳是固定造型，不代表每根手指独立解算。
* 松树及林内 LOD：`artisan_nature.py -- --out tmp/pine pine_tree pine_tree_v2 pine_tree_v3`，主干高度、针叶覆盖和投影轮廓均需对照。岩石使用同一入口加 `--scan-root <原扫描目录或 fa1c93b8 的 v2_rock.glb> rock`；不要在新石块上重复取样。
* 自然物：`artisan_nature.py -- --out tmp/nature gold_mine stone_mine berry_bush shrub oak_tree oak_tree_v2 oak_tree_v3 birch_tree birch_tree_v2 birch_tree_v3`。两类树按同一主干和枝位生成林缘、林内版本，校验高低模冠幅和树高。白桦树皮各通道共用 UV0，避免桌面引擎忽略独立的法线与粗糙度变换。
* Blender 的 `--` 分隔程序和脚本参数，只传一次。仅转码已有模型用上表的 `assets:desktop`，不必调用 Blender。

## 1. 整体美术基调

### 桌面街区：实墙、通道与出檐

先定地面行为与远景轮廓，再做素材。市场分紧凑和跨街，营房分长、短边，不能把方形旧模横向拉长。地块来自内容包的 `buildingPlots` 与图集清单的 `footprintTiles`；4×3 廊市在本地 X 的两侧各留 1 格店铺，中央 2 格从前到后至少净高 2.22，地板也不能封路。矩形地块只有 1.60 以上可外挑，最多 0.32。验收按裁过高度带的三角面而不是只查顶点；旧方地基、转向、相邻建筑和脚手架都需在桌面检查。

八文明用各自屋架与结构，细部磨蚀、织纹、稻穗与花穗在离线图集中完成。主体共用单个 PBR 图集材质，保留可替色面和独立运动节点，不为每片瓦、每根草发一次绘制。举例（仓库根目录）：

```powershell
& $env:BLENDER_BIN -b --factory-startup --python-exit-code 1 -P packages/assets-gen/blender/v2/boroughs/publish.py -- v2_market_west_europe_through
pnpm assets:build --only v2_market_west_europe_through --skip-previews
pnpm assets:inspect --id v2_market_west_europe_through
pnpm assets:validate --only v2_market_west_europe_through
```

第一条写作者源（未设 `BLENDER_BIN` 时替换为 Blender 可执行文件路径）；第二条才更新游戏所读文件。桌面审片用 `EMPIRE_ARCH_REVIEW=market@through` 看八国轮廓，再用 `EMPIRE_SCENARIO=market_street` 看实地穿行。

**在不覆盖发布件的情况下试做。** `--ao-rays` 控制离线遮蔽采样（默认 25，增加时归一化强度），`--dressing` 设自动庭院与倒角的面数目标，不裁剪已有主体；`--cell` 设图集中每个色块的像素边长（4 的正倍数），不传沿用原布局。增大色块会增加运行贴图成本，不等于单纯提高烘焙精度。按 ID 记录非默认参数以便复建。

```powershell
& $env:BLENDER_BIN -b -t 2 --factory-startup --python-exit-code 1 -P packages/assets-gen/blender/v2/boroughs/publish.py -- --out tmp/market-study --ao-rays 100 --cell 384 v2_market_west_europe_through
pnpm assets:validate --atlas-file tmp/market-study/v2_market_west_europe_through.glb
```

`--atlas-file` 按文件名查已登记建筑，检查候选图集，不写运行目录，不代替转码回读、完整校验和实机复核。

**城防、工坊、港口和公共建筑**也走 `boroughs/publish.py`。在模型 ID 前加 `--out tmp/<任务名>` 可隔离试烘；不加才写 `authoring/building-atlases`。两个入口使用同一套造型：兼容脚本 `build_slice_atlases.py` 也优先查 `boroughs`，不会把旧研究稿写回。该兼容脚本中仍使用旧打包器的建筑可传 `--native-size` 保留贴图原尺寸，不按旧配方缩至 2048。以 `identifiers()` 的清单为准，别为禁建项补位，也别覆盖圣盾已有的定制工坊。节点尾缀 `__fitted` 表示院落、器具和屋架已经齐备；普通实例不再附加第二套门廊，旧模型和改作他用的别名仍按原路径装配。审片板按格缩放，比较体量要进同一张地图。

- 城墙、城门沿本地 X 在 ±0.5 处拼接。墙只留小块阵营色，门在两面留真洞。按本席可见朝向和地块宽度拼 1–5 个刚性开间，同队同型同宽共用一个网格，不拉伸券石。用横、纵连排和两种队色核对接缝、选择框和搭架；不要用单件审片代替。船坞不铺整块地基或假水面，到 `town` 或 `naval_review` 看桩脚和真实水线。
- 除圣盾、苍穹外，六国城堡和奇观先按整件计算遮蔽，再由 `castle_shell.py` 从上半球 88 个方向筛选外表面，保留阵营面和接地边。26,000 只是旧版自动装饰的默认分配目标，不限制整模；筛后按实际顶点选 16 或 32 位索引。只适合不透明的静态地标，不用于独立运动件、植被或仰视开放的室内。改轮廓后要对照完整模型，复拍默认角、侧面与剪影。

- **按出场频率和轮廓分配面数。** [建筑参考值](../packages/assets-gen/desktop-building-limits.json)用于自动装饰和提示，按导出的可绘制三角计。比较时固定机位、种子和建筑布局，另看密集城区，不能把单件增面比例当成帧率降幅。
- **材质跟着构造走。** [表面](../packages/assets-gen/blender/v2/boroughs/surfaces.py)从共享库读取木纹、石灰、布料和瓦面，叠加粗尺度接缝、磨损与起伏；[纹理坐标](../packages/assets-gen/blender/v2/boroughs/course_uv.py)让木纹顺梁、砖缝和瓦行贴合坡向。每栋按需打成一份图集（长边参考 2,048 像素），底色、法线与 ORM 分开；有火再附发光图。风箱炉坊冷热两态几何和贴图坐标不动，查发光要按材质 → 纹理 → 图像追踪，不固定转码前的纹理序号。
- **檐下到路边。** 石灰、夯土和切石的色块下部留给返潮与泛碱；由物体高度配准，不把水线画上窗楣。瓦片按搭接、木料按纤维、织物按张力分别组合三张贴图。新增色板键追加在 `COLOURS` 末尾，已有种子按键序取得。换扫描方向也要同步翻转法线的对应分量。
- [院坪](../packages/assets-gen/blender/v2/boroughs/forecourt.py)的坡边和扇面共用图集一格，从实际低边烘柱脚沉积，住宅从最低门扇取入户位置。城市路网仍由地表绘制，不另铺满格底板。两侧小株只在有余量的院落落位，不增透明通道。复验要同光同镜看门槛和道路、回访密集街区核对树冠仍在树干上；切镜比较不能只看第一帧。
- **住宅要看一整条街。** 除圣盾外，七种建筑风格各有六户、每户三阶。初阶 `tier1`、`tier1b…f` 对应常规的无后缀、`v2…v6`，高阶同序用 `tier3`、`tier3b…f`。第五、六户在 `boroughs/lanes_<风格>.py` 制作，门槛和烟口按[实际加载的款式](../crates/empire-render/src/houses/borough/households.rs)配准。横竖各排 24 户，按 2×2 地块贴边，固定地图种子看[选房顺序](../crates/empire-render/src/houses/rhythm.rs)：第 1、5、9 户不应每四户轮回，也不能改成整组六户照搬。再看同址升级、拆建和缺件回退。圣盾的四列升级关系单独看，不按六户计。
- 田园图集的叶片保留 `MASK`，阈值 0.5。战场[用开局建筑预热镂空材质](../crates/empire-render/src/building_atlas/cutout.rs)，不改变原建筑的材质。验收要从其他街区第一次切入橄榄庄园和葡萄园，比较刚切入、约一秒和停稳后的画面；只看审片台不能排除深度先写、颜色迟到的黑影。
- 同时检查街道分支：八国穿街市场 `_through`、伐木场 `_v2` 和圣盾拱廊市场 `_arcade` 都可能绕过默认查找。发布后再用 `pnpm desktop:package --check` 核对模型、加载器旁文件和 KTX2，不把开发目录的完整性当作打包结果。

### 林木、矿脉与鱼群

**根颈是地表，不是包围盒底面。** 树干跨过地平面，根肩与树身共用连续表皮，不按建筑的最低点抬高。主干只用 UV0，树皮有独立颜色、法线和 ORM，树冠沿用双面 `MASK`、阈值 0.52。两部分都导出切线。移动镜头时要核对第一次进入树种视野与停稳后的帧，别只看暖机后的截图。树种、姿态和根部位置在采伐前后保持一致。

| 作者源 | 发布与复验 |
| --- | --- |
| 橡树、白桦、松树 | [主干](../packages/assets-gen/blender/v2/heartwood.py)与[树皮](../packages/assets-gen/blender/v2/tree_bark.py)服务共享源。每姿分别指定林缘 ID 和林内 `_lod1`；例如 `pnpm assets:build --only v2_birch_tree_v3,v2_birch_tree_v3_lod1 --skip-previews`。锁定输入时只更新对应 GLB 的 Git 对象 ID，复核桌面清单，林内件不另注册为浏览器树种。 |
| 棕榈、绯樱、翠竹 | `python -B packages/assets-gen/blender/v2/groves/publish.py --out tmp/groves palm bamboo sakura` 试制，物种可单选。定稿写到 `packages/assets-gen/blender/v2/authoring/groves`，再按 ID 执行 `assets:build`。每类三姿（无后缀、`_v2`、`_v3`），各有林内件。只有通用阔叶林混用橡树和白桦；缺少某个地区树姿才回退。 |

`pnpm assets:validate --only v2_sakura_tree_v2` 会[连同另一层一起检查](../packages/assets-gen/qa/groves.mjs)接地、材质、面数和冠幅。原生审片要看平地、斜坡、密林和采空后的林缘。坡地根部按周围半格地形下沉，主画面和阴影共用同一位移；长根越过第一段半格时重新按地形对角线插值。地表只在可见或曾看见的树脚显示泥痕。临空地的树冠按初始邻接关系降低，采伐只改变显隐层级，不改变存活树木的大小。增加树种时同步 [渲染查找](../crates/empire-render/src/canopy.rs)、[桌面数据检查](../tools/data-lint/src/desktop-models.ts)与[打包筛选](../tools/desktop-package/package.py)，不能只看开发目录里是否有文件。

- 金矿与石矿由 `nature_ore.py` 分派到 `gold_reef.py` 和 `stone_quarry.py`。普通矿使用冻结的共享输入，富矿 `v2_rich_gold_mine` 和 `v2_rich_stone_mine` 取 `authoring/desktop` 的独立模型，只有缺件才回到普通矿。替换冻结输入时连同各自的 `_ao_curve.png` 一起核对，更新 `legacy-inputs.json` 的对象 ID，再用 `pnpm assets:desktop --check-index --check-inputs` 确认可重建。单看俯视材质不足以判断矿脉是否被侧面的母岩挡住。
- [鱼群](../packages/assets-gen/blender/v2/shoal.py)用 `pnpm assets:build --only v2_shore_fish,v2_deep_fish --skip-previews` 同步 GLB 与 VAT。网格局部最低点归零，节点承担从河床到水面的高度。分别在浅水和深水连续看过至少一个 4 秒周期，检查翻身、出水和接缝。船舷磨损用静止姿态的坐标；在 `naval_review` 里复核近岸和远岸的尾迹，并实际暂停、恢复，核对动作与投影。

### 共享旧资产与浏览器版制作参考

* **风格定位**：**写实历史微缩史诗 PBR**（Realistic Historical Diorama PBR — *帝国时代 IV × 纪元 1800* 风格锚点）。
* **核心特征**：
  * **拒绝廉价塑料感**：所有金属、砌石、砖瓦、橡木、毛皮、织锦、锁子甲与札甲均通过 **22 种 1024×1024 实拍级无缝 PBR 材质库**（`packages/assets-gen/textures/materials/*.png`）经由 `pbr_craft.py` 自动派生多尺度切线法线（Scharr）、深层腔体 AO（`0.38–1.0`）与微粗糙度/金属度分层；
  * **光影融合一致**：统一写实橄榄草皮大地色域 + 影棚云带 HDR 天空 IBL + `PCFSoftShadowMap`（默认 `3072px`）冷天光投影 + WebGL2 深度图 SSAO 接地软影，杜绝建筑浮空、高饱和荧光阵营色与死白塑料高光；
  * **阵营辨识克制而醒目**：旗帜、盾面、罩袍、马衣饰带、门旗绑定独立材质槽 **`MAT_TEAM_COLOR`**（带织布微法线与低饱和度物理着色，严禁整片屋顶纯色涂满）。

---

## 2. 3D 资产刚性技术合同（Blender 5.3.0 → glTF 2.0 `.glb` + WebP）

### Blender 脚本与导出

- 本机基准 Blender 5.3.0。[探测器](../packages/assets-gen/src/blender-runtime.ts)接受 5.3.x，依次检查 `BLENDER_BIN`、`F:\SteamLibrary\steamapps\common\Blender\blender.exe`、Program Files 下的 Blender 5.3 和 PATH。
- Principled BSDF 用 `Base Color`、`Metallic`、`Roughness`、`IOR`、`Specular IOR Level`、`Coat Weight`、`Emission Color`、`Emission Strength`、`Alpha` 等现行端口；不要用旧名 `Specular`、`Subsurface Color`、`Transmission`。
- 平滑按面设置 `polygon.use_smooth`，硬边按法线角分割或倒角；不调用 `mesh.use_auto_smooth`。动画优先 `keyframe_insert(...)`，直接操作曲线时兼容 4.4+ Slotted Actions。
- 普通静态网格先应用变换，导出 `export_yup=True`；带蒙皮、枢轴或关键帧的部件保留局部变换，别逐件重置。参考[归一化与导出实现](../packages/assets-gen/blender/common_utils.py)。

### 尺度与模型检查

| 规范项 | 强制标准 | 校验方式 |
| :--- | :--- | :--- |
| **世界尺度** | `1.0 Blender Meter = 1.0 逻辑瓦片` | `asset-validator` 包围盒校验 |
| **坐标系** | 导出 glTF 标准右手系 **`+Y` 向上、`+Z` 朝前**（`export_yup=True`） | `asset-validator` 检查 |
| **原点 Pivot** | 严格位于模型**底面中心 `(0, 0, 0)`**，最小 `Y` 容差 `[-0.08, +0.05]` | `asset-validator` 检查 |
| **贴图格式与体积** | `common_utils.py` 启用 Blender 5.3 内置 **WebP 贴图压缩**导出 GLB（单奇观 `10–17 MB`、城堡 `4.7–8.5 MB`、单位 `1.8–4.8 MB`） | `assets:build` + 体积抽检 |
| **建筑占位贴合** | 占 `W×H` 瓦片的建筑实体墙脚紧贴占格边界（内收 `0.08 ~ 0.18 m`），兼顾相邻摆放防穿模与近战贴墙攻城视觉真实感 | `asset-validator` + 实机检查 |
| **阵营色** | 按[交付形态](#阵营色按交付形态区分)使用独立槽或图集遮罩，禁止 `flatShading` | 对应合同检查 + 实机换色 |
| **动画剪辑名** | 常规单位：`idle`, `walk`, `attack`, `death`；村民加 `gather`, `build`；投石车/巨型投石机加 `pack`, `unpack`, `fire`；风车磨坊：`idle` | `asset-validator` 动画轨检查 |
| **桌面建筑图集** | 正式源件放 `blender/v2/authoring/building-atlases/`。2026-12-04 在 `town` 场景实测，34 种主体建筑从拆材质版换成图集版，帧率从约 57 fps 升到约 87 fps，每帧省约 6 ms | `assets:validate` 图集检查 + 实机帧时 |

### 分级多边形预算金字塔（浏览器 M15 口径，与 `@empire/contracts` `ASSET_TRI_BUDGETS` 严格同步）

| 资产分级（`AssetBudgetCategory`） | 典型资产范围 | 目标面数（Tris） | 上限硬红线 | 贴图分辨率建议 |
| :--- | :--- | :---: | :---: | :---: |
| `resource`（高频重复自然与小道具） | 树林 / 矿脉 / 农田 / 浆果 / 羊鹿 / 地图道具 | 2,800 | **4,500** | 512–1024px |
| `infantry`（量产步兵与村民） | 村民（男/女）/ 民兵 / 长矛 / 弓手 / 投矛 / 重盾 / 重戟 / 火枪 | 9,000 | **15,000** | 512–1024px |
| `cavalry_siege`（骑兵 / 骆驼 / 攻城器 / 战舰） | 斥候 / 骑士 / 骑射 / 翼骑 / 骆驼 / 冲车 / 投石车 / 弩炮 / 风琴炮 | 16,000 | **28,000** | 1024px |
| `hero_elite`（文明精锐 / 英雄 / 重型旗舰） | 圣殿重骑 / 苍狼弓骑 / 玄甲连弩 / 狂战士 / 甲胄骑 / 重驼 / 投石机 / 重炮 | 22,000 | **36,000** | 1024px |
| `building_standard`（常规生产、民居与城防） | 民居 / 兵营 / 靶场 / 马厩 / 铁匠铺 / 市场 / 修道院 / 城门 / 箭塔（城墙保持 `8k–15k` 兼顾实例化性能） | 26,000 | **45,000** | 1024px |
| `building_landmark`（5×5 城堡 / 城镇中心 / 文明专属地标） | **8 文明专属 5×5 城堡**、黑暗~城堡城镇中心、8 文明特色建筑、升代地标 | 48,000 | **80,000** | 1024–2048px |
| `building_monument`（7×7 文明奇观与帝王首都中枢） | **8 文明专属 7×7 帝国奇观**、帝王城镇中心、帝王地标 | 80,000 | **130,000** | 2048px |

---

## 3. 22 种实拍级无缝 PBR 材质库（`packages/assets-gen/textures/materials/`）

`pbr_craft.py` 自动从 `packages/assets-gen/textures/materials/` 加载 22 张 `1024×1024` 可无缝平铺基础材质（缺失时自动降级到程序噪声），并按材质类别自动生成亮度归一化色差 Albedo、多尺度 Scharr 切线法线、深度凹缝 AO 与金属氧化粗糙度通道：

- **石材与墙体（6）**：`masonry.png`、`stone.png`、`granite.png`、`marble.png`、`porphyry.png`、`plaster.png`
- **木材与屋面（4）**：`wood.png`、`shingle.png`、`glazed_tile.png`、`thatch.png`
- **金属与甲胄（6）**：`steel.png`、`cast_iron.png`、`gilt_bronze.png`、`gold.png`、`mail.png`、`lamellar.png`
- **织物与有机（6）**：`cloth.png`、`silk.png`、`leather.png`、`fur.png`、`bark.png`、`obsidian.png`

---

## 4. 从设计稿到游戏内验收

Codex 负责新增或重制 3D 资产的设计、制作和自检，主代理负责美术定稿。遵循[文明设定与美术方向](./ART_DIRECTION.md)，先解决默认镜头下的轮廓、材质和动作，再决定制作方式。

1. **制作级设计参考**：优先复用已审定的文明设定，可用手绘、程序草模或生成图补足视角。新增概念稿放在 `packages/assets-gen/concepts/<wave>/<asset_id>.*`。
   * 必须为**纯色干净底、无强透视畸变、无氛围厚涂插画笔触**的制作级正交参考图：单位包含正/侧/背 + 3/4 视图，建筑包含正立面 + 侧立面 + 等轴 3/4 鸟瞰。
2. **成年人物比例与面部表现**：
   * 所有写实历史人形单位必须严格采用 **`1:6.8 – 1:7.4` 真实成年英雄头身比**（**严禁**旧版 `1:4.5–1:5.5` Q 版大头骨架）；
   * 作战兵种优先采用**闭面盔 / 护面鼻甲 / 护颊锁甲领 / 深阴影兜帽 / 沙漠面巾 / 浓须**扬长避短，平民单位采用干净柔和的面部块面 + 帽檐/头巾投影，**严禁**堆出突兀几何眼球与僵硬五官；
   * 单位关节必须采用柔和蒙皮（Smooth Skinning）与 Blender 5.x Slotted Actions 兼容关键帧（参考 `m15_humanoid_craft.py` / `m15_humanoid_motion.py`）。
3. **对照审片**：按 ID 增量构建。支持审片卡的模型可用 `pnpm assets:inspect --id <id>` 对照设计稿、轮廓和蓝红队色。再按[桌面增量流程](#桌面版增量出片2026-12-12)核对实际运行副本和连续动作。
4. **交付**：跑完整资产校验，检查发布清单与受跟踪文件。脚本按[仓库源码规范](../AGENTS.md#23-资产与可维护性)组织，重复构件优先复用。

---

### 4.1 通用人体母模 · Form Study

当前默认生成 **V2**，原始 V1 可单独重建。两代对照：[头像](../packages/assets-gen/concepts/form-study/v2/Faces.png)、[全身](../packages/assets-gen/concepts/form-study/v2/Silhouette.png)、[手腕](../packages/assets-gen/concepts/form-study/v2/Gesture.png)、[试姿](../packages/assets-gen/concepts/form-study/v2/Action.png)、[俯视缩略](../packages/assets-gen/concepts/form-study/v2/Scale.png)。图中每组左 V1、右 V2，使用同一正交相机、灯光和动作帧。俯视是造型检查，非实机截图。

[设计方向](../packages/assets-gen/concepts/form-study/Concept.png)是造型参考；比例以 Blender 正交图为准：[男版](../packages/assets-gen/concepts/form-study/SheetM.png) / [女版](../packages/assets-gen/concepts/form-study/SheetF.png) / [试穿](../packages/assets-gen/concepts/form-study/Forms.png)。两份独立的创作源，不是单位 ID、运行 GLB 或旧村民的原位替换。

从仓库根目录执行，使用 Blender 5.3.1（自带 NumPy）及工作区 JS 依赖。输出目录用新的工作目录；重建会写同名文件。

```powershell
$src = 'packages/assets-gen/blender/v2/authoring/sources/form-study'
$env:FORM_OUT = (New-Item -ItemType Directory -Path "tmp/form-$(Get-Date -Format yyyyMMdd-HHmmss)").FullName
$blender = if ($env:BLENDER_BIN) { $env:BLENDER_BIN } elseif (Test-Path 'F:/SteamLibrary/steamapps/common/Blender/blender.exe') { 'F:/SteamLibrary/steamapps/common/Blender/blender.exe' } else { 'blender' }
& $blender -b -t 4 --factory-startup --python-exit-code 1 -P "$src/assemble.py"
& $blender -b -t 4 --factory-startup --python-exit-code 1 -P "$src/verify.py"
node "$src/studio.mjs"
```

- 打开输出中的 `Studio.html`，拖动身高和体型，保存配方。将 JSON 拖到同目录 `MakeModel.cmd`，在 JSON 旁边生成独立可编辑的 .blend。配方只保存原型、身高和单一体型混合值，不保存检视姿势或镜头。右上角的 .blend 下载始终是原型。
- 原型 `M.blend` / `F.blend`：米制、Z 朝上、面朝 −Y，同序 13,380 顶点、13,378 四边面、相同骨名但各自匹配关节。骨架自定义属性 `Height_cm` 等比缩放；身体数据的 `power / lean / stout / veteran` 单键 0–1 驱动衣样，年长体态不等于面部老化。动作按绑定空间重新定向，1 / 31 / 61 / 91 帧检查站姿、提步、负重手势和举臂。不是行走动画。预览器取前三个姿势的变形快照，线框为细分后的三角网格。
- 衣样按身体边环裁剪，替换时同步处理 `Tailoring · lining` 遮罩；手部 `prop_l/prop_r` 和 `pack/belt/crown` 是非变形定位骨。不要打乱身体顶点编号。`Validation.json` 检查两套骨架、拓扑、归一化权重、驱动、脚底和 40 组试姿，报告衣身相交三角对，收口接触和穿插仍需审片。进入游戏前另做职业造型、减面、动作及 VAT，再按第 4 节构建验证。
- [源目录](../packages/assets-gen/blender/v2/authoring/sources/form-study/)的 `inputs` 是从项目沿用的 MakeHuman / MPFB 2.0.18 人体与 game_engine 权重采样出的数值输入，非插件代码。正常生成不加载扩展。需要重新采样时沿用 `aegis_mpfb_body.py` 的隔离扩展环境（MPFB2 232321450cb8f1090efb30dd70465c6749dc94d6），用 `sample.py` 输出到新的 `FORM_OUT`，把 `FORM_INPUTS` 指向该处复核。只制单版可设 `FORM_SEX=M` 或 `F`，跳过网页数据可设 `FORM_NO_WEB=1`；完整校验和审片器需要两版。

**两代审片。** 在独立目录设 `FORM_EDITION=1` 重跑构建得到 V1。另用 `FORM_EDITION=2` 生成 V2，设置 `FORM_BASELINE` 为 V1 的绝对目录再运行 `studio.mjs`，可在 3D 工坊保留机位切换两代。V2 保留原顶点次序与配方；`facial_offsets.py` 只在更改五官配方后用上述 MPFB 环境更新 `inputs/planes-v2.npz`。V2 的肤色细节图打包在 .blend 中，网页三维预览只显示顶点色和网格。

生成可拖动对比图时，在两版各自的 `FORM_OUT` 下用同一 Blender 命令执行 `proofs.py`，`FORM_RES=1280`、`FORM_SAMPLES=12`、`FORM_DIR=plates`、`FORM_JOBS=M,h25,1 F,h-25,1 M,18,1 F,-18,1 F,-35,31 M,35,61 F,180,1`。手部另设 `FORM_JOBS=M,w74,1 F,w0,91`、`FORM_RES=750`、`FORM_SAMPLES=10`，两版的 `FORM_DIR` 分别指定为 V2 输出下的绝对路径 `hand1`、`hand2`。回到 V2 输出重跑 `studio.mjs`，打开 `Compare.html`。腕部数据测量手掌相对前臂的轴向扭转，不代表整个关节的屈伸角。手部自交和衣物收边处的相交分开记录。

#### 4.1.1 母模的动作控制和近景派生

- **造型全部重制，制作工具复用。** 旧人物网格只作替换前对照，不以换贴图或重新绑定充当新版。每个职业先做设计稿，再从 V2 原型派生，校对体型、装备、阵营色和游戏距离下的轮廓。先在圣盾的枪、弓和男女村民验收；两个早期村民造型使用关节适配，不是从 V2 身体拓扑生成。坐骑单独处理鞍点、手缰和蹄足。
- 在上一节生成的两份原型上运行 [game_rig.py](../packages/assets-gen/blender/v2/authoring/sources/form-study/game_rig.py)。脚、手目标是非变形控制骨，位于 `Motion · IK`，每个控制骨的 `ik` 默认为 0 保留 FK 动作，调至 1 启用双节逆解。保留原骨层级、衣样权重、试姿和五个挂点。只写独立派生目录，不覆盖源文件。

```powershell
$env:RIG_OUT = (New-Item -ItemType Directory -Path "tmp/motion-$(Get-Date -Format yyyyMMdd-HHmmss)").FullName
& $blender -b -t 4 --factory-startup --python-exit-code 1 -P "$src/game_rig.py"
git diff --no-index --ignore-space-at-eol crates/empire-render/src/vat/live/rest.rs "$env:RIG_OUT/rest.rs"
```

- 输出 M/F-Motion.blend、Controls.json 和从两份绑定姿势提取的游戏关节表。母模更新时核对关节表差异，同步 [rest.rs](../crates/empire-render/src/vat/live/rest.rs)，再复查服装和鞋楦的[蒙皮适配](../crates/empire-render/src/vat/live/skin.rs)。不按顶点顺序把母模权重直接套到重拓扑成品上。
- 桌面版以屏幕每格物理像素做连续混合。≤80 保留 VAT，≥123 全权重启用[近景骨架](../crates/empire-render/src/vat/live.rs)。近景与远景共用步相和原动作，近景走路用双腿逆解和脚底支撑点，胸、颈、双臂在原动作上叠加关节变化。不能用作者控制骨测试误差代替实际移动中的脚滑测量。
- 验收同机位折返、短停、扛木、运矿、滚轮连续拉远拉近。确认切换没有重播动画，近景、远景分别验运行开销。母模工具不写单位 GLB 或 VAT；修改这些资产仍按 ID 重新构建。

### 4.2 圣盾王国 · V2 步军派生

[长枪兵设计稿](../packages/assets-gen/concepts/form-guard/Spear.png) · [弓箭手设计稿](../packages/assets-gen/concepts/form-guard/Archer.png) · [同尺度模型与特写](../packages/assets-gen/concepts/form-guard/Company.png) · [俯视缩略](../packages/assets-gen/concepts/form-guard/Distance.png)

先按 §4.1 生成 V2 两原型。以下从原型另存两个**定姿作者源**，不写部署目录。用同一个 Blender 进程串行计时，分开记录读入摆姿、量裁装配和保存；不含设计、写配方、试穿返修、网页打包及渲染。

```powershell
$guard = 'packages/assets-gen/blender/v2/authoring/sources/form-guard'
$out = Join-Path $env:FORM_OUT 'guard'
& $blender -b -t 6 --factory-startup --python-exit-code 1 -P "$guard/forge.py" -- $env:FORM_OUT $out
& $blender -b -t 6 --factory-startup --python-exit-code 1 -P "$guard/inspect_guard.py" -- $env:FORM_OUT $out
node "$guard/gallery.mjs" $out
& $blender -b -t 6 --factory-startup --python-exit-code 1 -P "$guard/proofs.py" -- $out --height 2048 --samples 24 --poses Spear:24:0:94:163 Archer:-19:0:-92:-162
& $blender -b -t 6 --factory-startup --python-exit-code 1 -P "$guard/proofs.py" -- $out --height 1260 --samples 20 --poses Spear:h26:p43:p-133 Archer:h-28:p-43:p133
```

- `fitting.py` 读取 M（power 0.8）和 F（power 0.24、lean 0.26），按各自的指骨摆握姿。`armory.py` 从掌心生成武器；`greaves*.py` 共用腰带、裙摆、裤腿和靴子的版型，`sentinel*.py` 和 `ranger*.py` 分别量裁上装。仅渲染手部检查用 `forge.py` 末尾加 `--hands`，不覆盖作者源。
- `Validation.json` 记录重开文件与母模的骨架、身体形态、顶点顺序、UV 和蒙皮权重联合指纹，外加可见求值网格三角数与弓弦通道检查。浏览器打开 `Guard.html` 可旋转、切视角和查看线框；网页使用量化网格与顶点色，不是 Cycles 材质。实渲看 `proofs/`。
- 定姿作者源保留原骨架，外层服装按当前体型量裁。桌面版沿用西欧长枪兵、弓箭手两个 ID，不改数值和其他文明。下列命令用 Blender、uv 和 Python 3.12 从上述两份 .blend 提取部件、分区减面、投射 2048² 材质并生成动作。默认只在工作目录试制和比对；审片通过后在第一条命令末尾加 `-Publish` 重跑，写入桌面作者源和动作校验基准，再执行后两条。

```powershell
& "$guard/issue.ps1" -Masters $out -Stage (Join-Path $env:FORM_OUT 'guard-field') -Blender $blender
pnpm assets:build --only v2_spearman_west_europe,v2_archer_west_europe --skip-previews
pnpm assets:validate
```

- 长枪兵 264 帧；弓箭手 219 帧。运行 GLB 用 `COLOR_0.r` 标阵营布面，白十字独立。动作由 `motion*.py` 直接驱动运行网格，唯一动画源是 30 fps VAT，不从 GLB 回放骨骼。验收待机、走、跑、攻击、阵亡及长枪架枪；`qa/guard-frames.mjs` 逐帧核对排入图集前的样本、包围盒和循环端点。实机另看双手换握、枪尖与目标、弓弦和箭迹，不用数据校验替代。
- [第一版损失定位](../packages/assets-gen/concepts/form-guard/Stages.png) · [四档版实机对照](../packages/assets-gen/concepts/form-guard/Field.png)。`embellish.py` 保留发束、金边、独立箭羽；`finish.py` 在静止姿态烘焙布料密度、皮革纹理和交错锁甲环的明暗与法线。内衬、金边不被邻近表面投射覆盖。不是逐环模拟。
- `ranks.py` 按服装、发丝、饰边、武器和纹章分组简化。GLB 仍仅一个场景网格节点，其余三个同源索引表放在未挂节点的 `GuardLOD1…3`，复用全部顶点流。加载时按引用压紧，保留 VAT 编号；缩放只换网格，不重置动画或换材质。验收检查索引、顶点流、阵营边界与真实切档，不把文件内四档面数相加当作单帧开销。

| 三角面 / 档位 | LOD0 | LOD1 | LOD2 | LOD3 |
| --- | ---: | ---: | ---: | ---: |
| 长枪兵 | 33,791 | 12,990 | 4,399 | 2,422 |
| 弓箭手 | 33,894 | 13,172 | 4,827 | 2,248 |

- [运行选择](../crates/empire-render/src/vat/formation/guard.rs) 按每格物理像素切换。高画质拉远阈值 118、72、38，拉近多留 10%；中、低画质阈值分别乘 1.12、1.25。1080p 视高 8 格可回到最高档。日志查 `guard … tier=… faces=… pixels_per_tile=…`。
- 性能对照用同一客户端与机位，600 枪兵 + 400 弓手四线交战；常规血量记录减员区间，持续千人另用独立测试配置把两兵种血量乘 40，预热 4 秒、采 12 秒、三轮取中位，不修改正式内容。

### 4.3 圣盾王国 · 重盾剑士、民兵、骑士与战马

[全队设定](../packages/assets-gen/concepts/form-oath/Design.png) · [重盾剑士](../packages/assets-gen/concepts/form-oath/Warden.png) · [民兵](../packages/assets-gen/concepts/form-oath/Levy.png) · [骑士](../packages/assets-gen/concepts/form-oath/Knight.png) · [战马鞍具](../packages/assets-gen/concepts/form-oath/Tack.png)

以下是**定姿高模**，桌面副本见下方“动作与部署”。以 §4.1.1 的男版动作母模派生，复用王家步军的衣版与工艺函数，不读取旧兵种或旧马的网格。盾内结构、腿甲与马衣分片参考旧四视图，徽记统一为圣盾白十字。Knight 的 Courser 集合是独立战马，Harness 是披挂；单马可另存。人体保留骨架，衣甲按当前姿态裁制，战马未绑定。

从仓库根运行，使用 §4.1 的 Blender 变量与 §4.1.1 的输出。下列命令是 Blender 作业本体，执行时按工程约定走 job-lock。展板需要 Edge 与 Node 可解析的 Playwright（本机可设置 `$env:NODE_PATH='E:/codex-tools/node_modules'`）。

```powershell
$art = 'packages/assets-gen/blender/v2/authoring/sources/form-oath'
$out = (New-Item -ItemType Directory -Path "tmp/oath-$(Get-Date -Format yyyyMMdd-HHmmss)").FullName
$block = (New-Item -ItemType Directory -Path "$out/Block").FullName
Copy-Item -LiteralPath "$env:RIG_OUT/M-Motion.blend" -Destination "$block/M.blend"
$flags = @('-b','-t','6','--factory-startup','--python-exit-code','1','-P')
& $blender @flags "$art/works.py" -- $block $out --make Warden Levy Knight --height 1880 --samples 26 --poses Warden:-9 Levy:-11 Knight:61
& $blender @flags "$art/works.py" -- $block $out --height 1300 --samples 15 --poses Warden:0:-90:180:p36:h-22:r-43:l130 Levy:0:90:180:p36:h-12:r31 Knight:0:90:180:p57:t90:h51:-56:r-36:l39:f73:b67 Bay:90:b59
& $blender @flags "$art/courser.py" -- $out
& $blender @flags "$art/audit.py" -- $block $out
node "$art/atelier.mjs" $out
node "$art/plates.cjs" $out
```

- [握持修正](../packages/assets-gen/blender/v2/authoring/sources/form-oath/grasp.py)记录五套掌心偏移与十五指节转角。变更柄径、手形或腕姿后重新拟合，检查拇指、掌缘、小指和护腕；不得只将道具吸附到掌骨。检查骑枪与镫脚、缰绳与指甲片时要看马的两侧。
- [重开核验](../packages/assets-gen/blender/v2/authoring/sources/form-oath/audit.py)比较 62 骨母模指纹，输出 Validation.json。每指检查最近采样点相对名义半径的偏差、指面采样点至握具网格的最短距离（毫米），另验指定零件对三角面交叠。不代表整手无穿透或动画已经适配。
- Oath.html 的网格为量化位置和顶点色；Company、Hands、Views、Stud、Profile 为同一组源模型的 Cycles 审片。各角色计时仅含载入、组装和保存，不含设计、编写脚本、首次调试、审片、渲染或制作运行资产。

#### 动作与部署

[派生入口](../packages/assets-gen/blender/v2/authoring/sources/form-oath/issue.ps1)读取 Warden、Levy、Knight 的裁衣母版。先在独立 Stage 中用 `foregrip.py` 输出剑斧正握版，再提取网格；塔盾与散兵从原裁衣母版派生，不从换握后的文件重复变换。`cut.py` 为游戏镜头加宽盾肩、放大软帽与羽饰、调整枪杆前后配重，保留掌心与握把直径。`cage.py` 分离持具与织物，保留面甲开孔、盾背支架和双面枪旗。`livery.py` 将原表面投射到 2048² 三图，四级索引共享一个 VAT。下表是单实例三角面，不含另行绘制的军团旗。

| west_europe（首发记录，后续修订以部署为准） | LOD0 / 1 / 2 / 3 | 30 Hz 采样 | 变形 |
|---|---|---|---|
| shield_swordsman | 40532 / 14851 / 5825 / 3225 | 224 帧 | 左手与盾同框架，右腕领剑 |
| militia | 39332 / 13617 / 4807 / 2067 | 206 帧 | 前臂渐变截止在握区外，斧随右掌 |
| knight | 59349 / 19654 / 9109 / 3469 | 269 帧 | 四肢、背鞍、骑手、缰绳同钟；冲锋与跑步同相，受阻回待机 |

三套都烘焙待机、行走、奔跑、攻击、倒地。骑士另有 charge 和 recoil。`TEXCOORD_1` 存两枚四位关节索引和混合权重，导入后转成现有四字节关节流。骑士用骑兵路程时钟，不套旧骑手二次摇摆。`contacts.py` 从 16 位位置图分别拟合手和持具，核对非倒地帧的握点漂移；不覆盖 GPU 插值与受击穿插。

**近景接战。** [落脚修正](../crates/empire-render/src/vat/live/contact.rs)读取步骑避让之后的显示位置。行进时扣除原步幅，只补侧移、转向和步幅残差；已有双腿逆解的角色不重复锁脚。攻击中让位时交替补步，骑乘按对角蹄组换重心。带关节标记的模型只在基础岛上生成鞋靴或蹄部权重，低垂的枪、剑和马镫不跟地形弯折。前臂、握点和持具沿用原动画的相对位置。骑手和坐骑共用采样时刻，当前跑步、冲锋相对慢步的采样相位分别滞后 24/96 周期（马）、9/96 周期（驼）；换步序后需重新对齐四蹄。

**战斗动作轨迹。** 更换 V2 关节标记、兵器或动作后，在仓库根运行 `node packages/assets-gen/blender/v2/authoring/sources/form-guard/combat-tracks.mjs`，加 `--check` 只核对。它从作者 GLB 和 16 位位置图集追踪同一持具端点与四块蹄底，按片段保存千分之一格坐标到 [trajectories.json](../crates/empire-render/src/vat/score/trajectories.json)。随渲染包编译，不覆盖图集，也不替代改模后的按 ID 构建。

**离手点。** 修改弓、弩、投掷武器或火铳时，同一命令加 `--release` 生成 [loose.json](../crates/empire-render/src/vat/score/loose.json)，加 `--release --check` 核对。每行依次是出手帧的尖端和从尾到尖的向量，单位为千分之一格。取实际消失的箭杆、弩矢或投掷物；火铳取管口中心，向量置零。检查新兵器是否列入 [release.mjs](../packages/assets-gen/blender/v2/authoring/sources/form-guard/release.mjs)，改帧序时同步调整取样和渲染器里的交接键。实机逐帧追一支弹体，从持有、离手到入轨，不只对最终命中点。喷火船另用 `--nozzles` 生成 [nozzles.json](../crates/empire-render/src/vat/score/nozzles.json)，加 `--nozzles --check` 复核。火流前端已经飞出，供液端仍要跟随甲板起伏及 `Nozzle` 关节后坐。

**步法与节奏。** 单次攻击在取帧前分别调整蓄力与回收，保留 0、0.56 命中键和 1；近景收势保持双臂与武器同一变换。骑乘走跑按各蹄的实际位移和高度换支撑，不再用统一步幅估计转弯内外侧。

**近身骑乘。** [四蹄换步](../crates/empire-render/src/vat/live/contact/close.rs)只在近景、非行进且有完整蹄底轨迹时接管。支撑蹄留在世界位置，抬起后才重新瞄准落点；下肢先扣掉源动作的同一段位移和抬升，再叠加侧步、退步、转向换蹄或前探接战。先落地的一蹄不等同组另一蹄落下就已承重。鞍、马身和骨盆跟随同一重心，骑手以上从鞍座反向平衡，握点与器械不各自追帧。行进、冲锋、受阻和死亡保留原片段，不改寻路、攻击或伤害。`empire_client::render::riding=trace` 的 `step` 记录单位、步法（Yield / ReinBack / Change / Bind）、先落蹄索引及总时长；它是动画响应，不是四条新的作战指令。

**马颈、缰手与受击。** [控缰层](../crates/empire-render/src/vat/live/bridle.rs)在四蹄支撑之后叠加，复用近景关节表，不改变远景采样。骑乘 UV1 的 1→2 区域从嚼子过渡到握点；双手持弓的合并绑定保留弓手上身，不把弓当缰绳。换装时核对颈甲、口衔、缰尾和手套的接缝。只对连续可见且存活的坐骑响应血量下降，局部避让只参考画面前方可见敌人，不能据此反推伤害来源。以同机位分别录近身控缰、侧向挤压与多人夹击，留意受击下沉、上身滞后和回正，不要只看片段峰值。

诊断用 `empire_client::render::bridle=trace`：`hit` 依次为单位、血量下降千分数和可见前方偏向；`aid` 为单位、收缰强度、侧向引导、颈根偏转与俯仰（弧度）、参考缰手相对胸部绑定的位移长度、受击附加鞍高（格）、上身附加俯仰（弧度）。这些是动画层信号，不是实际像素、武器命中或物理受力。复核时从解除暂停开始按单位对齐事件，计时压测关闭追踪。

**骑兵出招空间。** 更换骑乘近战武器或攻击动作时，除尖端轨迹外，另运行上述 `combat-tracks.mjs --arms`（`--arms --check` 只核对），由攻击首帧右手区的固定顶点组提取肘、握点与杆尾，生成随客户端编译的 [mounted-arms.json](../crates/empire-render/src/vat/score/mounted-arms.json)。新装备须核对 15 号关节区和起势，尤其是平放长枪或低垂刀尖；不能用每帧最低点代替杆尾。[出招层](../crates/empire-render/src/vat/live/room.rs)只使用近景可见骑乘单位，先收集上一姿势的颈、头与上身，再按当前朝向和已校正的落点预测兵器路径；不改命中、伤害、出招时钟及远景。

同构建设 `EMPIRE_LAB_PLAIN_GUARD=1` 对照关闭出招层，正常运行不设置。诊断 `empire_client::render::room=trace` 的 `pass` 依次为单位、出招相位、同帧修正前/后各三类最大侵入深度（马头与颈部、前方及自身骑手、侧后及同色骑手，千分之一格）、偏航与抬臂弧度、端点调整距离（格）。深度为两段兵器中心线与简化包围体的估计，不代表网格碰撞；逐帧检查正面、并排与侧向夹击，注意旗面和透视遮挡，测帧时关闭追踪。

**近景交锋。** [接触层](../crates/empire-render/src/vat/live/clash.rs)在出招避让后读取同一帧的可见姿势，以显示阵营色区分对手。按相同时刻扫两段刃杆，一次接触只给一次起始反冲；有限盾面先接招，再按抬起后的盾沿修正剑路。旗布和披风最后让开，挂点不动。它不判定游戏中的格挡、伤害或命中。镜头外和远景没有这层接触。

- 更换步兵武器时运行上述 `combat-tracks.mjs --edges`，从原动作中提取与尖端保持刚性距离的刃根/杆身。更换盾或骑乘布料时，从仓库根运行 `node crates/empire-render/src/vat/live/buckler/bake.mjs` 或 `node crates/empire-render/src/vat/live/drape/contacts.mjs`。三者均可追加 `--check` 核对。轨迹随渲染包编译；这不替代模型变更后的按 ID 构建。新装备要核对取样范围和顶点绑定，不能把控缰手当盾或让旗杆跟着旗尾形变。
- 同一构建仅将 `EMPIRE_LAB_PLAIN_STEEL=1` 设给对照组，保留原出招避让。诊断 `empire_client::render::bind=trace`：`bind` 为两段的间距、`guard` 为盾内穿入深度，记录双方 ID、同帧前后值（千分之一格）和接触点；`rim` 为盾间挤压权重（0–1）。`empire_client::render::drape=trace` 为旗尾及旧披风采样点最大侵入及偏移（千分之一格）。非攻击期盾、旗尾和旧披风用静息参考点叠加动态关节。按时间窗和单位/配对去重，不能把连续帧当成命中次数或把采样当成逐三角面检测。

**动画交付与源码启动。** 编辑输入仍是 `vat.json` 和两张 16 位 PNG。正式桌面打包由 [motion.py](../tools/desktop-package/motion.py) 按完整轨迹去重、写入 `.evat` 和共享 `.evp`，逐样本回读后才替换交付清单中的 PNG。客户端不匹配、缺少编码依赖或单层不合算时保留原图。交付体积按实际入选成员的字节求和，不计作者副本、开发缓存、程序或中继。

- 从根目录运行 `pwsh -NoProfile -File tools/desktop-package/motion-cache.ps1`（Python 3.14+、NumPy）让源码启动也走同一读取路径。它不是一次模型重烘。缓存位于已忽略的 `crates/empire-client/assets/.desktop-cache/vat2`，新代全部就绪才切换入口，重复执行复核后复用，编码器改变可用 `-Refresh` 重建。修改源图或帧表后，再次加载时按长度和修改时间逐套跳过旧缓存；编辑中需热更新时显式用 `EMPIRE_ASSET_WATCH=1`。
- 直采网格在完整位置和法线轨迹均相同时合并采样列，保留每个顶点的 UV、切线、蒙皮和握点。先按作者顶点编号生成远景层级，再按实际绘制顺序重排近景顶点。披风只提前排除不可能接触的外物，越界仍走全量检查。
- 对照时让同一客户端分别指向原 PNG 清单与仅替换动画的清单。原图组用 `EMPIRE_LAB_SOURCE_ANIMATION=1` 跳过运行时合列，用 `EMPIRE_LAB_FULL_BRUSH=1` 和 `EMPIRE_LAB_ORIGINAL_STREAM=1` 关掉披风预筛与近景重排。`EMPIRE_VAT_TIMINGS=1` 记录首次请求、图层配对、兵种可绘制三个时点；最后一项含模型装配，不等于窗口首帧或玩家可操作时间。用 `packed_atlases_equal_bevy_png_pixels` 对照原始与交付目录的实际 Bevy 解码。

**骑乘披风。** [裁片](../crates/empire-render/src/vat/live/drape/panels.rs)把自由布面沿经向分成六段，分叉双尾各三段。单肩披风保留原有鞍侧权重曲线。仅近景用骑乘调色板空闲的腿行 4–6、10–12；首权重的位 4（纵向）或位 5（双向）表示在动画表面变形，不走人腿逆绑定。领口、握点、翼架和蹄位不随布料动。更换这些模型或动画时，更新上述 contacts 后运行 `node crates/empire-render/src/vat/live/drape/panels.mjs`（可加 `--check`），同时核对内衬、纹章和静态挂点。不要对未核实的硬件岛复用这些行。

- [形变](../crates/empire-render/src/vat/live/drape/train.rs)读取与直采着色器一致的帧对和过渡，以可见位移、转速、步相及挥击姿态驱动弯折；先避邻骑与兵器，再沿骑手背部、鞍桥、马臀和翼架收拢。马鞍和脊背用随动作移动的近似包络，非全布料物理。远景继续原烘焙。录制直行、急停反转和近战，单独设 `EMPIRE_LAB_PLAIN_MANTLE=1` 对照旧的整片下摆；关闭整层交锋也会恢复旧绑定。
- [横向卷边](../crates/empire-render/src/vat/live/drape/train/weft.rs)在每段中线两侧独立滞后、卷入、受压。用绑定时的横坐标及相邻两行的权重分配接触修正。位 6 标识单肩披风；肩扣后方的出布曲线在网格与探针中使用同一遮罩。另占用 14 行及上述六行的影响量字段，每侧 XYZ 按千分之一格打包为 24 位整数，整体过渡改读 2 行。不增加顶点流或调色板长度。新资产须确认 14 行没有硬件占用。
- 仅设置 `EMPIRE_LAB_LONGITUDINAL_ONLY=1` 对照纵向版。默认双向版的 `empire_client::render::mantle=trace` 依次输出单位、片段、显示 XZ、速率、角速度、攻击相位（无为 −1）、同帧纵向→双向（自身包络、外物）、末段平均修正 XYZ、末段相对鞍部横移及高度（各为纵向→双向）、左右最外端相对所属中线的抬升量。距离类修正单位为千分之一格，侵入为六段共三十个探针中的最大值。另开 `empire_client::render::lining=trace` 可离线重放：单位、资产 ID、VAT 采样键、鞍/胸/右侧系数行、纵向六行、双向六行、邻近包络球和兵器线段。两项追踪均不要用于计时。

同机位检查急转、突停、侧向挤压和武器换握。`empire_client::render::foot=trace` 的 `plant` 行记录攻击时连续支撑的脚或蹄，依次为是否骑乘、显示位置与朝向引起的支点移动量、修正后剩余量（格）。换步接管时用站立蹄心作基准。比较累计残余路程及其占比时，同时列出连续支撑采样数；旧版用当前动画支点，两者都不是逐像素滑动量。`empire_client::render::action=trace` 的 `take` 依次记录单位、取样相位、修正前后端点 XZ、前方可见异色单位的横向位置/估计半径/纵向位置（无则三项均零）、动作标签。只用于比较同帧的局部穿越趋势，不是网格碰撞或命中统计。性能测试关闭追踪和录屏，按[帧时对照](../tools/desktop-review/README.md#美术改动的帧时对照)交替采样。

```powershell
# 接上节，省略 -Publish 只生成并审查候选包。
$stage = Join-Path $out FieldBake
node tools/job-lock/cli.mjs run --name oath-issue --resource gpu -- pwsh -NoProfile -File "$art/issue.ps1" -Masters $out -Stage $stage -Blender $blender -Publish
pnpm assets:build --only v2_shield_swordsman_west_europe,v2_militia_west_europe,v2_knight_west_europe --skip-previews
pnpm assets:validate
uv run --python 3.12 --with numpy==2.3.5 python -B "$art/contacts.py" $stage crates/empire-client/assets/vat
```

### 4.4 圣盾卫队 · 整体重制与动作验收

旧人形单位逐项完整重制，旧图、旧三视图只作参考；文件名有 `v2_` 不代表已换新。用 `node packages/assets-gen/qa/wardrobe.mjs tmp/fit --list` 盘点当前桌面 **人物** 网格，按节点区分旧骨架、四档卫队和劳动者。换成 `--all` 生成全部正面、侧面、动作反侧面；或给空格分隔的 ID 只渲本批。它是部署几何检查，不是实机光照或连续动作验收。

1. 先做兵种剪影与装备分区，再做高模和动作。[第一组设计](../packages/assets-gen/concepts/form-crown/) · [第二组设计](../packages/assets-gen/concepts/form-court/)；对应作者脚本 [Crown](../packages/assets-gen/blender/v2/authoring/sources/form-crown/) 与 [Court](../packages/assets-gen/blender/v2/authoring/sources/form-court/)。斥候、骠骑和重弩可用 `EMPIRE_ATELIER` 指定母版工作目录（含 Form2、Oath、Crown、Court）。可选 `form-study/stature.py` 从原男模另存 185/190 体格，保留手脚和头部尺度；不得以整人拉伸代替衣甲重裁。
2. 按正、侧、背核穿衣后的耳肩髋踝、膝线、颈部留白与负重。持具分别定掌心、虎口出柄方向、刃面和柄尾。空手先查肩肘腕发力与关节跳变；持具再看蓄力、接触、过势、回收和换手。刀斧量刃向与挥击切线，弓弩查箭路、弦、脸、手及离弦帧；盾看内握把，骑兵还要从两侧查嚼环—缰绳—拳、鞍、镫和马颈。握点无漂移不能替代这些检查。
3. 四级索引共用 30 Hz VAT。`form-guard/arm_review.py` 接受等时采样的肩、肘、腕、掌心轨迹与持具状态，分别看角度、速度和单帧折返，空手回收也要查。逐帧检查见 `form-oath/contacts.py`（剑斧腕折、肘张角、帧间跳变、刃向）、`pavise_checks.py`、`scout_contacts.py`、`hussar_contacts.py`、`arbalest_contacts.py`。阈值依动作而定；前臂轴与腕至握心向量夹角不是解剖测量。渲染端对骑步近战做局部避让，武器不算身体碰撞体，不改模拟位置、寻路或命中距离。
4. 按上节构建，ID 为 `v2_<下表兵种>_west_europe`。即使只动 VAT 也要更新 authoring、reference、跑 `pnpm assets:build --only <逗号分隔ID> --skip-previews` 和 `pnpm assets:validate`；用 `pnpm assets:desktop --models-only --only <逗号分隔ID> --validate --force` 核对运行副本。再用原生端看连续动作与混编交战。

| 兵种 | LOD0 / 1 / 2 / 3 三角面 | 总帧 | 重点 |
|---|---|---|---|
| templar_paladin | 74476 / 22083 / 9056 / 6652 | 269 | 圣殿重骑 · 骑枪与鞍座 |
| royal_longbowman | 47387 / 14692 / 6490 / 4627 | 219 | 皇家长弓 · 过弓与放箭 |
| halberdier | 38787 / 14215 / 4491 / 3139 | 264 | 长戟 · 接握与劈刺 |
| pavise_warden | 48307 / 15459 / 7301 / 5428 | 224 | 塔盾 · 腕线、让盾与内衬 |
| scout_cavalry | 53746 / 20003 / 8711 / 6427 | 269 | 斥候 · 护弓与刀锋 |
| king | 53228 / 14575 / 6334 / 4667 | 243 | 国王 · 长袍屈膝 |
| monk | 42049 / 15073 / 5701 / 4501 | 259 | 僧侣 · 杖头与抬掌 |
| hussar_raider | 68893 / 25101 / 9097 / 6623 | 269 | 骠骑 · 挥砍、控缰与披风 |
| heavy_crossbowman | 38741 / 11893 / 5469 / 4088 | 252 | 重弩 · 肩窝与箭路 |
| skirmisher | 37677 / 14579 / 4546 / 3143 | 227 | 散兵 · 投枪离手与回收 |

### 4.5 八文明人物重制 · 迁移与实机

[队列](../packages/assets-gen/qa/remake-plan.json)按桌面资产 ID 固定 21 批，起点 158 套中 17 套已部署，141 套待换。包含通用村民回退、掌旗变体和俘虏，不是独立兵种数。运行 §4.4 的 `--list` 同时生成 `queue.json`，遇到重复、缺件或未排期旧骨架会失败。排期不代表开工；作者记录与运行副本不同步记为 authored，deployed 不代替实机验收。

- [圣盾设计稿](../packages/assets-gen/concepts/form-banner/) → [作者源](../packages/assets-gen/blender/v2/authoring/sources/form-banner/)；[玄曜设计稿](../packages/assets-gen/concepts/form-jade/) → [作者源](../packages/assets-gen/blender/v2/authoring/sources/form-jade/)。共用 Form II 人体与握持检查，服装、武器、人马装备、步幅和握点按角色制作。医官与工兵从西欧旧切片合同移到四档 VAT，不改商车、船与草原切片。
- 只给可见军团当前的长枪、弓手、骑士掌旗者换装；加载完成前保留普通模型与程序旗，不叠两杆。其他军团照用程序旗，近景缩至 60% 并上移背部挂点，视高 15 格以上保持战术尺寸。检验要在原生客户端成建制生成，核对同队其余成员、侧向进攻和易手，不仅单独加载变体。
- 首批 15 套圣盾复建时，在写出 GLB/VAT 后用 §4.3 同一 uv 环境执行 `python form-guard/outline.py <候选 authoring 目录> <空格分隔的 ID>`（Guard/Oath 的 issue.ps1 已包含）。只重排 LOD2/3，保持 UV、队色、VAT 顶点地址不变。16 方向按整片可见性取舍，不对身体全局 PRUNE。新角色独立按部位给预算，不要对其盲跑旧批后处理。
- 用 `node packages/assets-gen/qa/wardrobe.mjs tmp/ranks --ranks <空格分隔的 ID>` 读部署副本。四列 LOD0–3、四行正面、正侧、动作反侧、背面；按实际材质剔除背面三角形，相对首档剪影交并比低于 0.8 报警。还要人工查手脚、盔颈、盾背、刃向、弦线；投影重叠不是穿插证明。实机帧率另按全景、中景、贴近战团分开记。

| 资产 ID | LOD0 / 1 / 2 / 3 三角面 | 30 Hz 帧 |
|---|---|---|
| v2_field_pioneer_west_europe | 41001 / 14595 / 5292 / 3112 | 225 |
| v2_hand_cannoneer_west_europe | 40102 / 12819 / 8310 / 7184 | 264 |
| v2_hospitaller_standard_west_europe | 39573 / 15140 / 5881 / 3979 | 229 |
| v2_petard_west_europe | 36479 / 12152 / 6970 / 5592 | 217 |
| v2_standard_bearer_archer_west_europe | 41082 / 14943 / 6255 / 4395 | 219 |
| v2_standard_bearer_heavy_cavalry_west_europe | 72438 / 23675 / 14137 / 11538 | 269 |
| v2_standard_bearer_spearman_west_europe | 38230 / 15068 / 6372 / 4359 | 264 |
| v2_spearman_east_asia | 31975 / 12835 / 5730 / 3926 | 264 |
| v2_archer_east_asia | 33333 / 12595 / 5352 / 3657 | 219 |
| v2_repeater_crossbowman_east_asia | 29376 / 10675 / 4985 / 3816 | 258 |
| v2_shield_swordsman_east_asia | 33975 / 13461 / 5481 / 3012 | 224 |
| v2_militia_east_asia | 29698 / 13712 / 5085 / 2695 | 206 |
| v2_halberdier_east_asia | 33122 / 14123 / 5998 / 4156 | 264 |
| v2_heavy_crossbowman_east_asia | 32924 / 11134 / 5275 / 4134 | 252 |
| v2_king_east_asia | 37706 / 16181 / 7816 / 4930 | 250 |
| v2_monk_east_asia | 36188 / 13999 / 6722 / 4637 | 259 |
| v2_knight_east_asia | 54279 / 18164 / 12257 / 10320 | 269 |

#### 4.5.1 第 03–09 批 · 50 套与近景调度

从 [设计目录](../packages/assets-gen/concepts/) 的同名分组查稿，在 [作者源](../packages/assets-gen/blender/v2/authoring/sources/) 用以下入口派生。只把已验过的四档 GLB、VAT 和 form-guard/reference 验收记录转入作者目录。高模母版、审片网页不进入运行包。逐 ID 跑 `pnpm assets:build --only <逗号分隔 ID> --skip-previews`，在部署目录复核模型、动作图、源摘要和上节四视角剪影。

| 目录与入口 | 套数 | 动态复核重点 |
|---|---:|---|
| form-civic / issue.ps1 | 8 | 八文明通用村民：空手、劳动、负重与卸货。圣盾男女专用模型优先，单测通用回退时用隔离资产根。 |
| form-frontier / commission.py | 11 | 玄曜步骑与坊吏：投掷时的护膝、火铳托肩、骑射拉弦、缰绳与副手。 |
| form-khan / campaign.py | 13 | 苍穹步军与随军角色：盾背握柄、刃向、双手握距、旗杆。工兵和医官也已转入四档合同。 |
| form-steeds / atelier.py | 10 | 苍穹骑兵及掌旗变体：双峰驼鞍位、马镫、搭箭与撒放、披毯边界。 |
| form-purple / produce.py | 8 | 紫宸甲骑具装和步军：枪锋、甲片层次、刀盾相位和弩机。 |

- `qa/vat-bounds.mjs` 对已发行批次查四档和动作记录。保留手掌、握柄等小部件不能单靠整体剪影判断。旗手按军团成组实拍；近景单兵检查和密集镜头检查分开，不用首档截图代替后者。
- `empire-render/src/vat/formation/focus.rs` 按画面内人数和每格物理像素判断密集近战，进出阈值分开。中心及小组选择保留首档，外圈用第二档，屏外预留长兵器余量再切最远档。只换索引，不重启动作。完整烘焙的角色使用 EMPIRE_DIRECT 顶点变体，颜色、深度、阴影都不再重复算旧程序步态。旧资产仍走原路径。
- 近景回归：RTX 5060 Laptop / Vulkan，高画质 1920×1080，圣盾 8 兵种各 125 人，500 对 500，种子 1221，视高 7.8 格。测试副本生命值 ×40，AI 关，自动接战，HUD 和声音开。预热到 tick 200，再采约 12 秒，不录屏、关插桩。正反顺序两轮分别 28.7 → 82.2、28.5 → 82.1 FPS。场内千人，不是同屏千人；外圈细饰会简化，不是等质或最低帧承诺。

**最终顶点缓存试验（基线 `29bb531a`）。** 保留每个部件共享选帧和过渡参数、各通道计算变形的路径。另试过在绘制前用 compute 写局部位置与法线，颜色、前置和阴影按顶点复用。实验池 128 MiB，未命中仍正常变形。下表为**平均帧时变化，正数更慢**，不是资产配额。

| 每顶点写回 | 步兵全景 | 步兵近景 | 骑兵全景 | 正常伤亡 |
|---|---:|---:|---:|---:|
| 24 B，位置、法线全精度 | +6.9% | +13.4% | +4.9% | +3.8% |
| 16 B，位置全精度、法线双 16 位 | +6.8% | +12.9% | +4.0% | +7.3% |
| 同上，整块读写 | +5.6% | +13.5% | −0.6% | +4.2% |

RTX 5060 Laptop、Vulkan、1080p 高画质开发构建。[千人接战](../tools/desktop-review/README.md)种子 1221，AI、HUD、声音关闭。前三列为 `sun` 42 / 7.8 格和 `wings` 42 格，均用 `--hold`；末列为 `sun` 22 格、原血量。200 刻后每次采 12 秒，正反序各一轮，合并完整呈现间隔；前两行共用关闭对照，整块版另配同程序关闭对照。整块版骑兵两轮分别 +2.6% 和 −3.9%，不能认定提速。16 B 版骑兵全景每帧写约 126 MiB，千人全命中仍较慢；仅看绘制通道会漏掉预计算和写回成本。未启用最终顶点缓存。

**方向光阴影专用姿态。** 完整烘焙（`EMPIRE_DIRECT`）的方向光投影不采样法线图、不混合法线、不算阵营 RGB。仍用原来的位置插值、装备修正、贴地和透明裁剪；相机法线、运动矢量与旧步态不变。默认启用，启动前设 `EMPIRE_SHADOW_POSE=off` 可同程序对照。若以后改用法线驱动位移或用顶点色改变透明度，须同步核对投影。

沿用上表场景和配置，另开 GPU 时间戳做正反序对照：步兵、骑兵全景阴影阶段分别为 0.850 → 0.755、1.171 → 1.038 ms。步兵一次原版只推进 13.81 tick/s，整对重测。关闭分段计时后，四组平均整帧按上表列序为 9.48 → 9.45、9.82 → 9.36、12.22 → 12.13、11.37 → 10.77 ms。两组全景正反序结果方向不一；正常伤亡组含原版慢帧，单看补测两轮为 11.06 → 10.72 ms。稳定收益是阴影阶段约 0.1 ms，不是整帧提速 11%。

**近景顶点复用。** 不透明、单图集的直接烘焙军队在加载时对 LOD0 按共顶点的邻面分组，让相机法线前置、主绘制及阴影各自更容易复用已变形顶点。不跨通道存姿态，不改顶点编号、面内绕序、动作或材质；低档仍取各自的索引。启动前设 `EMPIRE_CAMERA_POSE=off` 恢复原顺序。更改重排逻辑时复核重合面、武器和轮廓；不用于依赖绘制顺序的透明面。

上述配置，`sun` / `wings` 均为 7.8 格、`--hold`。前置 GPU 计时正反序各一次，步兵 1.965 → 1.884、骑兵 2.654 → 2.549 ms。另关分段计时，各四对 12 秒窗口，平均整帧耗时的配对变化中位数为 −3.5%、−3.3%。骑兵原版一轮集中卡顿；远景用的是其他档位也有明显波动，不以合并帧时或个别长帧推断普遍收益。

**中远景轨迹排序试验（未采用）。** LOD1–3 原本已按共顶点邻面分组。本次只把每个连通片的遍历起点改为最小原始顶点号，试图让相邻批次复用动画贴图。逐档核对 32 个兵种的三角形和绕序。按每窗口最多 64 个不同顶点、每 8 条相邻轨迹一块估算，访问区块数少 9.8%–10.9%，但各窗口独立顶点数之和反增 0.3%–1.1%；这是离线估算，不是硬件计数。不能按位置焊接：盾剑兵 LOD3 的 7,662 个顶点按原始位置、法线和第二套纹理坐标可分 3,174 组，加入主纹理坐标后仍需 7,662 个。

基线 `84478e34` 加同树改动，固定同一开发构建（SHA-256 前缀 `d1327277cf6f`），上述配置，千人 `--hold`，关闭分段计时。每景正反序各一对 12 秒，按平均帧时的配对变化中位数：`sun` 13 格 −0.4%、`wings` 22 格 −0.5%、`sun` 42 格 −3.4%、`wings` 42 格 +3.6%。骑兵全景两对都变慢，合并 P95 从 11.96 升至 12.41 ms。保留原顺序，不因单个镜头获益改默认或调整 LOD。

#### 4.5.2 第 10–21 批 · 74 套与接战复核

[设计稿](../packages/assets-gen/concepts/) 和 [制作脚本](../packages/assets-gen/blender/v2/authoring/sources/) 按下表同名目录配对。先做设计稿，核对站姿、持械侧和侧面衣甲厚度。复建用设计表里的英文代号，不用桌面 ID。下列制版脚本从仓库根目录用 `python -B -X utf8` 运行，高模保存在本机 `F:/Atelier`，游戏读取的是转换后的 GLB 和 VAT。

| 批次 | 目录 | 套数 | 设计 → 制版 | 重点 |
|---|---|---:|---|---|
| 10–11 | form-porphyry | 13 | taxis.py → issue_corps.py | 骑射、枪托、鞍毯内面、塔盾内衬 |
| 12–14 | form-foundry | 19 | ledger.py → casting.py | 火铳卫兵、骑枪、十字与双锤小旗两面 |
| 15–16 | form-fjord | 14 | roll.py → submit.py | 双手斧、披风、旋纹圆盾与毛领 |
| 17–18 | form-solar | 16 | patterns.py → festival.py | 羽披、兽首、石刃、俘虏和采石工 |
| 19–21 | form-crescent | 12 | diwan.py → issue_corps.py | 单峰驼脚掌与镫位、头巾避弦、小盾 |

- 例如曦阳 `festival.py Balam Kot`，五组候选默认写入仓库的 `tmp/form-<组名>/_scratch/<代号>/`，与高模和审片成品分开。核对后加 `--publish`；其他四组审片后用 `--steps issue`。不得把模型已出图、作者签名、桌面转档、实机加载混为一次验收。以 §4.4 的 `--list` 和实际部署摘要为准。迁移队列 141 项加原有 17 项共 158 套，其中 156 套四档人物、2 套专用劳动者；不是 158 种独立兵种。
- 对有四档的角色检查近景手掌与武器、弦箭和刃向。单面旗帜、盾背、裙甲和鞍毯在正面可通过的情况下，背面仍可能消失。看 `--ranks` 第四行和俯视偏角，复查部署 GLB，而非给所有材质开双面。圣盾掌旗弓手只为 LOD3 保留 LOD2 旗面、绲边、纹章和杆的预算。四国塔盾在公共制版步骤分开处理面板和木条，朝内的一层封住木条之间的透缝；圣盾塔盾在 bake 后还要用 `form-guard/outline.py` 重切远档，防止只保住盾牌却丢掉头盔下的脸和手肘。
- [触地检查](../packages/assets-gen/qa/guard-footing.mjs)跟踪同一脚底或蹄底顶点相邻帧在模型前向的速度，至少一半采样间隔有触地样本，速度中位数与客户端动作时钟偏差小于 1.5%。按烘焙动作而不是兵种名取值：Scout/Hussar 冲锋为 2.90/3.24，Knight/Cavalier/Paladin 冲锋为 2.60（缩放前米/秒）。这不等于启停、转身、受挤时世界空间零滑移。另验多人折返、骑步接触及骑骑错肩，纠偏只作用于渲染，不改模拟坐标和命中距离。
- 俘虏待机是跪姿，要用实际俘获并押送的走路片段验脚。采石工要框选、右键石矿、确认 Gather、验证满载返营和资源入账，**再看第二趟**；交货后返回矿点仍可能持有采集指令。宿主 `actor_view` 在追击、采集、建造、维修仍有路径点时向客户端投影行进，不能把指令当作已经出手。不改模拟命令、距离或命中帧。
- 镜头分档同样覆盖已移除选择标记、但尚未沉入地下的遗体。测固定人数负载时另跑一组原始生命值的伤亡局，避免只测到存活单位。分开比较同版本换模型与同模型换渲染代码，不跨组计算收益。

**两类缺件要分开查。** [envelope.py](../packages/assets-gen/blender/v2/authoring/sources/form-guard/envelope.py) 默认按母模每个可渲染部件的极点与抽样点，测到桌面各档表面的距离。四档一起漏了戟刃，档间比较仍会通过；这种情况回源修改分组和预算、重新提炼。展姿与绑定姿不同（改握、由站到跪）、鬃毛飞丝等会产生大偏差，需对照相同姿势手动复查。切到 `--tiers` 时对首档每个不同位置检查三档的最近表面。单位是作者空间毫米，单向顶点距离不等于视觉误差；仍需复核实际抽箭、徽章对比、盾背剔除和手指。

```powershell
# $pairs 是 JSON 数组，每项含 id 和母模 .blend 文件的 model 路径。$keys 是本次 ID 数组。
$root = 'packages/assets-gen/blender/v2/authoring'
$check = "$root/sources/form-guard"
$report = 'tmp/guard-review'
# 用项目的 job-lock light 队列运行；部署核对使用客户端目录，调整距离档则以作者副本为准。
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$check/envelope.py" -- $pairs crates/empire-client/assets/models/v2 "$report/live" @keys
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$check/envelope.py" -- $pairs "$root/desktop" "$report/indices" @keys --tiers --detailed
uv run --python 3.12 --with numpy==2.3.5 --with scipy==1.18.1 --with meshoptimizer==0.2.30a0 --with pillow==12.2.0 python -B "$check/infill.py" $root "$report/indices" @keys
```

[infill.py](../packages/assets-gen/blender/v2/authoring/sources/form-guard/infill.py) 默认预览；在候选副本加 `--write`，只改 LOD1–3 的索引及关联摘要。默认按 50 / 55 / 58 毫米触发补片，也检查塌陷的盔甲、浅色贴花与分指手套；不移动顶点、不改近档、不重排动画寻址。重切面片可能露出原本被遮住的相邻缺口，写入后再测同一组 ID，复跑预览，核对四视角、动作和面数变化。阈值是候选筛选条件，不是保证或验收分数。旧报告与作者源散列不符须重测；构建、强制回读和逐帧验证仍须单独执行。

## 5. 2D 视觉、原声音乐与三语配音资产规范

* **桌面环境声**：Sound 素材分层混制，48 kHz 双声道 Vorbis、−24 LUFS。林地 97 秒、流水 101 秒、草原 93 秒、城镇 103 秒，整段循环，错开相邻地貌重复的时刻。换片时同步 [曲表](../crates/empire-client/assets/audio/music/cues.json) 的每声道帧数；解码后跨首尾复听，核对单声道折叠，并在地图移动镜头验收。[可见地貌权重](../crates/empire-audio/src/terrain.rs) 每秒采样四次，沿用 1.2 秒平滑时间常数，不根据隐藏单位推测活动。
* **集结与胜利**：集结以短击接重鼓，胜利以展旗接欢呼；分别用 `regiment_clash`、`hegemony_diplomacy` 触发。后者的 `match.victory` 短效与文明胜利曲是两条独立声部。
* **地表无缝贴图**：6 张 `1024×1024`（`grass`、`dirt_path`、`cliff_rock`、`shallow_sand`、`meadow_flowers`、`snow`），配合连续旋转反平铺与三平面岩壁着色器。
* **启动页 & 加载幕布主视觉**：16:9 黄金时刻帝国全景油画 `packages/client/public/assets/ui/boot-backdrop.jpg`。
* **浏览器版 HUD 图标与文明纹章**：全量 `195` 张 Blender 统一打光透明 PNG 头像 + 多色鎏金珐琅矢量图标（`svg-icons.ts`）。
* **桌面拟音**：以 [manifest.json](../crates/empire-client/assets/audio/manifest.json) 的 `sfx/` 引用为准，47 个事件、102 个 48 kHz 单声道 Vorbis 变体。Sound 生成的拟音经分层剪辑、变速、滤波与响度调整，方向交给游戏混音。战斗底声和劳作按完整片段循环；军团冲锋与受阻各限一路，独立于普通交战的六路上限。警钟和集结号要同场复听，拒绝指令要按客户端降调后的实际声音验收。
* **复核与旧素材**：运行 `node tools/verify-hub/src/audio-check.mjs`，并用 `EMPIRE_MIX_CAPTURE` 的绝对 WAV 路径复听 `regiment_clash`、`economy` 及 [field_trial.py](../tools/desktop-review/field_trial.py) 的 siege / throng 场景。运行 Ogg 随库交付；`tools/audio-gen/field-sources.json` 的拟音部分仅作旧版溯源，`generate.py` 跳过 `authored` 项，`collapse.py` 默认只写临时对照目录。两者均不能重建现版拟音。
* **浏览器版音频资产库**：**27 首** Flow Music `Lyria 3.5` `-16 LUFS` 交响原声（`public/assets/music/manifest.json`，8 文明各 3 首 + 主页/交战/决战）与 **330 条**中/英/日男女分轨古装正剧语音（`public/assets/voices/manifest.json`）。
* **桌面版现行清单**：[曲表](../crates/empire-client/assets/audio/music/cues.json) 72 项，含菜单 1、和平 23、紧张 10、作战 10、升代 / 胜利 / 失败各 8、环境声 4。另有[事件表](../crates/empire-client/assets/audio/manifest.json)中的 26 个中文语音事件（不含同总线的 6 个选取音效），对应 48 个不同的录音文件。命令应答按[实际收令者](../crates/empire-audio/src/speech.rs)选择。不要把浏览器三语库计入桌面，也不要用合成音效覆盖录音。
* **六国临战和战斗曲**：玄曜、新月、霜狼、曦阳、紫宸、赤铁各两首，加上圣盾和苍穹各四首，合计 20 首紧张 / 作战曲。用配有 Silk9、Orch8 与 Orient8 的制谱环境执行 `music-python -B tools/audio-gen/standards/press.py --out tmp/score-pass byzantine_med ironforge_guild nordic_viking desert_oasis meso_sun east_asia`（输出必须是新目录）。逐曲检查首尾拼接、48 kHz 双声道长度、响度和峰值，复印比 SHA-256，再用真实切换录音复听。核对[录音表](../tools/audio-gen/standards/recordings.json)、曲表及[随包来源卡](../crates/empire-client/assets/audio/music/STANDARDS.txt)。[早期合成脚本](../tools/audio-gen/music.py) 只还原旧版到临时目录，不用它覆盖新曲。
* **桌面版首批音乐与环境声（TASK-254，2026-12-03，历史批次）**：19 首音乐（圣盾、苍穹各 9 首，加共用主菜单 1 首）与 4 段环境声（森林、河流、草原风、城镇），由 Google Flow Music `Lyria 3.5` 纯器乐模式生成，FFmpeg 8.1.2 做双遍 EBU R128 响度校准、等功率交叉淡化无缝循环，编码为 48 kHz 双声道 Ogg Vorbis。音乐 `-18 LUFS`，环境声 `-24 LUFS`。曲表 `crates/empire-client/assets/audio/music/cues.json`，由 `empire-audio` 读取。项目暂不商用，未设授权门槛。WAV 母带不入库。

---

## 6. HUD 图标规范（Glyph v2 · 实心剪影）

桌面版直接在 [WebView](../crates/empire-hud/src/webview/web/) 中绘制 SVG 图标与纹章，用 Canvas 绘制大厅地图和文明风景。`pnpm data:lint --desktop` 核对实体和科技实际使用的图形；`pnpm desktop:package --check` 从大厅和对局入口检查运行依赖，不把[历史插画和模型抠图](./art/exploration/lobby-legacy/)或旧图集当作回退。

以下规范适用于浏览器版 HUD 蒙版图标：`ui/generated/{buildings,units,controls,technology}` 与 `hud/{command,selection}`。风格以 `tools/icon-review/reference/` 的六个样板（民居、兵营、城堡、靶场、村民、弓手）为准，本节与样板冲突时以样板为准。

### 6.1 渲染事实（一切设计从这里出发）
* HUD **只读 alpha 通道**：图标作为 CSS mask，被填成象牙墨 `#efe7d6`、选中金 `#dcb873` 或资源色。RGB、渐变、高光、描边光晕全部会丢失，画了等于没画。
* 实际显示尺寸：指令格 **40px**，选中头像 **46–56px**（圆形浅底），编队格 30px，顶栏与侧栏 **16–19px**。**19px 下仍能一眼认出**是硬门槛。
* 背景：主要叠在顶部和底部的深色暗影上，也会压在明亮草地、农田上（带投影）。两种背景都必须清晰。

### 6.2 风格规则
1. **正立面实心剪影**：建筑只画正前方立面，不画透视、3/4 或等距角度。单位画胸像（头、肩和标志性装备），朝向统一。
2. **实心 + 镂刻**：主体实心填充，门、窗、箭孔、颈部、衣领、部件分界都用**镂空**表达。**严禁线框/描边画法**（现有线稿的根本问题）。
3. **两档墨**：只允许 alpha `1.0`（前景主体）和 `0.55–0.6`（后景/次要面，如城堡幕墙）。禁止渐变、软阴影、纹理噪点、半透明叠加。
4. **网格**：48×48 设计格，四周留 3 格安全边，落地线 y=43。主体高 32–38 格、宽 ≤ 42 格，对齐到 0.5 格。同组图标目测等重（墨量差 ≤ ±15%）。
5. **最小笔画**：实心笔画与镂空缝都 ≥ 2 格（导出后 128px 下约 5px）。镂空细节每个图标 ≤ 5 处，宁少勿多。
6. **识别靠轮廓，不靠内部小图案**：建筑先靠屋顶轮廓区分（人字顶、歇山、穹顶、垛口、尖塔、风车叶）；兵种先靠头盔和武器轮廓区分。同组任意两个图标的外轮廓必须一眼不同。
7. **几何**：直线加 30°/45° 斜线，弧线用正圆弧，圆角 ≤ 0.5 格。对称建筑严格左右对称。
8. **同一套零件**：拱门宽 7、方窗 5×5、箭孔 3×7、垛口 2.8×3、三角旗、屋顶坡度约 40°、建筑主体与屋顶之间留 3 格接缝。整套图标要像同一套字库，而不是 60 张各画各的插画。
9. **单位骨架**：所有人物都用村民胸像骨架（肩弧与村民样板同形，宽 30–31、顶 y=25.5；头心 y≈19；颈缝 2–3 格），只换头饰，并加**一件**标志物。手持武器时人物左移，武器放在右侧，与肩至少留 2 格，武器主体至少 3 格粗（参照弓手）。骑兵在胸像下方加马颈或马头轮廓，不画全身马。
10. **建筑标志物**：靶子、风车叶、钟等识别物只能占画面宽度的 ≤ 1/3，放在建筑旁边或屋顶上，不能替代建筑本体（参照靶场）。
11. **气质**：沉稳、古典、克制，参照纹章和古代印章的概括力。**不要**卡通、手机 App 图标、扁平插画腔；不要圆胖比例、表情、拟人、高光、双线描边、文字或字母。

### 6.3 交付与自检
* 源稿为干净几何 SVG，存于 `packages/assets-gen/glyphs/<set>/<id>.svg`，由脚本导出白色透明 PNG（`ui/generated/*` 为 128×128，`hud/*` 为 160×160），**覆盖原路径同名文件**，代码和 `generated-icon-assets.ts` 名单保持不变。文生图可以用于构思，但最终必须描摹成矢量几何，不得直接交付位图描边结果。
* 每批必须运行 `node tools/icon-review/cli.mjs --set <set>`（需 `pnpm dev`），把产出的审片图和样板并排逐行自检，并随交付附上审片图。
* **出现即退回**：线框/描边风格、透视或等距视角、渐变或噪点、内部细节过密、同组粗细或墨量不一、19px 下认不出、超出安全边、风格偏卡通。

## 7. 资产防浪费治理与体积门禁（`pnpm assets:audit`）

* **分类体积预算（WebP + Draco 后目标）**：`resource ≤ 1.5 MB`、`infantry ≤ 2.5 MB`、`cavalry_siege ≤ 3.5 MB`、`hero_elite ≤ 4.0 MB`、`building_standard ≤ 4.5 MB`、`building_landmark ≤ 6.5 MB`、`building_monument ≤ 9.0 MB`。
* **运行时按局按需加载**：`AssetManager.init()` 仅拉取清单与 6 张地表贴图；进入主页/遭遇战/联机前由 `ensureArchStylesLoaded(archStyles)` **仅按当前对局出场的文明建筑风格加载对应 GLB**，避免 1v1 浪费下载与解码其余 6 个未出场文明的奇观/城堡。
* **离线 Draco 解码器就绪**：前端已内置 `/assets/draco/` 本地 WASM 解码器（`DRACOLoader`），后续 Blender 导出开启 `KHR_draco_mesh_compression` 可将 `323 MB` 原始几何压缩 ~80%。
* **只读体检**：`pnpm assets:audit` 按下面的用途分组统计当前工作树的文件逻辑大小；`--json` 列出缺件、重复登记和未登记路径。桌面版核对源件、成套 VAT、贴图映射及其实际依赖，内容一致性另跑 `pnpm assets:validate`。浏览器模型的几何压缩与贴图预算只算主清单。未登记不等于可删。旧的 `--clean-caches` 已停用，不再整批删除 QA 证据。

| 用途 | 唯一来源及去向 |
| --- | --- |
| 浏览器运行 | `packages/client/public/assets/manifest.json`、直接加载的城墙连接件及 UI、字体、声音等。Vite 生产构建及 `web:package` 排除 `assets/models/v2/` 和私有构建暂存区。开发服仍可审片。 |
| 桌面源件 | 历史输入由 [冻结清单](../tools/desktop-assets/src/legacy-inputs.json) 按对象 ID 分批读取并逐项校验，不扫描浏览器目录、不依赖旧提交。新件在 `packages/assets-gen/blender/v2/authoring/`，按 `src/desktop-models.ts` 注册；动画件与同源 VAT 成套，场景摆件不带 VAT。 |
| 桌面部署 | `crates/empire-client/assets/` 是转码目标；音频和光标是受版本管理的输入。已有入库的少量 GLB、VAT 和 .meta 不可整目录清空。发行清单按 `tools/desktop-package/package.py` 解析，不以开发目录总量估算。 |
| 审片与恢复 | `previews`、概念稿、旧批次报告和 `tmp` 里的补丁不属贴图缓存。`clean:tmp` 只处理有关闭证据、至少 48 小时未写的探针 WebView 缓存，保留日志、截图和本地存储。 |

**独立桌面构建**：桌面字体来自 `packages/assets-gen/interface/fonts`，HUD 图形见第 6 节。Vite 兼容原 URL。pnpm assets:desktop --check-inputs 只校验源，不生成副本；--check-index 检查暂存树能否供浅克隆使用（加 --tree HEAD 查已提交版本）。改动浏览器资源不自动替换桌面定稿；删除最后一份受跟踪的冻结输入前，先将原件移入创作源或显式更新锁定清单并验证。无 Git 交付：源端执行 pnpm assets:desktop --export-inputs <新目录>，接收端将 EMPIRE_DESKTOP_SOURCE_ROOT 指向该目录，同时保留桌面创作源。pnpm desktop:package --check 只检查运行清单，不编译、不打包。

**桌面开发贴图**：`texture-formats.json` 里模型 `images[].png` 是内嵌 PNG 的内容键，开发树的回退图仍在 GLB 内。编码器从内存生成 BC7 和树冠 RGBA8，不再额外落一份 PNG；独立地表等源件保留双格式，打包时才按设备分流。`pnpm clean:assets` 默认只预览，`--apply` 才在独占队列里重读本工作树的映射、GLB 和编码回执。仅处理 `textures/v2/` 中可核对 SHA-256 的过期输出和已证实逐字节相同的内嵌副本；保留现用 KTX2、树冠 BC7 配对、来源不明或改动过的文件。若有外部 URI、缺失映射所指模型或自定义输出根，先排查再清理。

**旧工作树同步**：圣盾、苍穹各五套已入库的单网格动画件曾遗漏在转换列表外；若仍有本机旧版多网格副本，先保留本地改动，再按需用 `pnpm --filter @empire/desktop-assets convert --models-only --only <ID列表>` 更新 GLB 和 VAT，不要混用。

**历史源件**：原木、石块、麦捆用转码回执校验过的桌面定稿作为静态源。归档 `251bcb38` 的输入仍有双面材质，旧版转换器曾将不透明材质改为单面，不能用早期输入直接替换定稿。其余未被发行清单使用的 TASK-250 旧样件（营地与巢穴各两态、界碑、城门、矿石货物、挽马）若仍在本地会单列为未登记；归档路径为该版本的 `packages/client/public/assets/models/v2/`，不靠这些旧副本构建。

### 桌面便携交付

[设备选择与出包命令](./DEV_TOOLKIT.md#便携包与设备选择)以 Windows x64 为准。只转换本次发行清单里的文件，不动开发树、源图、音频或采样精度。发布前也要检查成套村民与旗手资源；不能拿缺件的旧清单当作等内容基线。

- **模型与贴图。** [compact.py](../tools/desktop-package/compact.py) 核对内嵌 PNG 的标识、绑定、采样器和替换纹理的各级 mip。合格的模型改用外部 KTX2，原 PNG 按内容散列存一份；无法安全拆分的保留原模型。默认通用版按实际设备选路。缺少 BC 支持时，[加载器](../crates/empire-client/src/host/texture_mapping/portable.rs) 按 `pngFallbacks` 将原始字节放回原图像槽，不从有损 BC7 反推。地表同样保留 PNG。
- **两种可选包。** `--bc` 省去可验证的 PNG 回退，要求 BC7。`--png` 给不支持 BC7 的设备，沿用通用版的模型、映射和 PNG，只省掉可证明不需要的 KTX2；模型内的 URI 仍是回填索引。遇到外部 KTX2 直连且没有回填、缺 PNG 或加载器不匹配时拒绝生成 PNG 版。换机或不确定时用通用版，勿手工删文件。
- **无损传输。** 匹配的客户端配合 Python 3.14+ 和 NumPy 启用 [GLP1](../tools/desktop-package/geometry.py) 和 [VAT2](../tools/desktop-package/motion.py)。前者对符合条件的已映射模型做整数字差分、字节分层和带校验的 Zstd，回读与改写后的标准 GLB 逐字节相同；仍用 `.glb` 路径，外部查看器请读开发树。后者对位置与法线逐帧比较完整轨迹，`.evat` 保存本地轨迹、列映射和引用，`.evp` 是按内容寻址的共享页。每层都与原图逐样本核对；仅当连同冷读共享页也更小时才替换。不要把开发缓存打进发行包。
- **容量口径。** 按同一版本、同一资源选择与同一可执行文件分别比较通用和 BC7。安装逻辑字节是全部成员长度之和（含程序、中继、说明和校验清单），不是文件系统实际分配。下载字节按最终 ZIP 或与它校准过的同参数 ZIP64 计数流计算，包含目录和文件头；不能把 GLB 压缩前后的安装差额再计入 ZIP。单列设备专版，标明兼容范围。
