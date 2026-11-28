# TASK-210 — M24 路线 3（Codex 3）：数据平衡/标签漏洞修复、海事与宗教国策学说扩编、全 16 图 RMS 认证

- **负责人**：Codex 3
- **所属阶段**：M24 全仓深度问题清零与系统纵深强化
- **核心目标**：修复 `templar_paladin` 漏 `'melee'`、马铠漏骆驼、`fletching`/`chemistry` 漏防御塔、风驰电掣漏骑射、`registry.ts` 射程不涨 `aggroRangeMilli`、Solaris 死科技与苍穹汗国拆栅栏刷金漏洞；新增 1 套**海事经济政策**与 1 套**宗教圣物帝国学说**（严格模块化落盘，绝不撑爆既有大文件）；完成《碧海群岛》圣物随人数扩容与中央宝藏岛认证、《英灵雪湾》西北外脊镜像对称、《双河》等全桥梁图兜底认证以及 `extreme-land.ts` / `habitat.ts` / `starts.ts` 边界认证。

---

## 0. 严格文件写入边界（零重叠 & 反“屎山”红线）

### 仅允许修改 / 新增以下文件
- `packages/data/**`（重点：`src/registry.ts`, `src/packs/base/index.ts`, `src/packs/base/techs.ts`, `src/packs/base/ages.ts`, `src/packs/base/civilizations.ts`, `src/packs/base/m23-landmark-civ-techs.ts`, `src/packs/base/entities/unique-units.ts`；新建 **`packages/data/src/packs/base/m24-policies-doctrines.ts` ≤ 450 行**）
- `packages/sim/src/mapgen/**`（重点：`archipelago.ts`, `connectivity.ts`, `cultural-maps.ts`, `bridges.ts`, `extreme-land.ts`, `habitat.ts`, `starts.ts`）
- `packages/data/tests/m24-data-integrity.test.ts`（新建数据/学说/标签单测，**≤ 450 行**）
- `packages/sim/tests/m24-maps-balance.test.ts`（新建 16 图 RMS 认证与边界单测，**≤ 450 行**）

### 严禁修改（Hard Forbidden）
- `packages/sim/src/{systems,engine,nav,ai}/**`（由 Codex 1 独占）
- `packages/client/**`、`packages/contracts/**`、`tools/**`
- **临界文件红线**：`packages/data/src/packs/base/techs.ts` 现为 **`782` 行**，**修改后必须严格 `< 800` 行**（推荐直接紧凑修改原位 `target` 行或把补充修复补丁放进 `m24-policies-doctrines.ts` 由 `index.ts` 合并应用！）。
- **零护甲泄露红线**：严禁对任何实体新增 `cavalry`、`infantry`、`archer`、`camel`、`ship`、`building`、`stone_defense`、`wall` 等身份护甲键，必须保持 `balance:lab --mode audit` **0 护甲泄露**！**严禁执行 `git commit`**。

---

## 1. P0 — 兵种标签、科技范围与 `registry.ts` 联动修复

1. **圣殿重骑兵 `templar_paladin` 补 `'melee'` 标签（`packages/data/src/packs/base/entities/unique-units.ts:11`）**：
   - 将 `tags: ['unit', 'military', 'cavalry', 'heavy_cavalry', 'unique']` 补齐 `'melee'`，使其正常吃满铁匠铺近战攻击（`forging`/`iron_casting`/`blast_furnace`）、`crucible_steel`、`spec_swift_raiders` 与 `imperial_sovereign_court` 加成。

2. **铁匠铺马铠、箭羽、化学与汗国风驰电掣补齐（`packages/data/src/packs/base/techs.ts` 或 `m24-policies-doctrines.ts`）**：
   - **`scale_barding` / `chain_barding` / `plate_barding`（`techs.ts:405-451`）**：补加 `{ tags: ['camel'] }` 的近战/远程护甲加成（`TagSelectorSchema` 仅支持 `tags` 全匹配，勿给 `camel_rider` 错加 `'cavalry'` 以免被反骑长矛克制，应新增对应 `'camel'` modifier，可做成紧凑单行保持 `techs.ts < 800` 行或在 `index.ts` 合并）；
   - **`fletching`（`techs.ts:357-371`）与 `chemistry`（`techs.ts:501-514`）**：`fletching` 文案为「弓手与防御建筑射程 +1，远程攻击力 +1」，`chemistry` 文案为「所有远程单位与箭塔远程伤害 +1」；为二者补上 `{ tags: ['defense'] }`（`applyStatModifierToClone` 只对有 `combat.weapons[0]` 的建筑生效，不会误改纯城墙）以覆盖 `watch_tower`、`keep_tower`、`castle`、`stone_bastion`、`theodosian_bastion`、`harbor_fort`、`pagoda_beacon`；
   - **`ut_wind_gallop`（`techs.ts:579-592`）**：文案为「攻城武器与骑射手移动速度 +15%」，补充 `{ tags: ['cavalry', 'archer'] }` 的 `locomotion.speedMilliPerTick` × `1.15`（精确命中 `cavalry_archer`、`nomad_horse_archer`、`steppe_mangudai` 且不影响近战骑兵）。

