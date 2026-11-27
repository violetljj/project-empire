# TASK-071: M9 森林、矿脉与民居轻量多形态变体包（降面数提性能 + 彻底终结复制粘贴感）

## 目标
响应玩家核心艺术洞察——**「树木与矿物的单模精度不需要堆到 2400 面，真正影响沉浸感的是缺少多种不同形状的变体！」**
本工单在**把单棵树面数从 ~2,350 面精简至 ~1,100–1,450 面（林区渲染直接提速近 2 倍！）**的同时，为最高频成群出现的 **森林、金矿、石矿与西欧民居** 打造 **10 件形态剪影截然不同的专属变体 `.glb`**，与 `TASK-070` 的多变体加载器完美咬合，彻底消灭森林/矿区/居民区的复制粘贴感！

## 覆盖新增变体资产（10 件全新 `.glb`，严禁覆盖原主模型！）
先用 Codex 内置文生图生成一张「森林与矿脉多形态变体概念对照板」存至 `packages/assets-gen/concepts/nature_variants_concept.png`，再在 Blender 5.3.0 + `pbr_craft.py` 中用**精悍清爽的多边形预算（1,050–1,450 tris/件）**精雕并导出以下 10 件变体：

### A. 森林树种变体（5 件，导出至 `packages/client/public/assets/models/nature/`，均保留 `Trunk` + `Canopy_1..5` / `Frond_1..5` 分层砍伐子网格！）
1. `oak_tree_v2.glb`（**高挑华盖橡树**，≤ 1,450 tris）：树干更高更修长、树冠偏上舒展成优雅双层伞盖；
2. `oak_tree_v3.glb`（**沧桑歪脖老橡树**，≤ 1,450 tris）：明显斜倚苍劲古干、不对称大侧枝与丰茂低垂叶团；
3. `pine_tree_v2.glb`（**风折高山苍松**，≤ 1,400 tris）：微弯树干、错落不对称的风吹针叶枝层；
4. `pine_tree_v3.glb`（**双干林间小松簇**，≤ 1,400 tris）：一高一矮相依的双干松树幼林簇；
5. `palm_tree_v2.glb`（**双株绿洲椰枣丛**，≤ 1,400 tris）：一大一小反向优雅弯曲的双干棕榈簇；

### B. 矿脉自然形态变体（4 件，导出至 `packages/client/public/assets/models/nature/`，均严禁铁轨/水晶/吊车，保留 `Ore_Tier_1..3` / `Rock_Tier_1..3`！）
6. `gold_mine_v2.glb`（**宽平卧伏露头金矿床**，≤ 1,600 tris，高 `0.48–0.58m`）：更宽阔低矮的扁平花岗岩盘，表面斜穿多条闪亮粗金矿脉（材质名含 `gold`/`ore`）；
7. `gold_mine_v3.glb`（**双岩夹缝富金矿堆**，≤ 1,600 tris，高 `0.62–0.74m`）：一大一小两块斜倚岩块夹出丰厚天然金块露头与脚下金砾；
8. `stone_mine_v2.glb`（**低矮层叠大理石板岩群**，≤ 1,600 tris，高 `0.48–0.60m`）：宽缓错落的银白大理石阶梯板岩与碎石滩；
9. `stone_mine_v3.glb`（**尖削断层花岗岩峰**，≤ 1,600 tris，高 `0.68–0.80m`）：不对称斜插的锐利冷灰花岗岩双岩峰；

### C. 轻量化农田多形态 + 居民区民居变体（3 件，导出至 `packages/client/public/assets/models/buildings/`）
10. `farm.glb`（**轻量化丰盈麦浪主版 · 压降至 ≤ 2,000 tris！**）：完整保留刚做出的自然羽化土缘、轻巧乡村角桩、角头金麦捆与丰盈柔和金黄麦浪美学，用高效重叠微弧麦浪条带把面数从 `6,472` 大幅压降至 **`≤ 2,000 tris`**（60 块农田直降 27 万三角面，大后期丝滑如飞！）；
11. `farm_v2.glb`（**轻量化青金大麦/燕麦拼布变体 · ≤ 2,000 tris**，`expectsTeamColor: false`）：不同犁沟节奏、略带嫩绿×暖琥珀色差的丰收麦田 + 对角木桶/扁筐点缀，彻底消除农田复制感；
12. `house_west_europe_dark_v2.glb`（**L 型带柴棚乡村小屋**，2×2，≤ 4,800 tris，带 `MAT_TEAM_COLOR`）：与主版长方形茅屋截然不同的 L 型拐角屋顶 + 侧边柴垛小院，让村落瞬间鲜活错落！

## 文件边界（严格零重叠！）
- **允许写**：
  - `packages/assets-gen/concepts/nature_variants_concept.*`
  - `packages/assets-gen/blender/gen_m9_silhouette_variants.py`（新建，`< 750` 行）
  - 导出上述 11 个全新的 `*_v2.glb` / `*_v3.glb` + 轻量化优化 `buildings/farm.glb`（**不覆盖其他任何原版主 `.glb`！**）
- **严禁写**：`asset-catalogue.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、除 `farm.glb` 外的任何原版主 `.glb`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 验收要求
- 自检脚本确认全部 12 个 `.glb` 非空、`minY ≈ 0`、底面中心 `(0,0,0)`、`export_yup=True`、三角面数严格低于上述精简上限（尤其 **`farm.glb` & `farm_v2.glb` ≤ 2,000 tris**、**树木 ≤ 1,450 tris**、**矿脉 ≤ 1,600 tris**），且全部树木/矿脉分层子网格命名（`Canopy_1..5` / `Frond_1..5` / `Ore_Tier_1..3` / `Rock_Tier_1..3`）100% 准确！
- 跑 `pnpm assets:inspect --id farm` 亲眼确认压面后的麦田依然丰盈自然、零“硬方盘塑料刺”感！
