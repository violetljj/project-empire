# TASK-217 · Rust 模拟核地基：数学库与地图生成第一刀

状态：待派发，等用户确认。负责人：Codex（模拟核）。路线依据：[ARCHITECTURE §3](../ARCHITECTURE.md) 的 P1b 阶段。

## 目标

建立 Rust 模拟核的工程骨架，用 TS 版作对照，证明"逐位一致"的移植方法可行。第一刀只做数学库和 RMS 地图生成（`packages/sim/src/mapgen`，20 个文件，约 3.7k 行），不碰 tick 管线、单位和 AI。

1. **工程骨架**：在仓库根目录建 Cargo workspace，成员写成 `crates/*` 通配，这样 TASK-218 的 `crates/empire-client` 不用改这个文件；`empire-native` 保留自己的 workspace，不并入。新建 crate `crates/empire-sim`，开启 `#![forbid(unsafe_code)]`，模拟逻辑里不允许出现浮点数。
2. **数学库移植**：`@empire/math` 的 `SeededRng`（Xoshiro128**）、查表三角函数、定点数运算、FNV-1a 哈希，与 TS 版逐位一致。用 TS 生成的固定向量做 Rust 单测，覆盖每个公开函数、多个种子、各 1000 个以上的输出。
3. **内容加载**：`@empire/data` 的 `ContentPack` 仍是唯一真相源。加一个构建步骤把编译后的注册表导出成 JSON，Rust 端用 serde 读取，地图生成需要的类型先手写。
4. **地图生成移植**：输入同样的模板和种子，输出的 `MapDocument` 与 TS 版逐字段一致。
5. **对照工具**：`tools/sim-parity/`，一条命令跑完"TS 生成 → Rust 生成 → 逐字段比较"，不一致时打印第一个不同的字段路径。
6. **移植方案文档**：写进 `docs/ARCHITECTURE.md` §3.5，控制在 40 行以内。内容包括：
   - 后续子系统的移植顺序；
   - 世界状态在 Rust 里的组织方式（ECS 还是结构体数组）；
   - 怎样做确定性并行（固定分块，按顺序归约）；
   - WASM 版怎样替换现有 Worker 里的 TS 模拟核；
   - 逐 tick 哈希对照的方法，可借鉴 `empire-native/bench/oracle-*.mjs`。

## 核心约定

- 确定性红线照旧：不用系统时间，不依赖哈希表的遍历顺序；如需 `HashMap`，用固定哈希器，并且不遍历它来驱动逻辑。
- TS 版是对照基准。移植中如果发现 TS 版本身有 bug，先记录下来，不要顺手修。

## 文件边界

- Allowed：`Cargo.toml`（根）、`crates/empire-sim/**`、`tools/sim-parity/**`、`docs/ARCHITECTURE.md` §3.5、本工单。
- Forbidden：`packages/**` 的源码（导出 JSON 的构建脚本除外，它要放在 `tools/sim-parity/`）、`empire-native/**`、`crates/empire-client/**`。

## 验收

- `cargo test -p empire-sim` 通过，`cargo clippy -- -D warnings` 无警告。
- `tools/sim-parity`：16 个地图模板 × 每个 5 个种子，`MapDocument` 全部逐字段一致。
- 报告 Rust 与 TS 生成同一张图的耗时对比。
- `pnpm verify` 仍然通过。按工单格式提交并推送。
