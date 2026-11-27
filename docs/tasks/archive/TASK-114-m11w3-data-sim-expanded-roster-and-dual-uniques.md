# TASK-114: M11-W3 内容包与模拟核 — 6 通用建筑兵种 + 8 文明双特色建筑 × 双特色单位/海上旗舰

- **负责人**：Codex 1（`@empire/data` 内容包 & `@empire/sim` 模拟核）
- **前置契约（已落地并编译通过）**：
  - `packages/contracts/src/content.ts`: `CivilizationDefSchema` 已新增 `extraUniqueBuildingIds?: string[]`
  - `tools/data-lint/src/lint.ts` 与 `tools/balance-lab/src/audit-roster.ts` 已同步支持 `extraUniqueBuildingIds`
- **严格文件写入边界（零重叠）**：
  - 仅允许修改/新增：
    - `packages/data/src/packs/base/entities/m11w3-generic.ts`（新建，`≤ 320` 行）
    - `packages/data/src/packs/base/entities/m11w3-civ-buildings.ts`（新建，`≤ 350` 行）
    - `packages/data/src/packs/base/entities/m11w3-civ-units.ts`（新建，`≤ 350` 行）
    - `packages/data/src/packs/base/entities/{mil-buildings.ts,naval.ts,siege-and-support.ts}`（挂载新可训练兵种 ID）
    - `packages/data/src/packs/base/{entities.ts,civilizations.ts,civ-ai-profiles.ts}`
    - `packages/sim/src/engine/{engine-state.ts,command-dispatcher.ts,production-phase.ts}`（支持 `extraUniqueBuildingIds` 专属建筑归属校验，零硬编码）
    - `packages/sim/tests/m11w3-expanded-roster.test.ts`（新建）
  - **严禁触碰**：`packages/sim/src/ai/**`、`packages/sim/src/mapgen/**`、`packages/contracts/**`、`packages/client/**`、`packages/assets-gen/**`。

---

## 核心交付：20 件声明式新实体（总实体数 100 → 120）与零护甲泄露数值工程

> **护甲类红线**：所有新单位与建筑必须显式声明自身类别护甲键（如 `infantry: 0` / `cavalry: 0` / `archer: 0` / `siege: 0` / `ship: 0` / `building: 0` / `stone_defense: 0`），保证 `pnpm balance:lab --mode audit` 保持 **0 护甲泄露**！

### A. 6 件通用建筑与兵种（`m11w3-generic.ts`）
1. **`war_camp`**（前线军帐，`2×2`，封建期，`110W`，`buildTicks: 520`，`maxHp: 950`，`tags: ['building', 'military', 'war_camp']`）：快建前线营盘，可训练 `militia`、`spearman`，光环 `{ radiusTiles: 6, unitAttackPct: 10, infantryHealPerInterval: 2 }`。
2. **`treasury_vault`**（帝国国库，`3×3`，城堡期，`150W 125S`，`buildTicks: 1200`，`maxHp: 2400`，`prosperityPoints: 5`，`tags: ['building', 'economic', 'treasury_vault', 'drop_off']`，`dropOffResources: ['gold', 'stone']`）：高防金库，光环 `{ radiusTiles: 6, passiveGoldPer40Ticks: 4, miningGatherPct: 15 }`。
3. **`stone_bastion`**（重型棱堡，`3×3`，帝王期，`150W 300S`，`buildTicks: 2600`，`maxHp: 3400`，`armor: { melee: 6, pierce: 11, building: 5, stone_defense: 5 }`，`tags: ['building', 'defense', 'tower', 'stone_bastion']`）：巨型石砌棱堡，`range 10` 三连齐射（`pierce: 11, siege: 6`, `burstCount: 3`），`garrison: 12`（`extraArrowsPerUnit: 1`）。
4. **`shield_swordsman`**（重盾剑士，`barracks` 训练，城堡期，`65F 30G`，`maxHp: 86`，`armor: { melee: 2, pierce: 5, infantry: 0 }`，`speed: 92`，`melee: 10, archer: 4, building: 3`）：抗箭重装步兵前排铁砧。
5. **`halberdier`**（重戟禁卫，`barracks` 训练，帝王期，`40F 30W`，无金垃圾兵！`maxHp: 68`，`armor: { melee: 1, pierce: 1, infantry: 0 }`，`speed: 100`，`melee: 7, cavalry: 28, camel: 20`，`tags: ['unit', 'military', 'infantry', 'melee', 'anti_cavalry']`）：后期反骑兵终极克星。
6. **`hussar_raider`**（轻翼骠骑，`stable` 训练，帝王期，`80F`，无金垃圾兵！`maxHp: 94`，`armor: { melee: 1, pierce: 3, cavalry: 0 }`，`speed: 162`，`melee: 9, monk: 12, siege: 8`，`tags: ['unit', 'military', 'cavalry', 'light_cavalry', 'melee']`）：极速抄家、反僧反攻城轻骑（`solaris_dominion` 在 `disabledEntityIds` 禁用）。

