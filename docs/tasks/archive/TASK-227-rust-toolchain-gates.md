# TASK-227 · 把 Rust 接入验收门禁与工具链

状态：已验收并归档。负责人：Codex。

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

## 实测与选择

- `cargo desktop-dev-build --bin empire-client --locked --jobs 6` 复用 `target/`。在 Windows x64、rustc 1.100.1、Bevy 0.20.1 和默认 MSVC 链接器下，依赖预热后改一行窗口标题，仅重编 `empire-client`，实测 5.677 秒（含 Cargo 包缓存锁等待）。`dumpbin` 确认客户端加载 `bevy_dylib.dll`。
- 开发版保留 Cargo 增量缓存，`desktop-dev` 按需开启。它将 Bevy 链接与客户端迭代分开。Windows x64 的默认链接器设为 Rust 工具链自带的 `rust-lld`，原生发行打包显式用 MSVC `link.exe` 和静态 Bevy。sccache 缓存对增量单元与最终链接有限制，当前工具链直接复用两条通道。
- 切换到 `rust-lld` 23.1.5 后首轮依赖构建为 20 分 18 秒。用同一客户端快照和命令，绑定编号 8、9 的 P 核逻辑处理器，预热后改一行窗口标题三次，墙钟时间分别为 10.778、6.858、6.001 秒，中位数 6.858 秒。三次均只重编 `empire-client`，无 Cargo 锁等待，达到 20 秒目标。`dumpbin` 确认输出仍加载 `bevy_dylib.dll`。
- `verify:fast` 运行全仓类型检查，`verify` 的 Rust Clippy 与 Rust 测试按顺序占用客户端通道，TS 门禁同时运行。独立告警用例触发 `-D warnings` 退出码 101，移除告警后退出 0。`contracts:check` 校验生成文件同步，`squad:status --files --owner codex` 按 crate 计数并标出桌面模块归属。
- 取消门禁时按启动记录中的存活 PID 结束本次启动的进程树。Windows 与 Linux 分支的模拟检查均通过。主代理的独立编译目录和通道见工具手册 G 节。
- 链接器切换前的独立工作区 `pnpm verify` 通过 10/10。Rust Clippy 和 workspace 测试均通过，TS 共 176 个测试文件、1,356 项通过、4 项跳过。
