# TASK-282 · 大厅开的局走桌面规则，难度接进桌面 AI

> **2026-12-19 核对**：接线已合入，原始问题描述仅供追溯。长川提交复测：每组 24 局，高档胜 15 / 14 / 10 局，均未达 17；休闲开局保护 0/24。地图、胜因和抽查口径见[看板](../PROJECT_BOARD.md)。等 [276](./TASK-276-ledger-timeouts-and-balance-pass.md) 调整后按同协议复测，不重做默认规则接入。
>
> 以下保留原派发与阶段记录。

状态：2026-12-09 派发，2026-12-10 代码随 `9319e1b0` 合入主线；第 4 段桌面难度阶梯未达 70% 门槛（标准/休闲 33.3%、困难/标准 20.8%、宗师/困难 41.7%；休闲 12:00 前零主力出击 0/24 通过），留待 TASK-276 八国平衡二轮后再行校准。负责人：Codex 模拟线程。主代理验收。

## 为什么

大厅和直启开的局用的是 `registry.generated.json`（只有 `base` 包），没设 `EMPIRE_RULESET` 时 `skeleton_match` 选的是 Legacy。玩家拿到的是旧规则加 `OpeningController`：坊区、网络、雇佣、名望、俘获、收买、木轨、地区与霸权都不在局里，八国只剩名字。TASK-270 至 276 的联赛都在 `desktop_v1` 上跑，TASK-277 的难度阶梯却量在 Legacy 上；`desktop_ai/**` 没有一处读 `AIDifficulty`，四档在桌面规则下行为完全相同。主代理验收 277 时漏看了这一点。外部审计（`tmp/audit-20261209/game_audit_report.md` §三）也报了后一半。

## 分段（连续做，每段一个提交，最后汇报一次）

1. **默认桌面规则**：大厅、直启和局域网开局一律走 `desktop_v1`；Legacy 只在显式 `EMPIRE_RULESET=legacy` 时用。`tools/sim-parity` 的 Legacy 固定指令回归保持 31/31 不变。桌面固定指令带因默认值改变而重定的基线，列在汇报里。
2. **难度进 `desktop_ai`**：`Coordinator` 和经济、军事、外交、霸权各子模块读席位的 `AIDifficulty`。至少接上：决策节拍、每分钟指令预算、成军与出兵门槛、微操深度、霸权积极度。休闲 12 分钟内不派主力（沿用 277 的定义）。宗师不作弊，只读 `PlayerView`。参数集中放在一个表里，不散落各模块。
3. **两处会让难度失真的 AI 毛病**（审计 §三 P0-2、P1-7，先写失败用例复现，复现不了就记"不成立"）：
   - `combat/hit.rs` 的 `players.len() < 3` 让 1v1 的 `visible_attackers` 恒空；只改桌面规则下的行为，Legacy 哈希不动；
   - 撤向主城的编队距离要求 1.8 格，小于主城半宽，永远解不开 `NoAttack`。
4. **桌面难度阶梯**：用 277 的阶梯工具和协议重测，地图改黑林加双河各一半，`desktop_v1`。相邻档 ≥ 70%；报告格式同 277（胜率、平均时长、首攻与首次主力出击）。墙钟预算：三组合计 ≤ 40 分钟，并行 8 线程，结论一出就停。

## 文件边界

- **Allowed**：`crates/empire-sim/src/desktop_ai/**`、`crates/empire-sim/src/combat/hit.rs`、`crates/empire-sim/src/rules/**`（只限第 3 段）、`crates/empire-host/src/skeleton_match*.rs`、`crates/empire-client/src/host/**`、`tools/sim-arena-rs/**`、`tmp/task-282/**`。
- **Forbidden**：`crates/empire-client-core/**`、渲染、HUD、契约、`packages/data/**`、胜利参数、`Cargo.toml` 的 profile 和特性。
- 不做新抽象、新 crate；新测试只加第 3 段的复现用例和难度参数表的一条读取测试。

## 验收

- `cargo test -p empire-sim -p empire-host` + `cargo clippy -p empire-sim -p empire-host -p empire-client -- -D warnings`；
- sim-parity 31/31；`pnpm sim:arena --matches 2 --ticks 600` 哈希不变；
- 直启不设变量即进 `desktop_v1`，开局日志写明规则集；阶梯三组都 ≥ 70%，未达标带数字汇报，下一步由主代理定。
