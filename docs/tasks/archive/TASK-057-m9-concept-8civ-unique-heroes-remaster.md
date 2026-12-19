# TASK-057: M9 概念驱动 8 大文明王牌专属英雄兵种精雕重制 C（8 件文明招牌兵）

## 目标
严格执行 `docs/ASSET_PIPELINE.md` 第 3 节新规——**「Codex 内置文生图 2D 概念三视图先行 → Blender 5.3.0 旗舰英雄雕塑重制 → `pnpm assets:inspect` 双图自检」**，将 **8 大文明最具代表性的城堡专属王牌兵种** 雕琢到“在战场上一眼就能惊叹其文明魅力”的 3A 级英雄品质！

## 覆盖资产（8 件文明招牌专属兵）
先用 Codex 内置文生图，以 [packages/assets-gen/concepts/villager_turnaround.jpg](../../../packages/assets-gen/concepts/villager_turnaround.jpg) 为统一画风与 1:6 英雄写实比例锚点，为以下 8 件文明王牌各生成 16:9 四视角概念三视图存至 `packages/assets-gen/concepts/<id>_concept.png`，再照图精雕并覆盖导出 `.glb`（均含 `idle, walk, attack, death` 动画 + 高辨识 `MAT_TEAM_COLOR`）：
1. `templar_paladin`（圣盾王国 · 圣殿圣骑士，骑乘 ≤ 5,800 tris）：鎏金十字重板甲、宽大飘扬圣殿披风与绣纹马衣、翼饰巨盔与重型长枪/大剑；
2. `steppe_mangudai`（苍穹汗国 · 蒙古突骑，骑乘 ≤ 5,800 tris）：披甲草原名驹、缨穗尖顶铁盔、札甲战袍与金色反曲强弓；
3. `repeater_crossbowman`（玄曜皇朝 · 神机连弩手，步兵 ≤ 3,000 tris）：大明/唐风山文甲、朱漆护肩与斗笠/凤翅盔、精雕木铜连发诸葛弩匣；
4. `imperial_camel`（新月商邦 · 帝国重装骆驼骑兵，骑乘 ≤ 5,800 tris）：披挂鎏金锁甲与织锦流苏鞍毯的高大沙漠战驼、头巾铁盔重甲弯刀骑士；
5. `frost_berserker`（霜狼公国 · 维京狂战士，步兵 ≤ 3,000 tris）：厚重狼皮毛领披肩、双持符文大斧、粗犷铁环护腕与编辫胡须战盔；
6. `cataphract`（紫宸拜占庭 · 铁甲圣骑，骑乘 ≤ 5,800 tris）：人马全覆鎏金青铜鳞甲、拜占庭紫金羽饰面甲与超长骑枪；
7. `jaguar_warrior`（曦阳神国 · 美洲豹武士，步兵 ≤ 3,000 tris）：极具冲击力的雕塑感美洲豹头罩战盔、彩羽盾牌、镶嵌黑曜石锯齿战棍（Macuahuitl）与豹纹战裙；
8. `hand_cannoneer_guard`（赤铁工坊邦 · 皇家铁甲火枪卫队，步兵 ≤ 3,000 tris）：精致重板半甲、羽饰宽檐铁帽、蒸汽铜箍长管重火铳与斜挎弹药匣。

## 文件边界（严格零重叠）
- **允许写**：
  - `packages/assets-gen/concepts/{templar_paladin,steppe_mangudai,repeater_crossbowman,imperial_camel,frost_berserker,cataphract,jaguar_warrior,hand_cannoneer_guard}_concept.*`
  - `packages/assets-gen/blender/gen_m9_civ_heroes.py`（新建，如需拆分辅助模块可建 `m9_hero_helpers.py`，单文件 `< 750` 行）
  - 覆盖导出上述 8 个 `.glb` 至 `packages/client/public/assets/models/units/`
- **严禁写**：`asset-catalogue.ts`、`build-assets.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、Codex 1/2 的任何 `.glb`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 验收命令
```powershell
pnpm assets:inspect --id templar_paladin
pnpm assets:inspect --id repeater_crossbowman
pnpm assets:inspect --id jaguar_warrior
pnpm assets:inspect --id cataphract
pnpm assets:validate
```
