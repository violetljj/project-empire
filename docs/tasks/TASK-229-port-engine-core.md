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
- 旧记录的计时范围不同。Rust 执行核心阶段，吞吐 10,244–46,028 tick/s、P99 0.472–0.515 ms、最大值 11.242–182.540 ms。TS 的管线主体为空，吞吐 236,474 tick/s、P99 0.0827 ms、最大值 0.7855 ms。
- 同一份空开局在 Ultra 7 251HX 的逻辑核 0–3 复测三轮。开跑前整机 CPU 连续三次为 13%、5%、6%，各轮前后均无编译器。967 实体、人口 10，预热 200 tick 后采 2,400 tick，末哈希均为 `3475568073`。Rust 为 77,119–81,366 tick/s、P99 0.145–0.239 ms、最大值 0.500–0.765 ms。TS 恢复驻军、迷雾和统计后为 278,090–294,500 tick/s、P99 0.097–0.161 ms、最大值 0.652–0.844 ms。两边无 tick 超过 4 倍速的 12.5 ms 预算。TS 在完全置空管线的复测为 335,650–346,430 tick/s。
- Rust 平均每 tick 的主要开销为驻军扫描 2.23–2.48 µs、战前和兵团统计合计 3.20–3.31 µs、队列和迷雾合计 2.94–3.15 µs、末尾统计和录像合计 4.03–4.17 µs。Rust 在这些阶段从实体存储扫描候选。TS 用分类名册限缩扫描，并复用静态资源的哈希后缀。该场景 Rust 三轮最高值均出现在每 100 tick 的录像校验点。[复现命令](../../tools/sim-parity/README.md)
- 客户端从 `HostRuntime::sample_view()` 取得相邻 tick 的 `WorldView` 和插值系数。实体按 ID 配对，`model_ids[model_index]` 对应模型。本席控制及 HUD 读取同一发布边界的 `player_view`。[宿主约定](../ARCHITECTURE.md#37-桌面-simrunner-约定)
- 桌面开发构建通过真实宿主测试。20 TPS 时钟连续发布相邻 tick，本席视图的 tick 与发布边界一致，两份视图共享静态地图，录像返回正确的开局校验点。
- 六国种子 `216001` 在边界 1212 因渔船木材价格发生分叉。TS 的 `Math.round(75 * 0.82)` 返回 61，十进制有理数舍入则是 62。Rust 用整数运算重现输入系数及中间结果的二进制舍入，仍以定点数保存属性。函数夹具、引擎 601 个边界和本局前 1,213 个边界均通过。
- 同一终局种子的边界 10426 命中僧侣接令后残留的行军状态。僧侣接受治疗、转化或圣物指令时取消原行军，圣物夹具及该局从开场到 10426 的 10,427 个边界通过。
