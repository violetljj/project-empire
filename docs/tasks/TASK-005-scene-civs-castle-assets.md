# TASK-005：场景环境 3D 资产 + 四文明建筑风格 + 城堡时代核心建筑大包

- **指派方向**：Codex（3D 建模与美术总监 — 会话 `01a217ea-a142-78b1-853c-c0870f0b5b4c`）
- **目标环境**：本机 **Blender 5.3.0**（`F:\SteamLibrary\steamapps\common\Blender\blender.exe`）
- **文件写权限边界**：仅修改 `packages/assets-gen/**` 与 `packages/client/public/assets/**`（含 `manifest.json`、`models/**`、`textures/**`、`icons/**`）；严禁修改 `packages/sim/**`、`packages/contracts/**` 或 `packages/client/src/**`。
- **前置阅读**：`AGENTS.md`、`docs/ASSET_PIPELINE.md`、`packages/assets-gen/src/build-assets.ts`

## 1. 任务目标与高标准精雕要求（用户明确指示：高标准精品级建模）
在 `TASK-004` 的基础上，将整体 3D 美术品质拉升至 **精品商业独立 RTS（对标《北境之地 Northgard》+《帝国时代 4》风格化微缩沙盘质感）**：
* **拒绝廉价“方盒/圆锥堆叠”感**：所有建筑必须具备精细轮廓与结构工艺——包括**斜角倒角（Bevel）、错落石砖与拱门、檐口木托架、瓦片垄脊、烟囱与炉膛、楼梯台阶、门窗框深凹、庭院微缩道具（木桶/货车/草捆/火盆/兵器架）**；
* **丰富的明暗与材质层次**：利用 Blender 5.3.0 **顶点色 AO 渐变（底部压暗、屋脊提亮、错色石块与木板）** 或程序化纹理烘托，搭配合理的粗糙度/金属度/温暖窗光自发光对比，让模型在 38° 等距日光阴影下质感饱满立体；
* **同步精修早期 M0 样板资产**：请同时将早期的 `town_center_west_europe_dark`、`pine_tree`、`gold_mine` 升级到同等高精雕标准（如松树做成带微弯树干、不规则分枝叠层与苔藓树根的自然风格松树；金矿做成错层岩石+璀璨多面体金晶簇+碎矿点缀）；
* **四文明文化辨识度拉满**：东亚必须有真实弧度上翘飞檐与斗拱朱柱、草原大帐必须有分层毡布穹顶与交叉纹饰图腾、新月商邦必须有马蹄拱廊与洋葱/半球穹顶、西欧必须有哥特石堡与半木斜撑；
* **等距预览自检**：批量生成后通过 `gen_portraits.py` / `previews/` 输出等距高俯角预览图自查轮廓、比例与阵营色可读性，确保每一个实体放进游戏里都耐看、惊艳。

## 2. 本批交付清单

### A. 场景环境与自然生态 3D 资产（`models/nature/` & `models/props/`）
1. `oak_tree`（`resource`，`1.4×1.4`）：暖绿蓬松多团块风格化阔叶橡树（区别于 `pine_tree` 尖塔松林）
2. `palm_tree`（`resource`，`1.4×1.4`）：弯曲树干与扇形棕榈叶（绿洲/沙岸/新月商邦生态）
3. `deer`（`resource`，`1.0×1.0`，含 `idle`, `walk` 动画）：轻盈带角林间梅花鹿
4. `relic`（`resource`，`0.9×0.9`）：金色圣物匣与石座（带温暖金色自发光细节点缀）
5. `farm`（`building_standard`，`logicalKey: 'farm'`，`3×3`，`expectsTeamColor: false`）：低矮平铺立体耕地、垄沟金黄麦浪、木栅栏角柱与草垛（整体高度 ≤ `0.45m` 不遮挡单位行走）
6. `prop_rock_cluster`（`resource`，`logicalKey: 'prop_rock_cluster'`，`1.4×1.4`）：带苔藓的装饰性自然岩石堆
7. `prop_flowers_grass`（`resource`，`logicalKey: 'prop_flowers_grass'`，`1.0×1.0`）：低面数风格化草簇与野花点缀（面数 ≤ 180 tris，供前端大面积实例化散布）
8. `prop_bridge_wood`（`building_standard`，`logicalKey: 'prop_bridge_wood'`，`2×2`，`expectsTeamColor: false`）：浅滩木桥板与低护栏构件

