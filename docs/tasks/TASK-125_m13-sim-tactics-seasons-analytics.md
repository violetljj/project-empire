# TASK-125: M13 模拟核——M10B 立体战术与炮塔、动态四季冰河封冻、经典开局规则、战后遥测与三轮性能压榨

- **优先级**: P0（M13 模拟核核心特性 + 零回归性能红线）
- **指派**: Codex 1 (`packages/sim/src/{engine.ts,types.ts,engine/**,systems/**,nav/**}`)

> 前置说明：Antigravity 已在 `@empire/contracts` 与 `@empire/data` 定义好全部 M13 共享契约与数据表（`SeasonId`、`TurretUpgradeId`、`upgrade_turret`、`MatchAnalytics`、`field_stakes`、`M10B_TURRET_UPGRADES`、`SimInitConfig` 新规则字段）。本工单负责在 `@empire/sim` 完整实现并保持 **100% 定点确定性** 与 **默认配置零性能回退**。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/sim/src/engine.ts`
- `packages/sim/src/types.ts`
- `packages/sim/src/engine/**`（建议新增独立模块化文件：`match-analytics.ts`、`match-setup.ts`，严禁把现有文件堆超 800 行）
- `packages/sim/src/systems/**`（建议新增独立模块化文件：`tactics-m10b.ts`、`seasons.ts`）
- `packages/sim/src/nav/**`
- `packages/sim/tests/m13-tactics-seasons-rules.test.ts`（新增全面单测）
- `packages/sim/tests/{combat,movement,sim-perf-determinism,fog}.test.ts`（如需补充断言）

> **严禁触碰**：`packages/sim/src/ai/**`（Codex 5）、`packages/contracts/**`、`packages/data/**`、`packages/client/**`（Codex 2 / Codex 4）、`tools/**`。

---

## 必做清单

### 1. M10B 立体城防与战场战术深度（建议独立模块 `packages/sim/src/systems/tactics-m10b.ts`）
1. **箭塔/城堡三选一专属炮塔升级（`upgrade_turret` 指令）**：
   - 在 `command-dispatcher.ts` 处理 `upgrade_turret`：校验建筑完工、属于玩家、标签命中 `TurretUpgradeDef.applicableTags`（`tower` / `castle`）、尚未安装或正在安装炮塔（互斥三选一）、玩家达到 `minAge` 且资源充足 → 扣资源并写入 `pendingTurretUpgrade`、`turretUpgradeTicks = 0`、`turretUpgradeTotalTicks = def.researchTicks`。
   - 在 `production-phase.ts`（或 `tactics-m10b.ts`）逐 tick 推进 `turretUpgradeTicks`，完工后设置 `entity.turretUpgrade = pending`、清除 `pending`、推送 `turret_upgraded` 事件。
   - 在 `combat.ts` 中，已安装炮塔的防御建筑拥有**独立的第二炮塔武器开火槽**（使用 `entity.turretCooldownTicks` 与 `TurretUpgradeDef.weapon`，与建筑原有箭雨独立冷却、优先攻击匹配其克制标签的射程内目标，例如 `boiling_oil` 专烧近身步兵/冲车、`springald` 专点敌方攻城器、`cannon` 重轰建筑/舰船/密集单位）。
   - 在 `snapshot-builder.ts` 与 `player-view.ts` 中暴露 `turretUpgrade`、`pendingTurretUpgrade`、`turretUpgradeProgress`；并写入 `computeStateHash` 保证确定性。
2. **野战拒马桩（`field_stakes`）**：
   - 作为可建造 1×1 防御设施（`blocksMovement: false`，已在 `@empire/data` 定义），允许村民与步兵建造（`constructionPower` 对 `stakes` 标签放行步兵）。
   - 当敌方 `cavalry` 或 `camel` 单位踏入已完工 `field_stakes` 半径 `900` 毫瓦片内时：
     - 若正在冲锋（`chargeReady`）立即打断冲锋并造成 `38` 点反骑穿刺伤害；普通经过造成 `18` 点伤害（对同一单位有 `30` tick 冷却防单帧秒杀），并施加 `stakeSlowTicks = 40`（`movement.ts` 中移速 `-35%`）；同时拒马桩自身消耗 `45` HP（可被步兵/远程拆毁）。
3. **三维地形与阵型战术取舍**：
   - **高地三维优势**：在 `combat.ts` 中，远程单位/防御建筑当攻击者海拔严格高于目标海拔（`attackerElev > targetElev`）时，额外获得 **`+1000` 毫瓦片（+1 格）射程**；在 `fog.ts` 中，海拔 `>= 2` 的视线源获得 **`+1` 格额外视野**（海拔 `>= 3` 获得 `+2` 格）。
   - **浅滩涉水惩罚 vs 木桥/冰面**：在 `movement.ts` 与 `combat.ts` 中，陆军单位位于 `shallow_water` 且**不在桥上且未冰封（`!waterFrozen`）**时，移速 `-20%`、近防与远防各 `-1`；踏在 `prop_bridge_wood` / `prop_bridge_stone` / 冬季冰面上全速无惩罚。
   - **密林伏击隐蔽（O(1) 零开销实现！）**：
     - 维护紧凑的 `forestCoverGrid: Uint8Array`（建图时遍历初始树木，每棵树给周围 2 格范围计数器 `+1`；砍光一棵树在 `resourceDepleted` 时减 `1`）。
     - 轻步兵与弓手（`infantry` / `archer` 且非 `cavalry` / `siege` / `ship`）站在 `forestCoverGrid[tile] >= 2` 的树林格且近 `50` tick 未发动攻击时自动进入 `stealthed = true`（`ambushReady = true`）；敌方在 `3.5` 格（`3500` 毫瓦片）外无法在 `fog` / `player-view` / `snapshot` / `combat` 自动索敌中发现该隐蔽单位！
     - 隐蔽单位发动第一击时立即显形并触发 **`+25%` 伏击破甲首击加成**！
   - **阵型真实战术取舍**：
     - `box`：近/远防 `+1`，移速 `-8%`；
     - `staggered`：承受溅射伤害（`splashRadiusMilli > 0`）`-35%`；
     - `flank`：移速 `+8%`，侧背攻击伤害额外 `+10%`；
     - `line`：标准无修正。

### 2. 动态四季与霜冬冰河封冻（独立模块 `packages/sim/src/systems/seasons.ts`）
- 仅当 `config.seasonsEnabled === true` 时启用（默认 `false`，保证所有旧测试与旧录像零变化！）。
- 每 `4800` tick（4 分钟）确定性轮转：`spring → summer → autumn → winter`，计算 `seasonProgress`（`0..1`）并推送 `season_changed` 事件。
- 四季确定性规则效果：
  - `spring`（春霖）：每 `200` tick 给未耗尽的浆果丛微恢复 `+5` 储量（不超过上限）；
  - `summer`（盛夏）：骑兵移速 `+5%`；
  - `autumn`（金秋）：农田采食速率 `+20%`；
  - `winter`（霜冬）：
    - 当 `season === 'winter'` 且 `seasonProgress >= 0.15 && seasonProgress <= 0.9` 时开启 `waterFrozen = true`：**浅滩（`shallow_water`）冻结为坚冰**（取消浅滩涉水减速与减防惩罚；同时将连接两岸且宽度 `<= 3` 格的窄河 `deep_water` 瓦片通过 `NavGrid.setWinterFreeze(true)` 临时开放 `LAND` 通行，解冻时 `setWinterFreeze(false)` 自动安全将仍在冰上的陆军推回最近岸边陆地格，严禁卡死或越界！）；
    - 冬季远离己方任意建筑 `10` 格以上的非北欧/非霜狼（通过是否有 `influenceBonusPct > 0` 或近邻建筑判定，**严禁硬编码 `civId`**！）单位移速 `-8%`。
- 将 `season`、`seasonProgress`、`waterFrozen` 输出至 `RenderSnapshot`、`PlayerView` 并写入 `computeStateHash`！

### 3. 经典帝国时代开局规则（独立模块 `packages/sim/src/engine/match-setup.ts`）
- 全部为 `SimInitConfig` 可选字段（默认值完全保留现有行为，旧测试零破坏）：
  - `startingResourcesMode`: `'standard'`（默认不动）| `'high'`（全资源 `+600`）| `'deathmatch'`（食物 `10000` / 木材 `10000` / 黄金 `8000` / 石料 `4000`）。
  - `startingAge`: 若指定 `feudal` / `castle` / `imperial`，开局自动将所有玩家推进至该时代、应用对应时代 `resolvedDefs`，并按时代赠送基础前置建筑（如城堡/帝王时代在安全空地预建 `barracks` + `blacksmith` 或 `house`×2，且遵循防重叠/可放置检查）。
  - `revealMode`: `'normal'`（默认）| `'explored'`（开局探索全图但保留动态迷雾）| `'visible'`（全图常亮，注意写入 `state.flags` / `FogOfWarSystem` 且保持确定性）。
  - `treatyMinutes`: `0`（默认）| `5` | `10` → 计算 `treatyRemainingTicks = treatyMinutes * 60 * 20`：
    - 停战期间禁止对敌方单位/建筑造成伤害、禁止招降、禁止 `attack_target` 敌方；到期时清零并推送 `treaty_ended` 事件。
- **上帝视角观战支持（零状态污染）**：`getRenderSnapshot(-1, includeDebugOverlays)` 当 `viewerPlayerId === -1` 时，输出全图可见 `fogGrid`（全 `FogState.VISIBLE`）与全部存活实体，且**绝不修改 `SimEngine` 任何权威状态或 `stateHash`**！
- 同步在 `exportReplay()` 写入新增可选元数据字段（`victoryMode`、`maxPopulationCap`、`diplomacyLocked`、`startingAge`、`startingResourcesMode`、`revealMode`、`treatyMinutes`、`seasonsEnabled`、`finalTick`）。

### 4. 战后多维遥测分析器（`packages/sim/src/engine/match-analytics.ts`）
- 仅在 `retainHistory === true` 时启用；`retainHistory === false`（`sim:arena --fast` / `sim:batch`）**零追踪、零分配、0% 性能开销**！
- 轻量记录每名玩家累计指标：`unitsKilled`、`unitsLost`、`buildingsDestroyed`、`buildingsLost`、`resourcesCollected`（采掘入库累加）、`tradeGoldEarned`、`peakPopulation`、`ageReachedTicks`。
- 每 `600` tick（30 秒，含 `tick === 0` 与 `game_over` 瞬间）采样一次 `PlayerAnalyticsSample`（`tick, score, totalResources, villagers, military, population`）。
- 完整实现 `engine.getMatchAnalytics(): MatchAnalytics`。

### 5. 模拟核三轮性能压榨（确保新功能 0 退化且长局更顺滑）
- 严格遵循 `forestCoverGrid` O(1) 查表，严禁在每 tick 对每个单位扫描附近树木；
- 停战判断与季节判断均采用 O(1) 整型标量分支；
- `combat.ts` 中对未安装炮塔的建筑走零分支快路径，避免为普通单位分配临时对象；
- `movement.ts` 中涉水/拒马桩检测仅在对应实体类型或瓦片类型为 `shallow_water` / 存在已完工 `field_stakes`（在 `EntityStore` 或计数中维护 `activeStakesCount`，数量为 0 时直接跳过！）时才触发！

---

## 验收标准与命令
1. 新增 `packages/sim/tests/m13-tactics-seasons-rules.test.ts`，覆盖：
   - 三种炮塔升级建造、互斥限制、独立火力与确定性重放哈希一致；
   - `field_stakes` 反骑打断冲锋与减速、步兵可建；
   - 高地 `+1` 射程、浅滩减防减速、密林隐蔽与伏击首击加成、阵型 `staggered` 减溅射；
   - 动态四季轮转与霜冬冰河通行/解冻安全撤回 + 重放哈希一致；
   - `startingAge`、`deathmatch`、`treatyMinutes` 停战保护与到期解禁、`getRenderSnapshot(-1)` 零污染上帝视角、`getMatchAnalytics()` 时间轴采样。
2. 全量验证命令：
```powershell
pnpm typecheck
pnpm --filter @empire/sim build
pnpm vitest run packages/sim/tests/m13-tactics-seasons-rules.test.ts packages/sim/tests/sim-perf-determinism.test.ts packages/sim/tests/combat.test.ts packages/sim/tests/movement.test.ts packages/sim/tests/fog.test.ts
pnpm sim:arena --matches 2 --ticks 600
```
3. 严守反屎山红线：单文件不得超过 800 行，无任何 `Math.random()` / `Date.now()` / 硬编码 `civId`。
