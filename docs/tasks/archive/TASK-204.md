# TASK-204 — M23 路线 B（Codex 2）：全功能型建筑科技树大拓展（50 项声明式科技 + 独立 SVG 图标 + 零护甲泄露）

- **负责人**：Codex 2
- **所属阶段**：M23 全架构性能优化与功能建筑科技深化
- **设计目标**：当前仓库共有 56 座建筑、111 项科技，但仍有 **22 座非城墙功能型建筑（侦察/防御 5 座、经济/军事/奇观 4 座、6 座时代地标、7 座零科技文明第二专属建筑）** 为零科技，且 `dock`（黑暗/封建 0 科技）、`siege_workshop`（1）、`town_center`（3）、`monastery`（4）、`ovoo_pasture`（无专属科技）科技偏薄。本次在不修改模拟核、不修改 `techs.ts` 与 `civilizations.ts` 的前提下，以 **100% 声明式 `@empire/contracts` + `@empire/sim` 已有机制** 新增 **50 项历史风味鲜明、数值克制、战略价值明确的科技**，让每一座非城墙功能型建筑都具备清晰的研究实用价值。

---

## 0. 严格文件写入边界（零重叠 & 反“屎山”红线）

### 仅允许修改 / 新增以下文件
- `packages/data/src/packs/base/m23-building-techs.ts`（新建，**≤ 450 行**，导出 `export const M23_BUILDING_TECHS: TechDef[]`，共 **28 项**通用防御/市政/海战/攻城/修道院/奇观科技）
- `packages/data/src/packs/base/m23-landmark-civ-techs.ts`（新建，**≤ 450 行**，导出 `export const M23_LANDMARK_CIV_TECHS: TechDef[]`，共 **22 项**时代地标与文明专属建筑科技）
- `packages/data/src/packs/base/index.ts`（修改：将 `withM21Production` 泛化为 `withPackProduction`，把 `M21_TECHS` + `M23_BUILDING_TECHS` + `M23_LANDMARK_CIV_TECHS` 自动注入宿主建筑 `production.researchableIds`，并将两份 M23 科技数组合入 `BASE_CONTENT_PACK.techs`）
- `packages/client/src/ui/m23-tech-icons.ts`（新建，**≤ 450 行**，导出 50 项新科技的独立 SVG 绘制映射 `M23_TECH_DRAWINGS`）
- `packages/client/src/ui/technology-icon-art.ts`（修改：导出必要基础绘制原语或接收其结果，合并 `...M23_TECH_DRAWINGS` 至 `drawings`）
- `packages/client/src/ui/tech-tree-modal.ts`（修改：在 `buildRowsForCiv` 的 `branches` 中新增 `['时代 · 地标', ['landmark_feudal_eco', 'landmark_feudal_mil', 'landmark_castle_eco', 'landmark_castle_mil', 'landmark_imperial_eco', 'landmark_imperial_mil']]`，使 12 项地标科技在科技树百科中完整可见）
- `packages/data/tests/m23-tech-coverage.test.ts`（新建，**≤ 450 行**，全面校验 50 项科技的结构、前置、物理属性生效与建筑菜单覆盖率）

### 严禁修改（Hard Forbidden）
- **严禁修改 `packages/data/src/packs/base/techs.ts`**（已 782 行，严守 `AGENTS.md` 单文件红线）。
- **严禁修改 `packages/data/src/packs/base/civilizations.ts`**（`packages/data/tests/m21-expansion.test.ts:67` 明确断言 `civ.uniqueTechIds` 长度为 3；文明专属建筑科技仅通过 `researchedAtIds: ['<unique_building_id>']` 绑定，由于他国无法建造该专属建筑，天然保持文明独占且不破坏既有单测）。
- **严禁修改** `packages/data/src/packs/base/entities/**`、`packages/sim/**`（由 Codex 1 / Codex 3 独占）、`packages/client/src/assets/**`、`packages/client/src/render/**`、`packages/client/src/worker/**`、`packages/client/src/app/**`、`tools/**`。
- **严禁执行 `git commit`**。

---

