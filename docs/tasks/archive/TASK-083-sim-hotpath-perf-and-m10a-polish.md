# TASK-083 — 模拟核 3×–5× 热路径确定性加速 + M10A 防套利与 AI 迷雾感知补全

- **负责人**：Codex 3
- **所属阶段**：M10A 模拟核精修与性能工程
- **前置契约（已更新至 `packages/contracts/src/ai.ts`）**：
  - `IAIController.shouldDecide?(tick: number): boolean`
  - `PlayerView` 新增可选字段：`visibleObjectives`、`economicPolicyId`、`policyCooldownTicks`、`doctrineId`、`prosperityScore`、`prosperityTier`、`researchedTechIds`、`chosenAgeBranches`
  - `VisibleEntityView` 新增可选字段：`waystationOwnerId`、`waystationCaptureProgress`、`tradeCargoResource`

---

## 0. 严禁越界声明（零冲突多线协作）

- **仅允许修改 `packages/sim/src/{engine.ts,engine/**,systems/**}` 与 `packages/sim/tests/**`**。
- **绝对禁止修改 `packages/sim/src/ai/**`、`packages/contracts/**`、`packages/data/**`、`packages/client/**`、`tools/**`**。
- **100% 确定性红线**：所有空间查询、集合遍历与平局打断必须严格按 `entity.id` 升序保持确定性！
- **严禁执行 `git commit`**。

---

## 1. 模拟核 4 大热路径确定性提速（目标：单核 `ticks/s` 显著提升，200 人口大局不掉速）

### 1.1 `dispatchTick` 跳过非决策 Tick 的 `PlayerView` 构建 + `getPlayerView` 零浪费预过滤
- 在 `packages/sim/src/engine.ts` `dispatchTick()` 中：若 `ai.shouldDecide && !ai.shouldDecide(this.tick)`，直接跳过 `this.getPlayerView(pid)` 与 `ai.decide(...)`！
- 在 `packages/sim/src/engine/snapshot-builder.ts` `getPlayerView()` 中：
  - **先做归属与迷雾可见性判断，再创建 `VisibleEntityView` 对象**（目前先对全图 900+ 个实体各 new 一个对象再丢弃掉 70% 的未见资源/敌军，GC 浪费巨大！）；
  - 同步补齐 `PlayerView` 的 M10A 字段：
    - `economicPolicyId`、`policyCooldownTicks`、`doctrineId`、`prosperityScore`、`prosperityTier`、`researchedTechIds`（排序数组）、`chosenAgeBranches`；
    - `visibleObjectives`：把处于迷雾 `EXPLORED`（及以上）的 `trade_waystation`、`neutral_market`、`sacred_site` 暴露给 AI（含 `waystationOwnerId` / `waystationCaptureProgress`），让 AI 在严格遵守战争迷雾的前提下能感知并争夺战略据点！

### 1.2 `combat.ts` 空间哈希索敌 & 三星指挥官光环 O(1) 缓存
- 在 `packages/sim/src/systems/combat.ts` 中：
  - 传入/使用 `engine.spatial`（或确保每 tick 步进战斗前同步活体可战斗/可受击单位与建筑至空间网格，或按玩家维护活跃战斗列表跳过全部 600 棵静态树和矿脉！注意：仅需跳过 `kind === 'resource'`/`gaia` 无 `health` 的实体即可立刻砍掉 70%+ 遍历，再叠加空间网格查询 + 按 `id` 排序，在 200 单位大混战下可再砍 80%！）；
  - 每 tick 开头扫一次活体 3 星老兵（`veteranRank === 3 && isComplete && garrisonedInId === undefined`）缓存成 `commanders: SimEntity[]`：当 `commanders.length === 0`（99% 的 tick）时 `commanderBonus` 直接 `O(1)` 返回 `0`，有指挥官时也只遍历极少数指挥官数组！
  - `findNearestEnemy` 与范围溅射（`applyProjectileImpact`、`selfDestructOnHit`）禁止遍历无血量资源树，严格保持 `id` 升序与原索敌平局规则。

