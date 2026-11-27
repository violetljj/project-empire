# TASK-065: M9C-1 经济、商贸与科技建筑 12 栋「2D 概念三视图先行 → Blender 5.3.0 精雕重制」

## 目标
推进 M9 全库 101 模型概念先行大一统！严格执行 `docs/ASSET_PIPELINE.md` 第 3 节新规——**「Codex 内置文生图 2D 概念三视图先行 → Blender 5.3.0 精雕重制 → `pnpm assets:inspect` 双图自检」**，将全部 **12 栋通用经济、商贸与科技建筑** 全部补全 2D 概念图并重制至统一 *帝国时代 IV × 纪元 1800* 手绘写实 PBR 标杆水准！

## 覆盖资产（12 栋，均导出至 `packages/client/public/assets/models/buildings/`）
先用 Codex 内置文生图生成统一暖调手绘写实风格 16:9 概念参考/三视图存至 `packages/assets-gen/concepts/<id>_concept.png`（可同类 2 栋拼一张清晰对照板或每栋单独出图，务必覆盖全部 12 栋！），再照图在 Blender 5.3.0 + `pbr_craft.py` 精雕并覆盖导出 `.glb`（底面中心 `(0,0,0)`、`export_yup=True`、`minY=0`、内收边距约 `0.08m` 防相邻穿模、除 `neutral_market` 外全部带醒目 `MAT_TEAM_COLOR`）：
1. `house_west_europe_dark`（2×2，≤ 8,000 tris）：黑暗时代中世纪茅顶半木民居、柴堆与石烟囱；
2. `house_west_europe_feudal`（2×2，≤ 8,000 tris）：封建时代二层悬挑红陶瓦顶木骨泥墙民居、暖光铅窗（微 `emissive`）；
3. `lumber_camp_dark`（2×2，≤ 8,000 tris）：原木锯架、整齐码放的圆木堆、木屑与工棚；
4. `mining_camp_dark`（2×2，≤ 8,000 tris）：露天矿石筛选台、木滑轮绞架、矿镐与碎石木箱；
5. `mill_dark`（2×2，≤ 8,000 tris，**必须保留 `idle` 风车叶片匀速旋转动画！**）：厚重石基木构风车磨坊、帆布风叶、门前麦袋与石磨盘；
6. `granary`（2×2，≤ 8,000 tris）：架空防潮石墩皇家圆木粮仓、麦捆檐棚与阵营色旗幡；
7. `market_west_europe_feudal`（3×3，≤ 8,000 tris）：热闹中世纪集市广场、彩色布棚、香料货车、天平秤摊与酒桶；
8. `neutral_market`（2×2，≤ 15,000 tris，`expectsTeamColor: false`）：古老丝路中立商驿、暖光拱廊、驼队系桩与旗帜货栈；
9. `blacksmith_west_europe_feudal`（3×3，≤ 8,000 tris）：石砌锻炉烟囱、炽热炭火（微 `emissive`）、铁砧水淬桶与兵器陈列架；
10. `guild_hall`（3×3，≤ 8,000 tris）：精致半木商会大厅、拱券门廊、鎏金天平徽记与暖光玻璃窗；
11. `university_west_europe_castle`（3×3，≤ 8,000 tris）：哥特学术拱廊书院、屋顶小型观星穹顶、钟楼与石阶；
12. `monastery_west_europe_castle`（3×3，≤ 8,000 tris）：庄严石砌修道院尖塔、彩色玫瑰窗（暖光微 `emissive`）、钟亭与圣坛十字。

## 文件边界（严格零重叠 — 与 Codex 2/3/4/5 零冲突！）
- **允许写**：
  - `packages/assets-gen/concepts/{house_west_europe_dark,house_west_europe_feudal,lumber_camp_dark,mining_camp_dark,mill_dark,granary,market_west_europe_feudal,neutral_market,blacksmith_west_europe_feudal,guild_hall,university_west_europe_castle,monastery_west_europe_castle}_concept.*`（或成组概念图）
  - `packages/assets-gen/blender/gen_m9c_eco_tech_buildings.py`（新建，`< 750` 行；如需可拆 `m9c_eco_helpers.py`）
  - 覆盖导出上述 12 个 `.glb` 至 `packages/client/public/assets/models/buildings/`
- **严禁写**：`farm.glb`、`nature/**`、`units/**`、`props/**`、`textures/**`、Codex 2/3 负责的建筑 `.glb`、`asset-catalogue.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 验收命令
```powershell
pnpm assets:inspect --id mill_dark
pnpm assets:inspect --id blacksmith_west_europe_feudal
pnpm assets:inspect --id monastery_west_europe_castle
pnpm assets:inspect --id market_west_europe_feudal
pnpm assets:validate
```
