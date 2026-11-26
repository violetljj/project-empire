# TASK-035: 一田一农 · 深度经济协同影响圈 · 8 文明规则级 `EffectHook` 执行器 · 神圣遗址 · 分权 AI 副官（M6）

- **负责线程**：Codex 1（确定性模拟核）
- **前置契约**：Antigravity 已在 `@empire/contracts`、`packages/sim/src/types.ts`、`packages/data/src/packs/base/entities/nature.ts` 落齐 `AutopilotMode`、`sacred_site` 实体、快照字段（`activeGatherers/maxGatherers/influenceBonusPct/sacredOwnerId/sacredCaptureProgress/autopilotMode/activeCivBuff`）及事件（`civ_bonus_triggered`, `sacred_site_captured`）。
- **严格文件边界（零重叠）**：
  - 允许新增：`packages/sim/src/systems/influence.ts`, `packages/sim/src/systems/civ-hooks.ts`, `packages/sim/tests/m6-eco-civ-depth.test.ts`
  - 允许修改：`packages/sim/src/systems/{economy,combat,victory,trade-civic}.ts`, `packages/sim/src/engine.ts`, `packages/sim/src/engine/{command-dispatcher,entity-lifecycle,production-phase,snapshot-builder}.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/data/**`, `packages/sim/src/mapgen/**`, `packages/sim/src/ai/**`, `packages/client/**`

---

## 1. 五大硬核系统交付（100% 确定性，零硬编码 `civId`）

### 交付 1：农田严格「一田一农」与真实采食速率梯度（`economy.ts` + `command-dispatcher.ts`）
1. **严格执行 `resourceNode.maxGatherers`**（特别是农田 `maxGatherers = 1`）：
   - 任何时候，一块农田最多只允许 **1 名**存活村民将其设为 `gatherTargetId`（包含正在采集 `gathering` 与正在交粮 `returning` 的归属农夫！）。
   - 当玩家或建造完工把第 2 名（或更多）村民派往已被占用的农田时，自动寻找 **8 格内最近的空闲己方农田** 分配过去；若周边无空田则置 `idle` 不叠田！
   - `snapshot-builder.ts` 为带 `resourceNode` 的实体输出 `activeGatherers` 与 `maxGatherers`（供前端显示 `耕作中 1/1` / `空闲农田 0/1`）。
2. **经济深度——采食效率梯度**：
   - 按资源标签微调有效采集倍率（符合经典 AoE 黑暗→封建食物经济演变）：狩猎 (`huntable` 梅花鹿) `1.25×` > 牧羊 (`herdable` 绵羊) `1.05×` > 浆果 (`berries`) `0.95×` > 农田 (`isFarm`) 基础 `0.90×`（但吃满磨坊协同后提升至 `1.04×` 且可持续自动续耕！）。

### 交付 2：空间影响圈与建筑邻接协同系统（新建 `packages/sim/src/systems/influence.ts`，`≤ 200` 行）
实现纯确定性空间查询辅助函数并接入经济、生产、贸易与战斗系统（同时向快照输出 `entity.influenceBonusPct`）：
1. **磨坊农田光环**：距离己方完整 `mill`（或 `town_center`）`≤ 4.5` 格的 `farm`，采食速率 **`+15%`**；
2. **军事工坊协同（铁匠铺 / 大学）**：距离己方完整 `blacksmith` 或 `university` `≤ 4.5` 格的军事训练建筑（`tags.includes('military')`），训练速度 **`+20%`**（若文明钩子配置了 `influenceMultiplier`，按倍率放大如赤铁工坊 `+35%`！）；
3. **市场繁华度**：己方完整 `market` 周围 `≤ 5` 格内每有 1 栋完整己方 `house`，该市场作为母港的贸易马车单趟产金 **`+4%`**（上限 `+24%`）；
4. **烽火防御网**：当敌军进入己方完整 `castle` / `watch_tower` / `town_center` 警戒圈 `≤ 7` 格内时，该防御圈内的己方战斗单位攻击冷却缩短 **`15%`**（受文明 `influenceMultiplier` 放大如圣盾王国 `25%`！）。

