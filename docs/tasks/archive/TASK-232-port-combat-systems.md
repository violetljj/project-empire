# TASK-232 · 模拟核移植：战斗、攻城与野生动物

状态：已验收，2026-12-02 归档。攻城战与 30 场 `balance:lab` 对撞一致，千对千战斗耗时已报告。负责人：Codex。通用规则见 [ARCHITECTURE §3.3](../../ARCHITECTURE.md)。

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
- 同机无编译器时，逻辑核 0–3 复测两轮，双方仍逐 tick 一致，末摘要为 `1632811528`。Rust 744.23–759.55 TPS、P99 2.298–2.597 ms、最大值 6.163–6.191 ms，两轮均为 0/120 tick 超过 12.5 ms。TS 989.04–1,041.68 TPS、P99 6.431–7.274 ms、最大值 29.536–30.468 ms，两轮各有 1/120 tick 超预算。此次样本仅计战斗阶段。ARCHITECTURE §3.6 的 14.1–14.5 ms 计入千人以上实战的整条 tick 管线。
- ARCHITECTURE §3.6 的扩编双桥实战也用 Rust 全管线重放了 1,800 tick。冻结 TS 指令、无实时 AI 与快照时，Rust 千人以上 794 tick 平均 12.025 ms、P99 29.332 ms、最大 68.784 ms，304 tick 超过预算。首差在第 52 个边界，存活单位范围 Rust 为 812–1152、TS 为 803–1152。此样本定位性能开销，整局一致后再做同口径比较。
- 补齐普通攻击目标和攻地指令后，120 tick 的指令夹具、原攻城和圣物僧侣夹具及 30 场 `balance:lab` 对照均通过。黑林的边界 1316、六国中局的边界 199 和六国种子 `216001` 的边界 2288 通过全状态对照。
- 最新扩编双桥 1,801 个边界哈希一致，末哈希 `2097094330`，存活单位均为 803–1152。双方采用固定指令，只计模拟核心。无编译器时首轮 1800 tick 的 Rust 吞吐 124.8 TPS、P99 20.752 ms、最大 54.821 ms，TS 162.2 TPS、P99 15.082 ms、最大 98.446 ms。超过千人的 816 tick 中，Rust 平均 10.209 ms、P99 24.705 ms、213 tick 超过 12.5 ms，TS 平均 7.973 ms、P99 17.465 ms、48 tick 超过预算。§3.6 的 TS 14.1–14.5 ms 包含增量快照。

固定指令的 TS 复测使用 `node tools/sim-parity/replay-profile.mjs <command-tape.json>`，Rust 使用 `economy-profile` 读取同一份指令带。两边在计时区间外校验每一个 `stateHash`。