### B. 6 个新文明第 2 特色兵种 / 4 大海上旗舰（`m11w3-civ-units.ts`，全 8 国均达 2 特色兵种！）
- **`royal_longbowman`**（圣盾王国 · 皇家重长弓，`castle` 与 `archery_range` 均列入可训，城堡期，`45W 45G`，`maxHp: 46`，`range: 8000` 超远程穿甲长弓，`pierce: 10`，`tags: ['unit', 'military', 'archer', 'ranged', 'unique']`）。
- **`treasure_junk`**（玄曜皇朝 · 郑和巨型宝船，`dock` 帝王期海上巨无霸，`220W 160G`，`maxHp: 240`，`armor: { melee: 2, pierce: 8, ship: 3 }`，`speed: 112`，`range: 10000`，双连重火炮+强力船战 `melee: 24, ship: 34, building: 160`, `burstCount: 2`, `splashRadiusMilli: 800`，`tags: ['unit', 'naval', 'ship', 'military', 'ranged', 'gunpowder', 'unique']`）。
- **`mamluk_dhow`**（新月商邦 · 新月商战帆船，`dock` 城堡期高速三角帆战船，`95W 55G`，`maxHp: 145`，`armor: { melee: 1, pierce: 7, ship: 2 }`，`speed: 155`，`range: 7500`，三连快矢 `pierce: 7, ship: 11, burstCount: 3`，`tags: ['unit', 'naval', 'ship', 'military', 'ranged', 'unique']`）。
- **`viking_longboat`**（霜狼公国 · 维京龙头长船，`dock` 封建期极速海岸劫掠战船，`85W 40G`，`maxHp: 135`，`armor: { melee: 1, pierce: 6, ship: 1 }`，`speed: 152`，`range: 6500`，四连齐射 `pierce: 6, ship: 9, burstCount: 4`，`tags: ['unit', 'naval', 'ship', 'military', 'ranged', 'unique']`）。
- **`dromon_fire_ship`**（紫宸拜占庭 · 拜占庭喷火德罗蒙，`dock` 城堡期重型希腊火旗舰，`110W 70G`，`maxHp: 175`，`armor: { melee: 2, pierce: 8, ship: 8 }`，`speed: 132`，`range: 4600`，高频喷火流 `fire: 9, ship: 16, building: 12`，`reloadTicks: 11`，`tags: ['unit', 'naval', 'ship', 'military', 'ranged', 'unique']`）。
- **`organ_gun`**（赤铁工坊邦 · 风琴连发火炮，`siege_workshop` 与 `castle` 城堡期多管连发火药炮，`90W 85G`，`maxHp: 75`，`armor: { melee: 2, pierce: 5, siege: 0 }`，`speed: 78`，`range: 7000`，五连齐射 `pierce: 8, infantry: 5, burstCount: 5`，`reloadTicks: 62`，`tags: ['unit', 'military', 'siege', 'ranged', 'gunpowder', 'unique']`）。
- 更新 `civilizations.ts`：为上述 6 个文明补充 `extraUniqueUnitIds`（连同原本已有双特色的 `steppe_khanate`、`solaris_dominion`，达成 **8 文明 × 2 特色兵种 = 16 件**！）。

