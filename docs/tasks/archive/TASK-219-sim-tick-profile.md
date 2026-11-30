# TASK-219 · 模拟核每 tick 开销拆分

状态：待派发，可立即开工。负责人：Codex。依据：[ARCHITECTURE §3](../../ARCHITECTURE.md)。

## 目标

迁移前先测清楚，每个 tick 的时间都花在哪里。这份数据决定移植后优先并行化哪些子系统，也是 Rust 版的性能基线。只读 TS 版，不修改模拟逻辑。

1. 新建 `tools/sim-profile/`：在 `TickPipeline` 外部按阶段计时，用 monkey-patch 或包装函数实现，不改 `packages/sim` 源码。阶段至少包括：指令分发、移动与寻路、ORCA 与接触、空间索引、经济与生产、战斗、迷雾、AI 决策（按四层分开）、胜利与外交、快照构建。
2. 场景：
   - 黑林隘道 3v3，tick 7180 前后各 2 分钟；
   - 六国乱世中局（`MIDGAME_TICKS` 快进后跑 5 分钟）；
   - 一个 1000 单位以上的大会战（可以用沙盒场景加 `debug_spawn_entity` 构造）。
3. 输出：每个阶段每 tick 耗时的平均值、P50、P99、最大值；单位数与耗时的关系曲线；4 倍速下每 tick 12.5 ms 预算的达标情况。
4. 结论写进 `docs/ARCHITECTURE.md` §3.6（20 行以内）：排出最贵的 5 个阶段，标出哪些天然适合多核并行。
5. 用法写进 `tools/sim-profile/README.md`，以后用同一套口径测 Rust 版。

## 文件边界

- Allowed：`tools/sim-profile/**`、`docs/ARCHITECTURE.md` §3.6、本工单。
- Forbidden：`packages/**` 源码、`crates/**`。

## 验收

- 一条命令跑出三个场景的报告，可重复，同一台机器上两次结果偏差小于 10%。
- 按工单格式提交并推送。

## 实测

三个场景每轮共 12,600 tick。固定 4 个 P 核、以 16 tick 交错双轮后，末状态哈希逐场一致，总均值轮间偏差 1.2%、1.5%、1.7%，P99 偏差不超过 3.1%。常规串行复测均值偏差达 11.5%–28.8%，有 CPU 调度漂移。场景表与移植优先级见 [ARCHITECTURE §3.6](../../ARCHITECTURE.md#36-typescript-每-tick-性能基线)，运行方式见 [sim-profile](../../../tools/sim-profile/README.md)。
