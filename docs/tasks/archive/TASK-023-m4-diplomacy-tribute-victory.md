# TASK-023: M4 动态外交矩阵 · 进贡 · 盟友视野 · 多模式胜利系统

- **负责线程**：Codex 1（确定性模拟核）
- **前置契约**：已由 Antigravity 落入 `@empire/contracts`（`DiplomaticStance`, `VictoryMode`, `VictoryCountdown`, `set_diplomacy`, `tribute`, `map_flare`, `diplomacy_changed`, `tribute_sent`, `victory_countdown_started`, `marketPrices`）及 `EngineState` / `SimPlayerState` / `trade-civic.ts` 类型桩。
- **严格文件边界（零重叠）**：
  - 允许新增：`packages/sim/src/systems/diplomacy.ts`, `packages/sim/src/systems/victory.ts`, `packages/sim/tests/diplomacy-victory.test.ts`
  - 允许修改：`packages/sim/src/engine.ts`, `packages/sim/src/engine/command-dispatcher.ts`, `packages/sim/src/engine/snapshot-builder.ts`, `packages/sim/src/systems/combat.ts`, `packages/sim/src/systems/fog.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/data/**`, `packages/sim/src/systems/{economy,trade-civic}.ts`, `packages/sim/src/mapgen/**`, `packages/client/**`

---

## 1. 核心目标

把底层的“静态 team 整数”升级为完整的**帝国时代风格动态外交与多模式胜利内核**：同盟/中立/敌对三态关系、资源进贡（含市场税率）、双向同盟共享视野、小地图信号灯，以及征服 / 奇观倒计时 / 全圣物倒计时 / 弑君（Regicide）四大胜利判定，同时把 `trade-civic.ts` 桩函数接入 `engine.ts` 与 `command-dispatcher.ts`。

## 2. 具体实现要求

1. **动态外交系统（`packages/sim/src/systems/diplomacy.ts`，`≤ 180` 行）**：
   - 初始化 `player.diplomacy = new Map()`：对同 `team` 玩家默认 `'ally'`，异 `team` 默认 `'enemy'`，对自己恒为 `'ally'`。
   - 导出确定性辅助函数：
     - `getStance(a: SimPlayerState, targetId: PlayerId): DiplomaticStance`
     - `isMutualAlly(a: SimPlayerState, b: SimPlayerState): boolean`（双方互相设为 `'ally'`）
     - `isHostile(a: SimPlayerState, b: SimPlayerState): boolean`（`a` 视 `b` 为 `'enemy'`，用于自动索敌/开火；中立不主动开火但允许手动强制攻击）
   - 处理命令：
     - `set_diplomacy`：若 `!state.diplomacyLocked` 且目标玩家存在且非本人，更新 `player.diplomacy.set(targetId, stance)`，发出 `diplomacy_changed` 事件。
     - `tribute`：检查发送方有市场或同盟关系（无市场也可发但收 30% 税，有市场收 20% 税，可用文明科技/默认 20% 计算确定性整型 `netAmount = Math.floor(amount * (100 - taxPct) / 100)`），扣除发送方资源、增加接收方 `netAmount`，发出 `tribute_sent` 事件。
     - `map_flare`：向事件流发出 `map_flare` 事件（带坐标 `x, y`）。
2. **战斗与战争迷雾联动外交**：
   - `combat.ts`：自动索敌与攻击判定改用 `isHostile(owner, targetOwner)`（不攻击 `'ally'` 和 `'neutral'`；手动 `attack_target` 允许打 `'neutral'` 与 `'enemy'`，禁止友伤打 `'ally'`）。
   - `fog.ts`：保持向后兼容 `getTeamGrid(team)` 的同时，支持按玩家双向同盟合并视野（或在 `update()` 中将互为 `isMutualAlly` 的双方视野合并到各自玩家/阵营格中；保持现有 `ai.test.ts` 与 `sim.test.ts` 100% 兼容）。
3. **多模式胜利系统（`packages/sim/src/systems/victory.ts`，`≤ 200` 行）**：
   - 在 `engine.ts` 每 tick 末尾（`if (!this.state.gameOver)`）调用 `stepVictorySystem(this, this.state)`：
     - **征服判定（所有模式通用）**：玩家无存活单位且无存活生产建筑时标记 `player.defeated = true`；仅剩单一互为同盟阵营时触发 `game_over`（`reason: 'conquest'`）。
     - **弑君模式（`victoryMode === 'regicide'`）**：开局（若实体表存在 `king`）在每个玩家城镇中心旁生成 1 名 `king`；某玩家 `king` 死亡立即标记 `defeated = true` 并触发相应胜负判定（`reason: 'regicide'`）。
     - **奇观倒计时（`victoryMode === 'standard'`）**：某玩家建成完整 `wonder` 时启动 `totalTicks = 6000`（5 分钟，便于实战节奏）倒计时并推 `victory_countdown_started`；奇观被毁则取消倒计时；归零则该阵营胜（`reason: 'wonder'`）。
     - **全圣物倒计时（`victoryMode === 'standard'`）**：当地图存在 `≥ 1` 枚圣物且全部圣物均供奉在同一阵营的修道院内时启动 `totalTicks = 4000` 倒计时；圣物被抢/修道院被毁则取消；归零则胜（`reason: 'relics'`）。
4. **接入 `trade-civic.ts` 桩与快照输出**：
   - `command-dispatcher.ts`：在 `switch (cmd.type)` 中接入 `set_diplomacy` / `tribute` / `map_flare`，并将 `market_trade` / `repair` / `town_bell` / `toggle_gate_lock` / `toggle_auto_reseed` / `trade` 委托给 `executeTradeCivicCommand(engine, state, player, cmd)`（若 `market_trade` 桩返回 `false` 保留原简易兜底，待 Codex 3 填满后无缝切动态物价！）。
   - `engine.ts`：在 `stepEconomySystem` 后调用 `stepTradeAndGatesSystem(this, this.state)`；在 `step()` 末尾调用 `stepVictorySystem(this, this.state)`。
   - `snapshot-builder.ts`：向快照输出 `player.diplomacy`（纯对象）、`player.autoReseedFarms`、`entity.gateLocked/gateOpen/townBellActive`、`snapshot.marketPrices`、`snapshot.victoryCountdown`，并同步纳入 `computeStateHash`（保证 100% 确定性）。

## 3. Non-Goals（严格禁止过度工程）

- **不改** AI 外交背刺策略（AI 维持正常出兵对战即可）。
- **不改** `packages/sim/src/systems/economy.ts`、`trade-civic.ts`、`packages/data/**`（留给 Codex 3 零冲突实现）。
- `diplomacy-victory.test.ts` 只写 **5–6 个精准秒级单测**（`< 1s`）：切换中立停火与切换敌对开火、进贡扣税到账、奇观建成倒计时与被毁中断、全圣物供奉倒计时、重放哈希 100% 一致。

## 4. 最小验收命令（跑通即交付）

```bash
pnpm vitest run packages/sim/tests/diplomacy-victory.test.ts packages/sim/tests/sim.test.ts packages/sim/tests/siege-monk.test.ts
pnpm verify:fast
```
