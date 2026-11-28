# TASK-198 — M22 路线 A（1 线）：4v4 极限大军团模拟核 2×–3× 性能突破（100% 确定性）

## 背景与实测诊断数据

我们在 M21 编译态下实测了 `4v4 404 单位 + 140 建筑（160×160 河道图）` 帝王混战压测，并采集了 V8 函数级 CPU 火焰图，定位到 4 个真实热路径瓶颈：
- 当前成绩：`avg = 7.02 ms/tick`，`P50 = 6.75 ms`，`P95 = 11.86 ms`，`P99 = 16.07 ms`，`MAX = 19.59 ms`（在 4× 加速或 8 人 600–800 单位大后期会跌破实时预算）。
- **实测热点 TOP 清单**：
  1. **`wildlife.ts` 竟然吃掉 4v4 战争总 CPU 的 `12.2%`**：`stepWildlifeSystem` (`7.2%`) + `separateWildlife` (`4.0%`) + `nearestUnit` (`1.0%`) —— 全图静止吃草或远离战斗的绵羊/鹿/狼/野猪每 tick 都在跑昂贵的分离与最近单位扫描！
  2. **`SpatialHashGrid.sortIds` + `queryRadius`（`4.1%`）+ GC（`1.8%`）**：每 tick 数百次空间查询反复分配新数组再排序，产生高频短命数组分配与 GC 抖动。
  3. **`movement.ts`（`9.0%`）+ `orca.ts`（`5.9%`）+ `contact.ts`（`2.3%`）+ `parked-path.ts`（`2.4%`）+ `yield-motion.ts`（`1.0%`）**：大量静止待命/采集中/远离拥堵区的单位仍高频执行局部避障与接触扫描。
  4. **`combat.ts` / `entity-store.ts` / `getDefForEntity`**：热循环重复构建 `sightSources` 或重复双层 Map 查找。

## 核心改造目标

1. **野生动物确定性低频/休眠调度（目标将 wildlife 开销从 12.2% 压至 `< 1.5%`）**：
   - 保持 100% 确定性（严禁 `Math.random` / `Date.now`，严禁改变羊群防穿模、猛兽追击、斥候夺羊、野猪反击等全部既有单测语义）。
   - 对非追击/非受击/非奔逃/无近距离活动单位的静止或漫步野生动物，采用确定性分槽更新（例如基于 `entity.id % N` 或空间早停），跳过冗余全量 `separateWildlife` 与 `nearestUnit` 扫描；有玩家单位逼近、受击、被驯化赶羊或猛兽接敌时立刻全频唤醒。
2. **空间索引零分配热路径（`packages/math/src/spatial.ts`）**：
   - 保留现有 `queryRadius` 公共签名与升序确定性返回语义，新增零分配 `queryRadiusInto(xMilli, yMilli, radiusMilli, out: EntityId[])`（或等价复写接口），并在 `movement` / `combat` / `wildlife` 热路径中复用持久 scratch 数组，彻底砍掉每 tick 数千个短命数组分配。
3. **大军团移动/ORCA/接触解算加速**：
   - 对处于稳定静止/驻扎/独立采集且周围无移动近邻的单位引入确定性快路径跳过无效 ORCA/接触解算；
   - 优化 `EntityStore` 中的 `sightSources` 等热路径视图缓存与 `combat-spatial.ts` / `movement-phase.ts` 的临时分配。
   - **注意**：完全保留所有现有公开接口签名与 `MapDocument` / `RenderSnapshot` 契约，不得引入任何非确定性。
4. **新增大军团性能与确定性回归单测**：
   - 新增 `packages/sim/tests/m22-large-battle-perf.test.ts`：验证 4v4 / 大规模多兵种混战下的双跑 100% 确定性 `stateHash` 一致性、零野生动物/防穿模回归，并输出压测基准耗时（目标 4v4 400+ 单位 `avg ≤ 3.5 ms/t`、`P99 ≤ 8.5 ms/t`）。

## 严格文件写入边界（零重叠）

**仅允许修改 / 新增以下文件**：
- `packages/math/src/spatial.ts` 及 `packages/math/tests/**`
- `packages/sim/src/systems/wildlife.ts`、`packages/sim/src/systems/wildlife-neighbors.ts`
- `packages/sim/src/systems/movement.ts`、`packages/sim/src/systems/combat.ts`、`packages/sim/src/systems/combat-spatial.ts`
- `packages/sim/src/nav/orca.ts`、`packages/sim/src/nav/contact.ts`、`packages/sim/src/nav/parked-path.ts`
- `packages/sim/src/engine/entity-store.ts`、`packages/sim/src/engine/movement-phase.ts`
- `packages/sim/tests/m22-large-battle-perf.test.ts`

**严禁修改**：`packages/sim/src/ai/**`、`packages/sim/src/mapgen/**`、`packages/sim/src/sandbox.ts`、`packages/data/**`、`packages/client/**`、`tools/**`。单文件不得超过 800 行。

## 验收命令

1. `pnpm verify:fast`
2. `pnpm vitest run packages/math/tests/ packages/sim/tests/wildlife.test.ts packages/sim/tests/hostile-wildlife.test.ts packages/sim/tests/navigation.test.ts packages/sim/tests/nav-perf-regression.test.ts packages/sim/tests/m22-large-battle-perf.test.ts`
3. `pnpm sim:arena --matches 2 --ticks 600`

完成后请简洁回报：4v4 400+ 单位优化前后 `avg / P95 / P99 ms/tick` 实测对比、改动文件清单与测试通过情况。
