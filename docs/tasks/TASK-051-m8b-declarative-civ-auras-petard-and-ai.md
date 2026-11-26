# TASK-051: M8B 声明式文明特色建筑光环、自爆爆破手、步兵筑城与 8 文明 AI 流派驱动

## 目标
基于已合入的 `@empire/contracts` 与 `@empire/data` M8B 数据基线（4 通用新建筑 + 6 新兵种 + 8 大文明专属特色建筑 + 7 项新科技 + `buildingAura` / `selfDestructOnHit` / `canBuildTags` / `uniqueBuildingId` / `extraUniqueUnitIds`），在 `packages/sim` 实现 **100% 声明式、零硬编码 `civId`/`defId`、100% 确定性定点数学**的模拟规则与 AI 全面适配！

## 文件边界（严格零重叠）
- **允许写**：
  - `packages/sim/src/systems/building-auras.ts`（新建，≤ 280 行）
  - `packages/sim/src/systems/{influence,economy,combat,trade-civic,civ-hooks}.ts`
  - `packages/sim/src/engine/{engine-state,command-dispatcher,production-phase,entity-lifecycle}.ts`
  - `packages/sim/src/engine.ts`（如仅需接入每 tick `stepBuildingAuras` 薄壳调用）
  - `packages/sim/src/ai/**`
  - `packages/sim/tests/m8b-civ-buildings-and-units.test.ts`（新建，核心回归测试 `< 2s`）
- **严禁写**：`packages/contracts/**`、`packages/data/**`、`packages/client/**`、`packages/assets-gen/**`、`tools/**`。
- **严禁自行 `git commit`**。

## 核心需求（零硬编码红线！）

### 1. 专属建筑与扩展专属兵种权限校验 (`engine-state.ts`, `command-dispatcher.ts`)
- 在 `EngineState` 中收集：
  - `uniqueUnits`: 所有文明的 `uniqueUnitId` + `extraUniqueUnitIds`；
  - `uniqueBuildings`: 所有文明的 `uniqueBuildingId`。
- `build` 指令：若 `state.uniqueBuildings.has(cmd.buildingDefId)` 且 `civ.uniqueBuildingId !== cmd.buildingDefId`，拒绝建造。
- `train` 指令：
  - `ownUnique = civ.uniqueUnitId === cmd.unitDefId || (civ.extraUniqueUnitIds?.includes(cmd.unitDefId) ?? false)`；
  - 若 `!ownUnique && state.uniqueUnits.has(cmd.unitDefId)` 拒绝训练；
  - 保留原有 `castle` 训练 `civ.uniqueUnitId` 的规则，并支持建筑自身 `production.trainableIds` 中的新兵种（注意：若 `steam_foundry` 等专属建筑声明可训 `hand_cannoneer`/`petard`，且该单位 `age` 高于玩家当前时代时，仅允许在 `bDef.tags.includes('unique_building')` 且 `AGE_ORDER.indexOf(player.age) >= AGE_ORDER.indexOf('castle')` 时提前在城堡时代解锁！让赤铁工坊邦的「蒸汽高炉提前火药」规则优雅生效且完全零硬编码！）。

### 2. 声明式 `buildingAura` 执行引擎 (`building-auras.ts` + `influence.ts` + `economy.ts` + `trade-civic.ts`)
所有效果均通过遍历拥有 `def.buildingAura` 的已完工建筑声明式驱动（**严禁写任何 `if (defId === 'ovoo_pasture')` 或 `civId` 特判**）：
1. **联网缩放 (`networkScalePerCopyPct`)**：若某建筑类型有 `networkScalePerCopyPct > 0`（如拜占庭蓄水池），统计己方已完工的同 `defId` 数量 `n`（上限 `5`），将其光环数值按 `100 + (n - 1) * networkScalePerCopyPct` 百分比放大！
2. **空间增益（集成入 `influence.ts` 或 `building-auras.ts` 查询函数）**：
   - `farmBonusPct`：覆盖半径内己方农田采集速率加成（取最大或叠加，取代磨坊默认 `+15%` 成为更强的粮仓 `+25%` / 蓄水池缩放）；
   - `farmGoldPerDeposit`：村民交食物时若其农田在具有 `farmGoldPerDeposit > 0` 的己方光环内，额外获得对应黄金（圣盾骑士修会堂「农田什一税」！）；
   - `militaryTrainPct`：覆盖半径内己方军事生产建筑训练加速；
   - `buildSpeedPct`：覆盖半径内己方未完工工地的修建加速（工匠行会/蒸汽高炉 `+30%`）；
   - `miningGatherPct`：覆盖半径内村民采金/采石速率加成（蒸汽高炉 `+25%` / 蓄水池）；
   - `unitAttackPct`：覆盖半径内己方作战单位攻击加成（英灵长厅/太阳神金字塔 `+15%`）。
