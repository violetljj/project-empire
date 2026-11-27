# TASK-128: M13 八文明千局数据驱动平衡大调优 + AI 全面精通 M10B 立体战术、四季与经典开局规则

- **优先级**: P0（解决实测 8 文明严重失衡 `85.7% vs 21.4%` + AI 全面适配 M13）
- **指派**: Codex 5 (`packages/data/src/packs/base/{civilizations,civ-ai-profiles}.ts` + `packages/sim/src/ai/**`)

> 前置实测证据（刚在 `fd585b3` 跑完的 56 局双循环 `open_plains` 15min 16 核基准）：
> - **严重超模**：`steppe_khanate` **85.7% (12-2)**，`100%` 城堡 @ `10:07`，`337.4 res/min`（全员断层第一）
> - **偏强**：`frostwolf_jarldom` **71.4% (10-4)**，`262.6 res/min`
> - **健康中游**：`aurelian_empire` **57.1%**、`crescent_sultanate` **50.0%**、`solaris_dominion` **42.9%**
> - **偏弱**：`xuanyao_dynasty` **35.7%**、`ironforge_guild` **35.7%**（城堡 @ `14:29` 太慢）
> - **严重垫底（默认主角文明！）**：`aegis_kingdom` **21.4% (3-11)**，仅 `28.6%` 上城堡，`220.2 res/min`！

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/data/src/packs/base/civilizations.ts`
- `packages/data/src/packs/base/civ-ai-profiles.ts`
- `packages/sim/src/ai/**`
- `packages/sim/tests/ai-*.test.ts`、`packages/sim/tests/civ-ai-personalities.test.ts`

> **严禁触碰**：`packages/sim/src/{engine.ts,types.ts,engine/**,systems/**,nav/**}`（Codex 1）、`packages/data/src/packs/base/tactics.ts`、`packages/contracts/**`、`packages/client/**`（Codex 2 / Codex 4）、`tools/**`。
> 注意：Codex 1 正并行在模拟核实现 `upgrade_turret`、`field_stakes`、`treatyRemainingTicks`、`startingAge`、`startingResourcesMode`、`waterFrozen` 的底层生效逻辑；这些契约字段均已由 Antigravity 写入 `@empire/contracts` 与 `@empire/data`，你直接按契约编写与测试 AI 决策即可！

---

## 必做清单

### 1. 数据驱动八文明平衡重调（零护甲泄露 + 56 局循环验证！）
1. **定位并温和收窄 `steppe_khanate` 前期雪球（85.7% → ~48–56%）**：
   - 审视 `civilizations.ts` 中 `steppe_food_hunt`（当前 `1.2` 全采食加成 + `bonusSheep: 2` + `house` 8 人口 + `ovoo_pasture` 自动生羊叠加过猛！），适度回调如 `steppe_food_hunt: 1.1`、`bonusSheep: 1`（保留其游牧高速骑射与掠夺特色，不伤文明灵魂！）。
2. **微调 `frostwolf_jarldom` 前期资源溢价（71.4% → ~48–56%）**：
   - 将开局资源从 `225/225` 回调至 `200/200`（仍自带 2 民兵先手与步兵筑城/伐木优势），或微调 `frost_wood_rate` `1.15 → 1.08`。
3. **定向扶正 `aegis_kingdom`（21.4% → ~45–55%）**：
   - 核查为何圣盾 15 分钟仅 28.6% 上城堡：既有数据侧（缺少早期经济加速，仅农田储量与建造退 12 木在黑暗/封建前 8 分钟几乎零增益！），也可能有 `civ-ai-profiles.ts` 侧（`fast_castle_knights` 偏执过早升本或兵农比失衡）。
   - 给圣盾补强声明式前期内政质感（例如轻微农田/全食品或砍树节奏加成，或骑士修会堂前期可及性/光环反馈，同时保持骑士+长弓+防御视野的核心身份），并调优 `aegis_kingdom` 的 AI 档案使其平稳到达封建/城堡！
4. **温和抬升 `xuanyao_dynasty` & `ironforge_guild`（35.7% → ~45–55%）**：
   - 核查玄曜开局 5 村但仅 `100` 食物导致的 TC 断农问题（可微调至 `125–140` 食物或优化玄曜开局采食分配）；
   - 核查赤铁为什么 `14:29` 才上城堡（开局 `190` 食物偏低且 AI 过早拍工业/矿场消耗木材延误封建/城堡，可调平开局食物至 `200` 并优化其 `civ-ai-profiles.ts` 升本节奏）。
5. **实测闭环验证**：
   - 必须实际运行：
     1. `pnpm balance:lab --mode audit` → **0 护甲泄露，24/24 时代达标**；
     2. `pnpm sim:arena --fast --round-robin --ticks 18000 --workers 16 --template open_plains` → **全部 8 文明领先率收敛至 `35%–65%` 区间（核心目标 `40%–60%`，无任何 `>70%` 或 `<30%` 极端离群国！）**，且各文明 `mean final gold < 600`、`castle` 到达率均衡；
     3. 额外跑一轮多地形混合验证 `pnpm sim:arena --fast --matches 16 --ticks 18000 --workers 16 --template all` 确认不同地貌下稳健且无性能回退（`worker ms/live tick <= 1.15ms`）。

### 2. AI 全面精通 M13 新系统（`packages/sim/src/ai/**`）
严格遵守 **零硬编码 `civId` / 零作弊（仅读 `PlayerView`）** 原则：
1. **炮塔升级决策（`upgrade_turret`）**：
   - 在城堡/哨塔（匹配 `registry.turretUpgrades` 的 `applicableTags`）完工且经济宽裕（不卡村民与升本资源）时，按战场态势自动安装最克制的炮塔：
     - 见到敌方较多近战/冲车或紧贴前线 → `boiling_oil`；
     - 城堡时代见到敌方攻城器（`siege`）或远程压制 → `springald`；
     - 帝王时代核心城堡/前沿箭堡 → `cannon`。
2. **野战拒马桩布防（`field_stakes`）**：
   - 当侦察到敌方拥有骑兵威胁（`cavalry` / `camel`）且己方已入封建时代、木材富余时，在关键前线防御建筑/资源点面向敌方的一侧布置 1–3 处 `field_stakes`（设置严格总量上限 ≤ 4，严禁重演霜狼乱铺 30 前哨！）。
3. **停战期策略（`view.treatyRemainingTicks`）**：
   - 当 `treatyRemainingTicks > 0` 时：
     - 不派兵浪费时间去撞敌方基地，改为**极限经济爆发（多 TC、早升时代、补满农田与科技、集结大军与前线营房）**；
     - 在停战倒计时最后 30 秒将主力集结至己方边境集结点，停战结束立刻发起有组织的协同攻势！
4. **高起始时代 & 死亡竞赛开局适配（`view.startingAge` / `view.startingResourcesMode`）**：
   - 当开局资源极高（如 `resources.food >= 3000 && resources.wood >= 3000`）或已处城堡/帝王时代时：
     - 立刻放开多线爆建（同时下多个兵营/马厩/靶场/攻城厂/城堡）与快速拉满铁匠铺科技，避免死亡竞赛模式下傻傻按黑暗时代 1 座兵营慢慢发育！
5. **冬季冰封态势感知（`view.waterFrozen`）**：
   - 在 `waterFrozen === true` 时适当放宽涉水/跨河进攻与驻防警惕，不因旧水域阻碍而放弃战机。

### 3. AI 性能守门
- 新增逻辑全部挂在合理的节拍门控下（如炮塔与拒马桩每 40–60 tick 检查一次），严禁增加每帧 O(N²) 扫描；确保 56 局 16 核基准 `worker ms/live tick` 与优化前持平或更低！

---

## 验收标准与命令
1. 在 `packages/sim/tests/ai-m13-adaptation.test.ts` 新增单测：
   - 验证 AI 在经济充裕时能为哨塔/城堡发出 `upgrade_turret`；
   - 验证 AI 在停战期专注发育不发起无效进攻；
   - 验证 AI 在死亡竞赛高资源开局快速拍下多军事建筑并暴兵；
   - 验证 8 文明 `balance:lab --mode audit` 0 告警。
2. 全量验证命令：
```powershell
pnpm typecheck
pnpm --filter @empire/data build
pnpm --filter @empire/sim build
pnpm data:lint --strict
pnpm balance:lab --mode audit
pnpm vitest run packages/sim/tests/ai-m13-adaptation.test.ts packages/sim/tests/ai-endgame-and-treasury.test.ts packages/sim/tests/civ-ai-personalities.test.ts packages/sim/tests/m9-lively-ai.test.ts
pnpm sim:arena --fast --round-robin --ticks 18000 --workers 16 --template open_plains
```
- 要求：全绿、0 护甲泄露、8 文明 56 局循环显著收敛至均衡区间、0 大文件告警！
