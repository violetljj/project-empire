# TASK-208 — M24 路线 1（Codex 1）：模拟核静默失效机制激活、战局漏洞清零与玩法完整性修复

- **负责人**：Codex 1
- **所属阶段**：M24 全仓深度问题清零与系统纵深强化
- **核心目标**：激活 `@empire/data` 中已声明但 `@empire/sim` 零执行的 3 大机制（`弹道学`、`狂战士生命再生`、`巨型投石机架设`）及 `aggroRangeMilli` 自动索敌联动；彻底清零战败僵尸塔/圣物卡死、僧侣招降满载运输船、农田/拒马无限叠放、时代地标跳过花费记录与退款、大商人行会无限套利、`onCivKill` 计数错位、5×5 城堡角对`沸油`免疫、运输船失事/卸载卡岸、背叛穿门、冬冰与修理漏洞等全部 P0/P1 模拟核隐患。

---

## 0. 严格文件写入边界（零重叠 & 反“屎山”红线）

### 仅允许修改 / 新增以下文件
- `packages/sim/src/types.ts`（仅限补充轻量化确定性实体状态字段，如 `trebuchet` 架设状态，禁止修改 `mapgen`/`ai` 类型耦合）
- `packages/sim/src/systems/**`（重点：`combat.ts`, `victory.ts`, `fog.ts`, `relic-monk.ts`, `civ-hooks.ts`, `trade-civic.ts`, `diplomacy.ts`, `seasons.ts`, `wall-topology.ts`, `economy.ts`；可新增职责单一的 `≤ 450` 行辅助模块）
- `packages/sim/src/engine/**`（重点：`command-dispatcher.ts`, `entity-lifecycle.ts`, `unit-orders.ts`, `tick-pipeline.ts` 等；可新增 `≤ 450` 行辅助模块）
- `packages/sim/src/nav/**`（如需局部辅助检查）
- `packages/sim/tests/m24-sim-integrity.test.ts`（新建专项回归单测，**≤ 450 行**）

### 严禁修改（Hard Forbidden）
- `packages/sim/src/mapgen/**`、`packages/sim/src/ai/**`
- `packages/data/**`、`packages/contracts/**`、`packages/client/**`、`tools/**`
- **确定性红线**：严禁调用 `Math.random()`、`Date.now()`、`performance.now()` 或依赖非确定性遍历顺序；全部几何计算保持 `MILLI_TILE = 1000` 定点整数与 `entity.id` 稳定序；新模块 `≤ 450` 行，既有文件不突破 `800` 行；**严禁执行 `git commit`**。

---

## 1. P0 — 静默失效机制激活（Silent No-Ops → Real Mechanics）

1. **真实「弹道学 (`ballistics` / `usesBallistics`)」预判与闪避（`packages/sim/src/systems/combat.ts:276-299, 358-394` + `packages/sim/src/engine/tick-pipeline.ts` / `entity-lifecycle.ts`）**：
   - 现状：`techs.ts:472-483` 定义了 `onUnitSpawn(enableBallistics: true)`，`WeaponDef` 具有 `usesBallistics`，但 `launchProjectiles`（`combat.ts:281-299`）与 `applyProjectileImpact`（`combat.ts:382-393`）完全未读取二者，单体远程投射物无视目标位移 100% 必中追踪。
   - **修复方案**：
     - 追踪玩家是否激活弹道学（如检查 `player.researchedTechIds.has('ballistics')` 或解析 `onUnitSpawn` / `enableBallistics` 钩子状态，禁止硬编码文明特判，推荐通过通用 `hasBallistics(engine, player)` 读取 `hooks` 中 `params.enableBallistics === true` 的已研科技/文明规则）；
     - 对单体非溅射投射物（`!weapon.splashRadiusMilli`）：
       - **未启用弹道学（`!weapon.usesBallistics && !playerBallistics`）**：在 `launchProjectiles` 锁定发射瞬间目标落点（可做轻微固定前置或直接以目标当前点为准），飞行到达时若目标已大幅横移离开命中判定半径（例如目标当前位置距 `proj.targetX/Y` 超过 `targetRadius + 650` 毫瓦片），则判定**未命中（Miss）**或改判落空（固定静止目标、建筑、近距离目标必然命中）；
       - **启用弹道学（`weapon.usesBallistics || playerBallistics`）**：根据目标当前速度向量（或上 Tick 位移 `vx, vy`）与预计飞行时间 `travelTicks` 做线性提前量预判（`leadX, leadY`），并在 `applyProjectileImpact` 校验命中窗口或以高命中精度追踪运动目标。
     - **回归保障**：确保静止靶场、贴脸射击、以及既有 `sim.test.ts` / `m11w3` / `m13` / `m22` 战斗平衡单测不被破坏。