## 1. 经源码验证的 `@empire/contracts` + `@empire/sim` 可用原语（严禁使用未实现字段）

仅允许使用以下在 `packages/data/src/registry.ts:50-118`、`packages/sim/src/engine/entity-lifecycle.ts:204-220` 与 `packages/sim/src/systems/{civ-hooks,diplomacy,trade-civic,influence}.ts` 中**真实执行**的字段：

1. **可用 `StatModifier.stat`（共 14 项）**：
   - `populationProvided`、`trainTicks`、`visionRadiusTiles`
   - `cost.food` / `cost.wood` / `cost.gold` / `cost.stone`
   - `health.maxHp`、`health.armorByClass.<ArmorClass>`
   - `locomotion.speedMilliPerTick`
   - `resourceNode.initialAmount`
   - `gatherer.carryCapacity`、`gatherer.buildPowerPerTick`、`gatherer.gatherPerTickMilli.<food|wood|gold|stone>`
   - `combat.primaryMaxRangeMilli`、`combat.primaryAttack.<ArmorClass>`
   - `garrison.capacity`（通过 `entity-lifecycle.ts` 的 `rebuildResolvedDefs` 生效，**注意**：`registry.resolveEntityDef()` 本身不改 `garrison.capacity`，测试中需通过 `SimEngine` 或直接校验 `modifiers` 生效）
   - **禁止使用未实现字段**：`reloadTicks`、`burstCount`、`splashRadiusMilli`、`aggroRangeMilli`、`buildingAura.*`、`buildTicks`、`regenPerMinute`。

2. **可用 `EffectHook.event` 与 `params`（共 6 项）**：
   - `onMatchStart`：`chargeBonusPctAdd`、`tradeBonusGoldPctAdd`、`tradeBonusFoodAdd`（均为整数累加，经 `civ-hooks.ts:69` `matchParam(..., key + 'Add')` 生效）。*(禁止使用 `influenceMultiplierAdd` 小数会被 `Math.trunc` 截断为 `0`；禁止使用非 `Add` 键 `marketFeePercent`；禁止在科技中用 `bonusSheepAdd` / `fieldBuilderTag`)*
   - `onAgeUp`：`<ageId>`（如 `{ castle: 0.90, imperial: 0.90 }` 对后续研究费用生效）、`ageUpGoldBonus` / `ageUpWoodBonus`。
   - `onBuildingComplete`：`tagFilter`、`refundPercent`、`flatWoodRefund`、`healAllyTag` / `healRadiusTiles` / `healNearby`。
   - `onUnitSpawn`：`tagFilter`、`withinAuraOf`（目标建筑必须拥有 `buildingAura`）、`foodRefund` / `woodRefund` / `goldRefund`。
   - `onKill`：`victimKind`（`'unit' | 'building'`）、`everyNKills`、资源字段 `food`/`wood`/`gold`/`stone`、`buffTicks`/`attackBuffPct`/`buffLabel`、`healAllyTag`/`healRadiusTiles`/`healNearby`。
   - `periodicAura`：`intervalTicks`、`targetKind`（`'unit' | 'building'`）、`tagFilter`、`healAmount`、`outOfCombatOnly`。
   - **禁止使用未实现事件**：`onGatherDeposit`、`onAttackHit`。

---

## 2. `withPackProduction` 接入硬要求（`packages/data/src/packs/base/index.ts`）

当前 `house`、`outpost`、`watch_tower`、`keep_tower`、`stone_bastion`、`harbor_fort`、`treasury_vault`、`wonder`、`landmark_*`、`aqueduct_cistern`、`iron_rail_depot`、`obsidian_forge`、`pagoda_beacon`、`runestone_circle` 均未定义 `production` 字段（为 `undefined`）。
- 必须将 `index.ts` 中的 `withM21Production` 升级为 `withPackProduction(def)`：
  - 对所有 `def.kind === 'building'`，汇总 `[...M21_TECHS, ...M23_BUILDING_TECHS, ...M23_LANDMARK_CIV_TECHS]` 中 `tech.researchedAtIds.includes(def.id)` 的科技 ID；
  - 若 `units.length || techs.length` 非空，则构建或合并 `production: { canAdvanceAge: production?.canAdvanceAge ?? false, trainableIds: [...new Set([...(production?.trainableIds ?? []), ...units])], researchableIds: [...new Set([...(production?.researchableIds ?? []), ...techs])] }`；
  - 保留既有单位与 M21 科技顺序，确保不破坏 `packages/data/tests/m21-expansion.test.ts` 的前缀与唯一性断言，同时保证客户端 `command-panel.ts` 选中上述任一建筑时立即显示全部研究按钮。