### C. 8 座新文明第 2 特色建筑（`m11w3-civ-buildings.ts`，全部 `age: 'castle'` + `tags` 含 `'unique_building'`）
全部挂载至各文明的 `extraUniqueBuildingIds`（达成 **8 文明 × 2 特色建筑 = 16 座**！且因全部为城堡期，完全不影响 `m8b` 封建测试！）：
1. **`jousting_arena`**（圣盾王国 · 皇家比武场，`3×3`，`175W 100S`，`maxHp: 2200`，`trainableIds: ['knight', 'hussar_raider']`，光环 `{ radiusTiles: 7, unitAttackPct: 15, militaryTrainPct: 25, prestigePer60Ticks: 2 }`）。
2. **`khan_ger_fort`**（苍穹汗国 · 金帐行营，`3×3`，`150W 100S`，`maxHp: 2100`，`populationProvided: 15`，`trainableIds: ['steppe_mangudai', 'hussar_raider']`，光环 `{ radiusTiles: 7, unitAttackPct: 15, militaryTrainPct: 20 }`）。
3. **`pagoda_beacon`**（玄曜皇朝 · 烽火宝塔，`2×2`，`125W 175S`，`maxHp: 2300`，`visionRadiusTiles: 13`，`range 9` 双连弩塔防 `pierce: 10, burstCount: 2`，光环 `{ radiusTiles: 7, buildSpeedPct: 30, passiveGoldPer40Ticks: 2 }`）。
4. **`madrasa_dome`**（新月商邦 · 智慧学宫，`3×3`，`175W 100G`，`maxHp: 2000`，`trainableIds: ['monk']`，`researchableIds: ['masonry', 'ballistics']`，光环 `{ radiusTiles: 7, goldPerNearbyDistinctBuilding: 2, prestigePer60Ticks: 2, buildingHealPerInterval: 6 }`）。
5. **`runestone_circle`**（霜狼公国 · 英灵符阵，`2×2`，`100W 150S`，`maxHp: 1900`，光环 `{ radiusTiles: 8, infantryHealPerInterval: 6, unitAttackPct: 20, prestigePer60Ticks: 2 }`）。
6. **`theodosian_bastion`**（紫宸拜占庭 · 狄奥多西重堡，`3×3`，`125W 275S`，`maxHp: 3200`，`armor: { melee: 6, pierce: 11, building: 6, stone_defense: 5 }`，`range 9` 双箭齐发 `pierce: 11, burstCount: 2`，`garrison: 10`，光环 `{ radiusTiles: 7, buildingHealPerInterval: 12 }`）。
7. **`obsidian_forge`**（曦阳神国 · 黑曜石神坛，`2×2`，`125W 125S`，`maxHp: 2000`，`dropOffResources: ['gold', 'stone']`，光环 `{ radiusTiles: 7, miningGatherPct: 25, unitAttackPct: 20, prestigePer60Ticks: 3 }`）。
8. **`iron_rail_depot`**（赤铁工坊邦 · 蒸汽铁道矿站，`3×3`，`175W 125S`，`maxHp: 2300`，`dropOffResources: ['gold', 'stone', 'wood']`，光环 `{ radiusTiles: 7, miningGatherPct: 35, passiveGoldPer40Ticks: 5 }`）。

### D. 模拟核零硬编码兼容 `extraUniqueBuildingIds`
- 在 `engine-state.ts` 收集所有文明的 `[uniqueBuildingId, ...(extraUniqueBuildingIds ?? [])]` 写入 `state.uniqueBuildings`。
- 在 `command-dispatcher.ts`（`build`）校验建造权限时，允许建造属于该文明 `uniqueBuildingId` 或 `extraUniqueBuildingIds` 的建筑，禁止建造他国专属建筑。
- 在 `production-phase.ts` 与 `command-dispatcher.ts`（`train`）校验专属单位（含 4 艘码头专属旗舰）时，确保他国无法在码头或城堡训练本国以外的专属战舰/兵种。

---

## 验收标准与必跑命令
1. 新增 `packages/sim/tests/m11w3-expanded-roster.test.ts`，覆盖：
   - 全 8 文明均满足 `2 特色建筑 + 2 特色单位` 且互相严格隔离（跨文明建造/训练专属被拒）；
   - 通用新兵种克制验证（`halberdier` 显著克制 `knight`，`shield_swordsman` 抗箭压制 `archer`，`hussar_raider` 高速斩杀 `monk`）；
   - 4 大海上旗舰均可在对应文明码头训练并正常航行/开火（含 `dromon_fire_ship` 火焰流、`treasure_junk` 远炮、`viking_longboat` 齐射、`mamluk_dhow` 高速）；
   - 3 座新通用建筑与 8 座新文明城堡建筑均可建造并正确激活光环。
2. 必须通过：
   ```bash
   pnpm typecheck
   npx vitest run packages/sim/tests/m11w3-expanded-roster.test.ts packages/sim/tests/m8b-civ-buildings-and-units.test.ts packages/sim/tests/naval-warfare.test.ts packages/data/tests/registry.test.ts
   pnpm balance:lab --mode audit
   ```
   - 确认 `balance:lab --mode audit` **0 护甲泄露**、无新增异常面板告警！
