# TASK-194 — M21 新一代高智商 AI 大脑重构 + 托管 Bug 彻底修复 + 深度盟友协同系统

- **负责线程**：Codex 2
- **最高设计授权（用户明确拍板）**：**对于 AI 和底层决策算法，你可以完全按照自己对高水平 RTS 的理解进行全面优化与体系级升级！** 以下我们列出的实锤问题与设计方向是供你参考的诊断线索与建议，而非死板条条框框——只要严守「100% 确定性」「战争迷雾诚实」「零硬编码 `civId/defId` 分支」与文件写入边界，你可以自由构想和实现更灵动、更聪明、真正像人类高手一样博弈与协同的 AI 架构（如实用效用/黑板规划、动态威胁热力图、实时经济缺口闭环、战局态势推演、战术多线微操与联军联合指挥系统）。

---

## 一、必须根治的已实锤缺陷（均有引擎对撞日志佐证）

1. **彻底修复“宗师托管打不过敌方标准 AI”的 4 大代码根因**：
   - **托管席位农田自动复种缺失**：`packages/sim/src/engine/match-setup.ts` 仅给 `if (player.isAI)` 开启 `autoReseedFarms = true`，人类 0 号席位在 `command-dispatcher.ts` 开启 `set_player_autopilot` 后从未开启自动复种，导致农田枯竭断粮！请让开启托管时同步启用 `autoReseedFarms = true`（并在合适时机与 AI 经济行为保持一致）。
   - **消除 `microDepth === 1` 给标准 AI 的畸形特权**：`macro-expansion.ts` (`fieldingFirstWave`) 与 `construction-priorities.ts` 硬编码了 `microDepth === 1` 才在封建期强行补第 2 座军事建筑爆兵，反而把困难/宗师排除在外。必须彻底清除此类反向特判，让困难/宗师在宏微观上全面优于标准。
   - **动态权衡“物理地标 vs 城镇中心升本”**：不要硬编码假定地标一定优于 TC 升本，而应基于当前 `def.buildTicks`、`age.advanceTicks`、可用空闲/近旁村民数与当前军情动态决策（有空闲建筑队能加速升本且防线安全时建地标并派 3–4 村快建，受压或人手紧缺时走 TC 队列）。注意：同行工单 TASK-196 正在把建筑与地标建造时长重标定到合理区间，AI 必须**完全读取运行时 `def.buildTicks` / `def.gatherer.buildPowerPerTick` / `def.gatherer.carryCapacity` 计算**，严禁写死旧常量！
   - **消除 `signatureReserve` 与僵化囤积导致的长期停滞**：实测圣盾宗师 12 分钟只建了 1 座兵营、0 座马厩、1 座 TC。高难度 AI 必须主动完成多 TC 经济滚雪球（城堡期 2–3 TC）、多军事建筑并线暴兵（依据文明强势兵种建足马厩/靶场/兵营/攻城厂，而非只守着初始兵营）。

2. **让 AI 真正“理解并博弈这款游戏”（高自由度核心升级）**：
   - **清晰可感知的难度阶梯**：`casual`（温和、给新手发育空间） < `standard`（基础攻防、有来有回） < `hard`（主动扩张、侦察反制、兵种克制） < `grandmaster`（强经济滚雪球、高效建筑布局与采运营地、精准转兵克制、多线骚扰、阵型拉扯与包抄集火、果断护送攻城器拆本终结残局）。
   - **会看地图与对手，动态博弈**：
     - 真正利用侦察情报驱动决策（看到敌方出重骑→立刻补矛兵/骆驼；看到敌方拍堡/起塔→立刻出冲车/投石车/巨投/加农炮并派主力护航；看到敌方薄弱农区→派轻骑绕后断农）；
     - 战斗微操更灵动：优势果断追击与压进拆关键生产/TC 终结对局，劣势成建制撤退重整而非葫芦娃送人头；远程与攻城器保持射程、近战主动前顶护炮、残血高价值骑兵/英雄拉回僧侣治疗；
     - 顺应文明特色与新兵种/新科技（全部基于声明式标签与属性自动识别，**严禁硬编码 `civId` 或 `defId` 分支**，严格遵守 `AGENTS.md` 红线）。
     - 积极研发关键经济科技（包括负重/手推车/伐木/采矿/磨坊科技）与铁匠铺/大学攻防升级。

