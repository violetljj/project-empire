# TASK-233 · 模拟核移植：外交、终局、胜利与文明机制

状态：第二批，TASK-229 的公共接口可用后开工。负责人：Codex。通用规则见 [ARCHITECTURE §3.3](../ARCHITECTURE.md)。

## 范围（TS 源：`packages/sim/src/systems/`，约 1.7k 行）

- `diplomacy`、`terms`、`war-weariness`、`victory`
- `abilities-edicts`、`civ-hooks`
- `fog`（权威迷雾：每个玩家的可见、已探索状态）

## 重点

- 迷雾计算可能是开销大头（见 TASK-219），可以按玩家并行。
- 终局调参（看板待办）在本工单验收后，于 Rust 版里另开工单处理。

## 验收

- 函数级对照全部通过；终局审计 `sandbox-audit --endgame` 的三个种子，Rust 版结果与 TS 版一致。
