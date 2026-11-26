# TASK-039: 时代双路线晋升 · 帝国威望与敕令 · 主动战术战技 · 冲车进驻加速 · 反攻城/加农炮弹道（M7）

- **负责线程**：Codex 1（确定性模拟核）
- **前置契约**：Antigravity 已在 `@empire/contracts`、`@empire/data`（`ages.ts` 时代双路线、`abilities.ts` 三大主动战技、`edicts.ts` 三大帝国敕令、`springald` 重型扭力弩炮、`bombard_cannon` 重型加农炮、`ContentRegistry` 分支与技能/敕令解析）与 `packages/sim/src/types.ts` 落齐全部契约。
- **严格文件边界（零重叠）**：
  - 允许新增：`packages/sim/src/systems/abilities-edicts.ts`, `packages/sim/tests/m7-landmarks-edicts-siege.test.ts`
  - 允许修改：`packages/sim/src/systems/{combat,movement,economy,influence,trade-civic}.ts`, `packages/sim/src/engine.ts`, `packages/sim/src/engine/{command-dispatcher,entity-lifecycle,production-phase,snapshot-builder,unit-orders}.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/data/**`, `packages/sim/src/ai/**`, `packages/sim/src/mapgen/**`, `packages/assets-gen/**`, `packages/client/**`

---

## 1. 五大硬核确定性机制交付（100% 定点确定性，零硬编码 `civId`/`defId`）

### 交付 1：时代双路线晋升（`abilities-edicts.ts` + `command-dispatcher.ts` + `production-phase.ts` + `entity-lifecycle.ts`）
1. `advance_age` 指令支持可选 `branchId?: string` 并记录在队列项 `ProductionQueueItemView.branchId` 中。
2. 升时代完成时调用 `applyAgeBranch(engine, state, player, newAge, branchId)`：
   - 从 `registry.getAge(newAge).branches` 查找 `branchId`；若未传或无效，按文明 `aiPreferredStrategy` 确定性选默认分支（`'boom_eco'` 优先选 `focus === 'economy'`，其余优先选 `focus === 'military'`，保证所有存量 AI 与单测 100% 兼容！）；
   - 记录 `player.chosenAgeBranches[newAge] = branch.id`，并在 `rebuildResolvedDefs` 中把 `new Set(Object.values(player.chosenAgeBranches ?? {}))` 传入 `registry.resolveEntityDef(...)`；
   - 同步刷新已有单位/建筑因 `maxHp` 提升带来的生命上限增长；
   - 立刻发放 `branch.grantResources` 并在己方 TC 旁可通行格刷出 `branch.grantUnits`（若某单位在文明 `disabledEntityIds` 中则降级刷 `branch.fallbackUnitDefId`），并发出 `civ_bonus_triggered` 战报与 `+15` 帝国威望！

### 交付 2：帝国威望 (`prestige`, `0..100`) 与三大限时「帝国敕令」（`abilities-edicts.ts`）
1. **威望获取（严格整数截断至 `0..100`）**：
   - 自然积累：每 `60` 帧（3 秒）`+1`；
   - 击杀敌方单位 `+3`、摧毁敌方建筑 `+8`、占领神圣遗址 `+10`、完成时代晋升 `+15`。
2. **`enact_edict` 指令与效果**：
   - 校验 `registry.edicts.get(cmd.edictId)` 存在、无生效中敕令、`(player.edictCooldownTicks ?? 0) === 0` 且 `(player.prestige ?? 0) >= edict.prestigeCost`；
   - 扣减威望，设置 `activeEdictId` / `activeEdictTicks` / `edictCooldownTicks`，发放 `grantResources` 并在 TC 旁刷出 `spawnUnitsAtTc`，发出 `edict_enacted` 事件（带 TC 坐标）；
   - 通过纯辅助函数把当前生效敕令的 `effects` 接入对应系统：
     - `trainSpeedPct` → `production-phase.ts`（军事建筑训练加速）
     - `gatherRatePct` / `buildSpeedPct` → `economy.ts`（采集/建造倍率）
     - `unitSpeedPct` → `movement.ts`（军团移速倍率）
     - `attackCooldownPct` / `armorAdd` → `combat.ts`（攻速与护甲加成）
     - `goldIncomeMultiplierPct` → `influence.ts`（神圣遗址）、`relic-monk.ts`/`engine.ts` 或 `trade-civic.ts`（商队产金加成）