2. **`frost_berserker` `regenPerMinute: 40` 生命再生（`packages/sim/src/systems/combat.ts` 或 `tick-pipeline.ts`）**：
   - 现状：`unique-units.ts:211` 声明 `regenPerMinute: 40`，`packages/sim/src` 零引用。
   - **修复方案**：在每 Tick 或固定周期（`SIM_TPS = 10` → 600 ticks/分）对所有存活、未进驻（或正常单位）且 `def.health?.regenPerMinute > 0` 且 `entity.hp < entity.maxHp` 的实体执行确定性整型累加回血（例如累加器或按 `tick % interval` 整除步进：`40/600` 即每 15 ticks 回 `1` HP，或用整数余数/确定性周期精确达到每分钟 `regenPerMinute` HP）。禁止在 `health.maxHp` 之外硬编码 `'frost_berserker'`。

3. **`trebuchet` `requiresUnpacked: true` 架设/打包机制（`packages/sim/src/systems/combat.ts:144-278` + `packages/sim/src/systems/movement.ts` / `types.ts`）**：
   - 现状：`siege-and-support.ts:41` 声明 `requiresUnpacked: true`，`packages/sim/src` 零引用。
   - **修复方案**：为 `SimEntity` 增加轻量确定性状态字段（如 `unpackProgressTicks?: number` / `packedState?: 'packed' | 'unpacking' | 'unpacked' | 'packing'`，默认新生产即 `'packed'`）：
     - 当 `weapon.requiresUnpacked` 为真时：
       - 移动前若处于 `'unpacked'`/`'unpacking'`，需经历短暂打包窗口（例如 `12` ticks，~1.2s）再起步；
       - 进入射程准备开火前若处于 `'packed'`，需经历短暂架设窗口（例如 `18` ticks，~1.8s）完成架设后方可开火；
       - 一旦完成架设保持原地攻击期间无需重复架设；
     - 保持逻辑简洁确定性，纳入状态哈希（如需要）或实体确定性步进，并在 `siege-monk.test.ts` / `m7-landmarks-edicts-siege.test.ts` 保持兼容（注意检查既有测试中 `trebuchet` 首次开火 Tick 预期，若 `18` ticks 过长可取 `10–15` ticks 兼顾战术窗口与既有测试窗口）。

4. **自动索敌半径 `aggroRangeMilli` 与射程升级联动（`packages/sim/src/systems/combat.ts:640`）**：
   - 配合 Codex 3 在 `registry.ts` 的同步，在 `combat.ts:640` `findNearestEnemy` 中将基础索敌上限兜底为 `const aggro = Math.max(aDef.combat!.aggroRangeMilli, weapon.maxRangeMilli);`，确保无论数据源是否预设足够大的 `aggroRangeMilli`，已升级射程的单位/防御塔/城堡/海防炮台都能在全部有效射程内自动索敌开火。

---

## 2. P0 — 战局规则、胜负与核心经济漏洞清零

