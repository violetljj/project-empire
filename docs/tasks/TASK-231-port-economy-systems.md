# TASK-231 · 模拟核移植：经济与城建

状态：第二批，TASK-229 的公共接口可用后开工。负责人：Codex。通用规则见 [ARCHITECTURE §3.3](../ARCHITECTURE.md)。

## 范围（TS 源：`packages/sim/src/systems/`，约 2.4k 行）

- `economy`、`production`、`gather-assignments`、`trade-civic`、`building-auras`、`building-tiles`
- 城墙：`wall-topology`、`wall-battlements`
- `seasons`、`influence`、`area-index`

## 验收

- 函数级对照全部通过。
- 只开经济的 1v1 对局（AI 只发展、不出兵）跑 10 分钟，与 TS 版逐 tick 一致；8 个文明各跑一局。
