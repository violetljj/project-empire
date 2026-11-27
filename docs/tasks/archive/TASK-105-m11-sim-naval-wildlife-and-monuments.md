# TASK-105: M11-Wave 1 核心模拟核 — 完整海战引擎 · 凶猛生态野兽 · 5×5 城堡 / 7×7 奇观

- **负责线程**：Codex 1
- **独占文件边界（严禁越界）**：
  - `packages/data/src/packs/base/entities/**`（`passability.ts`, `nature.ts`, `eco-buildings.ts`, `mil-buildings.ts`, 新增 `naval.ts`, `entities.ts`）
  - `packages/data/src/packs/base/naval-techs.ts`、`packages/data/src/packs/base/index.ts`
  - `packages/sim/src/types.ts`、`packages/sim/src/nav/nav-grid.ts`
  - `packages/sim/src/engine/{command-dispatcher.ts,entity-lifecycle.ts,production-phase.ts,snapshot-builder.ts,unit-orders.ts,tick-pipeline.ts}`
  - `packages/sim/src/systems/{wildlife.ts,combat.ts,economy.ts,building-auras.ts,movement.ts}`
  - `packages/sim/src/scenarios/sandbox-scenarios.ts`
  - 新增单测：`packages/sim/tests/naval-warfare.test.ts`、`packages/sim/tests/hostile-wildlife.test.ts`
- **禁止修改**：`packages/contracts/**`（Antigravity 已落盘所需 Schema）、`packages/data/src/packs/base/maps.ts`、`packages/sim/src/mapgen/**`、`packages/sim/src/ai/**`、`packages/client/**`、`packages/assets-gen/**`。

---

## 一、目标与架构契约（遵守 AGENTS.md 确定性 + 零硬编码红线）

`@empire/contracts` 已就绪以下新字段：
- `EntityDef.footprint.placementRule?: 'land' | 'coastal' | 'shore_land'`
- `BuildingAuraDef.shipRepairPerInterval?: number`
- `EntityDef.wildlifeBehavior?: { temperament: 'docile' | 'timid' | 'retaliatory' | 'aggressive', aggroRadiusMilli, leashRadiusMilli, chaseSpeedMilliPerTick, bountyGold }`
- `SimCommand` 中 `ungarrison` 新增可选 `target?: Vec2i`（用于运输船驶向海岸并自动登陆卸载）
- `ProjectileRenderState.kind` 新增 `'fire_stream'`；`EntityRenderState` 新增 `wildlifeEnraged?: boolean`

---

## 二、具体实现要求

### 1. 建筑巨构体量升级（`@empire/data`）
- `castle`（`mil-buildings.ts`）：`footprint` 升级为 **`5×5`**（`tilesX: 5, tilesY: 5`），`maxHp: 5800`，`populationProvided: 25`，`garrison.capacity: 25`，`visionRadiusTiles: 12`。
- `wonder`（`eco-buildings.ts`）：`footprint` 升级为 **`7×7`**（`tilesX: 7, tilesY: 7`），`maxHp: 6800`，`visionRadiusTiles: 12`。

### 2. 海战与海上经济数据（`entities/passability.ts` + 新增 `entities/naval.ts` + `naval-techs.ts`）
- `passability.ts` 新增：`WATER_PASSABILITY = PassabilityDomain.WATER | PassabilityDomain.SHALLOW`。
- **2 座海防/港口建筑**：
  1. `dock`（码头 · Dark · `150W` · `3×3` · `placementRule: 'coastal'` · `dropOffResources: ['food']` · `buildingAura: { radiusTiles: 6, shipRepairPerInterval: 10 }` · `trainableIds: ['fishing_boat', 'transport_ship', 'war_galley', 'fire_ship', 'demolition_raft', 'cannon_galleon']` · `researchableIds: ['careening', 'dry_dock', 'shipwright']` · tags `['building', 'economic', 'military', 'dock', 'naval', 'drop_off']`）
  2. `harbor_fort`（海防炮台 · Castle · `100W 200S` · `2×2` · `placementRule: 'shore_land'` · `maxHp: 2400` · 反舰重火力 `damageByClass: { pierce: 14, ship: 28 }` · `maxRangeMilli: 11000` · `garrison.capacity: 8` · `visionRadiusTiles: 13` · tags `['building', 'defense', 'tower', 'naval', 'harbor_fort']`）
