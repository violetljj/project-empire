# TASK-084 — 智能 AI 全面精通 M10A 深度系统 + `shouldDecide` 决策节流提速

- **负责人**：Codex 5
- **所属阶段**：M10A 智能 AI 进阶（紧接 `TASK-075` 42/42 全绿成果！）
- **前置契约（已落地 `packages/contracts/src/ai.ts` & `packages/data/src/packs/base/m10a-progression.ts`）**：
  - `IAIController.shouldDecide?(tick: number): boolean`
  - `PlayerView` 新增迷雾诚实字段：`visibleObjectives`（古商道驿站/中立商驿/神圣遗址）、`economicPolicyId`、`policyCooldownTicks`、`doctrineId`、`prosperityScore`、`prosperityTier`、`researchedTechIds`、`chosenAgeBranches`
  - `SimCommand` 新增：`set_economic_policy`、`adopt_doctrine`、`set_trade_cargo`、`advance_age` 支持 `landmarkTile` & `builderIds`

---

## 0. 严禁越界声明（零冲突多线协作）

- **仅允许修改 `packages/sim/src/ai/**` 与新增 `packages/sim/tests/m10a-ai-mastery.test.ts`**。
- **绝对禁止修改 `packages/sim/src/{engine.ts,engine/**,systems/**,mapgen/**}`、`packages/contracts/**`、`packages/data/**`、`packages/client/**`、`tools/**`**（Codex 3 正在 `TASK-083` 独占优化引擎与 `systems/`）。
- **零硬编码红线**：全部决策必须读取 `ContentRegistry` 的声明式属性（`economicPolicies`、`doctrines`、`prosperityTiers`、`exclusiveGroup`、`gatherRateMultiplierPct`、`isTradeWaystation`、`landmarkBuildingId`），严禁 `if (civId === ...)` 或硬编码单位/科技名！
- **单文件复杂度红线**：新建独立决策模块 **`packages/sim/src/ai/imperial-governance.ts`（≤ 360 行）** 处理国策/信条/地标升代/互斥科技/驿站与商车选货，薄壳接入 `strategic-director.ts` / `hierarchical-ai.ts`！
- **严禁执行 `git commit`**。

---

## 1. 核心交付内容（让 AI 真正“懂经济、懂城建、懂地标、懂国策、懂商路”）

### 1.1 `shouldDecide(tick)` 确定性节流接口（直接为全局模拟提速 2×–3×！）
- 在 `HierarchicalAIController` 实现 `shouldDecide(tick: number): boolean`，严格匹配控制器真实的决策周期（例如按难度 cadence，以及第 0 tick 必决策），使 `SimEngine.dispatchTick()` 在非决策 tick 完全跳过 `getPlayerView(pid)` 分配，**保持输出指令与确定性哈希 100% 一致**！

### 1.2 动态三态国家经济政策切换（`set_economic_policy`）
- 实时感知局势与冷却（`(view.policyCooldownTicks ?? 0) === 0`）：
  - **开局发育期**：使用偏农耕/人口发育的政策（含食/木正向修饰器）；
  - **商贸/高繁荣期**：当拥有市场/商车或繁荣度达到 ≥ 2 档且和平发育时，动态切换至偏贸易/税收政策（`tradeYieldPct > 0` / `prosperityTaxBonusPct > 0`）；
  - **战备暴兵/危机防御期**：当战略态势进入进攻总攻或基地遇袭、兵力显著落后时，果断切至战备军工政策（含 `military` 降费/提训修饰器）暴兵反打；战事平息后再切回经济政策！
- 仅 `standard` 及以上启用动态切国策（`casual` 保持默认政策以拉开难度阶梯）。

