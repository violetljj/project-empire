# TASK-122: 模拟核二轮极速提速（SpatialHashGrid / PlayerView 静态缓存 / Wildlife）+ 封堵相邻市场无限刷金漏洞

- **优先级**: P0（M12-Turbo Round 2：进一步消除 V8 Profile 剩余前 3 热点 + 修复实测抓到的 127k 黄金漏洞）
- **指派**: Codex 1 (`packages/math/src/spatial.ts` + `packages/sim/src/engine/{player-view,entity-store}.ts` + `packages/sim/src/systems/{fog,economy,wildlife,trade-civic}.ts`)

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/math/src/spatial.ts`
- `packages/sim/src/engine/player-view.ts`
- `packages/sim/src/engine/entity-store.ts`
- `packages/sim/src/systems/fog.ts`
- `packages/sim/src/systems/economy.ts`
- `packages/sim/src/systems/wildlife.ts`
- `packages/sim/src/systems/trade-civic.ts`
- `packages/sim/tests/sim-perf-determinism.test.ts`
- `packages/sim/tests/trade-civic.test.ts`

> **严禁触碰**：`packages/sim/src/ai/**`（Codex 5）、`packages/sim/src/engine.ts`、`packages/sim/src/nav/**`、`packages/client/**`、`tools/**`。

---

## 必做清单

### 1. 封堵“相邻市场/商队宫殿无限刷金”内核漏洞（`packages/sim/src/systems/trade-civic.ts`）
- **实测故障**：当玩家或 AI 把 `market` 与 `caravanserai_palace`（`isDomesticTradeHub`）紧挨着建造时，`trade_cart` 站在两建筑之间同时满足 `canInteract(cart, home)` 与 `canInteract(cart, remote)`，导致每 2 tick（0.1 秒）完成一次完整往返，15 分钟刷出 **127,499 黄金与 76,337 粮食**！
- **内核修复**：
  - 定义最小合法商路中心距 `MIN_TRADE_ROUTE_MILLI = 8 * MILLI_TILE`（现有所有商队测试间距均在 11–14 格，零回归）；
  - 在 `assignTrade()` 选择 `home` 市场时，过滤掉距离 `remote` 小于 `8000` 毫瓦片的市场（若无满足距离的市场则不开启该商路）；
  - 在 `stepCart()` 中同步校验：若 `distanceSq(home, remote) < 8000 ** 2`，安全中止该商路并令商队 `idle`；
  - 在 `packages/sim/tests/trade-civic.test.ts` 新增回归单测：紧挨摆放的 `market` 与 `caravanserai_palace` 不得形成每 2 tick 无限刷金循环，而间距 `>= 8` 格的合法商路正常运转。

### 2. `SpatialHashGrid` 消除大地图 Map 退化与千桶空清（`packages/math/src/spatial.ts`）
- **V8 实测问题**：
  - `DIRECT_IDS = 4096` 导致 128×128 / 192×192 地图上树占完 1..4050 后，**所有移动单位全部 `id >= 4096`** 退化到 `otherIds = new Map()`；
  - `SIDE = 32` 导致 >128 格大地图退化到 `distant = new Map()` 频繁分配数组；
  - `clear()` 每 tick 遍历历史上触碰过的全部 `1,024` 个 `localBuckets`（实测 `clear` + `insertOrUpdate` 占总 CPU **2.6%**，且拖慢 `movement` / `ORCA` / `combat`）。
- **优化方案**（100% 确定性，输出 ID 升序不变）：
  - 将 `SIDE` 提升至 `64`（完整覆盖 256×256 最大合法地图，`4096` 个定长槽位零 `distant` Map 退化）；
  - 用自动扩容的 `Int32Array`（初值 `-1`）+ `usedIds: number[]` 替代 `DIRECT_IDS = 4096` 与 `otherIds`，`clear()` 时只重置本帧插入过的 `usedIds` 与 `activeBuckets`（~60 个活跃格替代 1,024 格），同时保持 `remove()` 语义 100% 等价。

### 3. `getPlayerView` 增量静态资源缓存（V8 实测仍占 **6.9%**！）
- **根因**：`player-view.ts` 每 10 tick 仍遍历 4,092 个 `liveEntities` 对 3,800 棵静态树做 `fogGrid` 检查并新建 3,500 长度数组。
- **优化方案**（100% 确定性且与原输出逐字段完全一致）：
  - 在 `FogOfWarSystem`（`fog.ts`）暴露 `getPlayerExploredCount(playerId): number`；
  - 在 `EntityStore`（`entity-store.ts`）记录静态资源储量变更：`markStaticResourceChanged(entity: SimEntity)`（在 `economy.ts` 扣减 `node.resourceRemaining` 时调用，递增 `staticResourceMutationVersion` 并把该节点加入小集合或刷新缓存）；
  - 在 `player-view.ts` 为 `(engine, playerId)` 维护轻量缓存（`WeakMap<SimEngine, Map<PlayerId, PlayerStaticCache>>`）：
    - 将循环拆为两部分：`liveActors`（~200 个动态实体，每 10 tick 正常构建）+ `liveStaticResources`（~3,800 棵树/矿，使用增量缓存）；
    - 当 `exploredCount` 与 `staticResourceVersion` 均未变时，**零扫描 3,800 棵树**：仅刷新自上次以来 `resourceRemaining` 发生变化的少数（~15 棵）静态节点的冻结 `VisibleEntityView`；
    - 当 `exploredCount` 增加（斥候新探图）时，只扫描尚未探索的静态资源子集，追加并保持 `id` 升序；
    - 保持 `visibleResources`（合并静态资源与动态资源如动物/遗物）严格按 `id` 升序输出，结果与原版 **100% 逐字段等价**！

### 4. `WildlifeSystem` 缓存 `grazingExclusions`（V8 实测占 **1.7%**）
- 在 `packages/sim/src/systems/wildlife.ts` 中按 `engine.entities.buildingTopologyVersion` 缓存 `grazingExclusions(engine)`，避免每 tick 新建 `Set` 并遍历全部农场与建筑！
- `soleNearbyOwner` / `nearestUnit` 先计算 `units` 的简单全局包围盒 `(minX, maxX, minY, maxY)`，超出包围盒加半径的野生动物直接 O(1) 跳过全列表扫描（100% 数学等价）。

---

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/math build
pnpm --filter @empire/sim build
pnpm vitest run packages/sim/tests/sim-perf-determinism.test.ts packages/sim/tests/trade-civic.test.ts packages/sim/tests/m8b-civ-buildings-and-units.test.ts packages/sim/tests/m9-lively-ai.test.ts packages/sim/tests/wildlife.test.ts packages/sim/tests/fog.test.ts packages/sim/tests/economy.test.ts
```
