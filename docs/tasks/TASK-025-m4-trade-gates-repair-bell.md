# TASK-025: M4 贸易马车/中立商驿 · 动态物价 · 城门锁定 · 村民修理 · 城镇警钟 · 自动续耕

- **负责线程**：Codex 3（数据资产表 & 经济城防子系统）
- **前置契约**：Antigravity 已在 `@empire/contracts`、`packages/sim/src/types.ts`、`engine-state.ts` 落齐全部类型，并在 `packages/sim/src/systems/trade-civic.ts` 预置了待你实现的两个导出入口（Codex 1 会直接调用这两个入口，与你零文件冲突！）。
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/sim/src/systems/trade-civic.ts`, `packages/sim/src/systems/economy.ts`, `packages/sim/src/mapgen/resources.ts`, `packages/data/src/packs/base/entities/{eco-buildings,mil-buildings,siege-and-support,units}.ts`（以及 `packages/data/src/packs/base/entities/index.ts` 若需导出）
  - 允许新增：`packages/sim/tests/trade-civic.test.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/src/engine.ts`, `packages/sim/src/engine/**`, `packages/sim/src/systems/{combat,fog,movement,diplomacy,victory}.ts`, `packages/client/**`

---

## 1. 核心目标

一口气把最核心的帝国经济与城防实体骨架补厚：新增 **木门、石门、哨站、中立古商驿、贸易马车、国王（弑君模式用）** 6 个数据驱动实体，并实现**动态市场物价、贸易车自动往返产金、城门友军自动开关与锁定、村民修理受损建筑/攻城器械、城镇警钟一键避难/复工、农田枯竭自动续耕**！

## 2. 具体实现要求

1. **声明式新增 6 个 M4 核心实体（`packages/data/src/packs/base/entities/`）**：
   - 为了与当前 74 个 GLB 无缝衔接并保证 `pnpm data:lint --strict` 立即 100% 零警告，**暂用以下已有高匹配度 `visualAssetKey`**（下一拍 M4B 由 Codex 2 换上次世代专属 GLB）：
     - `palisade_gate`（木城门，黑暗时代，2×1 或 1×1 `isGate: true`, `blocksMovement: true`, `visualAssetKey: 'palisade_wall'`，由村民建造）
     - `stone_gate`（石城门，封建时代，2×1 或 1×1 `isGate: true`, `blocksMovement: true`, `visualAssetKey: 'stone_wall'`，由村民建造）
     - `outpost`（侦察哨站，黑暗时代，1×1，极廉价 25 木 5 石、超大视野 `visionRadiusTiles: 10`、无攻击，`visualAssetKey: 'watch_tower'`，由村民建造）
     - `neutral_market`（中立古商驿，不可摧毁或高血量 Gaia 建筑，2×2，标签 `['building', 'economic', 'trade_post', 'neutral_market']`，`visualAssetKey: 'market'`）
     - `trade_cart`（贸易马车，封建时代，由 `market` 训练，`cost: { wood: 100, gold: 50 }`，标签 `['unit', 'trade', 'economic']`，`visualAssetKey: 'battering_ram'`）
     - `king`（国王，不可直接训练，标签 `['unit', 'king', 'hero']`，高血量高移速无攻击，供弑君模式使用，`visualAssetKey: 'monk'`）
   - 记得把 `palisade_gate`、`stone_gate`、`outpost` 加入 `villager.gatherer.buildableIds`，把 `trade_cart` 加入 `market.trainableIds`！
2. **实现 `packages/sim/src/systems/trade-civic.ts`（`≤ 360` 行，严格保持确定性）**：
   - 完整实现 `executeTradeCivicCommand(engine, state, player, cmd)` 返回 `true` 处理以下 6 条指令：
     - **`market_trade`（动态物价）**：买 100 单位资源花 `price` 金并令该资源 `price = Math.min(300, price + 3)`；卖 100 单位得 `Math.floor(price * (100 - feePct) / 100)` 金并令 `price = Math.max(20, price - 3)`（`feePct` 尊重文明/科技或默认 20%，新月商邦维持低费率）。
     - **`trade`（贸易马车指派商路）**：选中己方 `trade_cart` 右键目标盟友 `market` 或 Gaia `neutral_market` → 找最近己方完整 `market` 为 `tradeHomeMarketId`，设 `tradeRemoteMarketId = target.id`，`action = 'trading'`，`tradeLeg = 'to_remote'`。
     - **`repair`（村民修理）**：选中己方村民对受损的己方/同盟建筑或 `siege` 单位下达修理 → `action = 'repairing'`，`targetEntityId = target.id`。
     - **`town_bell`（城镇警钟）**：选中己方 `town_center` 敲响警钟（`ring: true`）→ 将周围 14 格内己方空闲/采集/建造村民记录 `savedJob` 并派往 TC 驻扎（最多填满 TC 驻军上限），设 `tc.townBellActive = true`；解除警钟（`ring: false`）→ 释放 TC 驻军并自动恢复每个村民的 `savedJob` 继续干活！
     - **`toggle_gate_lock`**：切换己方城门 `gateLocked`；锁定时阻挡全部单位（含己方，通过 `nav.stampObstacle` 更新门格阻挡或把 gateTeam 置为不可通标记 `-99`），解锁恢复本阵营/盟友通行。
     - **`toggle_auto_reseed`**：切换 `player.autoReseedFarms = cmd.enabled`。
   - 完整实现 `stepTradeAndGatesSystem(engine, state)`：
     - **贸易马车循环**：`action === 'trading'` 的马车在 `tradeHomeMarketId` 与 `tradeRemoteMarketId` 之间往返寻路；抵达远端市场时根据两市场欧氏距离确定性计算 `gold = Math.max(15, Math.min(180, Math.floor(distTiles * 2.4)))` 装车返回；回到己方市场立即入账 `player.resources.gold += gold` 并再出发！
     - **城门自动开关状态**：未锁定的城门附近 1.8 格有友方/同盟单位时置 `gateOpen = true`，否则 `gateOpen = false`（供前端播放开关视觉）。
3. **扩展 `packages/sim/src/systems/economy.ts`**：
   - **修理执行（`e.action === 'repairing'`）**：贴边到达受损目标后每 tick 恢复生命值（约 `1.5×` 建造效率），按修复血量比例象征性扣除木/石（1 份木修 ~25 HP，木不足则停止）；满血后自动归 `idle`。
   - **农田自动续耕**：当农田耗竭触发 `onResourceDepleted` 前，若 `owner.autoReseedFarms === true` 且 `owner.resources.wood >= farmWoodCost`，直接扣木并重置 `node.resourceRemaining = farmDef.resourceNode.initialAmount`（不删农田、不中断农夫，丝滑续耕！）。
4. **随机地图放置中立古商驿（`packages/sim/src/mapgen/resources.ts`）**：
   - 在公平地图的对称两翼靠近中立边缘安全空地放置 **2 座 Gaia `neutral_market`**（确保不遮挡出生点/主矿区、所有 `rms.test.ts` 100 种子连通性与公平性认证继续 100% 通过！）。

## 3. Non-Goals（严格禁止过度工程）

- **不改** AI 控制器去主动玩贸易车/敲警钟（保证现有 `ai.test.ts` 稳定快速）。
- **不改** `packages/client/**` 或 `engine.ts`（Codex 1 已在 `engine.ts` 接入你的两个函数）。
- `trade-civic.test.ts` 只写 **5 个秒级单测**（`< 1s`）：动态市场买卖波动、贸易车往返中立商驿产金、村民修理受损建筑耗木回血、城镇警钟避难+解除复工、农田自动续耕 + 城门锁定切换。

## 4. 最小验收命令（跑通即交付）

```bash
pnpm vitest run packages/sim/tests/trade-civic.test.ts packages/sim/tests/rms.test.ts packages/sim/tests/sim.test.ts
pnpm data:lint --strict
pnpm verify:fast
```
