# TASK-059: M9B 地图自然资源与神圣遗迹 8 件概念先行精雕重制（Codex 5 首发任务）

## 目标
严格执行 `docs/ASSET_PIPELINE.md` 第 3 节新规——**「Codex 内置文生图 2D 概念三视图先行 → Blender 5.3.0 精雕重制 → `pnpm assets:inspect` 双图自检」**，把大地图上最决定自然风貌与视觉冲击力的 **8 件核心地图自然资产与圣迹** 全部重制为 *帝国时代 IV × 纪元 1800* 风格的手绘写实 PBR 标杆，同时**100% 保留 M8A 分层采集受损子网格结构**！

## 覆盖资产（8 件，均位于 `packages/client/public/assets/models/nature/`，面数上限 ≤ 2,400 tris，`expectsTeamColor: false`）
先用 Codex 内置文生图，以统一「风格化暖调写实手绘 PBR · 清晰立体剪影 · 底暗顶亮层次」风格（参考 `packages/assets-gen/concepts/villager_turnaround.jpg` / `sheep_turnaround.jpg` 画风），为以下 8 件地图资产各生成 16:9 概念参考/三视图存至 `packages/assets-gen/concepts/<id>_concept.png`，再照图精雕并覆盖导出 `.glb`：
1. **`oak_tree`（老橡树）**：苍劲盘根宽树干与自然分叉主枝 + 饱满错落、暖绿/金绿手绘云团状多层树冠；**必须拆分子网格** `Trunk` + `Canopy_1`..`Canopy_5`（支持伐木逐层落冠！）；
2. **`pine_tree`（风折高山松）**：直挺红棕鳞皮松干 + 层叠舒展下垂的冷翠松针枝冠，顶冠带高光绿意；**必须拆分子网格** `Trunk` + `Canopy_1`..`Canopy_5`；
3. **`palm_tree`（绿洲椰枣树）**：优雅微弯环纹树干 + 伞状舒展的羽状棕榈长叶与树冠下垂挂的金黄椰枣簇；**必须拆分子网格** `Trunk` + `Frond_1`..`Frond_5`；
4. **`berry_bush`（浆果花丛）**：自然蓬松深绿叶片灌木 + 4 簇醒目晶莹的红紫浆果与零星小白花；**必须拆分子网格** `Bush_Base` + `Berry_Cluster_1`..`Berry_Cluster_4`（支持采摘逐簇消失！）；
5. **`gold_mine`（璀璨金矿脉）**：层次分明的风化石英岩层 + 嵌出闪耀鎏金晶体/宽金脉带 + 矿口古老木矿支架与木轨枕；**必须拆分子网格** `Ore_Tier_1`（顶层富矿）`Ore_Tier_2`（中层矿脉）`Ore_Tier_3`（基岩底座），且金矿材质名包含 `gold` 或 `ore`（触发 Selective Bloom 日光金辉！）；
6. **`stone_mine`（层理花岗石矿）**：锐利阶梯状冷灰/白玉开采岩面 + 采石木吊架、铁楔与整齐码放的初凿石块；**必须拆分子网格** `Rock_Tier_1`..`Rock_Tier_3`；
7. **`sacred_site`（神圣遗址 · 1.6×1.6 地标焦点）**：宏伟古老的苔藓石柱祭坛环、中央悬浮/矗立的鎏金符文方尖碑与微弱暖金圣光符文（微 `emissive`），让玩家在地图上一眼锁定战略要地；
8. **`relic`（古老圣物匣 · 0.9×0.9）**：精雕石基座上安放的哥特式鎏金镶红宝石圣物匣（微 `emissive` 金芒），在地面清晰夺目！

## 文件边界（严格零重叠 — 与正在跑 M9A 的 Codex 1–4 零冲突！）
- **允许写**：
  - `packages/assets-gen/concepts/{oak_tree,pine_tree,palm_tree,berry_bush,gold_mine,stone_mine,sacred_site,relic}_concept.*`
  - `packages/assets-gen/blender/gen_m9_map_nature.py`（新建，≤ 750 行；如需拆分辅助模块可建 `m9_nature_helpers.py`）
  - 覆盖导出上述 8 个 `.glb` 至 `packages/client/public/assets/models/nature/`
- **严禁写**：`nature/sheep.glb`、`nature/deer.glb`、`units/**`、`buildings/**`、`props/**`、`textures/**`、`asset-catalogue.ts`、`build-assets.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 精雕与自检红线
- 统一底面中心 `(0, 0, 0)`、`export_yup=True`、`minY ≈ 0`、平滑法线/斜切棱面自然有机（告别生硬低面块），使用 `pbr_craft.py` 手绘质感；
- **必须**对核心资产执行 `pnpm assets:inspect --id <id>` 并**亲眼打开对比** `concepts/<id>_concept.*` vs `previews/inspect_<id>.png`，确认轮廓自然、色彩层次明快、分层子网格命名准确！

## 验收命令
```powershell
pnpm assets:inspect --id oak_tree
pnpm assets:inspect --id palm_tree
pnpm assets:inspect --id gold_mine
pnpm assets:inspect --id sacred_site
pnpm assets:validate
```
