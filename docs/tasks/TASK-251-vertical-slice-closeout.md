# TASK-251 · 竖切片收尾（247 余下部分 + 248 全部 + 竖切片验收）

状态：2026-12-03 派发，Codex 连续执行，不分单等待。负责人：Codex（模拟、AI 与宿主）；主代理同步做 TASK-249 第 2–4 段并异步审阅。依据 [GDD §0](../GDD.md#0-桌面版核心玩法-v12026-12-03-定)，通用规则见 [ARCHITECTURE §3.9](../ARCHITECTURE.md#39-竖切片工单通用规则task-244-至-task-250)。各阶段的细节仍以 [TASK-247](./TASK-247-age-progress-and-first-civs.md) 与 [TASK-248](./TASK-248-modular-ai.md) 为准，本单只规定顺序、关卡和验收。

## 怎么跑

- 在 `E:\rtx-art` 里按阶段推进。每阶段从最新 `main` 开分支 `codex/task-251-p<N>`。
- 每阶段门禁全绿后**自行合入 `main` 并推送**，无需等主代理。门禁：所改 crate 的 test 和严格 clippy、`tools/sim-parity` 旧规则固定指令、本阶段场景两次回放哈希一致。
- 每阶段完成后交一份不超过 15 行的简报（经用户转达），**不等回复，直接进入下一阶段**。
- 主代理异步审阅，问题以补单形式回来，不阻塞后续阶段。

## 阶段

**P0 · 收完 TASK-247。** 按工单和契约审定约定（见文末），交两国第 10 分钟的状态快照，存放于 `tmp/task-251/p0/`。

**P1 · 经营模块**（`crates/empire-sim/src/desktop_ai/economy/**`）
- 职责：选址建造、调整工位、照顾需求与住宅升级、推进时代进度并在满阈值时确认升级、做分支选择、用好本文明机制（庄园布田、畜群宰杀、劫掠、迁营收拢与展开）。
- 验收：黑林种子 1–5，两国各由经营模块单独运营，20 分钟和平条约。
  - 两国都在 25 分钟内升到城堡时代。
  - 第 10 分钟待命居民不超过 6 人。
  - 每局每国至少用到一次本国全部机制。
  - 不卡死，无被模拟拒收的指令。

**P2 · 军事模块**（`desktop_ai/military/**`）
- 职责：
  - 按地区评估威胁；
  - 用编队指令把闲置兵力编队，并按克制补齐兵种；
  - 清理中立营地，占领并驻守地区，保护己方城镇；
  - 接战或撤退时直接调用 regiments 现有的交战预判函数，预判不利就撤到最近的己方地区。
- 验收：黑林种子 1–5，四席位都由军事模块对打，开局预置帝王时代军队，跑满 45 分钟或分出胜负。
  - 零 panic。
  - 没有闲置超过 60 秒的编队。
  - 累计清营至少 3 次、占领地区至少 5 次、按预判撤退至少 3 次。

**P3 · 外交模块**（`desktop_ai/diplomacy/**`）
- 职责：按国力对比、厌战度、地区得失与性格，提出、接受或拒绝条款（割地、纳贡、称臣、议和）。条款只用现有的 `propose_terms` / `respond_terms` 与 `DiplomaticRegionalTerms`。
- 验收：P2 的对局加上外交模块，5 个种子里至少 3 局以条款收场的有限战争，割地和纳贡各至少出现一次；没有被模拟拒收的条款指令。

**P4 · 托管与 AI 帝国**
- 落实下面的预审契约，并在宿主里接通"三个模块各自交给副官或收回"。AI 帝国就是三个模块全部托管的席位。
- 性格参数（进攻性、撤退阈值、驻守比例、条款底线）从代码挪到 `packages/data/src/packs/desktop/**`，单独提交。
- 新建宿主场景 `EMPIRE_SCENARIO=slice_match`：黑林隘道，玩家一席对两个 AI 帝国，两国文明都要出场。
- 验收：
  - 对局中把军事模块交给副官再收回，指令流正确，没有残留命令。
  - 三模块全托管的玩家席位能独立打完一局。

**P5 · 竖切片验收**（GDD §0.10）
- `slice_match` 无人值守 10 局，玩家席位全托管：
  - 全部打完或到 45 分钟，零报错、零卡死；
  - 至少 6 局出现过以割地或纳贡收场的有限战争。
- 恢复：第 8 分钟用脚本对一国发起一波袭击，10 局里至少 8 局在 5 分钟内把食物和金的产出恢复到袭击前的 80%。
- 重放：抽 3 局各重放两次，哈希一致。录像留在 `tmp/task-251/p5/`，供主代理实机审片。
- 交一张汇总表：每局时长、结局、条款、各席位 AI 每 tick 耗时 p50/p99。
- GDD §0.10 第 1 条（前 10 分钟城市运转得好看、各类玩家都有事做）由主代理和用户试玩验收，不在本单。

**P5 之后**：同一线程接着做 [TASK-252 存档与读档](./TASK-252-save-load.md)。

## 预审契约（照此实现即可，不必再等审定）

- `SimCommand` 新增 `{ type: 'set_delegation', module: 'economy' | 'military' | 'diplomacy', delegated: boolean }`，作用于发令席位，由该席位的下一个 AI 节拍生效。
- 桌面 HUD 新增可选字段 `delegation: { economy: boolean, military: boolean, diplomacy: boolean }`，只给本席位下发。
- 旧的 `set_player_autopilot` 留给旧内容包，不改、不复用。
- 契约单独提交，提交说明附 JSON 样例。

## 停下来等主代理的情况（只有这些）

1. 需要预审契约以外的新 `SimCommand`，或要改现有契约字段。只增加可选 HUD 字段不用停：单独提交，在简报里列出。
2. 需要改旧 `ai/**`、`packages/sim`、`crates/empire-render/**`、`crates/empire-hud/**`。
3. 某项验收调了两轮仍达不到：停止调参，交数据。后续阶段不依赖它的就继续做。

## 效率与写法红线

- AI 每席位每 tick 耗时 p99 < 0.5 ms。决策按节拍分摊（例如每 8 tick 一次），不要每 tick 扫全图。
- 每个模块就是普通的函数和数据：不写行为树引擎、规划器框架、插件系统或通用黑板；单文件不超过 450 行。
- 新增单测聚焦核心不变量，日常单测总耗时 < 2 秒。长局写成 `#[ignore]` 测试，不新增工具、脚本框架或报表系统。
- 零特判：代码里不出现文明 id 或兵种 id，差异全部来自内容包。
- 为存档留路（[TASK-252](./TASK-252-save-load.md) 紧接本单）：新加的机制状态和 AI 各模块的内部状态都要能 serde 序列化，或者能从 `PlayerView` 与世界状态重建。不持有存不下来的缓存、闭包或线程句柄。

## 文件边界

- Allowed：
  - 模拟：`crates/empire-sim/src/mechanics/**`、`economy/**`（只限挂接点）、`desktop_ai/**`（新建）、`crates/empire-sim/tests/**`、`lib.rs` 的 mod 声明；
  - 宿主与数据：`crates/empire-host/**`、`packages/data/src/packs/desktop/**`；
  - 契约：`packages/contracts`（只限本单字段，单独提交）。
- Forbidden：`crates/empire-render/**`、`crates/empire-hud/**`、`crates/empire-client/**`、旧 `crates/empire-sim/src/ai/**` 的行为改动、`packages/sim`、`docs/`（简报经用户转达，看板由主代理更新）。
- 不在本单：其余六个文明、新的胜利路线（经济称霸、外交称霸）、多人共管、音频、存档。

## 审定记录

- 2026-12-03 TASK-247 契约 `109f53fe` 审定通过，附三条约定：
  - `current` 恒等于 `sources[].points` 之和。
  - `sources` 按内容包声明的顺序列出全部来源，0 点也要列出：圣盾为 `[prosperity]`，苍穹为 `[plunder, food]`。
  - 不用点数升时代的文明省略 `ageProgress`；满阈值后照常下发，直到升级开始；有 AgeBranch 的文明此时同时下发 `pendingAgeBranch`。
- 2026-12-03 预审 `set_delegation` 指令与 HUD `delegation` 字段，见上文。
