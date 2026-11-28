# TASK-203 — M23（1 线）：Sim Core & Nav 抗算力爆炸与大后期 CPU 加速

## 背景与性能痛点

在 400–800 单位、200+ 建筑、8 玩家与 `224x224` 大地图混战中，`@empire/sim` 的模拟核与导航层存在多处随实体数线性/平方退化（$O(N^2)$）与全局缓存雪崩热点，导致大后期单 Tick 耗时急剧攀升。本工单在不破坏**100% 确定性（`MILLI_TILE = 1000` 定点数、零 `Math.random`/`Date.now`/`performance.now`）**与**零硬编码文明/单位分支**的前提下，彻底消除以下算力爆炸源。

## 核心性能热点与优化清单（基于审计实证）

1. **全图实体线性扫描与每 Tick 冗余分配（`packages/sim/src/systems/`）**：
   - **建筑光环与周期脉冲（`building-auras.ts:50-61, 124-151, 169-181, 195-197`）**：
     - `pulseEconomy` 每 40 ticks 对每座光环建筑全量遍历 `engine.entities.roster.liveActors`（$O(A \cdot N)$）；`spatialBonus` 在每次采集/战斗查询时全量扫 `sources`；`spawnNearby` / `belowSpawnCap` 对 `liveActors` 做 `.filter().map()`。
     - **方案**：在 Tick 级或光环建筑变更时维护空间桶（或格网光环查表），复用静态/动态空间索引与预分配缓冲，消除 $O(A \cdot N)$ 全扫与临时数组分配。
   - **影响力与圣地（`influence.ts:55, 67-89, 193-197`）**：
     - `stepSacredSites` **每 Tick** 对每座圣地扫描全部 `roster.units`；`districts()` 在任意建筑变动时全量扫描建筑并线性调用 `countFriendly`（$O(B^2)$）。
     - **方案**：用粗粒度空间桶/格网查询替代圣地与区域建筑的全表扫描，并按安全节流或脏标记更新。
   - **贸易与城门自动开合（`trade-civic.ts:82, 205, 304-310`）**：
     - `stepTradeAndGatesSystem` **每 Tick** 为每座已建造完成的城门全量扫描 `roster.units`（$O(G \cdot U)$）；`assignTrade` / `townBell` 使用 `[...engine.entities.values()]` 展开全实体表。
     - **方案**：通过空间桶（或局部瓦片邻域索引）仅查询城门周边单位，取消无谓全实体集合拷贝。
   - **圣物与僧侣治疗（`relic-monk.ts:210-213, 261-273`）**：
     - 每 Tick 从 `roster.units` 过滤分配 `injured` 数组，再对每个空闲僧侣全表线性扫描所有伤员（$O(M \cdot I)$）。
     - **方案**：将伤员索引进复用空间格网或按 `4–5` Tick 节流配对（使用复用数组，零每 Tick 数组分配）。
   - **潜行反隐侦测（`tactics-m10b.ts:124-138`）**：
     - `isEntityVisible` 在每次潜行判定时线性遍历全部 `roster.sightSources`（被 `CombatFrame`、`getPlayerView`、`getRenderSnapshot` 等高频调用）。
     - **方案**：每 Tick 构建按阵营/视野半径分桶的侦测空间网格或局部单元格查表，把每次反隐查询降至 $O(1)$ 邻域格检索。
   - **M10a 驿站/繁荣度与文明钩子（`m10a-depth.ts:13-42, 144, 199-205`、`civ-hooks.ts:38-45, 141, 206, 211-230`）**：
     - `stepM10aDepth` 每 Tick 无条件遍历 `roster.units` 分配 `guards` 数组，再对每个驿站扫描全列表；`stepCivHooks` 每 Tick 为每个玩家过滤钩子并在 `periodicAura` 中全表扫描 `entities.values()`；`healNearby` 全扫 `liveActors`。
     - **方案**：先判 `waystations.length === 0` 早退 + 空间查询；在玩家/内容注册表侧缓存激活的 `CivHook` 掩码，并使用空间邻域查询替代 `entities.values()` 全扫。
   - **炮塔索敌与伤害计算分配（`combat.ts:65-77, 454-463, 643-664`）**：
     - `nearestTurretTarget` 直接线性扫描 `frame.enemiesOf(owner)`，**完全绕过 `CombatFrame` 空间哈希**（$O(T_{\text{turret}} \cdot E)$）；`damageAtTarget` 与 `attackDamage` 每次命中均创建 `{ ...armor }` / `{ ...damage }` 浅拷贝并调用 `Object.keys(...).sort()`。
     - **方案**：令 `nearestTurretTarget` 复用 `CombatFrame` 空间哈希（带最大射程裁剪）；改用零分配定点整型累计消除每次攻击的临时对象与键排序开销。
   - **经济采集人数统计与建造/枯竭重指派（`economy.ts:83, 95, 128, 187, 282, 316, 461`）**：
     - `countGatherers` 在每次 `findNearestSimilarResource` / `assignGatherTarget` / `nextCampResource` 内重新遍历 `liveGatherers` 并分配 `Map`；`findNearestDropOff` 在候选循环内直接跑 A*；资源枯竭/建成时全扫候选单位。
     - **方案**：单 Tick 一次统计或增量维护资源点采集人数；`findNearestDropOff` 先按曼哈顿/欧氏平方距离排序裁剪再做路径可达验证。
   - **城墙拓扑与胜利条件（`wall-topology.ts:27-35, 62-80, 109-119`、`victory.ts:50-58`）**：
     - `hasConnectorAt` 与 `findReplaceableWallOverlap` 线性扫描全部 `roster.buildings`；`victory.ts` 每 Tick 为每个玩家 `.some()` / `.filter()` 遍历 `actors`/`forces`/`sacredSites`/`wonders`。
     - **方案**：使用 $O(1)$ 瓦片建筑占用索引或局部区域查询；`victory.ts` 单遍遍历统计各阵营计数或基于活跃单位/建筑变更脏标记维护。