### 交付 3：单位主动战术战技 (`use_ability`：`盾墙结阵 / 急行突袭 / 齐射箭雨`)
1. `use_ability` 指令：校验 `ability = registry.abilities.get(cmd.abilityId)`；对每个选中己方存活单位，若满足 `appliesToTags` / `appliesToDefIds` 且 `(e.abilityCooldownTicks ?? 0) === 0`：
   - 设置 `e.activeAbilityId = ability.id`、`e.activeAbilityTicks = ability.durationTicks`、`e.abilityCooldownTicks = ability.cooldownTicks`；
   - 若 `ability.effects.chargeInstant` 为真，立刻置 `e.chargeReady = true`；
   - 对首个激活单位发出 1 条 `ability_activated` 事件（避免 20 个兵同时开技能刷屏 20 条事件）。
2. 每帧递减 `activeAbilityTicks`（归 0 清除 `activeAbilityId`）和 `abilityCooldownTicks`；在 `movement.ts` 叠加 `speedPct`，在 `combat.ts` 叠加 `meleeArmorAdd` / `pierceArmorAdd` / `attackCooldownPct`！

### 交付 4：冲车步兵进驻加速与破城加伤（`movement.ts` + `combat.ts` + `unit-orders.ts`）
1. 全面打通可移动载具（带 `garrison` 的单位如 `battering_ram`）进驻与释放：
   - `unit-orders.ts` 的 `releaseGarrison` 兼容 `shape === 'circle'`（`host.tileX` 为空时以 `milliToTile(host.x), milliToTile(host.y)` 为中心寻找周围空位释放！）；
   - `movement.ts`：若单位有 `def.garrison?.speedBonusPerUnitPercent` 且 `e.garrisonedIds.length > 0`，按 `100 + speedBonusPerUnitPercent * garrisonedIds.length` 整数倍率提升实际移速（满载 4 人 `+40%`！）；
   - `combat.ts`：冲车类载具每进驻 1 名步兵/村民，对建筑额外附加 `+20` `building` 伤害！

### 交付 5：反攻城重弩矢与加农炮弹丸类型 + 快照/AI 视野同步
1. `combat.ts` 发射投射物时：若武器 `id` 含 `'cannonball'` 或攻击者含 `'gunpowder'` 标签，弹丸 `kind = 'cannonball'`；若攻击者含 `'anti_siege'` 或武器含 `'bolt'`，弹丸 `kind = 'bolt'`。
2. `snapshot-builder.ts`：
   - 实体快照输出 `activeAbility`（含 `id/label/remainingTicks`）与 `abilityCooldownTicks`；
   - 玩家 HUD 快照输出 `prestige`、`chosenAgeBranches`、`activeEdict`、`edictCooldownTicks`；
   - `getPlayerView` 输出 `prestige`、`activeEdictId`、`edictCooldownTicks` 供 AI 合法读取。

## 2. Non-Goals（严格禁止过度工程）

- **不改** `packages/contracts/**`、`packages/data/**`、`packages/sim/src/ai/**`、`packages/client/**`。
- `m7-landmarks-edicts-siege.test.ts` 只写 **6 个精准秒级单测**（`< 1s`）：时代双路线永久加成与赠兵生效、帝国威望累积与敕令颁布效果生效、盾墙/急行/齐射主动战技加成与冷却生效、冲车进驻 4 步兵加速 +40% 且释放不卡死、重弩炮克制投石车与加农炮发射 `cannonball`、整套新机制重放哈希 100% 一致。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm vitest run packages/sim/tests/m7-landmarks-edicts-siege.test.ts packages/sim/tests/m6-eco-civ-depth.test.ts packages/sim/tests/sim.test.ts packages/sim/tests/siege-monk.test.ts
pnpm verify:fast
```
