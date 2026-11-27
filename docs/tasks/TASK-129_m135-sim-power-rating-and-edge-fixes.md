# TASK-129: M13.5 模拟核精修——全文明加权综合强度点数、停战禁建防偷家、高时代完整开局与冰封舰船安全边界

- **优先级**: P0（M13.5 细节精修 + 实时综合强度评分底座）
- **指派**: Codex 1 (`packages/sim/src/{engine,systems,nav}/**` + `packages/sim/src/types.ts`)

> 前置说明：Antigravity 已在 `@empire/contracts/src/snapshot.ts` 定义好 `PlayerPowerBreakdown`（`PlayerHudState.powerRating`）以及 `EntityRenderState` 的 `rallyTargetEntityId`、`stakeSlowed`、`frozenLocked`。本工单负责在 `@empire/sim` 完整实现，严禁引入性能回退（批跑 `--fast` 零开销）与确定性分叉。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/sim/src/types.ts`
- `packages/sim/src/engine/**`（建议新增独立模块 `packages/sim/src/engine/power-rating.ts`）
- `packages/sim/src/systems/**`
- `packages/sim/src/nav/**`
- `packages/sim/tests/m13-tactics-seasons-rules.test.ts`（追加对应回归测试）

> **严禁触碰**：`packages/sim/src/ai/**`、`packages/contracts/**`、`packages/data/**`、`packages/client/**`、`tools/**`。

---

## 必做清单

### 1. 全文明加权综合强度点数（`packages/sim/src/engine/power-rating.ts`）
- **性能红线**：仅在 `getRenderSnapshot()` 时按需计算并写入每个 `PlayerHudState.powerRating`（**绝不在 `step()` 主循环或 `computeStateHash()` 中计算**，确保 `sim:arena --fast` / `sim:batch` 0.00% 额外开销且不污染 AI `PlayerView` 迷雾诚实性！）。
- **全整型确定性加权公式**（单次遍历 `liveEntities` 汇总所有玩家，O(N) 极速，零硬编码 `civId`）：
  1. **`economy`（经济实力）**：
     - 村民 × `35` + 商车/渔船 × `40`；
     - 完工经济建筑（城镇中心 × `160`，市场/码头/文明特色经济建筑 × `65`，磨坊/伐木/采矿营地 × `35`，农田/民居 × `20`）；
     - 现存资源 `Math.floor((food + wood + gold + stone) / 25)` + `(prosperityScore ?? 0) * 8`。
  2. **`military`（军事战力）**：
     - 存活军事/海军/攻城/僧侣单位：按实体总造价 `Math.floor(totalCost * 45 / 100)`，再乘老兵系数 `(100 + (veteranRank ?? 0) * 12) / 100` 与当前血量比例 `Math.max(25, Math.floor(hp * 100 / maxHp)) / 100`；
     - 完工城防建筑（哨塔/哨堡/城堡按总造价 `35%` + 已安装炮塔 `+90`）。
  3. **`technology`（科技与时代）**：
     - 时代基础分（`dark: 0`, `feudal: 280`, `castle: 760`, `imperial: 1500`）；
     - 每项已研科技：`45 + Math.floor(techTotalCost * 25 / 100)`；
     - 已采纳国策 `+180`，持有圣物每件 `+160`。
  4. **`expansion`（疆域与掌控）**：
     - 探图比例 `Math.floor(exploredRatio * 400)` + 全部已完工建筑数 × `25` + 占领神圣遗址 × `220` + 占领商驿 × `140` + 已完工奇观 `+800`。
  5. **`total = economy + military + technology + expansion`**；若 `player.defeated === true` 则各项为 `0`。

### 2. 停战期 16 格禁建防“阴间偷家”（`match-setup.ts` + `command-dispatcher.ts`）
- 在 `match-setup.ts` 新增 `isTreatyBuildBlocked(engine, state, player, tileX, tileY, tilesX, tilesY): boolean`：
  - 当 `state.treatyRemainingTicks > 0` 时，检查待建造建筑中心距任意**非盟友且未战败玩家**的已完工/在建 `town_center`（或开局 `playerStarts[pid]`）是否 `< 16 * MILLI_TILE`；
  - 若命中，在 `command-dispatcher.ts` 的 `build` 分支拒绝执行，并推送 `{ type: 'command_rejected', tick, playerId, reason: 'treaty_zone' }`（顺手同步校验 `advance_age` 地标拍点）。

### 3. 高时代开局完整配置（`match-setup.ts` + `engine.ts`）
- 仅在显式指定 `startingAge !== 'dark'` 时生效（默认 `'dark'` 零变化，所有旧测试与旧录像哈希 100% 不变！）：
  - 梯度补齐开局村民总数（在各文明原有开局村民基础上补足至最低线：`feudal >= 5`、`castle >= 8`、`imperial >= 11`）；
  - 梯度配套基础建筑（`feudal`: `house`×2；`castle`: `house`×2, `barracks`, `blacksmith`；`imperial`: `house`×3, `barracks`, `archery_range`, `stable`, `blacksmith`, `siege_workshop`，自动跳过该文明 `disabledEntityIds`）；
  - 自动解锁严格早于 `startingAge` 的基础经济/基础兵线非互斥前置科技（如 `castle` 起步解锁 `loom`、`wheelbarrow`、`double_bit_axe`、`horse_collar`、`man_at_arms`；`imperial` 起步再解锁 `bow_saw`、`heavy_plow`、`long_swordsman`，且严格跳过文明 `disabledTechIds` 与 `exclusiveGroup` 互斥专精科技，保持玩家自由抉择！）并执行 `rebuildResolvedDefs` + `recomputePopulations`。

### 4. 霜冬冰封舰船安全边界（`seasons.ts` + `movement.ts` + `snapshot-builder.ts`）
- 当 `SeasonSystem` 触发 `setWinterFreeze(true)` 时：
  - 检查所有处于 `isWinterIce` 瓦片上的舰船（`passabilityMask & WATER` 且非 `LAND`）：优先将其安全推移至最近 3 格内未冰封的 `deep_water` 格并清空航点；若被完全包围无法撤出，则标记 `entity.frozenLocked = true`（在 `movement.ts` 中冻结移动，解冻 `thaw()` 时自动清除 `frozenLocked = undefined`！）。
  - 同时写入 `computeStateHash` 保证 100% 确定性。

### 5. 快照语义字段透出（`snapshot-builder.ts`）
- 在 `EntityRenderState` 中透出：
  - `rallyTargetEntityId`（仅对己方或上帝视角 `viewerPlayerId === -1` 且存在 `entity.rallyTargetEntityId` 时输出）；
  - `stakeSlowed: true`（当 `(entity.stakeSlowTicks ?? 0) > 0`）；
  - `frozenLocked: true`（当 `entity.frozenLocked === true`）。

---

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/sim build
pnpm vitest run packages/sim/tests/m13-tactics-seasons-rules.test.ts packages/sim/tests/sim-perf-determinism.test.ts
pnpm test:fast
```
- 要求：`m13-tactics-seasons-rules.test.ts` 新增断言覆盖 `powerRating` 权重排序/战败清零、停战 16 格禁建拦截、帝王开局自动村民/科技、冰封舰船撤出或锁冰、以及 `rallyTargetEntityId`/`stakeSlowed` 快照字段；`pnpm test:fast` 全绿！
