# TASK-216 · 终局机制：厌战、议和、称臣、投降（模拟核 + AI）

状态：待 Codex 执行。负责人：Codex（`packages/sim` 与 AI）。契约已经由主代理定好，客户端界面也由主代理同步在做。规则以 [GDD §1.1](../../GDD.md#11-终局厌战议和称臣与投降) 为准。

## 背景

M29 实证显示，56 场 15 分钟的对局没有一场打出胜负，六国乱世要靠奇观倒计时才能收尾。需要一套机制，让优势能落成结局。

## 契约（已合入，不要改；确实需要改时先停下来报告）

- `PlayerHudState`：`warWeariness`、`overlordId`、`incomingOffers`（只给接收方填）。
- `DiplomaticOffer`、`TermsKind`：`peace`、`vassalage`、`surrender`；其中 `subjectId` 是让步的一方。
- 指令：`propose_terms`、`respond_terms`、`declare_independence`。
- 事件：`player_defeated`、`terms_offered`、`terms_resolved`、`vassal_rebelled`。
- 编年史新增两种条目：`capitulation`、`independence`。
- `RivalDiplomacyView` 新增 `power`、`warWeariness`、`overlordId`。

## 目标

1. **厌战度**：新建 `systems/war-weariness.ts`。规则：
   - 单位阵亡按人口加分，建筑被毁加分，城镇中心陷落每座 +20，与国力更强的敌国交战时随时间缓慢增长；
   - 和平时每 10 秒回落 1 点，数值限定在 0–100；
   - 高于 60 时采集 −10%，通过现有修正管线实现，不要写死特判。
2. **条款**：新建 `systems/terms.ts`。
   - 实现提议、应答、过期（600 tick）。
   - 议和：一次性贡金，双方转中立，停战 8 分钟，期内禁止再宣战。
   - 称臣：
     - 双方锁定为同盟，共享视野；
     - 藩属跟随宗主的宣战与停战；
     - 藩属采集入账的 15% 上缴宗主；
     - 宗主可以解除称臣关系。
   - 投降：淘汰让步方，库存移交对方。
   - 自立：藩属国力超过宗主的 1.25 倍，且宗主厌战 ≥ 60。
3. **胜负**：`victory.ts` 里藩属算作宗主一方的幸存者。所有淘汰都要发 `player_defeated` 事件，带上原因和击败方。锁定外交时只允许投降。
4. **AI**：在 `ai/diplomacy-agent.ts` 里按 GDD 的阈值决定求和、称臣、投降；文明性格做 ±10 个百分点的修正。应答玩家提出的条款时，阈值放宽 10 个百分点。AI 改用 `power` 比值判断，不再用 `score`。藩属的 AI 要跟随宗主的战区。
5. **编年史**：每一次议和、称臣、投降、自立都写入编年史，标题和说明用中文，风格参照现有条目。
6. **AI 视图**：在 `player-view.ts` 里把 `power`、`warWeariness`、`overlordId` 填进 `RivalDiplomacyView`。快照层负责填 `PlayerHudState` 的三个字段。

## 核心约定

- 确定性红线：不能用 `Math.random`、`Date.now`，不能依赖 Map 的无序遍历。`pnpm sim:arena --matches 2 --ticks 600` 的重放哈希必须保持一致。
- 不写针对具体文明或单位的特判；数值放在 `@empire/data` 的常量或文明 AI 档案里。

## 文件边界

- Allowed：`packages/sim/**`、`packages/data/src/packs/base/civ-ai-profiles.ts`、`tools/balance-lab/**`、本工单。
- Forbidden：`packages/contracts/**`、`packages/client/**`、`packages/assets-gen/**`，以及 TASK-213、TASK-215 的文件。

## 验收

- 单测覆盖：厌战增减；三种条款各自的接受和拒绝；藩属胜利判定；自立；锁定外交下只能投降；条款过期。
- 执行 `pnpm verify` 和 `pnpm sim:arena --matches 2 --ticks 600`。
- 用 `tools/balance-lab/src/sandbox-audit.ts --endgame` 跑 3 个六国乱世的 45 分钟盲测种子，报告：决胜局数、决胜时间、称臣与投降次数、自立次数。目标是至少 2/3 的对局在 50 分钟内决胜，并且结局不全是奇观倒计时。
- 做完后按工单格式提交并推送；本工单验收后归档。

## 验收记录（2026-12-01）

- 实机：四国自由外交对局里走通了 AI 之间的称臣、玩家劝降被拒、AI 来投的诏书卡片、接受后以宗主身份获胜、编年史记录。
- `sandbox-audit --endgame`（种子 216001–216003，45 分钟）：3/3 决胜，用时 23.1 / 34.5 / 40.8 分钟；称臣 2 次，议和 5 次，投降 0 次，自立 0 次。三局都靠圣地倒计时收官，没有一局是奇观。
- 遗留问题：大多数国家的厌战度在中后期顶到 100，指标失去区分度；种子 216002 全程没有任何条款；投降从未发生。条款机制能用，但还没有成为决定胜负的主要途径，需要另开调参工单。