---

## 3. 50 项科技完整规格表

### 3.1 `packages/data/src/packs/base/m23-building-techs.ts`（28 项）

| # | `id` / 中文名 | 时代 | `researchedAtIds` | 前置 | 造价 (F/W/G/S) / Ticks | 声明式效果 (`StatModifier` + `EffectHook`) |
|---:|---|---|---|---|---|---|
| 1 | `town_watch` 城镇警备 | dark | `outpost`, `town_center` | — | 65/25/0/0 / 420 | `{tags:['outpost']}` 视野+3；`{tags:['town_center']}` 视野+2；`{tags:['villager']}` 视野+1 |
| 2 | `frontier_signal_fires` 边塞烽烟 | feudal | `outpost`, `watch_tower` | `town_watch` | 80/75/0/0 / 500 | `{tags:['outpost']}` 生命+150、木耗×0.80；`{tags:['defense']}` 视野+2 |
| 3 | `town_patrol` 全城巡哨 | castle | `outpost`, `keep_tower`, `stone_bastion` | `frontier_signal_fires` | 180/0/100/0 / 680 | `{tags:['villager']}` 移速×1.06、生命+10；`{tags:['outpost']}` 视野+3；`{tags:['tower']}` 视野+2 *(含 `outpost`/`stone_bastion`，兼容 `steppe_khanate`)* |
| 4 | `arrowslits` 箭垛射孔 | feudal | `watch_tower`, `keep_tower` | — | 120/100/0/0 / 580 | `{tags:['tower']}` 穿刺攻击+3、射程+1000 |
| 5 | `murder_holes` 堞口滚石 | castle | `watch_tower`, `keep_tower`, `stone_bastion` | — | 150/0/0/100 / 640 | `{tags:['tower']}` 生命×1.20、近战甲+2、对攻城攻击+4 |
| 6 | `fortified_casemates` 重装箭室 | castle | `keep_tower`, `stone_bastion` | — | 0/160/0/140 / 720 | `{defIds:['keep_tower','stone_bastion','theodosian_bastion']}` 驻军位+4、远程甲+2；`{tags:['tower']}` 石耗×0.88 |
| 7 | `bastion_artillery_ports` 棱堡火炮射口 | imperial | `stone_bastion` | — | 0/250/220/150 / 880 | `{defIds:['stone_bastion']}` 穿刺+5、对攻城+10、射程+1000、生命+600 |
| 8 | `heated_shot` 烧红炮弹 | castle | `harbor_fort`, `watch_tower` | — | 180/140/120/0 / 720 | `{tags:['tower']}` 对船只+16；`{defIds:['harbor_fort']}` 穿刺+4、射程+1000 |
| 9 | `coastal_chain_boom` 锁江铁链防线 | imperial | `harbor_fort` | `heated_shot` | 0/220/180/120 / 840 | `{defIds:['harbor_fort']}` 生命+800、远程甲+2、驻军位+4、视野+3；`{tags:['naval','defense']}` 石耗×0.80 |
| 10 | `hearth_kinship` 炉火繁衍 | feudal | `house` | — | 90/60/0/0 / 520 | `{tags:['house']}` 人口上限+3、生命+150 |
| 11 | `burgage_crafts` 坊市手工业 | castle | `house` | `hearth_kinship` | 160/140/0/0 / 720 | `{tags:['house']}` 视野+2、木耗×0.80；`{tags:['villager']}` 建造力×1.15、负重+2 |
| 12 | `village_militia_levy` 乡勇征召 | feudal | `town_center` | — | 120/0/60/0 / 560 | `{tags:['town_center']}` 驻军位+5、穿刺+3；`{tags:['villager']}` 生命+10、近战+2 |
| 13 | `imperial_bureaucracy` 尚书省署 | imperial | `town_center` | `hand_cart` | 350/0/280/0 / 960 | `{defIds:['villager']}` 训练耗时×0.80；`{tags:['town_center']}` 生命×1.25、石耗×0.80 |
| 14 | `field_rations` 行军干粮 | feudal | `war_camp` | — | 110/60/0/0 / 540 | `{tags:['military','infantry']}` 生命+8、食耗×0.92；`{defIds:['war_camp']}` 生命+250、视野+2 |
| 15 | `forced_march_drums` 急行战鼓 | castle | `war_camp` | `field_rations` | 180/0/120/0 / 700 | `{defIds:['war_camp']}` 木耗×0.80、生命+350；`{tags:['military','infantry']}` 训练耗时×0.88；Hook `onKill(victimKind:'unit', everyNKills:6, healAllyTag:'infantry', healRadiusTiles:5, healNearby:18)` |
| 16 | `bullion_standard` 官铸金衡 | castle | `treasury_vault` | — | 180/160/0/0 / 720 | `{tags:['villager']}` 采金×1.12；`{defIds:['treasury_vault']}` 生命+500、远程甲+2；Hook `onMatchStart(tradeBonusGoldPctAdd:12)` |
| 17 | `royal_exchequer` 帝国度支使 | imperial | `treasury_vault` | `bullion_standard` | 280/220/0/100 / 920 | `{tags:['economic']}` 石耗×0.85；`{tags:['villager']}` 采金/采石×1.10；Hook `onAgeUp(imperial:0.90)` |
| 18 | `gillnets` 深海拖网 | dark | `dock` | — | 75/75/0/0 / 480 | `{tags:['fishing_boat']}` 采食×1.25、负重+5 |
| 19 | `clinker_hulls` 叠板船壳 | feudal | `dock` | — | 120/140/0/0 / 600 | `{tags:['ship']}` 生命×1.18、远程甲+1；`{tags:['dock']}` 视野+2 |
| 20 | `naval_ram_prows` 撞角战艏 | castle | `dock` | `clinker_hulls` | 0/220/160/0 / 760 | `{tags:['ship','military']}` 对船+5、对建筑+8、移速×1.08 |
| 21 | `ironclad_rams` 包铁冲车甲 | castle | `siege_workshop` | — | 160/140/100/0 / 680 | `{defIds:['battering_ram']}` 生命+75、近战甲+2、驻军位+2、对建筑+40 |
| 22 | `greased_torsion_springs` 油润扭力绞盘 | castle | `siege_workshop` | — | 0/220/180/0 / 760 | `{defIds:['mangonel','springald']}` 射程+1000、对攻城+12 |
| 23 | `shrapnel_canisters` 开花霰弹 | imperial | `siege_workshop` | `iron_axles` | 280/260/240/0 / 920 | `{defIds:['mangonel','bombard_cannon']}` 近战攻击+10；`{defIds:['organ_gun']}` 穿刺+2、对步兵+4 *(拆分防止 `organ_gun` 混入近战通道)* |
| 24 | `herbal_medicine` 草药急救 | castle | `monastery` | — | 120/0/140/0 / 600 | `{tags:['healer']}` 生命+18、移速×1.12；Hook `periodicAura(intervalTicks:40, targetKind:'unit', tagFilter:'military', healAmount:2, outOfCombatOnly:true)` |
| 25 | `illumination` 圣光启迪 | imperial | `monastery` | `fervor` | 0/0/260/0 / 800 | `{tags:['monk']}` 金耗×0.80、训练耗时×0.80、视野+3；`{tags:['healer']}` 训练耗时×0.80 |
| 26 | `theocracy_tithe` 教区什一奉献 | imperial | `monastery` | `monastic_chronicles` | 220/0/240/0 / 840 | `{tags:['religious']}` 人口上限+8、生命+400；Hook `onBuildingComplete(tagFilter:'religious', flatWoodRefund:60)` |
| 27 | `monumental_patronage` 盛世营建诏 | imperial | `wonder` | — | 350/350/250/0 / 900 | `{tags:['wonder']}` 生命×1.25、近战甲+3、远程甲+3、视野+6；`{tags:['building'], notTags:['gaia','neutral_objective']}` 生命×1.10 |
| 28 | `sovereign_crusade` 天命征召 | imperial | `wonder` | — | 450/0/450/0 / 950 | `{tags:['military']}` 训练耗时×0.80、生命×1.10；Hook `onKill(everyNKills:5, attackBuffPct:15, buffTicks:160, buffLabel:'奇观天命')` |