2. **引擎快照冗余计算（`packages/sim/src/engine/`）**：
   - `snapshot-builder.ts:287, 301, 430, 480`：`getRenderSnapshot` 再次调用 `computeInfluenceBonuses(engine)`（而 `TickPipeline` 当 Tick 刚算完 `this.bonuses`），且每次都无条件克隆整张 `fogGrid` 并全遍历 `computePowerRatings` / `computeStateHash`。
   - `production-phase.ts:32-34`：`launchTile` 在嵌套瓦片循环内全扫 `roster.mobile`。
   - **方案**：复用到 `TickPipeline` 已算出的 `bonuses` 避免重复扫表；`launchTile` 使用空间索引/占用格检查；在不改变对外契约与确定性哈希语义的前提下精简 `snapshot-builder` / `player-view` 临时对象分配。

3. **Nav 全局 `revision` 雪崩失活（`packages/sim/src/nav/`）**：
   - `nav-grid.ts:365-396`、`hpa-pathfinder.ts:269-272`、`flow-field.ts:172-175`、`choke.ts:144`、`movement.ts:291, 464, 481`：
     - 场上任意一棵树被砍倒或任意一格栅栏/农田/房屋落成，都会触发 `stampObstacle` 自增全局 `nav.revision`，导致：`HpaPathfinder` 清空全部 `256` 条缓存路径；`FlowFieldCache` 清空全部流场（每次重建在 `224x224` 上重新分配 ~200–400KB `Int32Array`/`Uint8Array` 并全图洪泛）；`MovementSystem` 对全图所有移动中单位触发重检。
   - **方案**：在 `NavGrid` 中引入**分块/Chunk 脏版本号（Chunk Revision）**：单格变化只递增受影响 Chunk（及边界邻接 Chunk）版本号；`HpaPathfinder` 仅失效经过脏 Chunk 的缓存路径；`FlowFieldCache` 池化复用 typed array 缓冲区并按路径/Chunk 脏域增量失效。

## 工程红线与约束

1. **100% 确定性**：严禁在 `packages/sim` 中引入 `Math.random()`、`Date.now()`、`performance.now()` 或依赖非确定性遍历顺序；所有几何/空间判定保持 `MILLI_TILE = 1000` 定点整数与 `entity.id` 稳定序 tie-breaker；`pnpm sim:arena --matches 2 --ticks 600` 与重放 `stateHash` 必须前后一致或 100% 确定性自洽（不可打破已有录像/测试不变量）。
2. **零硬编码内容分支**：严禁出现 `civId === ...` 或 `defId === ...` 特判。
3. **文件规范**：新增独立辅助模块（如空间哈希网格、流场缓冲池）严格控制在 **`≤ 450` 行**，已有文件不得膨胀突破 `800` 行；零遗留临时目录/文件。

## 严格文件写入边界（零重叠）

**仅允许修改 / 新增以下文件**：
- `packages/sim/src/systems/{building-auras,influence,trade-civic,relic-monk,tactics-m10b,m10a-depth,civ-hooks,combat,combat-spatial,wall-topology,economy,victory,movement,fog}.ts`（及同目录新增 `≤ 450` 行独立辅助模块）
- `packages/sim/src/engine/{tick-pipeline,production-phase,snapshot-builder,player-view,entity-lifecycle,entity-store,power-rating}.ts`
- `packages/sim/src/nav/{nav-grid,hpa-pathfinder,flow-field,choke,parked-path}.ts`（及同目录新增 `≤ 450` 行独立辅助模块）
- `packages/sim/tests/m23-compute-explosion.test.ts`（新增专项压测与回归单测：覆盖 600–800 单位 / 200+ 建筑 / `224x224` 地图下光环、圣地、城门、潜行、炮塔、流场/HPA 局部失效的确定性与耗时/调用次数不退化界限）

**严禁修改**：`packages/sim/src/ai/**`、`packages/data/**`、`packages/contracts/**`、`packages/client/**`、`tools/**`。

## 验收命令

1. `pnpm typecheck`
2. `pnpm vitest run packages/sim/tests/m23-compute-explosion.test.ts packages/sim/tests/m22-large-battle-perf.test.ts packages/sim/tests/sim-perf-determinism.test.ts packages/sim/tests/nav-perf-regression.test.ts packages/sim/tests/hpa-route-cache.test.ts`
3. `pnpm sim:arena --matches 2 --ticks 600`（全部确定性哈希校验通过）
4. `pnpm squad:status`（确认 0 大文件告警、0 临时文件告警）

完成后请简洁回报：每项 $O(N^2)$ 与 Nav 缓存雪崩的改造摘要、600+ 单位场景单 Tick CPU 对比数据，以及上述全部验收命令通过结果。