3. **`registry.ts` 武器射程变更联动 `aggroRangeMilli`（`packages/data/src/registry.ts:108-117`）**：
   - 在 `applyStatModifierToClone` 修改 `w.maxRangeMilli`（`parts[1] === 'primaryMaxRangeMilli'`）后，同步确保 `def.combat.aggroRangeMilli = Math.max(def.combat.aggroRangeMilli, w.maxRangeMilli);`，使箭塔/城堡/海防炮台/弓手/投石机升级射程后自动索敌范围同步扩延。

---

## 2. P1/P2 — 文明平衡漏洞与海事/宗教政策学说扩编

1. **修复 `steppe_plunder` 拆木栅栏/拒马刷金漏洞（`packages/data/src/packs/base/civilizations.ts:59`）**：
   - 苍穹汗国 `steppe_plunder`（`onKill(victimKind: 'building', food: 30, gold: 20)`）当前拆 8 木栅栏或拒马桩能暴赚 30F+20G。
   - **修复方案**：在 `steppe_plunder` 的 `params` 中补充 `excludeTags: ['wall', 'stakes']`（与 Codex 1 `TASK-208` 在 `civ-hooks.ts:15-16` 同步新增的通用 `excludeTags` 过滤联动，排除了 `palisade_wall` / `stone_wall`（`'wall'`）与 `field_stakes`（`'stakes'`），同时继续奖励摧毁敌方经济/军事/城堡等正常建筑；`params` 为 `z.record(z.unknown())`，两线完全无编译耦合）。

2. **修复 Solaris 与 Frostwolf 时代路线 & 地标死科技（`packages/data/src/packs/base/ages.ts:87-88`, `packages/data/src/packs/base/m23-landmark-civ-techs.ts:109-114`）**：
   - `ages.ts:87-88` (`castle_citadel_order`)：当文明禁用 `knight` 时（`solaris_dominion`、`frostwolf_jarldom`），将 `fallbackUnitDefId` 由弱小的 `'militia'` 提升为更有城堡时代战力的兵种（或如 `'light_cavalry'` / `'man_at_arms'`，确保所有文明均未禁用，经核查 `frostwolf` 有 `light_cavalry` 和 `man_at_arms`，`solaris` 禁用全骑兵但拥有 `man_at_arms` / `jaguar_warrior`，因此 `'man_at_arms'` 全部 8 文明都合法拥有！）；
   - `m23-landmark-civ-techs.ts:109-114` (`lionheart_cavalry_drills`)：增加一条对重步兵/近战步兵（如 `{ tags: ['infantry', 'melee'] }` 移速 `+6%` 或生命 `+8%`）的协同修饰，使禁用全部骑兵的 `solaris_dominion` 也能从该地标 2 阶科技获得实在军力回报，同时避免给重骑叠护甲。

3. **新增「海事政策」与「宗教/圣物学说」（新建 `packages/data/src/packs/base/m24-policies-doctrines.ts` ≤ 450 行，接入 `index.ts`）**：
   - 使用已有 `EconomicPolicyDefSchema` 与 `ImperialDoctrineDefSchema`（以及经验证的 `StatModifier` 字段，**绝不触发护甲泄露**）各新增 1 项特色选择：
     - **经济政策 `maritime_charter`（重海兴港 / 航海特许）**：适合水图与商贸发育（例如：船坞/战舰/渔船木耗 `-12%`、渔船采食 `+15%`、商车与商船移速 `+8%`，`tradeYieldPct: 15`, `prosperityTaxBonusPct: 10`，温和平衡代价如步兵造价 `+6%` 或采石 `-8%`）；
     - **帝国学说 `sacred_relic_order`（圣辉护教团 / 圣物教令）**：在城堡时代解锁（`minAge: 'castle', prestigeCost: 60`），强化修道院/僧侣/圣辉步兵续航（如僧侣生命 `+25`、移速 `+12%`、训练 `-20%`，防御建筑自动缓修 `fortRepairPer40Ticks: 4`，步兵生命 `+8%`）。
   - 在 `packages/data/src/packs/base/index.ts` 将新政策与新学说并入 `economicPolicies` 与 `doctrines`（确认 `imperial-policy-panel.ts` 与 `AI` 均通过 `registry.economicPolicies` / `registry.doctrines` 动态读取，零硬编码数量）。

---

## 3. P0/P1 — 全 16 图 RMS 公平性、桥梁与越界认证修复