3. **周期性建筑特性（在 `stepBuildingAuras` 中按确定性整数周期执行）**：
   - `infantryHealPerInterval`（每 40 tick 为半径内受损己方 `infantry` 回血）；
   - `buildingHealPerInterval`（每 40 tick 为半径内受损己方 `building` 回血，按联网倍率缩放）；
   - `passiveGoldPer40Ticks` / `goldPerNearbyDistinctBuilding`（统计半径内己方不同 `defId` 已完工建筑种类数，每 40 tick 产金，上限 10）/ `goldPerNearbyHouse`（统计半径内己方 `house` 数量，每 40 tick 产金，上限 10）；
   - `prestigePer60Ticks`（每 60 tick 调用 `addPrestige(owner, amount)` 增加帝国威望，让曦阳太阳金字塔大幅加速皇家敕令！）；
   - `spawnEntityDefId` + `spawnIntervalTicks` + `spawnMaxNearby`（每 `spawnIntervalTicks` 检查半径内已有的同 `spawnEntityDefId` 数量，若 `< spawnMaxNearby`，在建筑外围找最近可通行格生成 1 个归属该玩家的实体，如苍穹敖包每 25 秒自动生羊！）。
4. **国内贸易枢纽 (`isDomesticTradeHub`)**：
   - 在 `trade-civic.ts` 的 `remoteMarket` 中：若目标建筑为己方已完工且 `def.buildingAura?.isDomesticTradeHub === true`（且不同于商车的 `home` 市场，或距 `home >= 6` 格），允许己方商车将其作为合法贸易终点往返跑商！

### 3. 通用爆破自爆 (`selfDestructOnHit`) 与 步兵战地筑城 (`fieldBuilderTag`)
1. **`combat.ts`**：当近战武器（`projectileSpeedMilliPerTick <= 0`）命中且 `weapon.selfDestructOnHit === true` 时：
   - 若 `weapon.splashRadiusMilli > 0`，对以目标点为中心、半径 `splashRadiusMilli` 内的全部非友军单位与建筑结算护甲分类溅射伤害（确保 `wall`/`stone_defense`/`building` 渠道正确生效！）；
   - 立即将攻击者自身击杀（`attacker.hp = 0; ctx.onEntityDied(attacker)`），释放爆破事件！
2. **`command-dispatcher.ts` & `economy.ts`**：
   - 在 `onMatchStart` 钩子读取 `fieldBuilderTag` 与 `fieldBuildableTags`（或 `uDef.canBuildTags`），允许具备该标签的作战单位（如霜狼步兵）作为 `build` 指令的合法 `builderIds` 建造匹配标签的建筑（`barracks`/`tower`/`outpost`），并在 `economy.ts` 中赋予这些前线工兵基础修建力（例如 `buildPowerPerTick = 8`）参与施工！

### 4. AI 全面适配 M8B 新建筑、新兵种与 8 文明专属流派 (`packages/sim/src/ai/**`)
- `HierarchicalAIController` 识别并隔离 `uniqueBuildings` 与 `extraUniqueUnitIds`（仅自己文明可用）；
- `StrategicDirector` 优先在黑暗/封建时代规划建造本文明专属建筑 `civ.uniqueBuildingId`（例如苍穹建敖包、霜狼建英灵长厅、紫宸建蓄水池、圣盾建修会堂、玄曜建观星台、新月建大巴扎、曦阳建太阳金字塔、赤铁建蒸汽高炉），并在合适时代建设 `granary`/`guild_hall`/`arsenal`/`keep_tower` 及训练新兵种（含 `eagle_scout`/`nomad_horse_archer`/`camel_rider`/`heavy_crossbowman`/`hand_cannoneer`/`petard`），确保 8 文明全部 `ai.test.ts` 20 项测试与确定性重放哈希 100% 通过！

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/sim exec vitest run tests/m8b-civ-buildings-and-units.test.ts tests/ai.test.ts tests/siege-monk.test.ts
pnpm sim:arena --matches 2 --ticks 600
```