### 3.2 `packages/data/src/packs/base/m23-landmark-civ-techs.ts`（22 项）

| # | `id` / 中文名 | 时代 | `researchedAtIds` | 前置 | 造价 (F/W/G/S) / Ticks | 声明式效果 (`StatModifier` + `EffectHook`) |
|---:|---|---|---|---|---|---|
| 29 | `chartered_ledgers` 皇家商契 | feudal | `landmark_feudal_eco` | — | 100/80/0/0 / 520 | `{tags:['villager']}` 负重+3、采食×1.08、伐木×1.08；Hook `onBuildingComplete(tagFilter:'economic', refundPercent:12)` |
| 30 | `merchant_exemptions` 御准免税路引 | castle | `landmark_feudal_eco` | `chartered_ledgers` | 180/0/140/0 / 680 | `{tags:['trade']}` 木耗×0.80、移速×1.12；Hook `onMatchStart(tradeBonusGoldPctAdd:15, tradeBonusFoodAdd:12)` |
| 31 | `muster_roll_call` 演武点卯册 | feudal | `landmark_feudal_mil` | — | 110/0/70/0 / 520 | `{tags:['military']}` 训练耗时×0.90；`{tags:['barracks']}` 木耗×0.82；Hook `onUnitSpawn(tagFilter:'military', withinAuraOf:'landmark_feudal_mil', foodRefund:8)` |
| 32 | `tempered_spearheads` 百炼枪锋 | castle | `landmark_feudal_mil` | `muster_roll_call` | 200/0/150/0 / 720 | `{tags:['anti_cavalry']}` 对骑兵+5、生命+10；`{tags:['infantry']}` 近战攻击+1 |
| 33 | `abbey_scriptorium` 修院抄经阁 | castle | `landmark_castle_eco` | — | 160/0/180/0 / 700 | `{tags:['religious']}` 木耗×0.78；`{tags:['monk']}` 生命+15、移速×1.12；Hook `onAgeUp(castle:0.90, imperial:0.90)` |
| 34 | `sanctuary_alms` 圣辉济世施舍 | imperial | `landmark_castle_eco` | `abbey_scriptorium` | 260/0/240/0 / 860 | `{tags:['villager']}` 生命+12、近战甲+1、远程甲+1；Hook `periodicAura(intervalTicks:40, targetKind:'unit', tagFilter:'infantry', healAmount:3, outOfCombatOnly:true)` |
| 35 | `royal_war_college` 皇家参谋院 | castle | `landmark_castle_mil` | — | 220/0/200/0 / 760 | `{tags:['military']}` 训练耗时×0.88、视野+1；`{tags:['military']}` 金耗×0.92；Hook `onUnitSpawn(tagFilter:'military', withinAuraOf:'landmark_castle_mil', goldRefund:6)` |
| 36 | `lionheart_cavalry_drills` 狮心骑兵操典 | imperial | `landmark_castle_mil` | `royal_war_college` | 340/0/280/0 / 920 | `{tags:['cavalry']}` 生命×1.10、移速×1.08；Hook `onMatchStart(chargeBonusPctAdd:20)` |
| 37 | `world_clearinghouse` 万国清算行 | imperial | `landmark_imperial_eco` | — | 300/250/0/0 / 880 | `{tags:['trade']}` 移速×1.18、生命+40；Hook `onMatchStart(tradeBonusGoldPctAdd:25, tradeBonusFoodAdd:20)` |
| 38 | `imperial_guild_charter` 万国百工特许令 | imperial | `landmark_imperial_eco` | — | 320/0/260/0 / 900 | `{tags:['villager']}` 四资源采速×1.10、建造力×1.20 |
| 39 | `ordnance_standardized_bore` 火炮制式膛径 | imperial | `landmark_imperial_mil` | — | 0/320/340/0 / 920 | `{tags:['gunpowder']}` 穿刺+3、训练耗时×0.85；`{tags:['siege']}` 金耗×0.88；Hook `onUnitSpawn(tagFilter:'gunpowder', withinAuraOf:'landmark_imperial_mil', goldRefund:15)` |
| 40 | `imperial_field_fortifications` 御前野战筑垒 | imperial | `landmark_imperial_mil` | — | 0/300/250/150 / 900 | `{tags:['defense']}` 生命×1.18、穿刺+3；Hook `periodicAura(intervalTicks:40, targetKind:'building', tagFilter:'defense', healAmount:6)` |
| 41 | `hydraulic_watermills` 高架水渠磨坊 | feudal | `aqueduct_cistern` | — | 100/90/0/0 / 540 | `{tags:['farm']}` 储量+85；`{tags:['villager']}` 采食×1.08、采石×1.10 |
| 42 | `byzantine_greek_fire_siphons` 蓄水虹吸火油 | castle | `aqueduct_cistern` | — | 0/180/160/0 / 720 | `{defIds:['dromon_fire_ship','fire_ship']}` 火焰攻击+3、射程+600；`{defIds:['aqueduct_cistern']}` 生命+450、视野+3 |
| 43 | `steam_rail_haulage` 蒸汽矿轨重载 | castle | `iron_rail_depot` | — | 160/180/0/0 / 700 | `{tags:['villager']}` 负重+5、采金×1.10、采石×1.10；`{defIds:['iron_rail_depot']}` 生命+500 |
| 44 | `armored_supply_bogies` 铁道炮架轮车 | imperial | `iron_rail_depot` | `steam_rail_haulage` | 0/260/240/0 / 860 | `{tags:['siege']}` 移速×1.12、木耗×0.88；Hook `onUnitSpawn(tagFilter:'gunpowder', withinAuraOf:'iron_rail_depot', woodRefund:12, goldRefund:12)` |
| 45 | `chivalric_tournaments` 王室比武大会 | castle | `jousting_arena` | — | 200/0/180/0 / 740 | `{tags:['heavy_cavalry']}` 训练耗时×0.85、近战+2；`{defIds:['jousting_arena']}` 视野+3；Hook `onUnitSpawn(tagFilter:'heavy_cavalry', withinAuraOf:'jousting_arena', foodRefund:15)` |
| 46 | `house_of_wisdom_astronomy` 天文星盘与译经 | castle | `madrasa_dome` | — | 150/0/175/0 / 700 | `{tags:['ship']}` 视野+3、移速×1.10；`{tags:['monk']}` 金耗×0.82；Hook `onAgeUp(castle:0.88, imperial:0.85)` |
| 47 | `volcanic_glass_tempering` 火山黑曜石淬刃 | castle | `obsidian_forge` | — | 180/0/160/0 / 720 | `{defIds:['jaguar_warrior','eagle_scout']}` 近战+2、生命+10；Hook `onKill(victimKind:'unit', everyNKills:3, gold:18)` |
| 48 | `signal_lantern_network` 千里烽燧灯阵 | castle | `pagoda_beacon` | — | 0/180/0/120 / 700 | `{defIds:['pagoda_beacon']}` 射程+2000、穿刺+3、视野+4；`{tags:['archer']}` 视野+2；`{tags:['defense']}` 视野+2；Hook `onBuildingComplete(tagFilter:'defense', flatWoodRefund:15)` |
| 49 | `skaldic_war_chants` 吟游战诗刻石 | castle | `runestone_circle` | — | 190/0/150/0 / 720 | `{defIds:['frost_berserker']}` 近战+2、移速×1.10；`{tags:['infantry']}` 生命+10；Hook `onKill(victimKind:'unit', everyNKills:3, healAllyTag:'infantry', healRadiusTiles:5, healNearby:22)` |
| 50 | `steppe_nomadic_herds` 长生天转场牧法 | feudal | `ovoo_pasture` | — | 90/80/0/0 / 520 | `{defIds:['ovoo_pasture']}` 人口上限+4、生命+300；`{defIds:['nomad_horse_archer','steppe_mangudai']}` 训练耗时×0.85、木耗×0.90 |

