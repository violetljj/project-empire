# TASK-031: 主控 AI 随时托管/接管 · 不平地形陡崖禁建 · M5 大兵团战法深化（招降/冲锋/拒马/侧背/老兵/夺羊/轰地）

- **负责线程**：Codex 1（确定性模拟核）
- **前置契约**：Antigravity 已在 `@empire/contracts` 与 `packages/sim/src/types.ts` 落齐全部类型与字段（`set_player_autopilot`, `attack_ground`, `unit_converted`, `autopilotEnabled/Difficulty/Status`, `veteranRank/chargeReady/bracing/convertingTargetId`）。
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/sim/src/nav/nav-grid.ts`, `packages/sim/src/engine.ts`, `packages/sim/src/engine/{command-dispatcher,snapshot-builder}.ts`, `packages/sim/src/systems/{combat,relic-monk,wildlife}.ts`
  - 允许新增：`packages/sim/tests/m5-tactics-autopilot.test.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/data/**`, `packages/sim/src/mapgen/**`, `packages/sim/src/systems/{economy,movement,trade-civic}.ts`, `packages/client/**`

---

## 1. 核心目标

一次打通玩家最期待的三大模拟层飞跃：**1) 主控玩家随时一键开启/关闭 AI 托管观摩算法（100% 确定性可重放）**；**2) 禁止建筑跨 2 级以上陡崖悬空穿模建造**；**3) 帝国时代最具翻盘爽感的 M5 核心战法闭环（僧侣招降 Wololo、骑兵动量冲锋、长矛静止拒马、侧翼/背袭增伤、百战老兵升星、斥候夺羊、攻城强制轰地）**！

## 2. 具体实现要求

1. **主控 AI 实时托管（随时接管 / 随时取消，100% 确定性）**：
   - 在 `command-dispatcher.ts` 处理 `set_player_autopilot`：
     - `cmd.enabled === true`：设 `player.autopilotEnabled = true`，`player.autopilotDifficulty = cmd.difficulty ?? 'grandmaster'`，`engine.setAIController(player.playerId, new StarterAIController(player.autopilotDifficulty))`；
     - `cmd.enabled === false`：设 `player.autopilotEnabled = false`，`player.autopilotStatus = undefined`，`engine.aiControllers.delete(player.playerId)`（保留玩家所有现有队列与采集命令，丝滑交还手控！）。
   - 在 `engine.ts` 的 AI 轮询处：当某 AI 控制器（含开启托管的人类主控！）本帧输出了命令时，自动生成简洁中文 `player.autopilotStatus` 意图摘要（例如含 `attack_move`/`attack_target` → `'前线进攻'`，含 `build` → `'营建扩城'`，含 `advance_age`/`research` → `'攀升科技'`，含 `train` → `'扩军备战'`，含 `gather` → `'统筹采掘'`）。
   - 在 `snapshot-builder.ts`：
     - 输出 `player.autopilotEnabled`、`player.autopilotDifficulty`、`player.autopilotStatus`；
     - 输出 `entity.veteranRank`、`entity.chargeReady`、`entity.bracing`、`entity.convertingTargetId`；
     - 在 `computeStateHash` 纳入 `player.autopilotEnabled`、`e.veteranRank`、`e.convertProgressTicks` 保证重放 100% 一致！
2. **建筑不平地形防陡崖悬空（`packages/sim/src/nav/nav-grid.ts`）**：
   - `NavGrid` 缓存地图的 `elevation: readonly number[]`；
   - `canPlaceBuilding(tileX, tileY, tilesX, tilesY)` 在检查 `isWalkable` 的同时，计算占地矩形内的 `minElev` 与 `maxElev`：若 `maxElev - minElev > 1`（跨 2 级及以上陡崖！）直接返回 `false`！允许 0 级平地与 1 级缓坡（前端 Codex 4 会为 1 级缓坡自动铺设石砌挡土台基）。
   - 注意确认现有 `rms.test.ts` 与 `ai.test.ts` 全绿（起始城镇中心和建筑落点在平地/1 级缓坡内不受影响）。
3. **M5 核心战法深化（严格数据标签驱动，零硬编码 `defId`！）**：
   - **僧侣招降（Wololo，`relic-monk.ts` + `command-dispatcher.ts`）**：
     - 僧侣右键敌方普通非建筑、非攻城、非国王单位（`attack_target` 或自动遭遇）进入招降吟唱（射程 `7 * MILLI_TILE`，吟唱约 `90` 帧，期间置 `monk.convertTargetId = target.id`）；
     - 满 90 帧立即转化：`target.ownerId = monk.ownerId`、`target.action = 'idle'`、`target.targetEntityId = undefined`、`target.waypoints = []`、重算人口、重置僧侣 `convertCooldownTicks = 240`（12 秒信仰恢复），发出 `unit_converted` 事件！
   - **侧翼与背袭增伤（`combat.ts`）**：
     - 近战与单体远程命中存活移动单位时，用攻击方向与目标朝向 `target.facingMilliDeg` 的夹角判定：侧面（`60°–135°`）伤害 `×115/100`，背袭（`>135°`）伤害 `×130/100`！
   - **骑兵动量冲锋 & 长矛静止拒马（`combat.ts`）**：
     - `tags.includes('cavalry')` 单位持续移动时每帧累积 `chargeDistMilli`，满 `2500` 置 `chargeReady = true`（停下超过 10 帧清零）；首击命中附加 `+40%` 额外破甲伤害并消耗 `chargeReady`；
     - `tags.includes('anti_cavalry')`（或对 `cavalry` 有额外伤害的步兵，如长枪兵）静止待命/交战时置 `bracing = true`；若被 `chargeReady` 骑兵迎面撞击，抵消冲锋加成并立刻反伤骑兵 `12` 点！
   - **百战老兵晋升星级（`combat.ts`）**：
     - 单位每次击杀敌军 `killCount++`：达 `3` 杀晋升 `veteranRank = 1`（`maxHp` 与 `hp` 提升 15%、攻击 +1）；达 `7` 杀晋升 `veteranRank = 2`（再提 15% HP、攻击再 +1）。
   - **斥候/友军近身夺羊（`wildlife.ts`）**：
     - Gaia 绵羊（`tags.includes('herdable') && !e.resourceFelled`）若在 3 格内仅有一方存活单位靠近，自动转为该玩家控制（可被该玩家移动赶回城内；若另一方单位独自靠近无人看守的绵羊可再夺走！）。
   - **攻城强制轰地（`attack_ground`，`command-dispatcher.ts` + `combat.ts`）**：
     - 带溅射武器（`splashRadiusMilli > 0`）的攻城器械收到 `attack_ground` 后，走到射程内朝目标坐标抛射巨石并触发溅射伤害！

## 3. Non-Goals（严格禁止过度工程）

- **不改** `packages/data/**`、`packages/sim/src/mapgen/**` 或 `packages/client/**`。
- **不改**现有 AI 核心策略文件（`packages/sim/src/ai/**` 保持原样）。
- `m5-tactics-autopilot.test.ts` 只写 **6 个秒级单测**（`< 1s`）：主控开/关 AI 托管及重放哈希一致、陡崖禁建 `maxElev-minElev>1`、僧侣招降转归属、侧背增伤 & 老兵升星、骑兵冲锋被长矛拒马反制、近身夺羊。

## 4. 最小验收命令（跑通即交付）

```bash
pnpm vitest run packages/sim/tests/m5-tactics-autopilot.test.ts packages/sim/tests/siege-monk.test.ts packages/sim/tests/sim.test.ts packages/sim/tests/rms.test.ts
pnpm verify:fast
```
