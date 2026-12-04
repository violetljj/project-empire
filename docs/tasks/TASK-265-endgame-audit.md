# TASK-265 · 桌面终局审计与调参

状态：2026-12-04 派发，给做完 TASK-262 的模拟线程。负责人：Codex（模拟与工程）。依据 [GDD §0.6–0.7 与 §1.1](../GDD.md#06-地区与有限战争)、[TASK-216 审计](./archive/TASK-216.md)、[TASK-259](./archive/TASK-259-ai-hegemony.md)。

## 为什么

GDD §0.7 规定桌面版的对局按三条路线收官：征服（投降或全部称臣）、经济称霸、外交称霸。战争为地区、商路和贡金而打，条款以地区为筹码。TASK-216 在旧规则下审计时，局局靠圣地倒计时收官，条款几乎不发生，厌战度中后期普遍顶到 100。之后有限战争（246）、称霸（256、259）都已合入，旧结论在 `desktop_v1` 下还成不成立，没人量过。

## 第一步：审计（不改代码）

用 `desktop_v1` 跑黑林 2v2 十局、金盆 1v1 十局，每局最长 54,000 tick，种子固定。每局记录：

- 收官 tick 与收官方式（投降、全部称臣、经济称霸、外交称霸、圣地、超时等）；
- 各类条款（议和、割地、纳贡、称臣、劝降、自立）的提出、接受、拒绝次数，以及提出时双方的国力比与厌战度；
- 每个席位每 5 分钟的厌战度；
- 地区易手次数。

汇成一张表。如果发现与 GDD 冲突的结构问题（例如 `desktop_v1` 仍有圣地胜利），先停下来报告，不要自行改规则。

## 第二步：调参

目标（黑林 2v2 十局）：

- 至少 6 局在 54,000 tick 内收官，超时不多于 2 局；
- 至少 5 局里有条款被接受，且至少一次是割地或称臣；
- 每个席位厌战度为 100 的时间不超过该局时长的 30%；
- 收官方式至少有两种。

调整顺序：先改 `packages/data/src/packs/desktop/content.json` 里的参数（厌战度的上升与恢复、条款的国力门槛），再改 AI 求和、索要条款的意愿（`desktop_ai/diplomacy/**`）。方向参考 TASK-216：交战状态本身不再持续累积厌战，和平时恢复更快，国力门槛随厌战度放宽，明显劣势的 AI 更主动求和。最多两轮，达不到就停，交数据。

## 底线

- 只动 `desktop_v1`：冻结规则 31/31 不回退，旧规则哈希不变。
- AI 自身确定性：同种子两次重放哈希一致；AI p99 ≤ 0.5 ms。
- 零硬编码文明特判，参数走数据包。
- 本机资源：编译 `--jobs 8`，长局取一半核心，全部套 job-lock。

## 文件边界

- Allowed：`crates/empire-sim/src/rules/{weariness,terms,regional_terms,victory}*`、`crates/empire-sim/src/desktop_ai/diplomacy/**`、`crates/empire-sim/tests/**`、`packages/data/src/packs/desktop/content.json`（只改终局相关参数）、`tmp/task-265/**`。
- Forbidden：契约、`render/client/hud`、`packages/sim`、其他 AI 模块、`Cargo.toml`、`docs/`。

## 验收

- 审计表加调参前后对比表，各局种子、收官方式、条款次数逐局列出。
- `cargo test -p empire-sim`、严格 Clippy、冻结规则 31/31、无脚本切片十局不卡死。
