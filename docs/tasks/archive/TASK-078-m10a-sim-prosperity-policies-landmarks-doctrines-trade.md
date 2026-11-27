# TASK-078 — M10A 模拟核深度拓展：城镇繁荣度、国家经济政策、物理地标升代、帝国信条、互斥科技、富矿与商道驿站

- **负责人**：Codex 3
- **所属阶段**：M10A（经济 / 发展 / 贸易 / 城建 / 文明特色 / 科技树深度）
- **前置契约（已由 Antigravity 完成并验证 0 Error）**：
  - `packages/contracts/src/content.ts`：`TechDef.exclusiveGroup`、`AgeBranchDef.landmarkBuildingId`、`EntityDef.{prosperityPoints, isTradeWaystation, gatherRateMultiplierPct}`、`EconomicPolicyDef`、`ImperialDoctrineDef`、`ProsperityTierDef`、`ContentPack.{economicPolicies, doctrines, prosperityTiers}`
  - `packages/contracts/src/commands.ts`：`advance_age` 新增可选 `landmarkTile` & `builderIds`；新增 `set_economic_policy`、`adopt_doctrine`、`set_trade_cargo`
  - `packages/contracts/src/snapshot.ts`：`veteranRank` 上限升至 `3`；`EntityRenderState` 新增 `waystationOwnerId` / `waystationCaptureProgress` / `tradeCargoResource` / `landmarkAgeTarget` / `landmarkBranchId`；`PlayerHudState` 新增 `economicPolicyId` / `policyCooldownTicks` / `doctrineId` / `prosperityScore` / `prosperityTier`
  - `packages/data/src/packs/base/m10a-progression.ts` + `ages.ts` + `registry.ts`：`resolveEntityDef(civId, techIds, chosenBranchIds, activePolicyId?, doctrineId?)` 已支持自动合入政策与信条修饰器！

---

## 0. 严禁越界声明（零冲突多线协作）

- **绝对禁止修改 `packages/sim/src/ai/**`**（Codex 5 正在 `TASK-075` 独占重写 AI 层）。
- **绝对禁止修改 `packages/contracts/**`、`packages/data/**`、`packages/client/**`、`packages/assets-gen/**`**。
- **严禁执行 `git commit`**。
- **反上帝文件红线**：核心新逻辑拆入 **`packages/sim/src/systems/m10a-depth.ts`（新建，≤ 360 行）**，对 `engine.ts`、`command-dispatcher.ts`、`production-phase.ts`、`entity-lifecycle.ts`、`snapshot-builder.ts`、`economy.ts`、`trade-civic.ts`、`combat.ts`、`mapgen/resources.ts` 仅做薄壳接入！

---

## 1. 必须实现的 7 大深度玩法机制（100% 确定性定点运算，零硬编码 `civId`/`defId`）

### 1.1 城镇繁荣度与三档繁荣红利（Urban Prosperity Tiers 1–3）
- 玩家状态 `SimPlayerState` 新增：`prosperityScore?: number`、`prosperityTier?: number`、`economicPolicyId?: string`（默认 `'agrarian'`）、`policyCooldownTicks?: number`、`doctrineId?: string`。
- 每隔 `20` ticks（及建筑完工/被毁时）确定性重算每位玩家的 `prosperityScore` 与 `prosperityTier`：
  - 扫描所有已完工、未死亡、属于该玩家且 `def.prosperityPoints > 0` 的建筑；若其距该玩家任一已完工 `town_center` 中心曼哈顿/欧氏距离 ≤ `9` 瓦片（`9 * MILLI_TILE`），计入 `prosperityScore`（单座建筑只计一次）。
  - 依据 `registry.prosperityTiers`（按 `tier` 升序）计算当前 `prosperityTier`（0 / 1 / 2 / 3）。
- 繁荣度红利生效：
  1. **周期税赋**：每 `60` ticks 发放 `Math.floor(tierDef.taxGoldPer60Ticks * (100 + policy.prosperityTaxBonusPct) / 100)` 黄金（最小 0）；
  2. **TC 练农提速**：在 `production-phase.ts` 中，当 `town_center` 训练 `villager` 时，叠加 `tierDef.villagerTrainPct` 的生产进度加速；
  3. **TC 防御火力强化**：在 `combat.ts` 中，当 `town_center` 射击时，伤害按 `100 + tierDef.tcAttackBonusPct` 百分比放大。