1. **战败方资产/视野/圣物清理（`packages/sim/src/systems/victory.ts:83-103`, `fog.ts:100-135`, `entity-lifecycle.ts`）**：
   - 现状：`victory.ts:87-89` 仅标记 `p.defeated = true`，未销毁或中立化其建筑、部队、城门与圣物，`fog.ts:115` 仍继续向其盟友共享视野，且战败方修道院持有的圣物会永久卡死全占圣物胜利（`victory.ts:119-137`）。
   - **修复**：当玩家由存活转为 `p.defeated = true`（含被击杀、无主力、或奇观/圣物/圣地倒计时结束结算时）：
     - 销毁其全部存活部队与建筑（调用 `killEntity`，会自动解除城门阻挡、释放驻军与**掉落修道院所持圣物** `dropHeldRelics`！若处于 `garrisonedIds` 内也一并安全清理，同时重算人口）；
     - 在 `fog.ts:115` `refreshSharing()` 中排除 `owner.player.defeated || viewer.player.defeated`，并在玩家战败时刷新一次 `engine.fog` 共享关系，立即切断死人视野。

2. **禁止僧侣招降运输船 / 舰船（`packages/sim/src/systems/relic-monk.ts:100`）**：
   - `canConvert` 必须拒绝 `def.tags.includes('transport') || def.tags.includes('ship')`（目前允许招降满载 `transport_ship`，导致船内最多 12 名敌方乘客含国王被劫持/溺死）。

3. **禁止 `farm` / `field_stakes` 等非阻挡建筑同格无限叠盖（`packages/sim/src/engine/command-dispatcher.ts:308-320`）**：
   - `farm`（`eco-buildings.ts:199`）与 `field_stakes`（`tactics.ts:24`）为 `blocksMovement: false`，`nav.canPlaceBuilding` 不会检测占用。
   - **修复**：在 `command-dispatcher.ts:309` 建造放置校验处，利用 `engine.entities.roster.buildingTiles` 检查拟建矩形 `(cmd.tileX, cmd.tileY, w, h)` 是否已存在非可替换城墙的己方/他人存活建筑（允许按原有逻辑走 `findReplaceableWallOverlap` 替换友好城墙）；若重叠则发出 `command_rejected`（`reason: 'invalid_placement'`）并拦截建造。

4. **时代地标建造记账、钩子激活与取消退款（`packages/sim/src/engine/command-dispatcher.ts:444-457, 565-571`, `packages/sim/src/systems/civ-hooks.ts:203-206`）**：
   - `advance_age` 在 `cmd.landmarkTile` 分支扣除 `ageDef.advanceCost` 后**必须调用 `rememberBuildPayment(site, ageDef.advanceCost)`**，使 `onCivBuildingComplete`（如 `theocracy_tithe`、`m21_hospital_stations` 等）正常触发；
   - `delete_entity`（`command-dispatcher.ts:565-571`）对未完工建筑（包括地标 `def.cost` 全 0）应优先读取 `paidBuildCost(e) ?? def.cost` 计算剩余比例退款！

5. **`grand_guild_league` 无限市场套利封堵（`packages/sim/src/systems/trade-civic.ts:39-68`）**：
   - `marketNoPricePenalty` 的初衷是买不涨价/卖不跌价的恒定汇率保护，但目前允许无限按 `100G` 买粮木再转手送盟友在高压 `state.marketPrices`（最高 `300G`）高抛印钞，或无限制零溢价刷石料。
   - **修复**：在 `exchange`（`trade-civic.ts:55-68`）中，持有 `marketNoPricePenalty` 的玩家：购买/出售价格可使用温和封顶或仍推进公共市场供需（或按单次 `exchange` 仅免除自身买入溢价惩罚但卖出仍受全局行情波动/卖出扣税或仅锁定合理折价区间，例如买入仍按 `Math.min(state.marketPrices[resource], BASE_MARKET_PRICES[resource] + 15)` 且照常推动 `state.marketPrices` 向供需收敛，同时卖出结算取 `Math.min(state.marketPrices[resource], BASE_MARKET_PRICES[resource])` 防止单人低买高卖或与盟友合谋套利）。请确保 `m10a-depth-systems.test.ts` 相关测试依然全部通过！

