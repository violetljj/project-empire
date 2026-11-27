# TASK-097 — AI 大脑彻底进化：根治 6 大蠢病、强化大局节奏与 8 国混战智能

> **负责线**：Codex 5  
> **文件写入边界（严格零重叠）**：
> - `packages/sim/src/ai/**`（鼓励抽取新独立模块如 `market-exchange.ts`、`macro-expansion.ts`、`multiplayer-targeting.ts`，保持单文件 `≤ 750` 行！）
> - `packages/sim/tests/ai-grandmaster-macro.test.ts`（新建 15 分钟实战宏观与 8 国混战验收单测）
> - 严禁修改 `packages/sim/src/nav/**`、`packages/sim/src/mapgen/**`、`packages/sim/src/systems/**`、`packages/sim/src/engine.ts` 或 `packages/client/**`。

---

## 1. 实机 `sim:arena` 诊断证据（为什么玩家觉得 AI 还是蠢！）

刚跑完的 10 分钟 `standard` 与 15 分钟 `grandmaster` 实机 `sim:arena` 暴露了 6 个触目惊心的 AI 愚蠢根因：

```text
# 10 分钟 standard 对局：
P1 A standard aegis_kingdom: age=feudal pop=14/25 gatherers=0/10 army=4 (peak=4 lost=6) | delivered F=737 W=230 G=0 S=0 | stock F=42 W=11 G=1101 S=0

# 15 分钟 grandmaster vs grandmaster 对局：
P0 A grandmaster aegis_kingdom:  age=feudal (feudal@7530) pop=23/30 gatherers=11/19 army=4  (peak=9  lost=25) | delivered F=1665 W=759 G=50 S=20 | stock F=5   W=29  G=2634 S=20
P1 B grandmaster steppe_khanate: age=feudal (feudal@7304) pop=35/58 gatherers=23/23 army=11 (peak=21 lost=16) | delivered F=3816 W=759 G=60 S=20 | stock F=471 W=232 G=2668 S=195
```

**6 大致命病灶一览**：
1. **指令预算饿死经济 + 逐个发采矿指令**：`OrderBudget` 把 `defend/fieldworks/civic/trade/repair` 排在 `developSettlement/produce/gather` 前面，且 `gather()` 每个闲民单独发 1 条 `entityIds: [worker.id]` 指令；打架时 `burst: 4..7` 瞬间被战斗和避险吃光，导致 **TC 断农、40%–100% 村民呆站不干活、15 分钟只采了 548–759 木材**！
2. **村民避险死锁（`gatherers=0/10`）**：敌方 1 个斥候在外围晃悠就把大批村民塞进 TC 并 `budget.hold()` 锁死，反复进出彻底瘫痪经济。
3. **坐拥 `2,840` 黄金饿死（市场金融形同虚设）**：手里堆了 `1,500–2,840` 黄金却 `F=5, W=29`，死活不靠市场大额买粮买木来续农/造房/升城堡时代！
4. **默认 `standard` 难度被阉割了文明个性与核心脑区**：`hierarchical-ai.ts:68` 写死 `rules.microDepth >= 2` 才加载 `CivAIProfile` 和实体地标晋升，导致玩家默认玩到的 `standard` 变成了“残血傻瓜 AI”！
5. **严重「添油战术」&「单兵营瓶颈」**：`attackSize: 3` 让 AI 刚凑够 3 个兵就送去敌方 TC 下死（`lost=25, peak=9`）；从不随经济扩张拍第 2–4 座兵营/靶场/马厩多线暴兵；15 分钟了连城堡时代都没点，更无法用大部队+冲车/投石机一波推平已残废的对手！
6. **多国混战（`2v2 / 3v3 / 4v4 / ffa8`）目标与节奏适配不足**：8 人大地图上容易全军死追最远敌人、缺乏最近/最弱/倒计时领跑者优先择敌；且 8 个 AI 在同一 tick 集中爆发计算容易卡顿，需要按 `playerId` 做确定性错峰调度！

---

## 2. 全面进化方案（赋予充分算法自由度，目标“像真人高手一样有章法”）

请恪守 **100% 确定性（无 `Math.random`）**、**战争迷雾绝对诚实（只读 `PlayerView`，严禁作弊）**、**零硬编码 `civId`/`defId`（全凭声明式 `CivAIProfile` / `tags` / `stats` 驱动）**，完成以下根本性重塑：

1. **批量经济指令 + 经济/军事双通道预算保护（彻底杜绝断农与闲民）**：
   - 将相同目标资源点的 `gather` 指令合并为批量 `entityIds: [...]`（1 条指令调度一整组伐木/采食村民，省下 80% APM！）；
   - 为**核心宏观生存指令（TC 续农、紧急补房、闲民复工、升时代、市场救急）**保留最低保障配额，绝不被前线拉扯/斥候逃跑把宏观指令饿死；
   - 合理提升各难度实际有效指挥节奏（如 `standard` 也流畅不断农、不闲民，`hard`/`grandmaster` 拥有更犀利的多线与微操节奏），且为 `shouldDecide` 增加确定性按 `playerId` 错峰（注意兼容无 `playerId` 调用的 `shouldDecide(tick)` 接口，或在内部按 `playerId` 均匀分摊重型规划如 `BasePlanner`/`SiteMap` 缓存，显著加速 8 人对局！）。
