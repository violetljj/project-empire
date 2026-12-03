# TASK-260 · 长局验收提速

状态：2026-12-04 验收归档，`7f3e0601`。受袭十局 1,028 秒降到 123 秒，P1 五种子 127 秒降到 36 秒，跑满全程的局逐局哈希不变；入口脚本 `tools/long-match-gates.ps1`，并行池在 `crates/empire-sim/tests/support/long_matches.rs`。种子 1000 一局 131 秒，阶段占比最高为 Movement 15.7%、Combat 15.6%、Wildlife 14.2%，分布平，没有单一热点（明细 `tmp/task-260/phase-timing.md`）。整轮门禁仍约 23 分钟，大头是冻结规则里黑林 3v3 一条 54,000 tick 单独跑 760 秒，另有回放器单独编译（`fixed-rules.mjs` 写死 `--jobs 6`）。以下为派发时原文。

状态：2026-12-04 派发，给 TASK-251 线程，合入 `105a0a7b` 后先做本单，再接 TASK-259（259 要跑的长局最多，先提速先受益）。负责人：Codex（模拟与工程）。

## 为什么

TASK-251 收尾轮一轮门禁从 22:48 跑到 23:57，约 70 分钟。实测耗时：

| 环节 | 耗时 | 原因 |
| --- | ---: | --- |
| `slice_match` 受袭组十局 | 1,028 s | `seeds.chunks(2)`：18 核机器一次只跑 2 局；重放接在原局后面串行跑，拖住整批 |
| empire-host release 编译 | 5 分 08 秒 | 门禁脚本设了 `CARGO_BUILD_JOBS=2`；各门禁族分别编译，排队等锁 |
| P1 五种子 | 127 s | `for seed in 1..=5` 串行 |
| 单局 45 分钟（54,000 tick） | 2.4–5 分钟 | 单线程每 tick 约 3–5 ms，AI 只占 0.1–0.3 ms，大头在模拟核 |

受袭组只判“袭击后五分钟内恢复”，在第 13 分钟左右就有结论，却每局跑满 45 分钟。

## 要做的

1. **并行跑种子**：长局套件（`slice_match` 验收、P1 五种子，以及 259 新写的黑林 2v2）一次把全部种子丢进线程池，线程数取 `min(局数, available_parallelism - 2)`。重放作为独立任务进同一个池，不接在原局后面。写一个不超过 60 行的共用函数，放测试代码里，不新建 crate。
2. **够判就停**：只判恢复的受袭组，跑到首次接触后 6 分钟（5 分钟窗口加 1 分钟余量）即停；要整局结论（议和、割地、称霸）的组照旧跑满。
3. **重放减半**：两局各重放一次即可证明确定性，不再各两次。
4. **编译一次**：门禁脚本在 job-lock 里拿到独占后不限并行度（去掉 `CARGO_BUILD_JOBS=2`），release 长局测试一次 `--no-run` 编好再分别运行。
5. **模拟核测速，只摘明显的浪费**：`tools/sim-profile` 只测 TS 版，不要用。照 `crates/empire-sim/src/engine/bench.rs` 的 `PhaseProbe` 写法，在测试里挂一个计时 `TickSystem`，跑一局 45 分钟 `slice_match`（种子 1000），按 `PIPELINE` 各阶段，加上 AI 决策和 `update_fog`，列出耗时与占比；占比最高的阶段再往下拆一层到函数。只改明显浪费的地方，比如每 tick 全图扫描、重复分配、不必要的克隆，不改算法和行为。计时代码只放测试里，不进模拟核。

## 验收

- `slice_match` 受袭组十局墙钟 ≤ 4 分钟（原 17 分钟），P1 五种子 ≤ 45 秒（原 127 秒）。
- 跑满全程的局，期末哈希与提速前逐局相同（第 5 条的改动也一样）；冻结规则 31/31。
- 交一张前后对照表：各门禁族的编译与运行耗时、整轮门禁总耗时、性能分析前五及处理结果。

## 文件边界

- Allowed：`crates/empire-host/src/scenarios/**/tests/**`、`crates/empire-sim/tests/**`、`crates/empire-sim/src/**`（只限第 5 条的、行为不变的性能修改）、门禁脚本、`tmp/task-260/**`。
- Forbidden：`desktop_ai/**` 的决策逻辑、`Cargo.toml` 的 profile、render/client/hud、`docs/`。不做报表工具，不加新依赖。
