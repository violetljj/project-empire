# TASK-256 · 胜利路线：经济称霸与外交称霸

状态：2026-12-03 验收归档（`e6537c2b`，契约 `2519770e`）：两种称霸的胜利与失守场景、回放哈希、`sim-parity` 31/31 通过；AI 尚不会争称霸，转 [TASK-259](../TASK-259-ai-hegemony.md)。2026-12-03 派发，可立即开工，与 TASK-251、TASK-255、TASK-257 并行。负责人：Codex（模拟与宿主）；结束画面与称霸进度条由主代理在 HUD 里做。依据 [GDD §0.7](../../GDD.md#07-胜利与终局)。TASK-246 已经给出判定接口和进度数据（`rules/territory/hegemony.rs`、`HegemonyProgress`），本单把它们接成真正的胜负。

## 目标

1. **判定接成胜负**（只在 `RulesetId::DesktopV1` 下生效，经典规则不变）：
   - **经济称霸**：有本方驻军保护的跨地区商路条数和库存财富都达到阈值，连续保持一段时间即胜。
   - **外交称霸**：本国加藩属实控的地区比例达到阈值，连续保持一段时间即胜。
   - 达标后进入倒计时，条件中途失守就清零重计。倒计时对所有席位可见。
   - 结局原因新增 `economic_hegemony`、`diplomatic_hegemony`，盟友随胜方一起获胜，规则与征服一致。
2. **阈值进内容数据**：商路条数、财富、地区比例、保持时长放进 `packages/data/src/packs/desktop/**`，带中文注释。初值按黑林隘道 4 席 45 分钟的节奏定：正常对局 30 分钟前不应触发，被压制的一方有时间反应。
3. **进度数据补全**：`HegemonyProgress` 两项各加 `thresholdMet: boolean` 与 `countdownTicks?: number`（剩余 tick，未达标时缺省），供 HUD 画倒计时。
4. **房规开关**：`MatchConfig` 用现有的 `victory_mode`，`standard` 三条路线全开，`conquest` 只开征服。不新增枚举值。

## 不做

- AI 主动追求称霸，或主动阻止对手称霸，留给 TASK-251 之后。
- HUD 界面和结束画面的文案，由主代理做。
- 厌战与条款门槛的终局调参（看板"待办·终局调参"），等 TASK-251 P3 验收后另开工单。

## 预审契约（照此实现，单独提交，附 JSON 样例，不用等审）

- `HegemonyProgressEconomy` 与 `HegemonyProgressDiplomacy` 各加 `thresholdMet`、`countdownTicks?`。
- 结局原因（模拟侧的结局原因与 `DesktopHudOutcomeReason`）加 `economic_hegemony`、`diplomatic_hegemony`。Zod Schema 与 Rust 生成代码同步。

## 验收

- 新建两个宿主场景 `EMPIRE_SCENARIO=hegemony_economy` 与 `hegemony_diplomacy`：开局预置好接近达标的局面，固定指令推到达标、倒计时走完、胜方出现。各附一段"中途失守、倒计时清零"的反例。
- 以上四段写成 `empire-sim` 或 `empire-host` 的单测，总耗时 < 2 秒；相同种子与指令重放哈希一致。
- 黑林隘道 4 席标准 AI 跑 10 局 45 分钟：记录每局结局和称霸进度峰值，交一张表。不要求出现称霸胜利，但不应在 30 分钟前触发。
- `cargo test -p empire-sim`、`cargo test -p empire-host`、两者的 `clippy -D warnings`、`pnpm data:lint` 通过；`sim-parity` 固定指令不回退（经典规则不受影响）。
- 门禁全绿后自行合入 `main` 并推送。

## 写法红线

- 判定写成普通函数，放在 `rules/victory.rs` 和 `rules/territory/**`，单文件不超过 450 行。不做事件总线或插件。
- 不改 `desktop_ai/**`。AI 读到的称霸进度只通过 `PlayerView` 现有字段。

## 文件边界

- Allowed：
  - `crates/empire-sim/src/rules/{victory.rs,territory.rs,territory/**}`；
  - `crates/empire-host/src/scenarios/**`（新文件）与 `scenarios.rs` 的注册行；
  - `packages/data/src/packs/desktop/**`（只限称霸阈值文件）；
  - `packages/contracts`、`crates/empire-contracts/src/generated/**`、`tools/contract-gen/**`（只限上面的预审契约，单独提交）。
- Forbidden：
  - `crates/empire-sim/src/{desktop_ai,mechanics,economy,regiments}/**`（归 TASK-251）、`crates/empire-sim/src/mapgen/**`（归 TASK-255）；
  - `crates/empire-net/**`（归 TASK-257）；
  - `crates/empire-render/**`、`crates/empire-hud/**`、`crates/empire-client/**`、`docs/`。

## 在哪里做

在 `E:\rtx` 的 `main` 上直接做：只暂存自己的文件，编译走 `tools/job-lock`。本单不编 Bevy。