### 1.3 物理地标选址升代（`advance_age` + `landmarkTile` + `builderIds`）
- 当满足升代条件且目标分支定义了 `branch.landmarkBuildingId` 时（`hard` / `grandmaster` 优先启用，找不到合适空地则优雅回退 TC 队列升代）：
  - 根据当前战略态势动态选分支（领先或龟缩发育选 `focus === 'economy'`；进攻压制或遇袭选 `focus === 'military'`）；
  - 复用 `base-planner.ts` 在城镇中心安全后方/内环（距 TC `4–8` 瓦片，兼顾增加繁荣度 `prosperityPoints: 5` 与防被拆！）选定合法 `landmarkTile`，指派 `2–4` 名附近村民作为 `builderIds` 发出物理地标升代指令！

### 1.4 城建繁荣度布局意识（Urban Prosperity Diversity）
- 在 `base-planner.ts` 规划民居、磨坊、粮仓、市场、铁匠铺、行会、修道院、大学与文明专属建筑时：
  - 对带 `prosperityPoints > 0` 的建筑赋予额外“靠近 TC `≤ 9` 格内圈选址加权”，并优先补齐**不同种类的市政建筑**（配合防爆茅屋套利的多样性门槛），让 AI 建出的城镇不仅整齐紧凑，还能自然迈入 2–3 档繁荣度吃满税收与练农加速！

### 1.5 帝国永久信条（`adopt_doctrine`）与互斥专精科技（`exclusiveGroup`）
- **信条抉择**：城堡时代且 `(view.prestige ?? 0) >= doc.prestigeCost` 且未选信条时，基于自身文明已解锁兵种构成、当前部队标签占比与建筑风格，在 `registry.doctrines` 中**声明式打分择优采纳**（骑兵占比高 → 骑兵系信条；攻城/城防多 → 工程系信条；商车/步射多 → 商业同盟系信条）！
- **互斥科技避冲突**：筛选可研发科技时，自动跳过与已研或已排队的同 `exclusiveGroup` 科技冲突的选项，并在二选一中根据自身主力标签占比择优研发！

### 1.6 争夺富矿、古商道驿站与商车智能选货（`set_trade_cargo`）
- **富矿优先**：在 `harvest-sites.ts` / `economy-manager.ts` 评估金矿与石矿价值时，纳入 `def.gatherRateMultiplierPct`（180% 富矿获得显著高权重，但综合考虑安全距离与威胁度，绝不盲目送农民！）；
- **占领古商道驿站**：读取 `view.visibleObjectives` 中 `isTradeWaystation` 的目标，当有空闲或巡逻作战分队且敌情允许时，派兵抢占未归己方的驿站，并把已控/探索到的驿站纳入商车远程贸易目标；
- **商车智能切货**：若某基础资源严重告急（如缺木建农田/攻城器、缺食卡农民、缺石修城堡），且黄金充裕时，动态给部分贸易马车发 `set_trade_cargo` 切换运载木材/食物/石料，缺口补齐后切回黄金！

---

## 2. 验证与交付标准（必须全部通过）

1. 新增精炼单测 **`packages/sim/tests/m10a-ai-mastery.test.ts`**（运行 `< 4s`），覆盖：
   - `shouldDecide` 节流生效且重放哈希 100% 一致；
   - AI 在危机/发育切换中真实发出 `set_economic_policy`；
   - AI 在城堡时代威望达标后择优发出 `adopt_doctrine`；
   - AI 优先在安全内环选址建造物理升代地标（`advance_age` 带 `landmarkTile`）；
   - AI 研发互斥专精科技不冲突、遇到资源缺口会给商车发 `set_trade_cargo`、能派兵争夺已探索的 `trade_waystation`。
2. 运行全套验证（用全新极速并行 `sim:arena` 验证新 AI 实力！）：
   ```bash
   pnpm --filter @empire/sim exec tsc --noEmit
   pnpm exec vitest run packages/sim/tests/m10a-ai-mastery.test.ts packages/sim/tests/m9-lively-ai.test.ts
   pnpm --filter @empire/sim build
   pnpm sim:arena --matches 2 --ticks 3600 --difficulty-a grandmaster --difficulty-b casual --fast --profile
   ```
3. 严禁遗留任何临时调试脚本，严禁 `git commit`，回复时汇报新 AI 实测战报与 `ticks/s` 提速结果！
