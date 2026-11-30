# TASK-232 · 模拟核移植：战斗、攻城与野生动物

状态：第二批，TASK-229 的公共接口可用后开工，需要 TASK-230 的空间查询。负责人：Codex。通用规则见 [ARCHITECTURE §3.3](../ARCHITECTURE.md)。

## 范围（TS 源：`packages/sim/src/systems/`，约 2.8k 行）

- `combat`、`combat-spatial`、`tactics-m10b`、`m10a-depth`、`siege-deployment`
- `relic-monk`（转化与圣物）
- `wildlife`、`wildlife-neighbors`

## 重点

- 大会战是性能的峰值场景。目标选择和伤害结算要设计成可并行的形式：先并行算出意图，再按实体 ID 顺序结算。

## 验收

- 函数级对照全部通过；`siege_battle` 场景和 `balance:lab` 的兵种对撞结果与 TS 版一致。
- 1000 对 1000 会战，4 倍速下每 tick 的战斗耗时报告。

## 阶段记录

- Rust release 的隔离单兵对撞 100 tick、圣物与僧侣 120 tick、野生动物 200 tick 和 1000 对 1000 的战斗阶段 120 tick，逐 tick 投影哈希与 TS 一致。
- 最新 `siege_battle` 对齐 120 tick 的战斗投影，最终摘要 `4287473103`。`balance:lab` 的 30 场默认兵种对撞均对齐胜负、结算 tick、剩余血量和存活数。
- Ultra 7 251HX 的两千单位对照在 120 tick 内保持两千存活单位。Rust 267.28 TPS、P99 7.2264 ms、最大值 194.3204 ms，1 个 tick 超 12.5 ms。TS 175.40 TPS、P99 121.595 ms、最大值 263.645 ms，4 个超限。保留开局样本与并行构建时的尖峰。
