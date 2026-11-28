# TASK-173：M18 跨时代建筑视觉演化补完 — 10 座全新城堡/帝王时代主力建筑（三视图先行 · 真 PBR + WebP）

> **负责线**：Codex 1（接续 `TASK-168` 之后执行）  
> **所属里程碑**：M18（繁荣帝国数值重塑 · 跨时代建筑演化 · 全库真 PBR/WebP 翻新）  
> **核心目标**：解决当前“升到城堡/帝王时代，全城除了主城外大部分民居/兵营/靶场/马厩/铁匠铺/市场/磨坊/箭塔仍停留在黑暗/封建木屋”的视觉割裂痛点，一口气补齐 **10 座跨时代高阶建筑模型**，让玩家每次晋升时代都能肉眼看到整座城邦华丽蜕变！

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改 / 新增以下文件，**严禁触碰边界外任何文件**（特别是 `tools/mp-server/`、`packages/data/`、`packages/client/src/`、以及 `TASK-174/175/176` 的旧生成器脚本）：

- **新增**：
  - `packages/assets-gen/concepts/m18_age_evolution/`（先由内置文生图产出标准建筑制作三视图/正侧+等轴 3/4 视图）
  - `packages/assets-gen/blender/gen_m18_age_evolution.py`（如超 700 行请合理拆分共用建筑构件子模块，**严禁单文件超过 800 行**！）
- **修改**：
  - `packages/assets-gen/src/asset-catalogue.ts`（仅本工单负责新增这 10 个模型 ID 注册到目录！）
- **产物（通过 `pnpm assets:build --only ... --skip-previews` 安全合并写入）**：
  - `packages/client/public/assets/models/buildings/<10 个新 GLB>`
  - `packages/client/public/assets/icons/<对应图标>`
  - `packages/client/public/assets/manifest.json`（经 `withAssetLock` 安全合并）

---

## 2. 必须完成的 10 座全新跨时代演进建筑清单

全部采用 **`pbr_craft.py` 22 套 1024px 真写实 PBR 材质球 + 腔体 AO + WebP 贴图压缩**，确保 `evolution-model.ts` 自动按时代无感热切换生效！

| 模型 ID | `logicalKey` | `archStyle` | `age` | 占地 | 造型演进方向启发（请充分发挥建筑美学想象力！） |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `house_west_europe_imperial` | `house` | `west_europe` | `imperial` | `2×2` | 帝王都城多层石砌联排府邸：雕花石拱门、彩釉/石板坡顶、阁楼老虎窗、熟铁阳栏与暖金窗格 |
| `barracks_west_europe_imperial` | `barracks` | `west_europe` | `imperial` | `3×3` | 皇家禁卫营堡：厚重城堡石垛、拱廊演武庭院、双联纹章旗杆、武装兵器架与厚铁大门 |
| `archery_range_west_europe_castle` | `archery_range` | `west_europe` | `castle` | `3×3` | 城堡时代弓弩靶场：石木射廊、顶棚箭楼、多列标靶与弩机检修台 |
| `archery_range_west_europe_imperial` | `archery_range` | `west_europe` | `imperial` | `3×3` | 帝王皇家射艺院：石砌穹拱射击回廊、火铳/重弩双靶墙、鎏金徽饰屋脊 |
| `stable_west_europe_castle` | `stable` | `west_europe` | `castle` | `3×3` | 城堡骑士马厩：石砌马厩主厅、拱形马栏、鞍具纹章挂架与干草阁楼 |
| `stable_west_europe_imperial` | `stable` | `west_europe` | `imperial` | `3×3` | 皇家御马监：气派石柱回廊、蓝灰石板高顶、雕花铁门与骑士锦旗 |
| `blacksmith_west_europe_imperial` | `blacksmith` | `west_europe` | `imperial` | `3×3` | 帝国皇家军械锻坊：高耸砖石双烟囱、炽热鼓风高炉、锻铁顶棚与成排精钢甲胄架 |
| `market_west_europe_imperial` | `market` | `west_europe` | `imperial` | `3×3` | 帝王大商行/交易所：石砌商业拱廊、高挑钟楼脊顶、锦缎帐篷摊位与满载货箱 |
| `mill_castle` | `mill` | `generic` | `castle` | `2×2` | 城堡石塔大风车磨坊：八角石砌风车塔身、高大布帆风翼、仓储石库与粮袋 |
| `watch_tower_imperial` | `watch_tower` | `generic` | `imperial` | `1×1` | 帝王重装要塞箭塔：厚壁切石方塔、外挑堞口枪眼、尖顶石板盔屋与皇家阵营战旗 |

---

## 3. 美术与技术硬合同（必须遵守）

1. **三视图先行 → 精雕建模 → 双图自检闭环**：
   - 先用内置文生图为各建筑产出纯色干净底标准三视图/等轴 3/4 视图存至 `concepts/m18_age_evolution/`；
2. **严格按 M15 放宽后的高精面数标准交付（严禁敷衍做回 5k 低模！）**：
   - `building_standard`（2×2 / 3×3 民居/兵营/靶场/马厩/铁匠铺/市场/磨坊/帝王箭塔）：目标 **`16,000 – 36,000` 三角面**（硬上限 `45,000`），几何细节必须撑得起近景审片（砖石砌缝起伏、瓦片屋脊、雕花拱窗、木梁斜撑、门廊与道具细节）；
   - 接入 `pbr_craft.py` 22 套 1024px 真写实 PBR 材质球 + 法线/粗糙度微反差 + 腔体 AO + WebP 内嵌压缩，常规单栋体积控制在 `≤ 5–6 MB`；
   - 必须包含 `MAT_TEAM_COLOR` 独立阵营材质槽（旗帜/盾牌/饰带）、底面几何中心归零 `(0,0,0)`、`+Y` 朝上。
3. **审片自检**：逐一执行 `pnpm assets:inspect --id <id>` 并与 2D 三视图对照，确保屋顶/砖石/木构比例挺拔、无浮空/无塑料感。

---

## 4. 验收命令与汇报要求

```powershell
pnpm assets:build --only house_west_europe_imperial,barracks_west_europe_imperial,archery_range_west_europe_castle,archery_range_west_europe_imperial,stable_west_europe_castle,stable_west_europe_imperial,blacksmith_west_europe_imperial,market_west_europe_imperial,mill_castle,watch_tower_imperial --skip-previews
pnpm assets:validate --quiet
pnpm data:lint --strict
pnpm squad:status
```
完成后汇报新增 10 座建筑的面数、体积、审片自检结果及命令输出（确保大文件告警 0）。
