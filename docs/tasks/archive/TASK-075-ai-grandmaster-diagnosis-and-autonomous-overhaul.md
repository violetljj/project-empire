# TASK-075: 实机对局诊断驱动的 AI 终极进化（全权放开 Codex 策略与算法主观能动性）

## 刚刚实机压测抓到的残酷真相（3 分钟 `sim:arena --matches 1 --ticks 3600`）
玩家刚在浏览器开 **F6 AI 托管** 实机观战，直接反馈「还是不够灵动和智能」。我立刻跑了 3 分钟实战诊断，结果一针见血：
```text
P0 A grandmaster aegis_kingdom: score=540 age=dark pop=10/15 gatherers=8/8 workers army=2 (peak=2 lost=0) | delivered F=210 W=30 G=0 S=0 | stock F=50 W=5 G=80 S=200
P1 B casual      steppe_khanate: score=541 age=dark pop=9/28  gatherers=6/6 workers army=3 (peak=3 lost=1) | delivered F=331 W=10 G=0 S=0 | stock F=61 W=85 G=100 S=150
```
**宗师 AI 打了整整 3 分钟（3600 tick）**：
- 8 个村民一共才交了 **`210` 食物、`30` 木材**（还不如休闲 AI 的 `331` 食物！）；
- 城镇中心严重空转（3 分钟只多了区区几个农民，且还在黑暗时代原地踏步）；
- 军队只有 `2` 个人，战损 0、毫无主动侦察骚扰与压迫感，总分 `540` 甚至落后 `casual`（`541`）！

**怪不得玩家看 F6 托管会觉得 AI 发呆、僵硬、不灵动！** 单元测试能绿，不代表真实对局里 AI 真的会玩这个游戏！

---

## 充分授权：放开你的算法与 RTS 战略主观能动性！
玩家非常认可你在算法与策略上的能力，明确希望**给你充分的自主设计空间**，由你亲自：
1. **先做真实对局剖析（用 `sim:arena` / 临时诊断脚本跑 3 分钟、6 分钟、10 分钟对局，跑完清理临时脚本！）**：
   - 亲眼查清为什么村民 3 分钟只交了 210F / 30W？（是不是频繁改派打断交货？是不是走太远采资源？是不是过早花光木头建无关建筑导致卡伐木场/卡房？是不是 `OrderBudget` 被无效高频微操耗光把产农/采矿挤掉了？是不是赶羊把羊赶歪或村民追着走动的羊打转？）
   - 查清为什么部队出得慢、集结慢、战场上显得呆板或缺乏压迫力与灵动拉扯？
2. **自主重构/升级 `packages/sim/src/ai/**` 打造真正“会打《代号：帝国》”的灵动大脑**：
   - **高效不卡顿的开局与中盘宏观**：TC 近乎零空转连续出农、贴近资源放伐木/采矿/磨坊营地、杜绝村民来回横跳白跑路、高效把羊赶到 TC 脚下吃、丝滑从猎物/浆果转农田、动态依边际缺口调配工种、精准把握升时代 / 2TC 暴经济 / 爆兵 / 科技 ROI / 文明专属建筑几何与皇家敕令节奏；
   - **灵动有压迫感、有进退智慧的战场指挥**：斥候积极探图+顺手赶羊+探测敌矿与木区、早期快攻/多线骚扰、分兵协同（前排抗线、远程拉扯+防过量齐射、骑兵绕长枪切经济与后排）、局部战力吃亏果断拉扯撤退重整、遇城防转攻城器（冲车进驻步兵/投石车护卫/爆破手）、僧侣积极治疗/抢圣物/占神圣遗址；
   - **让“观感”明显灵动起来**：玩家按 **F6 开启托管** 时，能肉眼看到 AI 像一位真正的 RTS 老手一样丝滑运营、积极探图赶羊、果断起兵压制、丝滑拉扯走位、主动应对敌情！
   - **清晰难度梯度**：`grandmaster` 在 `sim:arena` 3 分钟/8 分钟实局中对 `casual` 和 `standard` 形成压倒性经济、时代、兵力与战损领先，而 `standard` 同样灵动有趣（仅以更合理的 APM/兵力上限区分，不做木头人）。

---

## 仅需严守的 4 条工程宪法红线
1. **100% 确定性定点数学**（`sim:arena` 重放 `stateHash` 100% 一致）；
2. **战争迷雾绝对诚实（Fog-of-War Honesty）**（严禁偷看未探索敌军）；
3. **零硬编码 `civId`/`defId`**（全部通过 `@empire/data` / `ContentRegistry` 属性、标签、`ArmorClasses`、`buildingAura` 推导）；
4. **代码整洁与测试门禁**：单文件 `< 750` 行、零临时文件残留、`packages/sim/src/ai/**` + `packages/sim/tests/**` 独占文件边界（与其他线程零冲突）、**严禁自行 `git commit`**。

## 量化验收目标（用真实对局数字说话！）
```powershell
pnpm typecheck
pnpm exec vitest run packages/sim/tests/ai.test.ts packages/sim/tests/m8-anti-clipping-and-ai.test.ts packages/sim/tests/m9-lively-ai.test.ts packages/sim/tests/m6-eco-civ-depth.test.ts
pnpm sim:arena --matches 2 --ticks 3600
pnpm sim:arena --matches 2 --ticks 7200
```
- **硬指标参考**：
  - `3600 ticks`（3 分钟）：`grandmaster` 实际交付食物+木材应较旧版（`210F/30W`）**实现数倍跃升**（如稳定达到 `≥ 600+ F`、`≥ 200+ W`、农民数健康增长、显著压制 `casual`）；
  - `7200 ticks`（6 分钟）：`grandmaster` 稳健升入封建/城堡、建立清晰兵种组合并展开有效压制/交战，综合分与胜势显著领先 `casual` 且 **100% DETERMINISTIC**！