### 1.2 三态国家经济政策切换（`set_economic_policy`）
- 新指令 `{ type: 'set_economic_policy', playerId, policyId }`：
  - 校验 `registry.economicPolicies.get(policyId)` 存在、不等于当前政策、且 `(player.policyCooldownTicks ?? 0) === 0`。
  - 生效后设置 `player.economicPolicyId = policyId`、`player.policyCooldownTicks = policyDef.cooldownTicks`（`600` ticks = 30s），并重新调用 `rebuildPlayerDefs`（必须向 `registry.resolveEntityDef` 传入 `player.economicPolicyId` 与 `player.doctrineId`！）。
  - 同步刷新已有单位/建筑的 `maxHp`（同科技升级逻辑，保持比例或增幅一致），每 tick 递减 `policyCooldownTicks` 至 0。
  - 在 `trade-civic.ts` 中：
    - 商车贸易收益叠加 `policy.tradeYieldPct` + `doctrine.tradeYieldPct` + 所控商道驿站加成（每座 `+25%`，上限 `+50%`）；
    - 市场交易税 `fee` 按 `policy.marketFeeDiscountPct`（`50%` 即减半）折减。

### 1.3 物理地标选址升代（Physical Landmark Age-Up + 100% 向后兼容）
- `advance_age` 指令支持双路径：
  1. **旧路径（无 `landmarkTile`）**：完全保留现有在 `town_center` 队列推进时代的行为（确保所有既有测试与 AI 100% 兼容不破！）。
  2. **M10A 新路径（提供 `landmarkTile`）**：
     - 校验时代顺序、`requiredPreviousAgeBuildings`、前置资源、没有进行中的时代升级或未完工地标、`branch.landmarkBuildingId` 存在、且 `landmarkTile` 可放置该地标建筑（复用 `canPlaceBuilding` 校验）。
     - 立即扣除 `nextAgeDef.advanceCost`，在 `landmarkTile` 生成未完工的 `branch.landmarkBuildingId` 建筑实体，并在 `SimEntity` 记录 `landmarkAgeTarget: cmd.targetAge` 与 `landmarkBranchId: branch.id`；若提供了 `cmd.builderIds`，立刻派这些村民前去建造！
     - 当该地标在 `entity-lifecycle.ts` `buildingCompleted` 完工时，触发时代晋升逻辑（设置 `player.age = landmarkAgeTarget`、写入 `player.chosenAgeBranches[targetAge] = landmarkBranchId`、`rebuildPlayerDefs`、发放 `branch.grantResources` 与 `branch.grantUnits`、推 `age_advanced` 事件）。
     - 若地标建造中途被摧毁，不自动升代，玩家可重新发起升代（释放锁）。已完工地标自带 `buildingAura`（已有 `building-auras.ts` 自动生效！）与 `prosperityPoints: 5`。

### 1.4 帝国永久信条（`adopt_doctrine`）
- 新指令 `{ type: 'adopt_doctrine', playerId, doctrineId }`：
  - 校验玩家尚未选择过信条（`!player.doctrineId`）、信条存在、`AGE_ORDER.indexOf(player.age) >= AGE_ORDER.indexOf(doc.minAge)`、且 `(player.prestige ?? 0) >= doc.prestigeCost`。
  - 扣除 `prestigeCost`，设置 `player.doctrineId = doctrineId`，立刻 `rebuildPlayerDefs` 并刷新单位/建筑 `maxHp`。
  - 信条特殊效果：
    - `fortRepairPer40Ticks > 0`：每 `40` ticks 为该玩家所有已完工、未满血且带 `defense` 标签的建筑回复 `fortRepairPer40Ticks` HP；
    - `tradeYieldPct`：叠加至商车贸易收益；
    - `marketNoPricePenalty === true`：在 `trade-civic.ts` `exchange` 中，买卖不产生市场涨跌价惩罚（价格锁定基准 `100 / 100 / 130`，且 `fee` 仍按最低税率结算）。

### 1.5 科技树互斥专精组（`exclusiveGroup`）
- 在 `command-dispatcher.ts` 的 `research` 校验中：
  - 若 `tech.exclusiveGroup` 非空，检查 `player.researchedTechIds` 以及该玩家所有建筑当前 `productionQueue` 中的 `research` 项：只要存在另一项属于同一 `exclusiveGroup` 的科技，立即拒绝研发！

### 1.6 战略地图节点（富矿 / 古商道驿站）与贸易装货/劫掠深度
- **富矿采集倍率**：在 `economy.ts` 中，若资源节点的 `def.gatherRateMultiplierPct` 非空（`rich_gold_mine` / `rich_stone_mine` 为 `180`），采集效率按该百分比放大！
- **古商道驿站（`trade_waystation`）占领与收益**：
  - 在 `SimEntity` 新增 `waystationOwnerId?: PlayerId`、`waystationCaptureProgress?: number`（0–100）、`waystationCapturingPlayerId?: PlayerId`。
  - 每 tick 扫描 `def.isTradeWaystation === true` 的中立实体：若有且仅有一方（或同盟）的军事单位/僧侣在 `4.5` 瓦片半径内，占领进度每 tick `+2`（5 秒夺取），敌方靠近则先清零再逆转；占领满 `100` 后归属 `waystationOwnerId`！
  - 效果：
    1. 归属方每 `60` ticks 获得 `5` 黄金过路税；
    2. 在 `fog.ts` 中为归属方提供该驿站 `visionRadiusTiles`（7 格）视野；
    3. 归属方每控制 1 座驿站，商车贸易收益 `+25%`（上限 `+50%`）；
    4. 任意玩家的商车都可将 `trade_waystation` 视为合法远程贸易目标（与 `neutral_market` 相同逻辑，只要 `def.isTradeWaystation` 即可！）。