---

## 4. 护甲泄露与数值防膨胀红线（必查）

1. **零护甲泄露**：严禁给任何实体新增 `cavalry`、`infantry`、`archer`、`camel`、`ship`、`building`、`stone_defense`、`wall`、`monk`、`villager`、`hero` 等身份护甲键；只使用 `melee` / `pierce` / `fire`。
2. **`organ_gun` 物理通道隔离**：`shrapnel_canisters` 必须拆分成两条 modifier，绝不可给 `organ_gun` 注入 `melee` 攻击。
3. **禁止给重骑兵叠护甲**：`jousting_arena` 与 `landmark_castle_mil` 均不加骑兵护甲（防皇家骑士/圣殿重骑远程护甲破 9 变成弓手仅打 1 血的铁罐头）。
4. **`blockedChain` 零阻断**：上述所有前置科技（`town_watch`, `frontier_signal_fires`, `hearth_kinship`, `field_rations`, `bullion_standard`, `clinker_hulls`, `hand_cart`, `iron_axles`, `fervor`, `monastic_chronicles`, `heated_shot`, `chartered_ledgers`, `muster_roll_call`, `abbey_scriptorium`, `royal_war_college`, `steam_rail_haulage`）对所有合法拥有对应宿主建筑的文明均未被禁用。

