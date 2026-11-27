# TASK-067: M9D-1 全 8 文明城镇中心与 6 大异域民居 16 栋「2D 概念先行 → Blender 5.3.0 精雕重制」

## 目标
严格执行 `docs/ASSET_PIPELINE.md` 第 3 节新规——**「Codex 内置文生图 2D 概念三视图先行 → Blender 5.3.0 精雕重制 → `pnpm assets:inspect` 双图自检」**，将全游戏最具文明文化辨识度的 **西欧 4 时代城镇中心（4）+ 6 大非西欧文明城镇中心（6）+ 6 大非西欧文明民居（6）= 16 栋核心主城/民居** 全部补全 2D 概念图并精雕重制，让玩家一进战场就能一眼感受到 7 大迥异建筑文化美学与 4 时代阶梯式宏伟蜕变！

## 覆盖资产（16 栋，均导出至 `packages/client/public/assets/models/buildings/`）
先用 Codex 内置文生图生成高文化辨识度 2D 概念参考图存至 `packages/assets-gen/concepts/`，再照图精雕并覆盖导出 `.glb`（底面中心 `(0,0,0)`、`export_yup=True`、`minY=0`、全部带高辨识 `MAT_TEAM_COLOR`）：
### A. 西欧城镇中心 4 时代阶梯演进（4 栋，4×4，≤ 15,000 tris — **4 个时代必须有肉眼震撼的阶梯式华丽升级！**）
1. `town_center_west_europe_dark`（黑暗时代：质朴茅顶原木议事长厅、木篱庭院与石水井）
2. `town_center_west_europe_feudal`（封建时代：石基半木红瓦公馆、石砌门廊与木钟塔）
3. `town_center_west_europe_castle`（城堡时代：雄伟石砌双塔市政厅、板岩陡顶、拱廊庭院与彩旗）
4. `town_center_west_europe_imperial`（帝王时代：金碧辉煌的皇家大理石×鎏金圆顶议政宫、雕花廊柱与暖光花窗微 `emissive`）
### B. 6 大异域文明主城（6 栋，4×4，≤ 15,000 tris）
5. `town_center_steppe_nomad_dark`（苍穹汗国 · 宏伟白毡鎏金大汗金帐、苏鲁锭狼尾旗与木轮车架）
6. `town_center_east_asia_dark`（玄曜皇朝 · 朱漆飞檐重檐殿堂、青琉璃瓦、石阶照壁与暖光红灯笼微 `emissive`）
7. `town_center_desert_oasis_dark`（新月商邦 · 砂岩马蹄拱廊宫苑、绿松石/鎏金穹顶、中庭喷泉与椰枣荫）
8. `town_center_nordic_viking_dark`（霜狼公国 · 威武高耸木瓦龙头长厅、屋脊木雕龙头、圆盾墙与温暖火盆微 `emissive`）
9. `town_center_byzantine_med_dark`（紫宸拜占庭 · 红砖石带间砌拱廊皇宫、经典拜占庭大圆穹顶与紫金纹饰柱廊）
10. `town_center_meso_sun_dark`（曦阳神国 · 阶梯石基太阳祭坛神殿、羽蛇石雕栏与灼热金阳圣火盆微 `emissive`）
### C. 6 大异域文明民居（6 栋，2×2，≤ 8,000 tris — 与对应主城文化严丝合缝！）
11. `house_steppe_nomad_dark`（苍穹 · 彩纹游牧蒙古包白毡家帐）
12. `house_east_asia_dark`（玄曜 · 青瓦飞檐江南/唐宋四合小院民居）
13. `house_desert_oasis_dark`（新月 · 砂岩平顶穹顶庭院与花格窗民居）
14. `house_nordic_viking_dark`（霜狼 · 绿草厚木瓦北欧长屋民居）
15. `house_byzantine_med_dark`（紫宸 · 红陶瓦地中海石拱阳台民居）
16. `house_meso_sun_dark`（曦阳 · 彩绘石基茅顶中美洲高台民居）

## 文件边界（严格零重叠 — 与 Codex 1/2/4/5 零冲突！）
- **允许写**：
  - `packages/assets-gen/concepts/` 下对应上述 16 栋主城/民居的概念图
  - `packages/assets-gen/blender/gen_m9d_civ_towns.py`（新建，`< 750` 行；如需可拆 `m9d_civ_helpers.py`）
  - 覆盖导出上述 16 个 `.glb` 至 `packages/client/public/assets/models/buildings/`
- **严禁写**：`farm.glb`、Codex 1/2 负责的建筑 `.glb`、M8B 8 座文明专属建筑 `.glb`、`nature/**`、`units/**`、`props/**`、`textures/**`、`asset-catalogue.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 验收命令
```powershell
pnpm assets:inspect --id town_center_west_europe_imperial
pnpm assets:inspect --id town_center_east_asia_dark
pnpm assets:inspect --id town_center_byzantine_med_dark
pnpm assets:inspect --id town_center_meso_sun_dark
pnpm assets:validate
```
