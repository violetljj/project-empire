# TASK-118: 模拟核与热阶段系统极速优化（Sim Engine & Hot-Phase Systems Turbo）

- **优先级**: P0（M12-Turbo 模拟核提速 + 千局压测吞吐升级）
- **指派**: Codex 1 (`packages/sim/src/engine/**` + 非移动系统)
- **验收目标**: 在 **100% 确定性（`stateHash` 与现有逻辑零分叉）** 前提下，将 20-30 分钟中后期对局的引擎热阶段（`EntityStore`、`FogOfWar`、`getPlayerView`、`computeInfluenceBonuses`、`stepBuildingAuras`、`stepEconomySystem`、`stepCombatSystem`）开销大幅压低。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/sim/src/engine.ts`
- `packages/sim/src/types.ts`
- `packages/sim/src/engine/**`
- `packages/sim/src/systems/fog.ts`
- `packages/sim/src/systems/influence.ts`
- `packages/sim/src/systems/building-auras.ts`
- `packages/sim/src/systems/economy.ts`
- `packages/sim/src/systems/combat.ts`
- `packages/sim/src/systems/combat-spatial.ts`
- `packages/sim/src/systems/wildlife.ts`
- `packages/sim/tests/sim-perf-determinism.test.ts`（新增确定性与性能回归单测）

> **严禁触碰**：`packages/sim/src/nav/**`、`packages/sim/src/systems/movement.ts`（Codex 2）、`packages/sim/src/ai/**`（Codex 5）、`tools/**`（Codex 4）。

---

## 实测热点与必做优化清单（基于 V8 CPU Profile 实测）

1. **`EntityStore`（`packages/sim/src/engine/entity-store.ts`）增量维护 + 死尸隔离 + 角色位掩码缓存**：
   - 现状问题：每次任意 1 个实体 `set()`/`delete()` 就清空全部 19 个数组并全量重扫 4,683 个实体 + 执行 14 次 `.sort()`；且死亡实体（`action === 'dead'`）永不移出 `roster`，导致每 tick 遍历数百具死尸与 4,200 棵树。
   - 优化方案：
     - 构造时为每个 `defId` 预计算角色标志（unit/building/mobile/actor/wildlife/waystation/healer/monastery/relic/sacred/wonder/force/military/foodDrop/techNeighbor/house/aura/productionHost/tradeRepairGate/dropOff/gatherer/staticResource/sightCapable 等），消除每次重建时重复调用 `def.tags.includes(...)`。
     - 保持 `EntityStore` 作为 `Map<EntityId, SimEntity>` 对外 100% 兼容（`computeStateHash()` 与 `Regicide` 均继续正常工作），新增 `markDead(entity: SimEntity)` 并在 `killEntity()` 与 `resourceDepleted()` 调用。
     - 维护增量更新且按 `id` 升序排列的 `roster`（新增实体因 `id` 单调递增大多数情况 O(1) 尾部追加，仅乱序插入时二分插入或局部重排；静态资源与动态实体分层管理；提供 `liveSightSources`、`liveDropOffs`、`liveGatherers`、`liveBuildersAndGatherers`、`liveStaticResources`、`liveActors` 等轻量活体集合，跳过全部死尸与 4,200 棵无视野树木）。

2. **`FogOfWarSystem`（`packages/sim/src/engine/tick-pipeline.ts` + `packages/sim/src/systems/fog.ts`）跳过 4,200 棵盲树与死尸**：
   - `tick-pipeline.ts:94` 与 `engine.ts:250` 改为传入 `engine.entities.roster.sightSources`（仅包含活体、非驻扎且具有 `visionRadiusTiles > 0` 或 `waystationOwnerId !== undefined` 的实体，从 4,683 降到 ~150，**30× 提速**）。
   - 优化 `fog.update()` 顶部的外交共享检查：仅当玩家外交版本变化或首次调用时执行共享矩阵更新，避免每 2 tick 重复 `indexOf` 扫描。

3. **`getPlayerView()`（`packages/sim/src/engine/snapshot-builder.ts`）零排序 + 静态资源视图缓存**：
   - 当前占 V8 CPU **5.3%**，每 10 tick 扫描 4,683 实体、重复调用 `getDefForEntity` 两次、新建 3,500 个对象并执行 4 次 `.sort()`。
   - 优化方案：
     - 遍历已按 `id` 升序排列的 `roster.liveActors` / `roster.liveStaticResources` / `roster.waystations` / `roster.sacredSites`（若严格升序可省去 4 次 `.sort()`，或只对极小数组按需确认有序）。
     - 为不可移动静态资源缓存 `tileIndex` 与不可变 `VisibleEntityView`（仅当 `resourceRemaining` 或 `action` 变化时重建对象，99% 未采树木零分配复用到期安全；注意确保不被下游修改，不要破坏现有测试中对 `VisibleEntityView` 的读取）。
     - 单次循环内仅调用 1 次 `getDefForEntity(e)`，静态 tag 判定使用预计算表。

4. **`stepEconomySystem`（`packages/sim/src/systems/economy.ts`）消除 4,683 实体全表扫描**：
   - `findNearestDropOff()` 改为仅遍历 `roster.liveDropOffs`（~15 个建筑替代 4,683 个实体）。
   - `countGatherers()` 改为仅遍历 `roster.liveGatherers`（~60 村民替代 4,683 个实体）。
   - `nearestResource()` 改为按资源类型遍历活体资源列表（`roster.liveResourcesByType(type)`）或局部空间索引。
   - `stepEconomySystem` 的 `candidates` 使用 `roster.liveBuildersAndGatherers`（仅包含 `gatherer` 或 `action === 'building'` 的活体，注意保留完整行为语义，包括野外工程兵/建筑兵建造）。

5. **`stepBuildingAuras`（`building-auras.ts`）与 `computeInfluenceBonuses`（`influence.ts`）空间化与拓扑缓存**：
   - `building-auras.ts:158` 与 `line 95`：消除 `[...engine.entities.values()].filter(...)` 全表拷贝，改用 `roster.liveActors` / 空间查询（`engine.spatial` 或按需范围筛选，确保 100% 等价，注意建筑/农场可能不在移动 `spatial` 中，须用 `roster.liveBuildings` + `engine.spatial` 或 `roster.liveActors` 组合，绝不可漏掉建筑或资源）。
   - `influence.ts`：
     - 建筑间静态光环（farm↔foodDrops、military↔techNeighbors、market↔houses）按建筑拓扑版本号（建筑建造完成/死亡/政策变化时递增）缓存，避免无建筑变动时每 tick 重复双层循环。
     - 城堡/箭塔/主城 7000 半径威胁检测与守军攻速加成改用 `engine.spatial.queryRadius(building.x, building.y, 7000)` 替代遍历全图 `roster.militaryUnits`。

6. **`SimEngine.dispatchTick` 与 `retainHistory` 快速模式（`packages/sim/src/engine.ts`）**：
   - `SimInitConfig.retainHistory`（已接入契约，默认 `true`）：当 `retainHistory === false` 时，跳过 `structuredClone(recorded)`、跳过每 100 tick `computeStateHash()`、及时清空 `pendingEvents`，但保留 `officialResult` 与终局 `computeStateHash()` 100% 一致！
   - 缓存排序后的 `aiPlayerIds`（仅在 `setAIController` / 构造时刷新），避免每 tick `Array.from(...).sort()`。
   - `ai.shouldDecide(this.tick, pid)` 显式传入 `pid`。
   - `computeStateHash()` 改用按 ID 升序的活体遍历，避免为 4,683 个实体每次分配并排序 `entityIds` 数组（注意：必须保证输出哈希与原版 **逐位完全相同**！）。

---

## 工程红线与验收命令
- 100% 确定性：严禁 `Math.random()` / `Date.now()` / `performance.now()`，严格 TypeScript（`strict: true` + `noUncheckedIndexedAccess: true`），单文件 `≤ 600` 行。
- 新增 `packages/sim/tests/sim-perf-determinism.test.ts` 验证：
  1. `retainHistory: true` 与 `retainHistory: false` 在同一种子运行 1200 ticks 后最终 `computeStateHash()` 100% 相同；
  2. `EntityStore` 活体增量缓存 + `FogOfWar` + `getPlayerView` + `influence` + `economy` 在复杂有死亡、拆建筑、采伐树木场景下与权威语义 100% 一致，且二次重放哈希 100% 相同。
- 完成后运行并确保全绿：
  ```powershell
  pnpm typecheck
  pnpm --filter @empire/sim build
  pnpm vitest run packages/sim/tests/sim-perf-determinism.test.ts packages/sim/tests/sim-determinism.test.ts packages/sim/tests/economy.test.ts packages/sim/tests/combat.test.ts packages/sim/tests/fog.test.ts packages/sim/tests/m10a-depth.test.ts
  ```
