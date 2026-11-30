# TASK-227 · 把 Rust 接入验收门禁与工具链

状态：待派发，可立即开工（小工单）。负责人：Codex。

## 目标

1. `pnpm verify:fast` 加入 `cargo check --workspace`；`pnpm verify` 加入 `cargo clippy --workspace -- -D warnings` 和 `cargo test --workspace`，与现有各项并行跑。
2. `pnpm squad:status` 加上 `crates/` 分区：统计各 crate 的改动文件数，并标出越界改动（按 AGENTS.md 第 1 节的分工）。
3. 编译提速：评估 sccache 或 mold 的替代方案，以及按 crate 拆分编译单元；Bevy 开发模式开启动态链接特性（`bevy/dynamic_linking`，只在开发时用）。目标是改一行 `empire-client` 代码后的增量编译不超过 20 秒，实测数据写进本工单。
4. 在 `docs/DEV_TOOLKIT.md` 新增 G 节"Rust 工具链"，写清环境要求、常用命令和提速设置。

## 文件边界

- Allowed：`tools/verify-hub/**`、`tools/squad-status/**`、`.cargo/config.toml`、`docs/DEV_TOOLKIT.md` 的 G 节、本工单。
- Forbidden：各 crate 的源码。

## 验收

- `pnpm verify` 在 Rust 代码有 clippy 警告时会失败，修好后通过。
- 按工单格式提交并推送。
