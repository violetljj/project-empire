# TASK-047: M8A 物理防穿模引擎革命 + 智能 AI 战术/内政大升级

## 目标
根治实机对战中“单位彼此堆叠穿模、骑士/冲车钻入城墙/建筑、绵羊穿入城镇中心”的物理穿模问题，并全面升级 4 层战术 AI 的经济发育、兵团集结、克制配兵、战技施放与防线修缮能力。

## 文件边界（严格零重叠）
- **允许写**：
  - `packages/sim/src/nav/**`
  - `packages/sim/src/systems/movement.ts`
  - `packages/sim/src/systems/combat.ts`
  - `packages/sim/src/systems/wildlife.ts`
  - `packages/sim/src/ai/**`
  - `packages/sim/tests/m8-anti-clipping-and-ai.test.ts`（新增，核心回归测试 `< 2s`）
- **严禁写**：`packages/client/**`、`packages/assets-gen/**`、`packages/data/**`、`packages/contracts/**`、其他测试文件（除非确需同步兼容断言）。
- **严禁自行 `git commit`**。

## 核心需求

### 1. 根治物理穿模（100% 确定性整数定点数学）
1. **交战/静止单位软分离（Soft Overlap Separation）**：
   - 在 `movement.ts` 中，当前 `a.moving = false` 的单位（如近战接敌清除了 `waypoints` 的骑士/步兵/冲车，或刚生成/拥挤在一起的待命单位）完全跳过 `resolveContacts` 与位置更新，导致多个单位堆叠进同一坐标严重穿模。
   - 新增确定性定点分离步（如 `resolveStationaryOverlaps`）：按 `id` 升序扫描所有非驻扎活体移动单位，对两两距离 `< r1 + r2` 的交叠单位施加有上限的整数微推力（例如每 tick 最多推开 `min(overlap/2, speed/2)` 毫瓦片），**必须经 `clearSweep` 校验不得把单位推入不可通行瓦片或建筑内部**，且不破坏 210 人过 2 格城门测试与静止单位零抖动。
2. **近战/攻城攻击建筑贴边停靠（拒绝钻进城墙/城堡）**：
   - 检查 `combat.ts` 中 `attack_target` 追击路径与 `strikeRange`：近战骑兵、冲车、步兵攻击网格建筑（如城墙、哨塔、城堡）时，不要直接以 `{ x: target.x, y: target.y }` 建筑中心作路径终点导致冲入建筑边界；采用贴边停靠点（留出 `attacker.radius + 80` 毫瓦片安全边距）并确保 `clearSweep` 与建筑实体保持外边距（尤其 `cavalry`/`siege` 的有效接触边界不陷入墙体）。
3. **野生动物防穿建筑（`wildlife.ts`）**：
   - 绵羊与鹿的温和漫游目标点与每步位移必须用 `clearSweep` 按动物碰撞半径（至少 `380` 毫瓦片）校验，严禁绵羊/鹿贴进或穿入城镇中心、房屋、农田边角。

### 2. AI 算法全面优化（严守战争迷雾不作弊原则）
1. **更聪明的经济平衡与多 TC 扩张 (`economy-manager.ts`, `strategic-director.ts`, `base-planner.ts`)**：
   - 动态重分配闲置或严重溢出资源（例如木材/食物大量积压而缺金/缺石升时代或出兵时，加速重新平衡村民工种，缩短重分配滞后）；
   - 城堡时代起在经济安全且资源充裕时，允许标准/困难/宗师 AI 补建第 2 座城镇中心加速爆农，并优先将农田建在磨坊/TC 影响圈内；
   - 建筑受损（如城堡/城镇中心/哨塔血量 `< 70%` 且周围暂无近身敌兵威胁）时，指派附近 1–2 名空闲或采木村民执行 `repair` 指令修缮！
2. **更聪明的军团集结与协同作战 (`tactical-micro.ts`, `strategic-director.ts`)**：
   - **集结后再齐推**：避免兵营/马厩源源不断单兵“葫芦娃救爷爷”式送塔；出兵先在前线集结点集结到目标规模再整体推进，攻城器（冲车/投石车/弩炮/加农炮）与护卫步骑协同推进；
   - **动态克制与劣势撤退**：侦测到敌方主力兵种（如重骑/弓海/攻城）时更有针对性地补建克制建筑与兵种；当突击队在敌方城堡/箭塔火力下局部人数严重劣势且无攻城器掩护时，果断后撤重整而非白给；
   - **主动施放兵种战技 `[F]`**：在 `tactical-micro.ts` 中（`microDepth >= 2`），根据 `PlayerView` 与 `registry.abilities` 声明式检测可用战技——步兵接敌或遭箭雨时开启 `shield_wall`、骑兵突袭/追击开启 `forced_march`、弓手集火齐射开启 `volley_salvo`（零硬编码 `defId`，全走标签/效果驱动！）。

## Non-Goals
- 不改 `@empire/contracts` Schema、不改 `@empire/data` 实体表、不改前端。
- 不破坏 `navigation.test.ts` 全部 11 项测试、`ai.test.ts` 全部 20 项测试与 100% 确定性重放哈希。
- 新增单文件 `≤ 450` 行，存量文件不突破 `800` 行告警线。

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/sim exec vitest run tests/m8-anti-clipping-and-ai.test.ts tests/navigation.test.ts tests/ai.test.ts
pnpm sim:arena --matches 2 --ticks 600
```