2. **智能村民避险与秒复工**：
   - 仅当敌军真正贴近该村民并具备致命威胁（或该村民刚掉血）时，才将**受威胁的那一小批村民**短暂避险（而非惊动全村！）；
   - 一旦威胁离开 5 格或避险超短时窗口（如 25–35 ticks）立即释放并**在同一决策轮次立刻派回安全资源点干活**；若仅 1 名敌方斥候骚扰且己方附近有 4+ 村民，甚至可冷静评估继续在 TC 箭雨保护下干活或反击赶走，彻底根治 `0/10` 经济瘫痪！
3. **积极市场金融调节 & 坚决不断木不断农**：
   - 当某资源严重积压（例如黄金 `> 550` 且食物或木材 `< 250`，或差一点粮/金就能立刻点升城堡/帝王时代！）且已建市场时，主动连续执行合理数量的 `market_trade`（买粮/买木/卖多余木粮换金），**彻底消灭“手握 2,800 金却 5 粮 29 木发呆”的荒唐局面**；
   - 校准开局与封建期伐木保底（确保黑暗末期~封建初期始终有稳定 3–6 名伐木工，绝不断木造房/造营/造田）。
4. **真正的「成建制波次 + 多营暴兵 + 攻城终结者」**：
   - 告别 3 人添油送死！根据时代、文明 `CivAIProfile`（快攻文明允许早期 4–5 人精准骚扰经济，但绝不盲冲 TC；主力推进波次按时代成长为 `6–8`（封建）→ `12–18`（城堡+攻城器）→ `20+`（帝王决战）），先集结成编队再配合兵种协同与攻城器（冲车/投石车/巨投/加农炮）总攻破局；
   - **多生产建筑扩展（Macro Production Scaling）**：当资源富余或进入封建中后期/城堡/帝王时代时，主动建造第 2–3 座主力军营/靶场/马厩 + 2 座 TC 经济起飞，使经济与军力真正滚雪球到 `50–100+` 人口，具备在 15–22 分钟内**真正终结弱势对手（推平 TC 赢得征服胜利）**的魄力！
5. **全难度下放基线聪明度 & 文明特色扬长避短**：
   - `standard` 难度也启用 `CivAIProfile` 文明战略个性、健康发育节奏与合理兵种克制（不再阉割大脑！），难度阶梯改为清晰的：
     - `casual`：温和低速发育与基础出兵（新手练习）；
     - `standard`：聪明有章法、会升时代、会暴兵、体现文明个性、不呆站不囤死钱；
     - `hard`：紧凑运营、主动压迫、熟练克制转兵与多营扩张；
     - `grandmaster`：高强度运营、精准时代时机、多线骑兵袭扰、攻城协同与犀利战技/微操！
6. **8 国混战智能择敌 & 团队协防**：
   - 在多敌战场（`ffa4 / ffa6 / ffa8 / 2v2 / 3v3 / 4v4`）中，基于已侦察情报综合评估各敌方目标优先级：**优先打击正在逼近基地的敌人 > 触发奇观/圣物/圣地倒计时的领跑者 > 距离最近且可击破的邻国**，避免跨半张 224×224 地图舍近求远！

---

## 3. 硬性实机定量验收标准（用 `sim:arena` 说话，达标即收工！）

请直接跑 `pnpm sim:arena` 实测验证以下硬指标，**全部达标即可收工交付**：
1. **15 分钟 `grandmaster vs grandmaster` 对局 (`--ticks 18000`)**：
   - 双方不再卡在封建时代——**均能顺利升入城堡时代（或提前通过军事总攻分出胜负）**；
   - 未被打垮的一方村民数 `≥ 30`、采木量 `≥ 2,000`、不再出现“手握 2,000+ 黄金但粮木归零”的极端囤积死锁；
   - 军队峰值规模显著提升（能拉出 `15–30+` 规模主力波次 + 攻城器械），而非 3 人添油。
2. **10 分钟 `standard vs casual` (`--ticks 12000`)**：
   - `standard` 在经济、时代、军力上形成碾压优势（甚至直接打穿或高分胜出），再无 `0/10` 村民呆站瘫痪。
3. **100% 确定性与全部回归单测通过**：
   - 新建 `packages/sim/tests/ai-grandmaster-macro.test.ts` 验证上述宏观发育、市场调剂、防死锁与多国择敌不变量；
   - `pnpm --filter @empire/sim exec tsc --noEmit`
   - `pnpm exec vitest run packages/sim/tests/ai.test.ts packages/sim/tests/m9-lively-ai.test.ts packages/sim/tests/m10a-ai-mastery.test.ts packages/sim/tests/civ-ai-personalities.test.ts packages/sim/tests/ai-grandmaster-macro.test.ts`
   - `pnpm sim:arena --matches 2 --ticks 600`（100% DETERMINISTIC）
