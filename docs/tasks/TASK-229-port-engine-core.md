# TASK-229 · 模拟核移植：引擎核心

状态：第二批，TASK-217 接口设计合入后开工。负责人：Codex。通用规则见 [ARCHITECTURE §3.3](../ARCHITECTURE.md)。**这是第二批的关键路径**，其他移植工单都依赖它定下的公共接口。

## 范围（TS 源：`packages/sim/src/engine/`，17 个文件约 4.9k 行，加上 `engine.ts`、`types.ts`）

1. **实体存储与生命周期**：`entity-store`、`entity-lifecycle`；稳定的实体 ID 分配。
2. **指令**：`command-dispatcher`、`order-queue`、`unit-orders`、`debug-commands`。
3. **tick 管线**：`tick-pipeline`、`movement-phase`、`production-phase`；各子系统按固定顺序挂进来，没移植完的子系统先用空实现占位。
4. **视图**：`player-view`（AI 只能读迷雾过滤后的视图）、`snapshot-builder` 和 `incremental-snapshot` 改写成渲染视图，接 TASK-223 的 `SimRunner`。
5. **对局装配与统计**：`match-setup`、`match-analytics`、`power-rating`、`endgame-state`。
6. **stateHash 与录像**：哈希算法与 TS 版逐位一致；录像读写。

## 公共接口归属

本工单负责实体存储、tick 管线和渲染视图这三套公共接口。其他移植工单需要改动时，向本工单提出。

## 验收

- 空子系统下，开局装配后的 stateHash 与 TS 版逐 tick 一致，跑 600 tick。
- 接上 TASK-223 的宿主后，桌面客户端能按 20 TPS 推进一局空对局。