1. **`archipelago_seas` 圣物随人数扩容 + 中央宝藏岛认证（`packages/sim/src/mapgen/archipelago.ts:194-201`, `connectivity.ts:51-121`）**：
   - 不再硬编码仅 1 枚圣物：按玩家数量在中央岛（及对称浅滩礁岛/岛缘安全点）放置至少 `Math.max(3, Math.min(playerStarts.length + 1, 7))` 枚圣物（确保 8 人局不再靠 1 枚圣物卡死）；
   - 扩大 `heart` 中心宝藏周围 `clearings` 保护圈，防止 `groves()` 树木堵死富金/富石采矿面；
   - 在 `certifyArchipelago`（`connectivity.ts:51-121`）新增对 `heart` 岛的强制认证：验证中央岛至少存在可登陆浅滩/深水海岸，且全部中央岛圣物、圣地、富金/富石矿均有连续陆地采矿/到达面相连。

2. **`valhalla_fjord` 西北侧矿点/圣物镜像对称（`packages/sim/src/mapgen/cultural-maps.ts:266-269`）**：
   - 将 `nordic_fjord` 单独无镜像的西北外脊 `rich_gold_mine` 与 `relic` 改为对称成对放置（或使用 `pair` / 居中镜像点），消除西北出生位的先天资源与圣物偏袒。

3. **全桥梁图桥梁认证兜底（`packages/sim/src/mapgen/bridges.ts:58, 79-114`, `connectivity.ts`）**：
   - 为所有设计有河道桥梁的地图（`open_plains`, `twin_rivers`, `rhine_castles`, `jiangnan_mist`, `sakura_shrine`, `valhalla_fjord`, `highland_fjords`, `imperial_crown`）在 `placeBridges` 补充与 `highland_fjords` 同款的宽松浅滩兜底扫描，确保任何合法尺寸/人数/种子下绝不静默丢桥（`bridges.length >= 1`），并在 `connectivity.ts` 增加桥梁连通认证。

4. **RMS 越界与直接调用组队修复（`extreme-land.ts:28-35, 49-51, 88-93, 185-188`, `habitat.ts:29-32`, `starts.ts:16-35, 57-61`）**：
   - `extreme-land.ts`：修正 `equipForestBanks` 在改地形前先检 `canSettle` 的顺序错位；对 `x`、`y` 补充严格 `[0, width-1]` / `[0, height-1]` 边界守护（包括 `buffer.fill` 的 `y >= 0 && y < height` 检查）；校验 `board.place('relic'/'rich_gold_mine')` 返回值失败即回退候选或抛明确 `RmsLayoutError`；
   - `habitat.ts:30-31`：`terrain[t - width]` 与 `terrain[t + width]` 访问前补充 `t >= width` 与 `t + width < terrain.length` 行边界守护；
   - `starts.ts:16-35` (`opposingBanks`)：增加最小间距安全钳位，并在考虑队伍或保持公平分边的前提下，确保 `twin_rivers` / `rhine_castles` / `black_forest_maze` 即使在直接调用 `SimEngine`（如 `sim:arena`）时出生坐标对称均衡。

---

## 4. 新增专项单测（`packages/data/tests/m24-data-integrity.test.ts` & `packages/sim/tests/m24-maps-balance.test.ts`）

1. **`packages/data/tests/m24-data-integrity.test.ts`（≤ 450 行）**：
   - 验证 `templar_paladin` 拥有 `'melee'` 且吃满近战锻造攻击；`camel_rider` / `imperial_camel` 吃满 `scale/chain/plate_barding`；`fletching` / `chemistry` 作用于防御塔与城堡；`ut_wind_gallop` 作用于 `cavalry_archer` / `nomad_horse_archer` / `steppe_mangudai`；
   - 验证 `registry.resolveEntityDef` 升级射程后 `combat.aggroRangeMilli >= combat.weapons[0].maxRangeMilli`；
   - 验证 `maritime_charter` 政策与 `sacred_relic_order` 学说注册完整、Modifiers 生效、0 护甲泄露；`castle_citadel_order` 降级兵种与 `lionheart_cavalry_drills` 对 `solaris_dominion` 有效。
2. **`packages/sim/tests/m24-maps-balance.test.ts`（≤ 450 行）**：
   - 扫跑全 16 张地图模板（含 2p / 4p / 8p 典型尺寸与多随机种子）：验证 `archipelago_seas` 8p 圣物数 `>= 3` 且中央宝藏岛与玩家岛全认证；`valhalla_fjord` 西北/东南高地资源与圣物镜像对称；全部桥梁图 `bridges.length >= 1`；`extreme-land` / `habitat` 无越界 `undefined` 访问。

---

## 5. 验收命令（交付前全部跑通）

```powershell
pnpm typecheck; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm data:lint --strict; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm balance:lab --mode audit; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm vitest run packages/data/tests/ packages/sim/tests/m22-all-maps-bridges.test.ts packages/sim/tests/m24-maps-balance.test.ts packages/sim/tests/rms.test.ts packages/sim/tests/m147-rms-ecology.test.ts; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm squad:status
```

完成后请简洁回报：数据标签/政策学说/射程联动修复摘要、`techs.ts` 精确行数（`< 800`）、全 16 图认证与 `balance:lab --mode audit`（确认 **0 护甲泄露**）实测结果。
