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