### 交付 3：通用声明式 `EffectHook` 执行器（新建 `packages/sim/src/systems/civ-hooks.ts`，`≤ 220` 行）
**严禁写 `if (civId === '...')`！** 完全读取 `registry.getCivilization(player.civId).hooks` 通用执行以下标准事件参数（与 Codex 3 在 `civilizations.ts` 中配置的钩子 100% 对齐）：
- **`onMatchStart`**：
  - `marketFeePercent`: 写入 `player.marketFeePercent`（接入 `trade-civic.ts` 市场交易费率！）
  - `bonusSheep`: 在起始 TC 附近安全可通行格生成 N 只归属该玩家的 `sheep`
  - `influenceMultiplier` / `tradeBonusGoldPct` / `tradeBonusFood` / `chargeBonusPct`: 通过辅助函数读取给对应系统使用
- **`onAgeUp`**：
  - `feudal` / `castle` / `imperial`: 科技研发折扣系数（接入 `command-dispatcher.ts` 的 `research` 扣费！）
  - `ageUpGoldBonus`: 升时代时入账额外黄金并推 `civ_bonus_triggered`
- **`onBuildingComplete`**：
  - `refundPercent`: 建筑完工按比例返还所耗资源（如 `10` = 返 10%）；或 `tagFilter` + `flatWoodRefund`（如农田完工返还 15 木）
- **`onUnitSpawn`**：
  - `tagFilter` + `woodRefund` / `goldRefund`: 如攻城器械训练完成返还 30 木
- **`onKill`**：
  - `victimKind: 'building' | 'unit'` + `food/wood/gold/stone`: 摧毁敌建筑/击杀敌兵立刻掠夺资源并推 `civ_bonus_triggered`！
  - `everyNKills` + `gold` + `attackBuffPct` + `buffTicks` + `buffLabel`: 每累计 N 杀触发全军限时攻击增益（`player.civAttackBuffTicks`）与黄金奖励，并推 `civ_bonus_triggered`！
- **`periodicAura`**（每 `intervalTicks` 执行一次）：
  - `targetKind: 'unit' | 'building'`, `tagFilter?`, `healAmount`, `outOfCombatOnly?`: 步兵脱战自愈 / 建筑缓慢自修！

### 交付 4：神圣遗址（`sacred_site`）僧侣占领与倒计时胜利（`influence.ts` + `victory.ts`）
- 地图上每个 `defId === 'sacred_site'` 的中立遗址：
  - 若 3 格内仅有单一阵营的存活 `monk` 且无敌方军事单位争抢，每秒推进 `20%`（即 5 秒 / 100 帧）占领进度 `sacredCaptureProgress`；
  - 达到 100 归属该玩家 `sacredOwnerId` 并发出 `sacred_site_captured` 事件；
  - 已占领的遗址每 40 帧（2 秒）为占领者产出 `+2 黄金`；
  - 若地图存在 `≥ 1` 处 `sacred_site` 且全部由同一互为同盟阵营占领，在 `victory.ts` 启动 `kind: 'sacred_sites'`, `totalTicks: 4800`（4 分钟）倒计时胜利（丢掉任意遗址则取消）！

### 交付 5：分权 AI 副官（`full | economy | military`）
- 在 `command-dispatcher.ts` 读取 `set_player_autopilot` 的 `cmd.mode ?? 'full'` 写入 `player.autopilotMode`；
- 在 `engine.ts` 中，当某玩家为开启托管的人类玩家时按 `autopilotMode` 确定性过滤 AI 输出的命令：
  - `'full'`：全部执行；
  - `'economy'`（首席宰相·只托内政）：仅放行采集、造经济/人口建筑、训练村民、研发经济科技与升时代命令，**拦截全部军事攻击/行军与军事出兵命令**（军队完全归玩家手操！）；
  - `'military'`（前线元帅·只托军团）：仅放行战斗单位移动/攻击移动/进攻、军事训练与军事科技命令，**拦截村民采集与经济建筑命令**！

## 2. Non-Goals（严格禁止过度工程）

- **不改** `packages/data/**`、`packages/sim/src/mapgen/**`、`packages/sim/src/ai/**` 或 `packages/client/**`。
- `m6-eco-civ-depth.test.ts` 只写 **6 个精准秒级单测**（`< 1s`）：一田一农自动分流第二村民、磨坊/铁匠铺协同加成生效、通用 `EffectHook` 掠夺/建房返税/脱战自愈生效、神圣遗址僧侣占领产金与全占倒计时、分权 AI `economy` 模式不干涉玩家军队、确定性重放哈希一致。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm vitest run packages/sim/tests/m6-eco-civ-depth.test.ts packages/sim/tests/sim.test.ts packages/sim/tests/diplomacy-victory.test.ts packages/sim/tests/trade-civic.test.ts
pnpm verify:fast
```
