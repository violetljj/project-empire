# TASK-231 · 模拟核移植：经济与城建

状态：已验收，2026-12-02 归档。八国各 12,000 tick 经济录像共 96,008 个边界哈希一致。负责人：Codex。通用规则见 [ARCHITECTURE §3.3](../../ARCHITECTURE.md)。

## 范围（TS 源：`packages/sim/src/systems/`，约 2.4k 行）

- `economy`、`production`、`gather-assignments`、`trade-civic`、`building-auras`、`building-tiles`
- 城墙：`wall-topology`、`wall-battlements`
- `seasons`、`influence`、`area-index`

## 验收

- 函数级对照全部通过。
- 只开经济的 1v1 对局（AI 只发展、不出兵）跑 10 分钟，与 TS 版逐 tick 一致；8 个文明各跑一局。

## 阶段记录

- 六项 TS 函数及结算夹具通过。无停战的 Aegis 首 tick 隔离对照在建筑光环、影响力、经济、贸易与生产结束后均为 `2662210904`，后续战斗、野生动物和移动阶段改变了整局哈希。
- 八个文明各用 TS 生成 12,000 tick 的经济指令录像。补齐实付科技价格的哈希语义并修正宽桥栏杆端点后，同一版 Rust 回放了八局，96,008 个边界哈希全部一致。