### B. 圣盾王国（`west_europe`）城镇中心跨时代视觉蜕变 + 核心建筑（均需 `MAT_TEAM_COLOR`）
1. `town_center_west_europe_feudal`（`4×4`，`age: 'feudal'`）：木石强化结构、石砌门楼、红陶瓦顶与更华丽的旗帜
2. `town_center_west_europe_castle`（`4×4`，`age: 'castle'`）：厚重石砌主楼、双角塔、城垛与拱廊
3. `town_center_west_europe_imperial`（`4×4`，`age: 'imperial'`）：精雕哥特尖顶、镀金圆顶饰件与宏伟皇家战旗
4. `blacksmith_west_europe_feudal`（`3×3`，`logicalKey: 'blacksmith'`）：石砌铁匠炉（带橙红炉火微发光）、风箱、铁砧与兵器架
5. `market_west_europe_feudal`（`3×3`，`logicalKey: 'market'`）：中世纪集市货摊、阵营色条纹遮阳篷、木货车与粮袋
6. `monastery_west_europe_castle`（`3×3`，`logicalKey: 'monastery'`）：哥特石砌修道院、尖塔钟楼与彩绘玫瑰窗
7. `siege_workshop_west_europe_castle`（`3×3`，`logicalKey: 'siege_workshop'`）：重木龙门起吊架、巨型木轮与攻城原木
8. `castle_west_europe_castle`（`4×4`，`logicalKey: 'castle'`，`building_landmark`）：四隅厚重角楼、城垛、铁栅吊闸、高耸中世纪主堡与大型飘扬阵营旗（面数 ≤ 5,500 tris）

### C. 其余三大文明建筑美学分化（让玩家切换文明一眼大变样！均需 `MAT_TEAM_COLOR`）
1. **苍穹汗国（`archStyle: 'steppe_nomad'`）**：
   * `town_center_steppe_nomad_dark`（`4×4`）：气派草原大汗金帐穹顶、木围栏、图腾旗杆与战鼓
   * `house_steppe_nomad_dark`（`2×2`）：白色圆顶游牧毡帐（蒙古包）配阵营色纹带
2. **玄曜皇朝（`archStyle: 'east_asia'`）**：
   * `town_center_east_asia_dark`（`4×4`）：重檐歇山飞檐殿堂、朱漆梁柱、青灰瓦顶、夯土台基与宫灯
   * `house_east_asia_dark`（`2×2`）：青瓦飞檐中式民居院落与木门楼
3. **新月商邦（`archStyle: 'desert_oasis'`）**：
   * `town_center_desert_oasis_dark`（`4×4`）：暖砂岩拱廊宫殿、半球穹顶、宣礼塔尖与织锦挂毯
   * `house_desert_oasis_dark`（`2×2`）：平顶砂岩泥砖庭院屋配织布凉棚

### D. 扩展 2D 无缝地形贴图与图标
1. 补充 2 张 `512×512` 无缝地形贴图：`meadow_flowers.png`（暖阳野花丰茂草地）、`snow.png`（高寒雪原），同步注册进 `manifest.textures`。
2. 为所有新增建筑与核心生态资产渲染 `128×128` 统一风格 2D 图标并注册进 `manifest.icons`。

## 3. 验收标准
1. 全部遵守 Blender 5.3.0 API 规范、`1m = 1 tile`、底面中心原点 `minY ≈ 0.000`、`MAT_TEAM_COLOR` 规范与面数预算；
2. 完整运行并通过：
   * `pnpm assets:build`（0 报错）
   * `pnpm assets:validate`（全部模型 100% PASS）
   * `pnpm typecheck`（0 报错）
