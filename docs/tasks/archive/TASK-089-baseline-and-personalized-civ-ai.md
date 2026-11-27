# TASK-089 — 基线 AI + 8 大文明个性化“扬长避短”高级战术 AI 架构

- **负责人**：Codex 5
- **所属阶段**：M10 智能 AI 巅峰演进（紧接 `TASK-084` 9/9 全绿与 `3,754 live ticks/s` 提速！）
- **用户核心诉求与授权**：
  > 「对于 ai 算法，可以有一条基线，但是对于不同的文明，也要有更个性化的 ai 算法，使得不同文明的高级 ai 算法也可以扬长避短。」
  - 本单授予你**高度算法与架构自由度**！你可以自由设计基线决策器与文明策略驱动层（Strategy Profile / Playbook / Tactical Policy），只受两条工程红线约束：
    1. **零硬编码文明名红线**：严禁在 `packages/sim/src/ai/**` 中写 `if (civId === 'xuanyao')`；全部个性化行为必须通过 **`CivilizationDef.aiProfile`（已在 `packages/contracts/src/content.ts` 落地 `CivAIProfileSchema`！）+ 声明式 `modifiers`/`hooks`/`buildingAura`/`disabledEntityIds`/`uniqueUnitId`** 驱动！
    2. **防钻牛角尖止损线**：一旦 8 文明个性化 AI 行为测试全绿、且多核 `sim:arena` 实证各文明展现出清晰可辨的差异化策略并保持高水准胜率/确定性，立刻收工交付！

---

## 0. 严禁越界声明（零冲突多线协作）

- **允许修改/新建范围**：
  - `packages/sim/src/ai/**`（建议新建 `packages/sim/src/ai/civ-doctrine.ts` ≤ 350 行统一解码 `CivAIProfile` 与声明式特征，避免把 `strategic-director.ts` 撑成上帝文件！）
  - 新建 **`packages/data/src/packs/base/civ-ai-profiles.ts`**（为全部 8 个文明定义精雕细琢的 `CIV_AI_PROFILES: Record<string, CivAIProfile>`；注意：**暂时不要修改 `civilizations.ts`**，Codex 3 正在 `TASK-080` 中编辑它！你的 `civ-doctrine.ts` 优先读取 `civ.aiProfile`，若为空则根据文明的声明式 `hooks`/`modifiers`/`uniqueBuildingId`/`disabledEntityIds` 自动推导出等价的 `CivAIProfile`——等 Codex 3 交卷后由 Antigravity 2 行把 `CIV_AI_PROFILES` 挂到 `civilizations.ts` 上即无缝合体！）
  - 新建 **`packages/sim/tests/civ-ai-personalities.test.ts`**
- **绝对禁止修改**：`packages/sim/src/{engine.ts,engine/**,systems/**,mapgen/**}`、`packages/data/src/packs/base/civilizations.ts`、`packages/contracts/**`、`packages/client/**`、`tools/**`。
- **严禁执行 `git commit`**。

---

## 1. 架构目标：统一高水准基线 + 8 文明个性化“扬长避短”

1. **统一稳健基线（Baseline Layer）**：
   - `casual` / `standard` 使用干净稳健的通用基线（开局零闲置、不卡房、基础克制转型、基本守家与 M10A 运作），保证任何未来新 Mod 文明也能开箱打出合格水准；
2. **高级个性化“扬长避短”层（`hard` / `grandmaster` 全面激活 `CivAIProfile` + 声明式特质）**：
   - **扬长（Play to Strengths）**：
     - 自动识别并放大本文明的核心优势：如**多建筑联动光环**（`networkScalePerCopyPct` 蓄水池连网 → 主动规划 3–4 座覆盖经济与军营；`goldPerNearbyDistinctBuilding` 观星台 → 刻意在周围拍多样性建筑圈；`farmGoldPerDeposit` 修会堂 → 紧贴修会堂成片开农田；`spawnEntityDefId` 敖包 → 提早拍 2 座生羊；`isDomesticTradeHub` 大巴扎 → 提早拉满国内/驿站双商路；`fieldBuilderTag` 前线工程步兵 → 让步兵直接在前线抢建兵营与哨塔！）；
     - 依据 `powerSpikeAge`、`aggression`、`boomBias`、`tradeBias`、`fortifyBias`、`raidHarassWeight` 差异化调度经济配比（`ecoPriorityWeights`）、升代地标分支（`ageUpFocus`）、国策切换时机、信条选择（`preferredDoctrineId`）与主力兵种配比（`preferredUnitTags` + 特色兵优先级）；
   - **避短（Mitigate Weaknesses）**：
     - 自动规避 `avoidUnitTags` 与残缺科技线（例如缺骑兵板甲/无石墙的游牧与霜狼，不与敌方重堡阵地死磕，而是采用高 `raidHarassWeight` 绕侧翼袭扰矿区/伐木点/商车，遇城墙则转攻城器破局；无骑兵的神国利用高移速步兵 + 僧侣招降反制敌方重骑；前期慢热的火药/铁壁文明提升 `fortifyBias` 优先补哨塔/箭堡/低价反制兵熬过前期，熬到城堡/帝王峰谷一波炮火平推！）；
   - **实时局势变通（Adaptive Override）**：
     - 个性化不是死板剧本！当侦察到敌方正在极端快攻、筑重墙、或出硬克我方主力的兵种时，`grandmaster` 必须动态覆盖偏好配比，立刻切 `war_economy`、补对应 `counterPriorityTags` 反制兵或提前下攻城厂！

---

## 2. 验证与交付标准（必须全部通过）

1. 类型检查与测试全绿：
   ```bash
   pnpm --filter @empire/sim exec tsc --noEmit
   pnpm exec vitest run packages/sim/tests/civ-ai-personalities.test.ts packages/sim/tests/m10a-ai-mastery.test.ts packages/sim/tests/m9-lively-ai.test.ts
   ```
   - `civ-ai-personalities.test.ts` 验证：不同文明的 `grandmaster` AI 真实产生**显著可测的策略差异**（例如：拜占庭铺多座蓄水池+反制兵、新月拉商贸+市场调剂、苍穹早骚扰+绕侧翼、霜狼前线建兵营、赤铁重石矿+炮火、玄曜观星台多样建筑圈+科技领先、圣盾农田重骑、曦阳鹰豹+僧侣控图），且确定性哈希 100% 一致！
2. 用 18 核极速 `sim:arena` 跑一轮 8 文明交叉对比观察真实表现（不需过度死调）：
   ```bash
   pnpm --filter @empire/sim build
   pnpm sim:arena --matches 4 --ticks 3600 --difficulty-a grandmaster --difficulty-b standard --fast --workers 4
   ```
3. 严禁遗留临时脚本、严禁 `git commit`，汇报新增模块与实测战报！
