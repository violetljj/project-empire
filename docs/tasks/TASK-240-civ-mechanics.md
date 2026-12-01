# TASK-240 · 文明通用机制模块（首批：圣盾 × 苍穹）

状态：可以开工。前置只要求规则引擎的固定指令对照已通过（TASK-235 阶段结果已满足）；旧 AI 的整局逐位对照、浏览器版换用 WASM 都不再是前置。负责人为 Codex（模拟核），契约由主代理先行。依据 [CIVS.md](../CIVS.md)。

## 目标

把 CIVS.md §2 的通用机制做成数据驱动的模拟模块，先用圣盾王国与苍穹汗国跑通，再交给后续三批文明复用。

1. **契约**（Codex 起草，主代理审定后合入）：`CivilizationDef` 新增 `mechanics`；为 `Estate`、`Influence`、`AgeBranch`、`Herd`、`Plunder`、`Packable` 定义参数结构；新增对应的 `SimCommand`（收拢、展开、宰杀、选分支）与 `SimEvent`。
2. **模块**（Codex）：上述六个模块进 `crates/empire-sim`，每个模块一个文件，带单测；模拟核里不出现文明 id。
3. **数据**：`packages/data` 里为两国写桌面版文明定义，按 CIVS.md §4.1、§4.2 配置；旧定义保留给浏览器版。
4. **AI**：两国的 AI 会用自己的机制：圣盾围绕庄园布局农田并在城堡时代选分支，苍穹会放牧、劫掠和迁营。
5. **宿主**：新状态（畜群数量、劫掠值、影响范围、收拢状态、分支选择）经宿主暴露给渲染与 HUD。

## 核心约定

- 确定性红线照旧：定点数、`BTreeMap`、固定分块归约。
- 每个模块的参数全部来自数据，数值先按 CIVS.md 的描述取中间值，平衡在验收阶段调。
- 浏览器版不改；`tools/sim-parity` 的固定指令录像对旧文明定义仍须逐位一致，作为规则引擎的回归门禁。
- AI 只要求行为正确（能打完整局、会用自己文明的机制），不要求与旧 TS AI 逐指令一致。

## 文件边界

- Allowed：`crates/empire-sim/**`、`crates/empire-client/src/host/**`、`packages/data/src/packs/desktop/**`（新目录）、`tools/sim-*`。
- 契约：`crates/empire-contracts` 与 `packages/contracts` 只改本工单需要的字段，单独一个提交，提交前交主代理审定。
- Forbidden：`src/render/**`、`src/hud/**`、`packages/sim`。

## 验收

- `cargo clippy --workspace -- -D warnings`、`cargo test --workspace` 通过；旧文明的 parity 不回退。
- 圣盾对苍穹 AI 换边 20 局（种子 1000 起，间隔 97），双方都实际用到自己的机制（日志计数：庄园加成次数、分支选择、宰杀、劫掠、迁营次数），胜率在 38%–62% 之间。
- 附一份两国第 10 分钟的状态快照，供主代理检查画面能否认出文明。