- **6 艘基础舰船**（`passabilityMask: WATER_PASSABILITY`，均带 `tags` 含 `'unit', 'naval', 'ship'` 与 `armorByClass.ship: 0`）：
  1. `fishing_boat`（渔船 · Dark · `75W` · `maxHp: 60` · `speed: 118` · `gatherer: { carryCapacity: 15, gatherPerTickMilli: { food: 26, wood: 1, gold: 1, stone: 1 }, buildPowerPerTick: 1 }` · tags `['unit', 'economic', 'naval', 'ship', 'fishing_boat']`）
  2. `transport_ship`（运输船 · Feudal · `125W` · `maxHp: 110` · `speed: 132` · `garrison: { capacity: 12, allowedTags: ['villager', 'infantry', 'archer', 'cavalry', 'camel', 'monk', 'siege', 'hero'] }` · tags `['unit', 'naval', 'ship', 'transport']`）
  3. `war_galley`（战舰 · Feudal · `90W 30G` · `maxHp: 125` · `armor: { melee: 0, pierce: 6, ship: 0 }` · `speed: 135` · 远程箭雨 `damageByClass: { pierce: 8, ship: 10 }`, `maxRangeMilli: 7000`, `reloadTicks: 42`, `burstCount: 2`）
  4. `fire_ship`（喷火战船 · Castle · `75W 45G` · `maxHp: 130` · `armor: { melee: 0, pierce: 7, ship: 6 }` · `speed: 130` · 近距希腊火 `weapon.id: 'greek_fire_stream'`, `damageByClass: { fire: 6, ship: 11 }`, `maxRangeMilli: 3200`, `reloadTicks: 12`, `projectileSpeedMilliPerTick: 480` → `combat.ts` 判定为 `'fire_stream'`！）
  5. `demolition_raft`（爆破火船 · Castle · `70W 50G` · `maxHp: 65` · `speed: 158` · `selfDestructOnHit: true`, `splashRadiusMilli: 2600`, `damageByClass: { melee: 90, ship: 145, building: 200 }`）
  6. `cannon_galleon`（重炮盖伦 · Imperial · `200W 150G` · `maxHp: 165` · `armor: { melee: 1, pierce: 7, ship: 0 }` · `speed: 108` · `weapon.id: 'naval_cannonball'`, `damageByClass: { melee: 35, building: 220, stone_defense: 150, ship: 28 }`, `minRangeMilli: 3000`, `maxRangeMilli: 13000`, `splashRadiusMilli: 1000`, `reloadTicks: 140`）
- **3 项海战科技**（`naval-techs.ts`）：`careening`（城堡 · 船只近/远防 +1/+2、运输船载量 +5）、`dry_dock`（帝王 · 船速 ×1.15、运输船载量 +5）、`shipwright`（帝王 · 船只木耗 ×0.8、造船耗时 ×0.75）。
- **2 种海上鱼群资源**（`nature.ts`）：`shore_fish`（浅滩鱼群 · `220 Food` · `maxGatherers: 4` · `passabilityMask: PassabilityDomain.SHALLOW` · `blocksMovement: false` · tags `['resource', 'fish', 'shore_fish', 'food']`）、`deep_fish`（深海鱼群 · `320 Food` · `maxGatherers: 4` · `passabilityMask: PassabilityDomain.WATER` · `blocksMovement: false` · tags `['resource', 'fish', 'deep_fish', 'food']`）。

### 3. 凶猛与鲜活的中立生态数据 + 内核（`nature.ts` + `wildlife.ts` + `combat.ts`）
- 给既有 `sheep` 补 `wildlifeBehavior: { temperament: 'docile', ... }`，给既有 `deer` 补 `wildlifeBehavior: { temperament: 'timid', aggroRadiusMilli: 4200, leashRadiusMilli: 10000, chaseSpeedMilliPerTick: 120, bountyGold: 0 }`（靠近时反向受惊逃逸，支持斥候「驱鹿进城」）。
- 新增 4 种凶猛中立动物（`nature.ts`）：
  1. `wild_boar`（狂暴野猪 · `kind: 'resource'` · `360 Food` · `health: { maxHp: 75, armorByClass: { melee: 0, pierce: 0 } }` · `combat: melee 7, maxRange 750, reload 36` · `wildlifeBehavior: { temperament: 'retaliatory', aggroRadiusMilli: 0, leashRadiusMilli: 18000, chaseSpeedMilliPerTick: 96, bountyGold: 0 }` · tags `['resource', 'huntable', 'boar', 'wildlife', 'food']`）
  2. `gray_wolf`（灰狼 · `kind: 'gaia'` · `health: { maxHp: 30 }` · `combat: melee 4, maxRange 700, reload 34` · `wildlifeBehavior: { temperament: 'aggressive', aggroRadiusMilli: 5000, leashRadiusMilli: 10000, chaseSpeedMilliPerTick: 108, bountyGold: 10 }` · tags `['gaia', 'predator', 'wolf', 'wildlife']`）
  3. `brown_bear`（棕熊 · `kind: 'gaia'` · `health: { maxHp: 90, armorByClass: { melee: 1, pierce: 1 } }` · `combat: melee 9, maxRange 800, reload 42` · `wildlifeBehavior: { temperament: 'aggressive', aggroRadiusMilli: 5200, leashRadiusMilli: 9500, chaseSpeedMilliPerTick: 92, bountyGold: 25 }` · tags `['gaia', 'predator', 'bear', 'wildlife']`）
  4. `desert_lion`（荒漠雄狮 · `kind: 'gaia'` · `health: { maxHp: 65 }` · `combat: melee 8, maxRange 780, reload 36` · `wildlifeBehavior: { temperament: 'aggressive', aggroRadiusMilli: 5800, leashRadiusMilli: 11000, chaseSpeedMilliPerTick: 114, bountyGold: 20 }` · tags `['gaia', 'predator', 'lion', 'wildlife']`）