3. **深度盟友协同系统（让 2v2 / 4v4 真正有“联军感”）**：
   - 重构 `packages/sim/src/ai/ally-coordination.ts`（并可新增协同辅助模块）：
     - **联军集结同步总攻**：发起进攻前在集结点短时集结，发出协同信号并等待附近盟友响应，形成多路夹击/合兵一处推平敌方核心；
     - **兵种互补协同**：观察可见盟友部队构成（如盟友重骑居多→己方适当提高弓手/长枪/攻城器权重），真正打出联合作战；
     - **智能雪中送炭进贡**：不仅被动响应求援，也主动检测盟友资源缺口/响应具体资源请求（粮/木/金/石），在自身富裕时定向进贡；
     - **主动联防与抢修**：发现盟友主城/奇观/前线受袭，果断驰援解围，而非死等每 60 秒一次的求救信号。
   - **玩家盟友战术指挥入口**：增强 `packages/client/src/ui/diplomacy-modal.ts` 与 `packages/client/src/ui/flare-wheel.ts`，为人类玩家提供直观的**盟友快捷指令**（如：集结总攻、紧急协防、定向求粮/木/金/石、自由进攻/固守防线等——复用现有 `map_flare` 协议与 `intent`/`note` 字段，**不改 `packages/contracts`**！）。

---

## 二、不可违背的工程红线

1. **100% 确定性**：严禁 `Math.random()` / `Date.now()` / 非确定性遍历，所有计算使用整型定点数与确定性排序。
2. **战争迷雾诚实（Fog-of-War Honesty）**：所有 AI 决策严格只读经迷雾过滤的 `PlayerView`，禁止偷看未探索敌方状态。
3. **零硬编码内容特判**：禁止在 `packages/sim` 写 `if (civId === '...')` 或 `if (defId === '...')`。

---

## 三、独占写入边界（严禁越界）

- **允许写入**：
  - `packages/sim/src/ai/**`（整个 AI 子目录全权自主重构）
  - `packages/sim/src/engine/match-setup.ts`
  - `packages/sim/src/engine/command-dispatcher.ts`（仅 `set_player_autopilot` 相关逻辑）
  - `packages/client/src/ui/diplomacy-modal.ts`
  - `packages/client/src/ui/flare-wheel.ts`
  - `packages/sim/src/__tests__/ai-*.test.ts`（新增 AI 强度、宗师托管胜率与盟友协同单测）
- **禁止触碰**：`packages/contracts/`、`packages/data/`、`packages/sim/src/mapgen/`、`packages/sim/src/nav/`、`packages/sim/src/systems/economy.ts`、`packages/sim/src/systems/civ-hooks.ts`、`packages/sim/src/systems/tactics-m10b.ts`、`packages/assets-gen/`、`packages/client/src/render/`。

---

## 四、验收标准与命令

必须新增确定性回归测试并实测验证：
1. **宗师托管（0号人类席位开启 `grandmaster` 托管）vs 标准敌方 AI** 在多组随机种子下**稳定碾压获胜或保持绝对战力/经济领先**（彻底杜绝“宗师兵力只有标准 1/3”的倒挂现象）；
2. **4 人/2v2 联军协同测试**：验证盟友会对玩家/队友信号响应同步集结进攻、联防救火、定向进贡，且保持 100% 确定性哈希一致。

```bash
pnpm --filter @empire/sim typecheck
pnpm --filter @empire/sim test
pnpm sim:arena --matches 2 --ticks 2400
pnpm --filter @empire/client typecheck
```
完成后简洁汇报 AI 架构升级要点、宗师托管 vs 标准实测对比数据、盟友协同能力与测试结果。
