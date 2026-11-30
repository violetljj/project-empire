# TASK-217 · Rust 模拟核地基：契约、数学库与地图生成

状态：已派发 Codex 4。负责人：Codex（模拟核）。路线依据：[ARCHITECTURE §3](../../ARCHITECTURE.md) 的 M1 阶段。这是正式迁移的第一步，不是试点。

## 开工前

- `packages/sim` 从现在起冻结新功能，只修 bug（见 AGENTS.md 开头的决议）。
- `empire-native/` 停止开发。如果你手上有它未提交的改动，先按现状提交收口，再开始本工单。

## 目标

1. **工程骨架**：主代理已建好根目录的 Cargo workspace（成员为 `crates/*`）。新建 `crates/empire-sim`，开启 `#![forbid(unsafe_code)]`，权威状态里不出现浮点数，也不要因为 Bevy 或 glam 的浮点向量好用就把权威运算改成浮点。**`empire-sim` 不得依赖 Bevy、wgpu 或任何窗口和渲染库**，必须能独立运行、测试，并编译成 WASM。
2. **契约 crate**：在 `crates/empire-contracts/src/map.rs` 里先手写地图生成需要的类型（`MapDocument` 及其依赖），serde 序列化格式与 Zod Schema 一致。TASK-220 的契约自动生成完成后，由 TASK-220 把这些类型换成生成版，并保证本工单的对照测试依然通过。
3. **数学库移植**：`@empire/math` 的 `SeededRng`（Xoshiro128**）、查表三角函数、定点数运算、FNV-1a 哈希、空间网格，全部与 TS 版逐位一致。用 TS 生成的固定向量做单测，覆盖每个公开函数、多个种子、每组 1000 个以上的输出。
4. **内容加载**：`@empire/data` 的 `ContentPack` 仍是唯一真相源。导出脚本把编译后的注册表写成 JSON，Rust 端用 serde 读取。
5. **地图生成移植**：`packages/sim/src/mapgen`（20 个文件，约 3.7k 行），同样的模板和种子要输出逐字段一致的 `MapDocument`。
6. **对照工具** `tools/sim-parity/`：一条命令跑完"TS 生成 → Rust 生成 → 逐字段比较"，不一致时打印第一个不同的字段路径，附 README。以后各子系统的逐 tick `stateHash` 对照也放在这里，可借鉴 `empire-native/bench/oracle-*.mjs`。
7. **移植方案**：写进 `docs/ARCHITECTURE.md` §3.5，控制在 40 行以内。内容包括：
   - 剩余子系统的移植顺序；
   - 世界状态在 Rust 里的组织方式；
   - 确定性并行的做法；
   - 渲染侧如何读取双缓冲世界状态（与主代理的 `empire-client` 对接的接口草案）；
   - AI 是否随同移植；
   - 性能预算：20 TPS 的 4 倍速下每 tick 只有 12.5 ms。之后每个子系统验收时，都要报告高倍速下的吞吐量和尾部耗时（P99、最大值）。
8. **每 tick 开销拆分**：用现有 TS 版在黑林隘道和六国乱世中盘各跑一次，按子系统列出每 tick 的耗时，包括寻路、避障、空间查询、战斗、迷雾、AI 和快照构建。这份数据用来决定移植后优先并行化哪些子系统，写进 §3.5。

## 文件边界

- Allowed：`crates/empire-sim/**`、`crates/empire-contracts/**` 中的地图类型、根 `Cargo.toml` 的 `[workspace.dependencies]`、`tools/sim-parity/**`、`docs/ARCHITECTURE.md` §3.5、本工单，以及收口提交 `empire-native/**`。
- Forbidden：`packages/**` 源码（导出脚本放在 `tools/sim-parity/`）、`crates/empire-client/**`、TASK-213 和 TASK-215 的文件。

## 验收

- `cargo clippy --workspace -- -D warnings` 与 `cargo test --workspace` 通过。
- `tools/sim-parity`：16 个地图模板 × 每个 5 个种子，`MapDocument` 全部逐字段一致。
- 报告 Rust 与 TS 生成同一张图的耗时对比。
- `pnpm verify` 仍然通过。按工单格式提交并推送；通过后归档本工单，并派发 M2 工单。

## 实测

- Rust 与 TS 各自生成 16 个模板 × 5 个种子。默认尺寸覆盖 80–224 瓦片，玩家数覆盖 2/3/4/6/8，完整 `MapDocument` 为 80/80 逐字段一致。另通过紧凑黑林小图的对照。
- 80 张图生成中位数为 TS 16.59 ms、Rust release 4.24 ms。对同一张黑林隘道（96×96、4 人、种子 42）重复 12 次是 12.52 ms 和 3.27 ms。输入导出、JSON 传输与对照不计时。
- 四个种子各 1,024 份 TS 固定向量，覆盖定点数、PRNG、FNV-1a、查表三角函数与空间格。`empire-sim` 以库形式通过 `wasm32-unknown-unknown` 编译。移植入口和复测指令见 [sim-parity](../../../tools/sim-parity/README.md)。
- TS PRNG 对完整 i32 闭区间请求 `nextInt` 时会把跨度截成 0，返回 `NaN`。Rust `try_next_int` 保留消耗一次随机数的语义，并以 `None` 表达该边界。RMS 用到的区间都有确定的整型结果。