6. **`onCivKill` 计数器、攻击加成覆盖与 `excludeTags` 过滤支持（`packages/sim/src/systems/civ-hooks.ts:15-16, 235-260`）**：
   - 在 `matches(def, p)`（`civ-hooks.ts:15-16`）中新增通用反选标签支持：`(!Array.isArray(p.excludeTags) || !p.excludeTags.some(t => typeof t === 'string' && def.tags.includes(t)))`，供数据驱动钩子（如 Codex 3 的 `steppe_plunder`）排除廉价栅栏/拒马刷金，零硬编码特判；
   - 将 `everyNKills` 的计数判定改到通过 `params.victimKind` 过滤之后（按各规则或按匹配过滤后的有效击杀数计次，防止混杂建筑击杀吞掉第 `N` 杀步兵触发）；
   - 更新 `player.civAttackBuffPct` / `civAttackBuffTicks` 时，若已有更高或同强度的活跃增益，不得用更低 `pct`（如 `15%`）覆盖更高增益（如 `20%`），应取更强增益或在同强度时刷新持续时间。

7. **炮塔机制与运输船卸载修复（`packages/sim/src/systems/combat.ts:591-598, 665-691`, `packages/sim/src/engine/unit-orders.ts:113-128, 193-222`）**：
   - **`boiling_oil` 与多格建筑边缘判距**：在 `combat.ts:670-685` 与 `inStrikeRange` 中，当攻击方本身也是 `shape === 'grid'` 的多格建筑（如 5×5 `castle` 发动 `boiling_oil`，`maxRangeMilli: 3500`）时，攻击距离须从攻击建筑**实体占地边界（矩形边缘）**而非中心点计算（或者利用建筑 `tilesX/tilesY` 半宽扩充有效半径 `halfSpanMilli`），确保贴近 5×5 城堡墙角攻击的敌军在 `boiling_oil` 射程内立即受击！
   - **`cannon` 炮塔索敌优先级（`combat.ts:678-683`）**：`cannon` 对 `building` 权重 `40` 高于 `siege` `28` 导致优先打民居忽略冲车/火炮。计算 `priority` 时应赋予高威胁活体军事/攻城目标（`def.tags.includes('siege')` 或 `def.combat` 单位）合理优先权重（例如当目标为非防御性纯建筑且无武器时降低其优先级，使有威胁的攻城器/战斗单位优先于普通房屋/农田）。
   - **运输船卸载与沉船疏散（`unit-orders.ts:117-125, 198-215`）**：`stepGarrisonOrders` 遍历检查是否存在至少 1 名当前可下船的乘客（而非死盯 `garrisonedIds[0]`）；`releasePassengers` 沉船求锚点时按乘客半径从大到小依次尝试，避免单个大体积冲车找不到落点导致其余 11 名小体积单位一同溺亡。

---

## 3. P1 — 外交门禁、冬冰、城墙与修理漏洞修复

1. **背叛门禁 & 进贡折扣/舍入（`trade-civic.ts:223-233`, `diplomacy.ts:91-99`）**：
   - `allowedGateTeams`：在未锁队、前同盟玩家 `isMutualAlly(owner, player)` 变为敌对后，即便同队编号（若支持同队变态或同队号混编），应精确校验队内是否全员互盟或仅允许通过验证的同盟队伍（若 `player.team === owner.team` 但 `!isMutualAlly(owner, player)` 则不得继续放行）；
   - `diplomacy.ts:91-99` `tribute`：应用 `mercantile` 等经济政策的 `marketFeeDiscountPct` 减免进贡税率，并校验 `netAmount >= 1`（`cmd.amount = 1` 且扣除后 `netAmount === 0` 时拒绝或免扣，避免白丢资源）。
