# TASK-064: 金矿、石矿与中世纪农田写实历史风格彻底重构（告别微缩矿轨/科幻水晶/方盒刷子田）

## 玩家实机审片反馈（必须彻底根治！）
1. **`gold_mine` & `stone_mine` 显得怪异出戏**：
   - 旧金矿把一个“0.25m 高的小人国木矿洞+工业铁轨”塞进 1 米石堆里，顶上还长出科幻网游风的橘黄水晶尖刺；
   - 旧石矿在未开采的野生矿脉顶上凭空立着工业吊车塔，既不合历史逻辑又与 `0.75m` 村民严重比例失调！
2. **`farm` 农田显得像“巧克力硬方盘插满塑料刷毛”**：
   - 厚重深棕矩形硬木框压在草地上非常生硬；麦子排成死板的稀疏直立尖刺网格，缺少真实田野金黄麦浪的丰盈柔和质感。

## 目标
严格执行「Codex 内置文生图 2D 概念三视图先行 → Blender 5.3.0 精雕建模 → `pnpm assets:inspect` 双图自检」闭环，把 **金矿、石矿、农田** 3 件最高频核心经济资产重塑为对标 **《帝国时代 IV》×《庄园领主》** 的**自然写实历史风标杆**！

## 覆盖资产与硬性美术规格（3 件）

### 1. `gold_mine`（自然露头原生金矿脉 · `nature/gold_mine.glb`，≤ 2,400 tris）
- **先出新版概念图**：`packages/assets-gen/concepts/gold_mine_v2_concept.png`（16:9 四视角，明确标注 *NO minecart tracks, NO wooden tunnel door, NO sci-fi glowing crystal spikes*）；
- **写实历史造型**：
  - 贴地舒展的**低矮天然露头矿岩群**（占地 `1.1–1.25m`，高度克制在 **`0.55–0.72m`**，与 `0.75m` 村民并肩采矿比例极其自然！）；
  - 由 3 组自然斜裂、层叠错落的深灰/暖赭花岗母岩构成，岩石剖面与裂隙间镶嵌**大片丰厚、熠熠生辉的金属原生金脉与粗大块状自然金块**（金属质感强，太阳光下耀眼辨识，材质名含 `gold` 或 `ore` 以触发 Selective Bloom 柔和金芒！），底部散落自然碎矿石与小块金砾，无缝贴合地表；
- **必须保留分层采集子网格**：`Ore_Tier_1`（上层富金岩块）、`Ore_Tier_2`（中层矿岩）、`Ore_Tier_3`（底座母岩与散碎矿砾）。

### 2. `stone_mine`（自然层理采石岩脉 · `nature/stone_mine.glb`，≤ 2,400 tris）
- **先出新版概念图**：`packages/assets-gen/concepts/stone_mine_v2_concept.png`（16:9 四视角，*NO wooden crane derrick, NO industrial structures*）；
- **写实历史造型**：
  - 高度 **`0.55–0.75m`** 的**天然银灰/乳白石灰岩与花岗岩露头层理岩群**（冷白银灰色调与金矿暖金形成极高地图辨识对比！）；
  - 展现自然断裂的斜层理岩石块、清晰硬朗的开采节理切面、岩缝微苔与底部风化碎石屑，自然从泥土草坡中“长”出来；
- **必须保留分层采集子网格**：`Rock_Tier_1`、`Rock_Tier_2`、`Rock_Tier_3`。

### 3. `farm`（中世纪金浪麦田 · `buildings/farm.glb`，3×3 占位约 `2.82×2.82m`，≤ 7,500 tris，`expectsTeamColor: false`）
- **先出概念图**：`packages/assets-gen/concepts/farm_concept.png`（16:9 四视角，俯视 3/4 视角必须展现丰盈柔和的金色麦浪与自然融入草地的田埂！）；
- **彻底摒弃“深棕木方盘 + 稀疏塑料硬刺”**：
  - **柔和低矮的自然犁土田床**：超薄缓坡收边（高度仅 `0.02–0.05m`），柔和露出湿润暖褐色的平行犁沟与淡淡土缘，自然衔接周边草地，**不要厚重的四周封闭硬木框**（仅在四角/一侧点缀轻巧质朴的矮木桩与两三段低矮原木栅栏或小界石增加乡村层次）；
  - **丰盈柔和的连片金黄麦浪**：用密集错落、自然微弯低垂的**双面/曲面麦穗束带与交错麦浪簇**铺满 5–6 条清晰犁垄——底层透出些许嫩黄绿麦秆，中上层呈丰润饱满、随风微微一致斜倾的**温暖金黄与琥珀麦浪**，告别僵直竖立的稀疏褐刺；
  - **田头生活气息**：一角放 1–2 捆扎好的丰收金麦捆、小编织篮或木水桶，构图疏密得当。

## 文件边界（严格零重叠 — 与 Codex 1/2/3/4 零冲突！）
- **允许写**：
  - `packages/assets-gen/concepts/{gold_mine_v2,stone_mine_v2,farm}_concept.*`
  - `packages/assets-gen/blender/gen_m9b_mines_and_farm.py`（新建，`< 700` 行）
  - 覆盖导出：`packages/client/public/assets/models/nature/{gold_mine,stone_mine}.glb` 与 `packages/client/public/assets/models/buildings/farm.glb`
- **严禁写**：`asset-catalogue.ts`、`build-assets.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、其他 `.glb`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 验收命令（必须亲眼打开审片卡核对！）
```powershell
pnpm assets:inspect --id gold_mine
pnpm assets:inspect --id stone_mine
pnpm assets:inspect --id farm
pnpm assets:validate
```
