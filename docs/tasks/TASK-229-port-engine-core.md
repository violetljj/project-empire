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

## 阶段记录

- 空管线对照使用 80×80 平原上的两个席位，真实 TS 引擎完成装配和指令分发。601 个边界哈希、6 个录像校验点和 5 批指令全部对齐，覆盖授予资源、集结点、占格出生、重复 ID 击杀和升代。[复现命令](../../tools/sim-parity/README.md)
- 最新夹具加入空对局仍会运行的驻军、迷雾和赛后统计。两席 `PlayerView` 的实体投影、公开军力，以及完整 `MatchAnalytics` 均通过对照。Rust 录像经过 JSON 往返，从 tick 249 续跑至 600，与连续运行一致。故意修改 tick 200 校验点后，播放器定位并拒绝该分叉。
- Ultra 7 251HX、967 实体、总人口 10。预热 200 tick 后各取 2,400 样本，Rust 四轮空引擎吞吐 10,244–46,028 tick/s、P99 0.472–0.515 ms、最大值 11.242–182.540 ms。TS 同开局替换掉管线后的样本为 236,474 tick/s、P99 0.0827 ms、最大值 0.7855 ms。Rust 仍执行核心迷雾、驻军和命令队列，两组开销范围不同。
- 客户端从 `HostRuntime::sample_view()` 取得相邻 tick 的 `WorldView` 和插值系数。实体按 ID 配对，`model_ids[model_index]` 对应模型。本席控制及 HUD 读取同一发布边界的 `player_view`。[宿主约定](../ARCHITECTURE.md#37-桌面-simrunner-约定)