- **生态与战斗闭环**：
  - `wildlife.ts` 完整驱动 `timid`（受惊反向跑开）、`retaliatory`（被玩家攻击/采猎受伤后设为 `enraged = true`，锁定攻击者追杀至 `leashRadiusMilli`）、`aggressive`（领地内主动追咬落单玩家单位，超牵引半径回巢脱战）。
  - `combat.ts` 允许玩家单位攻击并自动反击 `enraged` 或 `aggressive` 的 Gaia 野生生物；当 `wild_boar`（或其他带 `resourceNode` 的动物）生命值归 0 时，**转为倒地可采集尸体（`resourceFelled = true`，保留 `resourceRemaining = 360`，停止仇恨移动）**而非直接删除！当 `predator` 被击杀时，按 `bountyGold` 奖励击杀方黄金！
  - `snapshot-builder.ts` 透传 `wildlifeEnraged` 字段。

### 4. 海战核心规则实现（`nav-grid.ts`, `production-phase.ts`, `economy.ts`, `unit-orders.ts`, `building-auras.ts`）
- **贴岸与近海建造校验（`nav-grid.ts`）**：
  - `canPlaceBuilding(tileX, tileY, tilesX, tilesY, placementRule = 'land')`：
    - `'land'`：保持既有逻辑；
    - `'coastal'`（码头）：占格内全部格无障碍、海拔 ≤ 1，且同时满足（含至少 1 格 `WATER | SHALLOW`）AND（含至少 1 格 `LAND` 或周边 1 格相邻 `LAND`）AND（周边 1 格至少存在 1 格可通航 `WATER` 格供出船）；
    - `'shore_land'`（海防炮台）：占格全为可行走 `LAND`、海拔差 ≤ 1，且 2 格内存在 `WATER | SHALLOW`。
  - 村民靠近 `coastal` 码头工地时可从陆地边缘正常施工与修理。
- **码头水面出船（`production-phase.ts`）**：按船只 `passabilityMask` 搜索码头周边最近可通航水域瓦片生成，并在水面执行集结点移动/捕鱼。
- **渔船海上捕鱼与交付（`economy.ts`）**：
  - 渔船仅采集带 `'fish'` 标签的水上食物点（不能上岸砍树采矿），村民可采集 `shore_fish` 但不可采集 `deep_fish`；
  - 渔船满载后自动寻找最近己方水域可达的 `dropOffResources` 含 `'food'` 的码头（`dock`）交付并自动返回续采！
- **码头修船光环（`building-auras.ts`）**：每 40 tick 治疗半径内受损己方 `ship` 单位（`shipRepairPerInterval`）。
- **运输船装兵与跨海抢滩登陆（`unit-orders.ts` & `command-dispatcher.ts`）**：
  - 陆军对己方 `transport_ship` 执行 `garrison`：陆军走到距运输船最近的海岸边缘（距离 ≤ 2.2 格）即可登船（若船离岸较远，运输船在 `idle` 状态下可自动靠岸接应或在 2.4 格岸距直接登船！）；
  - 对 `transport_ship` 执行 `ungarrison`（可带 `target?: Vec2i`）：若带 `target` 且当前不在岸边，运输船自动沿水路航行至距 `target` 最近的近岸水域格，抵达后立即将船上所有陆军安全卸载到紧邻的陆地/浅滩格！无 `target` 时在船周 2.5 格内寻找最近可行走陆地卸载；若运输船在深海被击沉，无法找到陆地则船员随船阵亡。
- **海战沙盒场景（`sandbox-scenarios.ts`）**：新增 `naval_clash`（带两岸码头、渔船、双方战舰/喷火船/爆破火船/重炮盖伦对决、一艘满载骑士的运输船、岸边 5×5 城堡以及岸上野猪与灰狼群）。

---

## 三、验证标准
1. `pnpm --filter @empire/data build && pnpm --filter @empire/sim build` 0 报错；
2. 新增 `packages/sim/tests/naval-warfare.test.ts`（覆盖码头贴岸校验、出船、渔船自动捕深海鱼交付、战舰/喷火船/爆破船/加农战舰交战与重放确定性、运输船装兵跨海并带 `target` 抢滩登陆）；
3. 新增 `packages/sim/tests/hostile-wildlife.test.ts`（覆盖灰狼/棕熊主动攻击落单村民、击杀获赏金、野猪被拉回 TC 击杀后留下 360 食物可采集尸体、鹿受惊逃逸及重放确定性）；
4. 全量运行 `npx vitest run packages/sim/tests/naval-warfare.test.ts packages/sim/tests/hostile-wildlife.test.ts packages/sim/tests/sandbox.test.ts packages/data/tests/registry.test.ts` 100% 绿灯，且所有新增/修改文件严格 `< 800` 行。
