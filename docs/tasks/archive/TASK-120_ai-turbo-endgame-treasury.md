# TASK-120: AI 热路径提速 + 彻底根治囤金、霜狼哨塔刷屏与残局拖延（AI Turbo & Endgame Brain）

- **优先级**: P0（M12-Turbo 同时解决 AI 12%+ CPU 热点与实测暴露的三大 AI 智商硬伤）
- **指派**: Codex 5 (`packages/sim/src/ai/**`)
- **验收目标**:
  1. **性能**：消除 `ResourceMemory.observe()`（实测占全引擎 **6.8%**）与 `inspectSources()`（**3.7%**）的 $O(N \times M)$ 瓶颈，AI 决策耗时降低 **4× 以上**；
  2. **AI 智商**：根治基准测试实测抓到的三大真问题——① 霜狼领封建狂刷 30 座哨塔卡死在封建时代；② 新月/玄曜等富金文明狂囤 5,000–24,584 黄金却不买粮升帝、不扩兵营、不爆兵/建奇观；③ 绝对优势兵力（64 兵 vs 9 人口）30 分钟内无法终结敌方残余基地！

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/sim/src/ai/**`
- `packages/sim/tests/ai-endgame-and-treasury.test.ts`（新增针对囤金/升代/哨塔节制/残局清场的回归单测）

> **严禁触碰**：`packages/sim/src/engine/**`、`packages/sim/src/systems/**`、`packages/sim/src/nav/**`、`tools/**`。
> **宪法红线**：严禁在 `packages/sim/src/ai/**` 中硬编码任何 `civId` 或 `defId`（如 `frostwolf_jarldom`、`crescent_sultanate`、`outpost`、`springald`）！所有逻辑必须通过 `EntityDef` 标签/属性、`CivAIProfile`、`AgeDef` 等声明式数据驱动；严格遵守战争迷雾诚实原则（只读 `PlayerView`）。

---

## Part 1：AI 决策热路径极速化（实测吃掉 >12% 全引擎 CPU）

1. **`ResourceMemory.observe()`（`packages/sim/src/ai/resource-memory.ts`）从 $O(N_{\text{res}} \times N_{\text{eyes}})$ 降为 $O(N_{\text{res}} + \text{sightArea})$**：
   - 现状：4,000 棵树 × 150 个单位 = 每 10 tick 每位 AI 执行 600,000 次 `eyes.some(...)`！
   - 优化：维护持久化可复用的代际戳 `Uint32Array(mapWidth * mapHeight)` 视野格网与按半径预计算的圆盘行半宽表（与 `FogOfWarSystem` 同理）。每次 `observe` 递增代际号、将每个 `eye` 的视野圆盘涂入格网，之后每个资源点只需 $O(1)$ 查表 `grid[ty * W + tx] === gen`！结果必须与原逻辑 **100% 等价**。
   - 减少不必要的 `{ ...e }` 克隆（仅当记录变化或首次存入 `deposits` 时复制），保持输出按 `id` 升序。

2. **`inspectSources()`（`packages/sim/src/ai/harvest-sites.ts` + `harvest-routes.ts`）去 `Set` 与快剪枝**：
   - 将每 10 tick 新建的 `new Set<number>()`（`blocked`）替换为持久化可复用的代际戳 `Uint32Array(W * H)`（或平铺 `Uint8Array`）！
   - 按资源类型预分组 `drops`（`food`/`wood`/`gold`/`stone`），消除对 4,000 棵树逐一调用 `dropOffResources?.includes(...)` 的内层扫描。
   - 在内层循环中先比较廉价的平方距离 `d >= haul2` 与距离上限，再调用较贵的 `safeGatherLeg` / `safety.exposed`；并在 `wildlife-ai.ts` 的 `wildlifeLaneOpen()` 中当 `survey(frame).predators.length === 0` 时 $O(1)$ 立刻返回 `true`！
   - 对 `wood` 节点调用 `routes.distance(...)` 前，若已有足够近的木材（或距离远超最近合法木源）注意避免为 3,000 棵跨海/地图对角的远树做无意义路径检查（确保不改变正常采伐与海岛/森林地图经济行为）。

3. **`ScoutMemory.observe()`（`scout-memory.ts`）与 `HierarchicalAIController.decide()`（`hierarchical-ai.ts`）**：
   - `hierarchical-ai.ts:145-146`：`getPlayerView` 返回的 `ownEntities` / `visibleEnemies` 已经有序，增加 $O(N)$ 有序性检测，已有序则零拷贝零排序直接复用。
   - `scout-memory.ts` 减少重复分配与无意义 `eyes.some` 扫描。

---

## Part 2：彻底修复三大实测 AI 智商硬伤（零硬编码 civId/defId！）

### 痛点 1：前线野战建筑无限刷屏导致卡在封建时代（实测霜狼领 15 分钟狂造 30 座哨塔、0/3 升城堡！）
- **根因已定位**：`packages/sim/src/ai/civ-fieldcraft.ts:22-51` (`layFieldworks`)：
  - `layFieldworks` 在 `hierarchical-ai.ts:205` 早于 `developSettlement` 与 `marketInvestment` 执行，抢光了全部木材；
  - 既没有限制时代（黑暗时代就造了 8 座哨塔！），也没有限制前线非生产建筑（防御塔/哨塔）的总数上限！步兵每走 8.5 格就再造一座，直到刷出 30 座把经济彻底掏空。
- **修复要求**：
  - 黑暗时代禁止 `layFieldworks`（必须 `view.age !== 'dark'` 且 `workers.length >= 12`）；
  - 限制前线工程总上限（例如距离主城 `>= 7000` 的前线防御/瞭望建筑总数上限 `2` 座、前线兵营上限 `2` 座），且场上有未完工前线工程时不重复铺地基；
  - 保护经济与升代木材储备：必须满足 `stock.wood >= def.cost.wood + 200`（若正准备建市场或缺农田/民房，再预留额外木材，不得抢占住房/市场/农田/升代预算）。

### 痛点 2：富金文明狂囤 5,000–24,584 黄金不买粮升帝、不扩产、不建奇观
- **根因已定位**：
  1. `market-exchange.ts:20`：`imminent = stock.food + 400 >= age.advanceCost.food` 导致城堡时代手握 `1309` 粮 + `5042` 金时仍判定为非 `imminent`，拒绝用富余黄金买 `500` 粮秒点帝王时代！
  2. `market-exchange.ts:27-29`：`targetFood <= 400`、`targetWood <= 380`、`targetStone = 0`（有 2 TC 后），导致帝王时代手握 `24,584` 黄金却因 `food >= 400 && wood >= 380` 一单都不买！
  3. `construction-priorities.ts:27-38` (`marketInvestment`)：仅在 `food < 300 || wood < 2*market.wood` 才规划市场；若黄金已 `>= 600` 但粮木刚好略高于阈值就永远不造市场。
  4. `macro-expansion.ts:22`：兵营/马厩/靶场上限硬封死在 `4` 座，有 `24,000` 黄金和 60 农民也造不出第 5~8 座产兵建筑！
- **修复要求**：
  - **`marketInvestment`**：当 `!crisis` 且未拥有市场、已到封建及以上且 `stock.gold >= 550`（尤其是 `stock.gold >= stock.food + stock.wood` 或正攒升代资源）时，主动规划建设市场；
  - **`MarketExchange.run`**：
    - 放宽 `imminent`：只要 `age` 存在且（`stock.food + 400 >= age.advanceCost.food` **或** `stock.gold >= age.advanceCost.gold + 500` 且满足升代前置建筑/农民数），即刻把 `ageFood` 纳入买粮目标，用富余黄金果断买粮秒升城堡/帝王！
    - 富金泄洪机制：当 `surplus >= 1000`（扣除升代金后）时，动态抬高 `targetFood` 与 `targetWood`（例如随 `surplus` 线性升至 `1800`），且在缺城堡或进入帝王且兵力充沛时纳入 `targetStone`（城堡 `650` 石 / 奇观所需石料）以买石拍城堡或奇观；
    - 富金时（`surplus >= 1200`）单次购入上限由 `8` 手提高到 `15` 手、交易冷却由 `45` tick 缩短至 `20` tick！
  - **`macro-expansion.ts` & `strategic-director.ts`**：
    - 城堡/帝王时代当资源充裕（`food + wood + gold >= 1800`）或农民 `>= 32` 时，生产建筑上限从 `4` 提升至 `6–8` 座；
    - 帝王时代 `armyGoal` 允许随人口上限充分扩军（直逼 `popCap - workers`），不再手握万金停产；
    - 城堡/帝王攻城期 `siegeGoal` 提升至 `Math.min(5, 2 + Math.floor(army.length / 10))`。

### 痛点 3：绝对优势无法终结残局（实测 64 军 vs 9 人口打满 30 分钟 `Decisive 0/2`！）
- **根因已定位**（4 处代码合力导致）：
  1. `civ-production.ts:133-136`：纯反攻城单位（带 `anti_siege` 标签、无对建筑高加成，如弩炮 `springald`）因为 `!weapon.splashRadiusMilli` 拿到了与冲车/投石机一样的拆城高分，导致 AI 造了 **9 台弩炮**、只造了 **1 台冲车**！
     - **修复**：对防御工事的攻城高分（`+28`）只授予真正的**拆建筑攻城器**（`tags.includes('siege')` 且任意武器 `(damageByClass.building ?? 0) >= 35`）；纯 `anti_siege`（非拆建筑器）在已有 `>= 2` 台且高于已侦察敌方攻城器数量时给予强递减惩罚，不再盲目造 9 台弩炮！
  2. `tactical-micro.ts:461-543` (`siegeColumn`)：`battery = machines[0]` 只让 2 名护卫跟着编号最小的攻城器（比如一台旧弩炮），其余冲车/投石机因距离这 2 名护卫 `> 5200` 而不断被下发 `stop` 指令原地罚站！
     - **修复**：优先选真正的拆建筑攻城器作为领衔 `battery`；对于每一台攻城器，只要其自身 `6500` 半径内有 `>= 2` 名己方非攻城战斗单位（不局限于那 2 个固定 `guards`），就允许其推进并开火拆城！
  3. `civ-fieldcraft.ts:149-155` (`attackableOnRaid`)：纯骑兵团无论多大（哪怕 40 骑兵、对面只剩 1 座残血主城！）都拒绝攻击任何带武器建筑（TC/城堡/塔）！
     - **修复**：`attackableOnRaid` 仅对**小型**游击骑兵队（`group.length < 10`）生效；大军团（`>= 10` 人）或正在执行主力推进时必须果断强拆敌方主城与产兵建筑！
  4. `tactical-micro.ts:223-249` (`retreatFromForts`) + 残局全图扫荡（`assault-waves.ts` + `tactical-micro.ts`）：
     - 当敌方防御点周围我方兵力形成绝对碾压（`support.length >= 12 && support.length >= defenders.length * 2 + 4`）时，禁止因“无攻城器”触发 `withdraw-fort-` 后撤，一鼓作气拆毁！
     - 当 `memory.campaignContacts.filter(e => !e.vacated)` 为空（敌主基地已平推、残兵/分矿躲在战争迷雾里）且我方军队 `>= 8` 时，不再只派 1 个斥候慢慢逛街、全军原地发呆！派出最多 `3–4` 支机动清剿分队（每队 `2–5` 人，优先快骑）用 `attack_move` 分别扫荡不同未探索/最陈旧的扇区（通过 `memory.frontier` + `recordDestination` 错开目标扇区），高效猎杀敌方残余产兵建筑与农民，彻底达成**正式征服胜利**！
     - 同步确保主力拆建筑优先级把能产兵的建筑（`production.trainableIds.length > 0`，即 `victory.ts` 判定征服的 `roster.forces` 目标！）与敌方主城排在农田/民房之前。

---

## 工程红线与验收命令
- 100% 确定性，零硬编码 `civId`/`defId`，严格迷雾诚实，单文件 `≤ 650` 行（如 `tactical-micro.ts` 接近 675 行，可把残局扫荡辅助函数抽到独立小文件如 `endgame-sweep.ts`，严禁把单文件胀破 750 行！）。
- 新增 `packages/sim/tests/ai-endgame-and-treasury.test.ts` 验证：
  1. `ResourceMemory` 视野格网与旧扫描逻辑 100% 等价；
  2. 富金文明（手握 3000+ 金、缺粮）会在市场主动买粮并点击升代/购石，不会无限囤金；
  3. 前线工程建筑（如霜狼野战步兵）受时代与数量上限约束，不会在黑暗/封建刷出 >2 座前线哨塔；
  4. 绝对兵力优势且已知目标清空时，AI 会派出多支清剿分队用 `attack_move` 扫荡迷雾，并在找到敌残余产兵建筑/农民后完成征服；
  5. 攻城推进时不会因旧反攻城单位卡住冲车/投石机的开火推进。
- 完成后运行并确保全绿：
  ```powershell
  pnpm typecheck
  pnpm --filter @empire/sim build
  pnpm vitest run packages/sim/tests/ai-endgame-and-treasury.test.ts packages/sim/tests/ai-economy.test.ts packages/sim/tests/ai-combat.test.ts packages/sim/tests/ai-civ-identity.test.ts packages/sim/tests/ai-countdown.test.ts packages/sim/tests/ai-wildlife.test.ts packages/sim/tests/ai-naval.test.ts
  ```
  （确保 `packages/sim/tests/ai*.test.ts` 全部通过！）
