# TASK-042: 主动战技 3D 光环 · 火药加农炮炽热弹道与冲击波 · 冲车满载徽记 · 敕令金光脉冲（M7）

- **负责线程**：Codex 4（Three.js 渲染与 VFX 首席技术美术）
- **前置协同**：
  - Codex 1 正在实现主动战技 (`activeAbility`)、帝国敕令 (`edict_enacted`)、冲车步兵进驻 (`garrisonCount`) 与 `cannonball` / `bolt` 弹丸；
  - Codex 2 正在打造 Wave 5 的 `springald`、`bombard_cannon`、6 大非西欧文明主城及 `battering_ram`/`mangonel`/`monk`/`university` 次世代高模；
  - 你的任务是为 M7 的所有高燃战斗与战略时刻注入一眼惊艳、绝不杂乱且高帧率（`≥ 120 FPS`）的 3D 视觉表现！
- **严格文件边界（零重叠）**：
  - 允许新增：`packages/client/src/render/ability-fx.ts`（将战技光环、敕令脉冲等封装为独立模块，严防 `world-renderer.ts` 膨胀！）
  - 允许修改：`packages/client/src/render/{world-renderer,vfx-system,building-lifecycle-fx,minimap}.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/data/**`, `packages/sim/**`, `packages/assets-gen/**`, `packages/client/src/{app/**,ui/**,audio/**}`

---

## 1. 四大高燃 3D 视觉交付

1. **单位主动战技 3D 光环（新建 `packages/client/src/render/ability-fx.ts`，`≤ 220` 行）**：
   - 当可见单位拥有 `entity.activeAbility` 时，按 `activeAbility.id` 渲染贴合地面的轻量高辨识度动态光环（复用于同一网格池，避免每帧 `new Mesh` GC 抖动！）：
     - **`shield_wall`（盾墙结阵）**：稳重半透明蓝金护盾环 + 柔和脉冲边框；
     - **`forced_march`（急行突袭）**：暖金疾风底环 + 定时向 `vfx-system.ts` 发射轻盈金尘尾迹；
     - **`volley_salvo`（齐射箭雨）**：炽热琥珀橙火力光环。
   - 收到 `ability_activated` 事件时，在目标处释放一道短促清脆的贴地扩散涟漪环。
2. **重型加农炮 (`cannonball`) 炽热弹道与震撼爆炸（`world-renderer.ts` + `vfx-system.ts`）**：
   - 渲染 `proj.kind === 'cannonball'`：深黑炽红核心炮弹 + 飞行中持续喷吐灰黑火药烟缕与亮橙火星尾迹；
   - 炮弹命中/消失时触发**重炮爆炸 VFX**：橙红火光瞬闪 + 扩散地面冲击波环 + 飞溅焦土火星与滚滚硝烟；
   - 渲染 `proj.kind === 'bolt'`（重型扭力弩炮巨箭）：比普通弓箭更粗长、带金属银光箭簇与锐利破空光尾。
3. **冲车步兵进驻满载视觉（`world-renderer.ts` / `ability-fx.ts`）**：
   - 当移动攻城载具（如 `battering_ram`）`garrisonCount > 0` 时，在 2D 叠加层血条旁清晰绘制鎏金步兵徽记（如 `⚔×4`），且移动时脚底扬尘更密集，直观体现「满载步兵推冲车冲阵」的爽感！
4. **帝国敕令宏伟金光脉冲（`ability-fx.ts` + `vfx-system.ts` + `minimap.ts`）**：
   - 收到 `edict_enacted` 事件时，在己方/可见城镇中心爆发一道宏大的皇家暖金冲击光环 + 缓缓升腾的金色微尘；
   - 在小地图对应位置闪烁一圈金色皇家脉冲环！

## 2. Non-Goals（严格禁止过度工程）

- **严禁**让 `world-renderer.ts` 超过 **`780` 行**（保持全仓大文件告警 `0`！新逻辑尽量放进 `ability-fx.ts` 和 `vfx-system.ts`）。
- **严禁**每帧在渲染循环中反复 `new THREE.Geometry` / `new THREE.Material` 造成显存泄漏。
- 保持 `qa:visual` **8/8 PASS · 0 报错 · 平均 FPS ≥ 120**。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm verify:fast
pnpm squad:status
pnpm qa:visual --extra-scenarios siege_battle,eco_stress,civ_parade
```
