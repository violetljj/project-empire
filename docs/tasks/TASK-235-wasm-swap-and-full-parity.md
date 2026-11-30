# TASK-235 · 整局对照与浏览器版换用 Rust 模拟核

状态：第二批收尾，TASK-229 至 TASK-234 全部完成后开工。负责人：Codex。通用规则见 [ARCHITECTURE §3.3](../ARCHITECTURE.md)。

## 目标

1. **整局对照**：`tools/sim-parity` 批量跑全部沙盒场景、16 张地图、8 个文明的对局和现有录像夹具，Rust 版与 TS 版逐 tick stateHash 一致。不一致时自动二分，定位第一个分叉的 tick 和子系统。
2. **WASM 版**：`empire-sim` 编译成 WASM，替换浏览器版 Worker 里的 TS 模拟核，接口保持 `SimCommand` 进、`RenderSnapshot` 出。浏览器版从此跑在 Rust 上，等于又一次整体验收。
3. **工具链切换**：`sim:arena`、`balance:lab`、`replay:doctor` 改为调用 Rust 版（原生或 WASM）。
4. **解冻**：通过后，TS 模拟核正式退役，不再维护。此后的玩法改动全部在 Rust 版里做，第一项就是终局调参。

## 验收

- 整局对照 0 分叉；浏览器版 `pnpm verify` 和 `pnpm qa:visual` 通过。
- 报告 Rust 原生版、WASM 版与 TS 版在同一局里的每 tick 耗时对比。