- **商车自由选货（`set_trade_cargo`）与劫掠赏金**：
  - 在 `SimEntity` 新增 `tradeCargoResource?: ResourceType`（默认 `'gold'`）。
  - 新指令 `{ type: 'set_trade_cargo', playerId, entityIds, resource }`：对玩家名下所有带 `trade` 标签的实体设置 `tradeCargoResource = cmd.resource`。
  - 在 `trade-civic.ts` `stepCart` 到家卸货时，按 `cart.tradeCargoResource ?? 'gold'` 发放对应资源（若为 `stone` 按 `75%` 折算以防石料溢出，其余 100%）。
  - 在 `combat.ts` / `entity-lifecycle.ts` 击杀实体时：若阵亡单位是满载返程的贸易马车（`(victim.tradeGoldCarried ?? 0) > 0`），向击杀方发放 **50% 载货价值** 的劫掠赏金（与载货类型一致，或黄金）！
- **地图生成器对称投放（`packages/sim/src/mapgen/resources.ts`）**：
  - 在所有随机地图模板的中立争议区，确定性对称生成 `1` 对 `rich_gold_mine`（每侧 2 块或中线对称 2 块）、`1` 对 `rich_stone_mine`、以及 `1`–`2` 座 `trade_waystation`（沿用现有对称放置与防重叠距离校验，确保任何种子不卡出生点、不阻塞寻路！）。

### 1.7 三星王牌老兵与战地指挥官光环（`veteranRank 1..3`）
- 在 `combat.ts` 中将老兵晋升扩展为 3 档：`killCount >= 2` → 1 星，`>= 5` → 2 星，`>= 10` → 3 星（皇家近卫），3 星额外 `+15%` 攻击与 `+15%` 生命上限。
- 3 星单位辐射 **4 瓦片战地指挥官光环**：周围 4 瓦片内友军攻击冷却缩短 `8%`（攻速 `+8%`，不可叠加自身多次，按每单位取最优一次生效）。

### 1.8 托管副官、快照与确定性哈希（必查！）
- **`engine.ts` `deputyOrder`**：把 `set_economic_policy`、`adopt_doctrine`、`set_trade_cargo` 纳入 `economy`（与 `full`）副官许可范围。
- **`snapshot-builder.ts`**：
  - `PlayerHudState` 完整导出 `economicPolicyId`、`policyCooldownTicks`、`doctrineId`、`prosperityScore`、`prosperityTier`；
  - `EntityRenderState` 完整导出 `waystationOwnerId`、`waystationCaptureProgress`、`tradeCargoResource`、`landmarkAgeTarget`、`landmarkBranchId`；
  - `computeStateHash` 必须纳入全部新增玩家与实体状态字段，保证 100% 重放哈希一致！

---

## 2. 验证与交付标准（必须全部通过）

1. 新增单测 **`packages/sim/tests/m10a-depth-systems.test.ts`**（精炼务实，运行 `< 1.5s`），覆盖全部 7 大机制 + 确定性重放哈希一致：
   - 繁荣度 1→2→3 档位计算、周期税收与 TC 练农/攻击加成；
   - 经济政策切换、冷却拦截、修饰器重算（如 `war_economy` 降军费）与市场折税；
   - 物理地标升代（选址建地标 → 完工升代 + 发奖 + 光环）与旧 TC 升代向后兼容；
   - 城堡时代声望采纳帝国信条（不可二次更换 + 城防自愈 / 无市场涨价惩罚）；
   - 互斥科技组（研发 `spec_heavy_phalanx` 后拒绝 `spec_swift_raiders`）；
   - 富矿 180% 采集速度、古商道驿站占领/收税/视野/商路加成、商车切货（木/粮/石）与被劫掠 50% 赏金；
   - 3 星王牌老兵晋升与 4 瓦片指挥官攻速光环；
   - 相同种子 + 相同 M10A 指令序列重放 2 次，`stateHash` 100% 相同！
2. 运行以下验证命令并确认全绿：
   ```bash
   pnpm --filter @empire/sim exec tsc --noEmit
   pnpm exec vitest run packages/sim/tests/m10a-depth-systems.test.ts packages/sim/tests/m6-eco-civ-depth.test.ts
   pnpm sim:arena --matches 2 --ticks 600
   ```
   （注：若 `packages/sim/src/ai/` 此时正被 Codex 5 改写导致 `sim:arena` 临时编译异常，先跑 `packages/sim/tests/m10a-depth-systems.test.ts` 与 `m6-eco-civ-depth.test.ts` 并在汇报中说明即可，绝对不要碰 `packages/sim/src/ai/**`！）
3. 回复时简要汇总改动文件、新增行数与实测结果，严禁 `git commit`。
