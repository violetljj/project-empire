# TASK-240 · 文明通用机制模块（首批：圣盾 × 苍穹）

状态：契约审定通过，待接入模拟模块。规则引擎门禁见 [TASK-235](archive/TASK-235-fixed-rule-regression.md)。负责人为 Codex（模拟核）。依据 [CIVS.md](../CIVS.md)。

## 目标

把 CIVS.md §2 的通用机制做成数据驱动的模拟模块，先用圣盾王国与苍穹汗国跑通，再交给后续三批文明复用。

1. **契约**（Codex 起草，主代理审定后合入）：`CivilizationDef` 新增 `mechanics`；为 `Estate`、`Influence`、`AgeBranch`、`Herd`、`Plunder`、`Packable` 定义参数结构；新增对应的 `SimCommand`（收拢、展开、宰杀、选分支）与 `SimEvent`。
2. **模块**（Codex）：上述六个模块进 `crates/empire-sim`，每个模块一个文件，带单测；模拟核里不出现文明 id。
3. **数据**：`packages/data` 里为两国写桌面版文明定义，按 CIVS.md §4.1、§4.2 配置；旧定义保留给浏览器版。
4. **AI**：两国的 AI 会用自己的机制：圣盾围绕庄园布局农田并在城堡时代选分支，苍穹会放牧、劫掠和迁营。
5. **宿主**：新状态（畜群数量、劫掠值、影响范围、收拢状态、分支选择）经宿主暴露给渲染与 HUD。
6. **平衡阶段**：给 `sim:arena`、`balance:lab`、`replay:doctor` 接入 Rust 后端。

## 契约审稿

`CivilizationDef.mechanics` 为可选对象，六个模块可各自声明。旧文明定义省略该字段。桌面指令和事件的拟议分支先由独立 schema 生成 Rust 类型，审定后随对应处理器接入正式指令和事件。 [字段定义](../../packages/contracts/src/mechanics.ts)

| 模块 | 声明的参数与建议语义 |
| --- | --- |
| Estate | 庄园、受益建筑、格半径、采集加成及可选什一税。税率用万分比，首批 8% 写作 800。覆盖叠加、折算余数与收税建筑失效时的处理待审。 |
| Influence | 每类锚点的格半径与可越界建筑例外。首批建议要求整个占地都在影响覆盖内，跨锚点覆盖允许拼接。 |
| AgeBranch | 按目标时代定义 2–3 个选项及其单位、建筑、科技解锁表。首批在进城堡时代时选其一，后续能复用到多次转折。 |
| Herd | 牧场、牲畜、上限、繁殖间隔、宰杀点与时长、每只食物、可驱赶的接触距离。宰杀命令点名实际的牲畜实体。 |
| Plunder | 破坏建筑、击杀和打击采集点按目标定义及冷却计奖。升时代按目标时代付劫掠值与四资源费用。 |
| Packable | 每个建筑定义关联一个车队定义与收拢、展开时长。提议沿用实体 ID，展开按格定位，动画观察转换完成事件。 |

时间用整数 tick，影响半径用格，近身接触用毫瓦片。内容载入时将检查同类键唯一、定义存在以及单位和建筑类型匹配。足迹以被展开建筑的内容定义为准。

桌面 HUD 可选的 `mechanics` 发送本席劫掠值、各牧场 ID 与牲畜数和容量、待选时代及选项、已收拢建筑数。单位造价可声明 `livestockCost`，包含牲畜定义 ID 和数量。模拟模块接入后，苍穹骑兵按该字段从牧场扣马。旧内容包和旧 HUD 消息可省略这两个字段。 [审定记录](../art/civs/REVIEW.md#task-240-契约草案审定主代理2026-12-01)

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
