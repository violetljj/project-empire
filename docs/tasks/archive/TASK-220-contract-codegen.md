# TASK-220 · 契约自动生成：Zod 到 Rust

状态：待派发，可立即开工。负责人：Codex。依据：[ARCHITECTURE §3.2](../../ARCHITECTURE.md)。

## 目标

迁移期间，跨语言契约只维护 `packages/contracts` 里的 Zod 一份，Rust 类型自动生成，避免两边手工同步出错。

1. 新建 `tools/contract-gen/`：
   - Zod Schema 导出成 JSON Schema（用 Zod 4 自带的 `z.toJSONSchema`，或同等工具）；
   - 再用 `typify` 等工具生成 Rust serde 类型，写入 `crates/empire-contracts/src/generated/`。
2. 覆盖范围：`SimCommand`、`SimEvent`、`RenderSnapshot` 及子类型、`PlayerHudState`、`MapDocument`、`ContentPack`、`ReplayDocument`、`AssetManifest`、联机消息（`multiplayer.ts`）。
3. 生成结果必须能用：
   - 可辨识联合（`type` 字段）生成 `#[serde(tag = "type")]` 枚举；
   - 可选字段生成 `Option` 并跳过 `None`；
   - 整数生成 `i32`/`u32`，不要生成 `f64`；
   - 命名符合 Rust 习惯，同时通过 `serde(rename)` 保持 JSON 字段名不变。
4. 往返测试：用现有 TS 测试夹具和录像里的真实数据（例如 `empire-native/bench/fixtures/*.replay.json`），做 TS 序列化 → Rust 反序列化 → Rust 序列化 → 与原 JSON 逐字段比较。
5. 加命令 `pnpm contracts:gen`；`pnpm verify` 增加一项检查：Zod 改了但生成文件没更新时报错。
6. TASK-217 完成后，把 `crates/empire-contracts/src/map.rs` 的手写类型换成生成版，并保证 TASK-217 的对照测试依然通过。

## 文件边界

- Allowed：`tools/contract-gen/**`、`crates/empire-contracts/src/generated/**`、`crates/empire-contracts/Cargo.toml`、`crates/empire-contracts/src/lib.rs` 中的 `mod generated` 导出，根 `package.json` 中新增的脚本，`tools/verify-hub` 中新增的那一项检查，本工单。第 6 条额外允许改 `src/map.rs`。
- Forbidden：`packages/contracts/src/**`（Zod 是源头，有问题提给主代理）、`crates/empire-sim/**`、`crates/empire-client/**`。

## 验收

- `pnpm contracts:gen` 生成的结果可以复现；`cargo clippy --workspace -- -D warnings` 通过。
- 所有覆盖类型的往返测试通过。
- 按工单格式提交并推送。

## 实测

- 用 Zod 3 兼容的 JSON Schema 导出器生成 88 个定义和 10 个文件。`pnpm contracts:gen --check` 通过，故意使生成的 Schema 过期时会打印路径并退出 1，恢复原字节后重新通过。
- 覆盖录像、活跃快照、地图、资产清单、125 个实体定义和现有中继夹具。黑林隘道的历史录像中有 77 条 `move` 目标携带完整城镇中心视图。现有 TS `ReplayDocumentSchema.parse` 会剥掉 `x/y` 之外的 539 个多余字段，生成的 Rust 类型按同一契约往返。
- `src/map.rs` 重导出生成的地图类型。切换后 80 张地图重新逐字段一致，独立 M1 的 Rust Clippy、单测和 WASM 编译通过。
