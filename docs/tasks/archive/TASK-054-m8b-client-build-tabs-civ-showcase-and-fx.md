# TASK-054: M8B 前端全链路闭环（4 分类建造栏 · 文明专属档案/科技树 · 爆破火枪视听特效 · 自动影响圈）

## 目标
为 M8B 新增的 **4 大通用建筑、6 类新兵种、8 大文明专属特色建筑与 7 项新科技** 打通完整、直观、高质感的前端交互、信息展示与视听特效闭环！

## 文件边界（严格零重叠）
- **允许写**：
  - `packages/client/index.html`
  - `packages/client/src/app/{command-panel,game-state}.ts`
  - `packages/client/src/ui/{skirmish-lobby,tech-tree-modal,campaign-heraldry,hud-dock.css,svg-icons}.ts`（以及必要样式微调）
  - `packages/client/src/render/{atmosphere-fx,vfx-system,world-renderer}.ts`
  - `packages/client/src/audio/sound-engine.ts`（或既有音效模块）
- **严禁写**：`packages/contracts/**`、`packages/data/**`、`packages/sim/**`、`packages/assets-gen/**`。
- **严禁自行 `git commit`**。

## 核心需求

### 1. 建造面板 4 分类重构 + 专属建筑高亮 + 战地步兵筑城 (`index.html`, `command-panel.ts`, `game-state.ts`, `hud-dock.css`)
- 将村民建造栏从 2 页签升级为 **4 个清晰紧凑页签**（快捷键 `B` 顺次循环切换，1024×768 与 1280×800 均严守 **0px 溢出**！）：
  1. **`eco`（经济）**：`house`, `farm`, `lumber_camp`, `mill`, `granary`, `mining_camp`, `market`, `town_center` + （若本文明 `uniqueBuildingId` 属于经济/农业/商贸类则置顶高亮展示！）
  2. **`tech`（科技）**：`blacksmith`, `guild_hall`, `university`, `monastery`, `wonder` + （若本文明专属建筑带 `tech`/`religious` 标签则置顶高亮！）
  3. **`mil`（军事）**：`barracks`, `archery_range`, `stable`, `siege_workshop`, `arsenal` + （若本文明专属建筑带 `military` 标签则置顶高亮！）
  4. **`def`（防御）**：`outpost`, `palisade_wall`, `palisade_gate`, `watch_tower`, `stone_wall`, `stone_gate`, `keep_tower`, `castle`
  - 提示：为确保玩家在任意页签绝不错过文明特色，在 `eco` 或对应主分类的**首位**醒目附上本文明 `civ.uniqueBuildingId`，Tooltip 带「<span class="hl-purple">文明专属建筑</span>」与 `buildingAura` 中文摘要！
- **战地步兵筑城（声明式读取 `fieldBuilderTag` / `fieldBuildableTags`）**：当玩家仅选中具有战地建造能力的作战单位（如霜狼公国步兵）时，在指令面板追加其可建的前线建筑按钮（`barracks`, `watch_tower`, `outpost`），点选即可直接放蓝图并派该批步兵前线施工！
- **生产建筑训练列表 (`addProductionCommands`)**：
  - 自动过滤非本文明的 `extraUniqueUnitIds`（仅拥有方可见并标「文明专属」）；
  - 若当前建筑带 `unique_building` 标签且玩家已达城堡时代，允许展示并训练其 `trainableIds` 中的高阶兵种（与 `packages/sim` 规则严格对齐！）；
  - 兼容 `granary` / `ovoo_pasture` 的农田自动续耕开关与 `caravanserai_palace` 的市场交易按钮。

### 2. 遭遇战大厅 & 科技树深度展示 8 文明特色 (`skirmish-lobby.ts`, `tech-tree-modal.ts`, `campaign-heraldry.ts`)
- **`skirmish-lobby.ts`**：
  - 文明档案卡（`#lobby-dossier`）醒目展示：**「专属特色建筑（含解锁时代与核心机制简述）」+「专属兵种（含早期替换兵与城堡精锐）」**；
  - 扩充 `summarizeHook` 自动解读 `fieldBuilderTag`/`fieldBuildableTags`（“步兵可直接建造前线兵营/哨塔/哨站”），并新增 `summarizeBuildingAura` 自动把本文明 `uniqueBuildingId` 的 `buildingAura` 转成简明中文特性条！
- **`tech-tree-modal.ts`**：
  - 在 4 时代发展矩阵中补入全部新建筑（`granary`, `guild_hall`, `arsenal`, `keep_tower`, `civ.uniqueBuildingId`）、全部新兵种（`heavy_crossbowman`, `camel_rider`, `hand_cannoneer`, `petard` + `civ.extraUniqueUnitIds`）与全部 7 项新科技，文明专属建筑与专属兵种使用金色/紫色 `node-unique` 样式高亮！

### 3. 声明式光环圈 + 爆破自爆/火绳枪视听特效 (`atmosphere-fx.ts`, `vfx-system.ts`, `world-renderer.ts`, `sound-engine.ts`)
- **自动读取 `buildingAura.radiusTiles` 绘制影响圈 (`atmosphere-fx.ts`)**：
  - 让 `FieldRings.influence` 支持传入 `ContentRegistry` 或半径/配色参数：所有带有 `def.buildingAura?.radiusTiles` 的建筑（`granary`, `guild_hall`, `arsenal`, 全部 8 座文明专属建筑）选中或摆放蓝图时自动渲染对应半径的精致虚线光环（生态绿/金税黄/战意红/水利蓝）！
- **攻城爆破手 (`petard`) & 火绳枪手 (`hand_cannoneer`) 视听反馈**：
  - `petard` 死亡且贴近敌方建筑/单位爆发时，触发猛烈火球 + 扩张冲击波 + 浓烟木石飞溅 VFX 与低频爆破轰鸣 SFX；
  - `hand_cannoneer` / `hand_cannoneer_guard` 开火时触发枪口白烟闪光与清脆火铳齐射声效！

## Non-Goals
- 不改 `packages/sim`、`packages/data`、`packages/contracts`、`packages/assets-gen`。
- 保持 `world-renderer.ts` `< 790` 行，全仓大文件告警为 `0`！

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm squad:status --fast
```