### 1.3 `fog.ts` 增量探索计数 + 跳过静态无视野树矿
- 在 `packages/sim/src/systems/fog.ts` 中：
  - 在 `update()` 时维护每个玩家已探索格子计数 `exploredCounts: Map<PlayerId, number>`（每当某格从 `UNEXPLORED` 首次变为 `> 0` 时递增），使 `getPlayerExploredRatio(playerId)` 变为 **`O(1)`**（彻底消除每次 `getPlayerView` 遍历 9,216 个迷雾格子的开销！）；
  - `engine.ts` 调用 `this.fog.update(this.entities.values(), ...)` 直接传迭代器（不再每 2 tick `Array.from(...)` 分配大数组），并在循环开头直接跳过 `entity.ownerId === GAIA_PLAYER_ID && entity.waystationOwnerId === undefined`（秒跳全图 600+ 棵树和矿脉！）。

### 1.4 `movement.ts` `workApproach` 消除全实体扫描
- 在 `packages/sim/src/systems/movement.ts` `workApproach()` 中，使用 `ctx.spatial.queryRadius(...)` 替代对全图 `ctx.entities.values()` 的线性遍历（仅查施工/采集点周围 `Math.max(halfX, halfY) + gap + 2000` 范围内的移动单位；若有协同同目标的远程正在走来的工人，通过轻量索引或有限范围查询兼顾，保持防穿模效果不变！）。

---

## 2. M10A 玩法漏洞修复与细节抛光（`packages/sim/src/systems/m10a-depth.ts`）

### 2.1 城镇繁荣度防“爆茅屋刷金”套利（城建多样性门槛 + 同类上限）
- 升级 `recomputeProsperity(engine, player)`：
  - **同类建筑上限**：同一 `defId` 计入繁荣度的数量设上限——带 `house` 标签的建筑最多计 **4 座**（上限 `8` 分），其他市政建筑同一种最多计 **2 座**，杜绝“拍 12 座黑暗时代茅屋白嫖 320 金/分”的套利；
  - **多样性门槛**：统计城镇中心 `9` 格内有效繁荣建筑的**不同建筑种类数（`distinctTypes`）**：
    - Tier 1（兴旺集镇）：`score >= 6` 且 `distinctTypes >= 1`
    - Tier 2（繁华都邑）：`score >= 14` 且 `distinctTypes >= 3`
    - Tier 3（帝国明珠）：`score >= 24` 且 `distinctTypes >= 5`
  - （同步更新 `packages/sim/tests/m10a-depth-systems.test.ts` 中对应的繁荣度断言，并新增防爆茅屋套利回归测试：拍 12 座房屋只能停在 Tier 1、不能刷出 Tier 2/3！）

### 2.2 古商道驿站争夺平滑读条（`captureWaystation`）
- 修复僵持闪断问题：
  - 若 `contested === true`（双方敌对单位同时在 4.5 格内）：**冻结当前 `waystationCaptureProgress` 与 `waystationCapturingPlayerId`**，不归零、不跳变；
  - 若无人驻守（`claimants.length === 0`）：已有归属方时保持 `100`；无归属方且进度 `> 0` 时每 tick 平滑衰减 `-2` 至 `0`（归零后清空 `waystationCapturingPlayerId`）；
  - 补一条单测验证僵持冻结与放弃衰减行为！

---

## 3. 验证与交付标准（必须全部通过）

1. 运行类型检查与核心测试套件：
   ```bash
   pnpm --filter @empire/sim exec tsc --noEmit
   pnpm exec vitest run packages/sim/tests/m10a-depth-systems.test.ts packages/sim/tests/sim.test.ts packages/sim/tests/m6-eco-civ-depth.test.ts packages/sim/tests/m8-anti-clipping-and-ai.test.ts
   ```
2. 运行 2 局确定性重放验证，并顺手对比优化前后的 `live ticks/s` 提升幅度：
   ```bash
   pnpm --filter @empire/sim build
   pnpm sim:arena --matches 2 --ticks 1200
   ```
3. 回复时简要列出改动文件、单测结果与 `live ticks/s` 实测数据，严禁 `git commit`。
