# TASK-261 · 模拟核单局提速

状态：2026-12-04 派发，给做完 TASK-259/260 的线程。负责人：Codex（模拟与工程）。依据 [TASK-260](./archive/TASK-260-long-match-speed.md) 的阶段计时。

## 为什么

TASK-260 之后，长局门禁的瓶颈变成单局本身：
- `slice_match` 种子 1000 跑满 45 分钟要 131 秒，每 tick 约 2.4 ms。
- 冻结规则里黑林 3v3 一条 54,000 tick 要 760 秒，每 tick 约 14 ms，整轮门禁的一半时间花在它上面。
- 阶段耗时很平均：Movement 15.7%、Combat 连战斗前统计 15.6%、Wildlife 连编队统计 14.2%、生成 AI 视图和派发 9.4%、Economy 9.4%、tick 末统计和校验点 7.0%、AutoShelter 5.5%。和平期的局里，战斗和野生动物各占 15%，说明多半是每 tick 的空转扫描，不是真在算东西。

真实对局后期也会用上同样的提速。

## 要做的

1. **先拆到函数**：用 TASK-260 的 `profile.rs`，把上面七个阶段各拆一层到函数，统计（analytics）单独列。黑林 3v3 冻结用例也照样测一次，它的单位多、战斗多，热点可能不同。
2. **按占比从高到低改**，常见手段：
   - 没有事发生的实体不进逐 tick 扫描（空闲野生动物、无目标单位、没有队列的建筑）；
   - 每 tick 新建的 Vec、BTreeMap 改成复用缓冲；
   - 生成 `PlayerView` 时不整份复制迷雾和地形（现在 `fog.grid(id).to_vec()`）；
   - 统计按采样间隔记，不每 tick 全量算，前提是统计不进状态哈希。
3. **顺手两件**：`tools/sim-parity/fixed-rules.mjs` 去掉写死的 `--jobs 6`；`tools/long-match-gates.ps1` 把回放器 `economy-profile` 并进同一次 cargo 编译。

## 底线

- 本机资源上限：编译 `--jobs 8`，长局线程池取一半核心；`tools/long-match-gates.ps1` 与 `long_matches.rs` 里现有的“全核”和 `cores - 2` 一并改成一半核心，运行时留出至少 4 GB 空闲内存。

- 行为一点不变：结果必须逐位相同，不换算法，不改遍历顺序。
- 不在单局内开多线程（测试已经把核占满），不写 `unsafe`，不加依赖。
- 计时代码只放测试里。

## 验收

- 种子 1000 的 `slice_match` 跑满 45 分钟 ≤ 65 秒（原 131 秒）；黑林 3v3 冻结用例 ≤ 380 秒（原 760 秒）。
- 冻结规则 31/31；TASK-259 的无脚本切片十局、黑林 2v2 十局，期末哈希与 `d6226c2d` 逐局相同。
- 交前后对照表：各阶段与前十个函数的耗时，每项改动对应的收益。
- 最多两轮。两轮达不到目标就停，交数据，由主代理定下一步。

## 文件边界

- Allowed：`crates/empire-sim/src/**`（只限行为不变的性能修改）、`crates/empire-sim/tests/**`、`crates/empire-host/src/scenarios/**/tests/**`、`tools/sim-parity/fixed-rules.mjs`、`tools/long-match-gates.ps1`、`tmp/task-261/**`。
- Forbidden：`desktop_ai/**` 的决策逻辑、契约、`packages/**`、render/client/hud、`Cargo.toml`、`docs/`。
