# TASK-056: M9 概念驱动核心主力兵种与骑兵精雕重制 B（6 大主力常备兵种）

## 目标
严格执行 `docs/ASSET_PIPELINE.md` 第 3 节新规——**「Codex 内置文生图 2D 概念三视图先行 → Blender 5.3.0 雕塑级重制 → `pnpm assets:inspect` 双图自检」**，将战场上最常成群出动的 **6 大主力步兵与骑兵** 全面重制为 1:6 英雄写实比例、盔甲切面与战马肌肉流线极具质感的旗舰 PBR 资产！

## 覆盖资产（6 件）
先用 Codex 内置文生图，以 [packages/assets-gen/concepts/villager_turnaround.jpg](../../../packages/assets-gen/concepts/villager_turnaround.jpg) 为统一画风锚点，为以下 6 个兵种各生成一张 16:9 四视角概念三视图保存至 `packages/assets-gen/concepts/<id>_concept.png`，再照图精雕并覆盖导出 `.glb`（均含 `idle, walk, attack, death` 动画 + `MAT_TEAM_COLOR`）：
1. `militia`（民兵/长剑士，≤ 3,000 tris）：锁子甲+纹章战袍、圆顶钢盔、鸢盾与阔剑；
2. `spearman`（长枪兵，≤ 3,000 tris）：宽檐铁盔（Kettle Hat）、厚棉甲护肩、长杆白蜡木枪与轻盾；
3. `skirmisher`（掷矛手，≤ 3,000 tris）：轻便皮甲披风、圆盾背面插备矛、蓄力投掷姿态；
4. `scout_cavalry`（斥候轻骑，≤ 5,800 tris）：矫健枣红战马（修长马颈、 sculpted 肌肉躯干与飘逸马尾，告别僵硬木马！）、轻甲骑手与阵营色披风；
5. `knight`（重装骑士，≤ 5,800 tris）：高头披甲战马（彩纹阵营色马衣 + 钢制马面甲）、全套板甲骑士、羽饰头盔、纹章盾与骑兵剑/枪；
6. `cavalry_archer`（弓骑兵，≤ 5,800 tris）：灵动草原骏马、轻装鳞甲弓骑手、反曲角弓与饱满箭囊。

## 文件边界（严格零重叠）
- **允许写**：
  - `packages/assets-gen/concepts/{militia,spearman,skirmisher,scout_cavalry,knight,cavalry_archer}_concept.*`
  - `packages/assets-gen/blender/gen_m9_core_military.py`（新建，如需辅助模块可建 `m9_cavalry_helpers.py`，单文件 `< 750` 行）
  - 覆盖导出上述 6 个 `.glb` 至 `packages/client/public/assets/models/units/`
- **严禁写**：`asset-catalogue.ts`、`build-assets.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、Codex 1/3 的任何 `.glb`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 精雕工艺与视觉自检闭环
1. 告别大头积木人：全部士兵统一 **1:5.5–1:6 英雄写实比例**，平滑有机体 + 锐利金属铠甲边缘 + 底暗顶亮明暗渐变；
2. 战马重构：建立真正自然优雅的战马躯干、弓形颈部、雕刻马首与四肢关节比例，奔跑与待机姿态舒展有生命力；
3. 导出后必须跑 `pnpm assets:inspect --id <id>` 并**亲眼打开对比**概念图 vs 审片卡，修正任何穿插、僵硬或比例失衡，直至 6 件全部过检！

## 验收命令
```powershell
pnpm assets:inspect --id militia
pnpm assets:inspect --id spearman
pnpm assets:inspect --id knight
pnpm assets:inspect --id scout_cavalry
pnpm assets:validate
```