2. **冬冰冻结/解冻与遮蔽所过滤（`seasons.ts:79-80, 119-135, 213-221`）**：
   - `freeze` 使用 `touchesIce(engine, entity, radius)` 与 `thaw` 保持一致；
   - `thaw` 时若 `exitPoint` 返回 `undefined`，放宽至全图安全最近陆地/水岸搜寻并一并迁移滞留冰面的地面**圣物 (`relic`)**，杜绝单位/圣物永困深水；
   - `refreshShelters` 过滤掉未完工地基（`!building.isComplete`）、`palisade_wall` 与 `field_stakes`，避免 1% 进度木桩提供 10 格冬季暖气光环。
3. **城墙替换退款与零友伤 & 修理对称性（`wall-topology.ts:134-142`, `entity-lifecycle.ts:152-160`, `economy.ts:375-387`）**：
   - `replaceOverlappingWalls` 优先使用 `paidBuildCost(old) ?? def.cost` 计算残余退款，并在替换友方城墙为城门前标记/绕过 `wall_breach` 对己方守城弓手的 25% HP 友伤（仅敌方/自毁拆墙才正常触发或友方升级零伤害安全撤离）；
   - `economy.ts:375` 修理判断修复：`masonry` 应为 `(targetDef.cost?.stone ?? 0) > 0`，`timber`（需消耗木材）应为 `(targetDef.cost?.wood ?? 0) > 0`（使 `wonder` `1000W/1000S` 正常消耗石料与木材，使 `stone_wall` `0W/24S` 仅需并消耗石料而不强求木材）。
4. **指令坐标边界防御（`command-dispatcher.ts:168-188, 537-541`）**：
   - 对 `move`、`attack_move` 与 `ungarrison` 的 `cmd.target` 校验 `Number.isFinite` 并钳位到地图边界 `[0, width * MILLI_TILE - 1]` / `[0, height * MILLI_TILE - 1]` 内，防止越界坐标污染寻路与状态。

---

## 4. 新增专项单测（`packages/sim/tests/m24-sim-integrity.test.ts`）

使用真实 `SimEngine` 覆盖并断言以下关键修复（**≤ 450 行**）：
1. `ballistics` 启用与未启用对横向移动靶的命中/提前量差异；`frost_berserker` 随时间 `regenPerMinute` 自动回血；`trebuchet` 需经历短暂架设窗口后开火；`aggroRangeMilli` 在射程科技后覆盖全射程自动索敌。
2. 战败方建筑/塔/城门销毁且所持圣物掉落（不卡死 Relic Victory）；僧侣无法招降 `transport_ship`；`farm` / `field_stakes` 同格禁止无限叠放；时代地标记录花费、触发 `onCivBuildingComplete` 且取消按进度退费。
3. `boiling_oil` 击中 5×5 城堡角落贴身敌军；`cannon` 炮塔优先打击攻城武器而非普通房屋；`onCivKill` 在混合击杀下精确按 `everyNKills` 触发且不被弱 buff 覆盖；`grand_guild_league` 不得低买高卖刷金。
4. `stone_wall` 修理不消耗木材、`wonder` 修理正常消耗石料；友方城墙升级城门不误伤己方墙上弓手；冬冰解冻不遗漏圣物与岸边单位。

---

## 5. 验收命令（交付前全部跑通）

```powershell
pnpm typecheck; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm vitest run packages/sim/tests/m24-sim-integrity.test.ts packages/sim/tests/wall-gate-bridge-live.test.ts packages/sim/tests/bridge-crossing.test.ts packages/sim/tests/trade-civic.test.ts packages/sim/tests/siege-monk.test.ts packages/sim/tests/m10a-depth-systems.test.ts packages/sim/tests/m13-tactics-seasons-rules.test.ts; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm sim:arena --matches 2 --ticks 600
```

完成后请简洁回报：每项静默机制与漏洞的修复摘要、新增单测覆盖项与全部验收命令实测输出。