---

## 5. SVG 图标与测试要求

1. **50 枚独立 SVG 图标**：`packages/client/tests/production-icon.test.ts:77` 断言全部基础科技渲染后拥有**互不重复**的 SVG 图像！在 `packages/client/src/ui/m23-tech-icons.ts` 中为 50 项新科技 ID 各绘制一个**视觉上严格互异**（组合轮廓 + 徽记位置/配色/元素差异）的 SVG 字符串，并在 `technology-icon-art.ts` 中合入 `drawings`。
2. **新增单测 `packages/data/tests/m23-tech-coverage.test.ts`**：
   - 验证新增 50 项科技 ID、全部 `StatModifier.id`、`EffectHook.id` 在全库零重复；
   - 验证全部 22 座此前零科技非城墙功能建筑（`outpost`, `watch_tower`, `keep_tower`, `stone_bastion`, `harbor_fort`, `house`, `treasury_vault`, `war_camp`, `wonder`, 6 座 `landmark_*`, `aqueduct_cistern`, `iron_rail_depot`, `jousting_arena`, `madrasa_dome`, `obsidian_forge`, `pagoda_beacon`, `runestone_circle`）以及 `dock`（含黑暗/封建）、`siege_workshop`、`town_center`、`monastery`、`ovoo_pasture` 均满足 **`registry.entities.get(id)!.production?.researchableIds.length >= 1`**；
   - 仿照 `functional-building-techs.test.ts` 逐条验证每项 `StatModifier` 至少命中 1 个实体且在 `resolveEntityDef`（及 `SimEngine` 对 `garrison.capacity`）中产生预期数值变化；
   - 验证全部 8 文明无任何 `requiresTechIds` 循环或被禁用前置锁死。

---

## 6. 验收命令（交付前全部跑通）

```powershell
pnpm typecheck; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm data:lint --strict; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm balance:lab --mode audit; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm vitest run packages/data/tests/ packages/client/tests/production-icon.test.ts
```

完成后请简洁回报：50 项科技与 22 座零科技建筑覆盖验证结果、`data:lint --strict` 结果、`balance:lab --mode audit`（确认 **0 处特攻护甲泄露**）以及单测通过情况。
