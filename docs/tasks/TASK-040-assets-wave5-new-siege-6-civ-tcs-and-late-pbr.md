# TASK-040: 3D 资产 Wave 5 — 2 大全新火药/反攻城高模 + 6 大非西欧文明主城 + 攻城器/僧侣/大学 PBR 升维

- **负责线程**：Codex 2（Blender 5.3.0 首席 3D 技术美术）
- **使命**：Wave 1–4 已交付 38 件惊艳全场的次世代 PBR 资产！本轮 **Wave 5 精准 12 件精雕** 将彻底实现：
  1. 补齐 M7 两大全新重型器械 **`springald`（重型扭力弩炮）** 与 **`bombard_cannon`（重型加农炮）**；
  2. 将其余 **6 大非西欧文明城镇中心** 全部升级到 `pbr_craft.py` 次世代水准，让玩家切换任意文明开局即震撼；
  3. 升级中后期最高频的 **`battering_ram`、`mangonel`、`monk`、`university_west_europe_castle`**，使全库次世代 PBR 资产突破 **50 件**！
- **严格文件边界（零重叠）**：
  - 允许修改/新增：`packages/assets-gen/**`, `packages/client/public/assets/**`
  - **严禁修改**：`packages/contracts/**`, `packages/data/**`, `packages/sim/**`, `packages/client/src/**`

---

## 1. Wave 5 精准 12 件精雕清单（严格用 `--only` 增量构建）

| # | 资产 ID | 类别 / 动画 | 精雕升级重点 |
| :-: | :--- | :---: | :--- |
| 1 | `springald` | `cavalry_siege` (`idle/walk/attack/death`, `MAT_TEAM_COLOR`) | **M7 全新反攻城高模！** 四轮重木绞盘底盘 + 两侧粗绳扭力束与金属加固双弩臂 + 蓄势待发的粗铁巨箭 + 阵营旗饰（约 2,600–3,800 面） |
| 2 | `bombard_cannon` | `cavalry_siege` (`idle/walk/attack/death`, `MAT_TEAM_COLOR`) | **M7 全新火药重炮！** 雕纹古铜/黑铁加农巨炮筒 + 宽厚双铁箍木轮炮架 + 炮尾铁球弹药箱与火绳支架 + 阵营彩旗（约 3,000–4,200 面） |
| 3 | `town_center_steppe_nomad_dark` | `building_landmark` (`[4,4]`) | **苍穹汗国主城**：恢弘大汗金顶毡包穹庐 + 彩绘毛毡围壁与牛角图腾旗杆 + 木围栏、篝火暖光与马鞍补给堆（约 7,500–10,000 面） |
| 4 | `town_center_east_asia_dark` | `building_landmark` (`[4,4]`) | **玄曜皇朝主城**：朱红圆柱台基 + 优雅起翘重檐歇山飞角屋顶 + 暖光红灯笼、影壁石阶与阵营龙纹旗（约 8,000–11,000 面） |
| 5 | `town_center_desert_oasis_dark` | `building_landmark` (`[4,4]`) | **新月商邦主城**：暖砂石拱券宫院 + 釉蓝鎏金葱形穹顶 + 宣礼小塔、丝绸遮阳篷与庭院水池暖光灯（约 8,000–11,000 面） |
| 6 | `town_center_nordic_viking_dark` | `building_landmark` (`[4,4]`) | **霜狼公国主城**：高耸人字木瓦维京长屋大厅 + 屋脊交错雕龙头 + 挂满圆盾的木廊、石砌火塘暖光与维京战旗（约 7,500–10,500 面） |
| 7 | `town_center_byzantine_med_dark` | `building_landmark` (`[4,4]`) | **紫宸拜占庭主城**：红砖白石交替拱廊会堂 + 宏伟半圆大穹顶与侧廊 + 暖光拱窗、大理石柱阶与紫金仪仗旗（约 8,000–11,000 面） |
| 8 | `town_center_meso_sun_dark` | `building_landmark` (`[4,4]`) | **曦阳神国主城**：三层阶梯雕石太阳金字塔基座 + 顶层太阳神殿双石柱与**暖金圣火盆** + 羽饰图腾旗（约 7,500–10,500 面） |
| 9 | `battering_ram` | `cavalry_siege` (`idle/walk/attack/death`) | 厚重人字覆铁木顶蓬 + 铁链悬吊公羊头撞木 + 四巨轮与两侧透气窗缝（约 2,800–4,000 面） |
| 10 | `mangonel` | `cavalry_siege` (`idle/walk/attack/death/pack/unpack/fire`) | 重木铆钉车架 + 粗绳绞盘与高翘抛石勺臂（盛着石弹）+ 护木盾板与 `MAT_TEAM_COLOR` 旗（约 2,800–4,200 面） |
| 11 | `monk` | `infantry` (`idle/walk/attack/death`) | 立体褶皱教袍与披肩 + 兜帽慈祥面容 + 高举**暖金自发光圣徽权杖**与手捧金边圣典（约 1,800–2,500 面） |
| 12 | `university_west_europe_castle` | `building_standard` (`[3,3]`) | 典雅石砌学府：拱窗藏书楼 + 铜绿观测穹顶与浑天仪尖顶 + 暖光书房窗与庭院日晷（约 5,500–7,200 面） |

> 记得在 `packages/assets-gen/src/asset-catalogue.ts` 中注册新增的 `springald` 和 `bombard_cannon`，同步刷新全部 12 件的 128×128 图标与 `manifest.json`！确保 `minY ≈ 0.000`、`footprintTiles` 严守合同、`MAT_TEAM_COLOR` 与动画轨 100% 合规！

## 2. Non-Goals（严格禁止过度工程）

- **严禁**重导 Wave 1–4 或其余未列出的旧模型！仅 `--only` 增量构建这 12 件。
- **严禁**修改 `packages/data/**`（`springald` 和 `bombard_cannon` 已由 Antigravity 写入 `siege-and-support.ts` 与 `mil-buildings.ts`）。
- **严禁**新建任何临时目录或自行 `git commit`；仅输出 5 张核心审片卡（`springald`, `bombard_cannon`, `town_center_east_asia_dark`, `town_center_steppe_nomad_dark`, `battering_ram`）。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm assets:build --only springald,bombard_cannon,town_center_steppe_nomad_dark,town_center_east_asia_dark,town_center_desert_oasis_dark,town_center_nordic_viking_dark,town_center_byzantine_med_dark,town_center_meso_sun_dark,battering_ram,mangonel,monk,university_west_europe_castle --skip-previews
pnpm assets:inspect --id springald
pnpm assets:inspect --id bombard_cannon
pnpm assets:inspect --id town_center_east_asia_dark
pnpm assets:inspect --id town_center_steppe_nomad_dark
pnpm assets:inspect --id battering_ram
pnpm assets:validate
pnpm data:lint --strict
```
