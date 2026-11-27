# TASK-123: 修复主控 F6 宗师托管变弱 + 3v3 队友救援 + 商路间距 + AI 二轮提速

- **优先级**: P0（直接解决玩家实机痛点：“主控 F6 托管宗师明显更弱”、“3v3 队友不救人被 2v1 锤爆” + AI 决策再降一半耗时）
- **指派**: Codex 5 (`packages/sim/src/ai/**`)

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/sim/src/ai/**`
- `packages/sim/tests/ai-endgame-and-treasury.test.ts`

> **严禁触碰**：`packages/sim/src/engine.ts`、`packages/sim/src/engine/**`、`packages/sim/src/systems/**`、`packages/sim/src/nav/**`、`packages/client/**`、`tools/**`。
> **宪法红线**：严禁硬编码任何 `civId` / `defId`，100% 确定性，严格战争迷雾诚实（仅读 `PlayerView`）。

---

## 必做清单

### 1. 根治“主控 F6 宗师托管比原生 AI 弱 1,500–3,500 分”的三大硬伤
实测发现，哪怕真人仅在开局 **0.05 秒（`tick=1`）** 按下 `F6`，15 分钟积分就比原生 `tick=0` 宗师 AI 掉 **-1,464 分**；开局 2 秒按 F6 掉 **-1,780 分**；30 秒按 F6 掉 **-3,575 分**！
- **修复 ①（`hierarchical-ai.ts:178`）**：
  - 现状：`startCrew(frame)` 写死了 `view.tick === 0`！真人绝不可能在第 0 帧按下 F6，导致 F6 托管永远错过最优开局编组采掘！
  - 修复：允许在 `seat` 首次决策（或 `view.age === 'dark' && frame.workers.length <= 4 && frame.workers.every(w => w.action === 'idle')` 且未遭遇危机/威胁）时调用 `seat.economy.startCrew(frame)`！注意确保现有开局测试零回归。
- **修复 ②（`resource-memory.ts`）**：
  - 现状：玩家中局按 `F6` 接管时，新建的 `ResourceMemory` 初始 `deposits = []`，而 `observe()` 跳过所有不在当前视野圆内的 `view.visibleResources`，导致托管 AI 对玩家已经探出来的金矿/石矿/果丛/林地**完全失明**！
  - 修复：在 `ResourceMemory` 首次观测且 `view.tick > 0`（中途 F6 接管！）时，对于 `view.visibleResources` 中所有已探索的静态资源节点（`ownerId === GAIA_PLAYER_ID && d?.resourceNode && !d.locomotion && !d.wildlifeBehavior && !d.tags.includes('herdable') && !d.tags.includes('huntable') && (e.resourceRemaining ?? 0) > 0`），直接纳入初始 `deposits` 记忆（100% 战争迷雾诚实，因为 `PlayerView` 本身只暴露该玩家已探索的地形资源！）。
  - 注意：`view.tick === 0` 正常开局或后续 tick 保持严格现有可见性刷新语义（一旦视野重访发现枯竭立即清除），确保现有 `ResourceMemory` 单测 100% 全绿！
- **修复 ③（`economy-manager.ts:340-361`）**：
  - 现状：中途 F6 接管时，玩家已派去采集但正在路上的村民会被放进 `this.unidentified` 冻结 **160 tick（8 秒）** 才接管。
  - 修复：将 `unidentified` 观察等待窗口从 `160` 缩短至 `40` tick（2 秒），且若村民已 `idle` 立即接管，大幅降低交接空窗。

### 2. 修复 3v3 / 团战队友不救援（`multiplayer-targeting.ts`）
- **实测根因**：`multiplayer-targeting.ts:102` 规定“救援正在挨打的盟友（`priority = 2`）”只在 **`distance <= 36000`（36 格）** 内生效。在 96×96 / 128×128 的 3v3 地图上，队友距离经常达到 45–65 格，导致邻居 2v1 强推 1 号位时，我方两位队友全程袖手旁观！
- **修复方案**：
  - 将救援响应距离改为随地图尺度自适应（例如 `const rescueRange = Math.max(48_000, Math.trunc(view.mapWidth * 700));`），让团战队友在盟友基地遭大军围攻时能切实出兵协防！

### 3. 修复国内商路贴脸造市场 + 商路最小 8 格间距（`civ-districts.ts` + `trade-governance.ts`）
- **实测根因**：`civ-districts.ts:117` 把配对 `market` 的锚点设成 `anchor: hub`（紧贴 `caravanserai_palace`），导致商队贴脸往返触发 127k 刷金漏洞（内核已由 TASK-122 强制禁止 `< 8` 格商路）。
- **修复方案**：
  - `civ-districts.ts:114-118`：规划配对 `market` 时，计算一个距离 `hub` 至少 **14 格** 的对侧锚点（沿 `hub → home` 方向外推并钳位在地图安全范围内，而非 `anchor: hub`），让国内商路成为合法且高收益的长途商道；
  - `trade-governance.ts:40-42`：挑选商路终点时要求 `squared(home, remote) >= 8000 ** 2`，绝不给商队下发小于 8 格的非法路线。

### 4. AI 二轮热路径提速（V8 实测 `ResourceMemory.observe` 仍占 **4.8%**、`inspectSources` 占 **3.8%**）
- **`ResourceMemory.observe`（`resource-memory.ts`）**：
  - 对于 `e.ownerId === GAIA_PLAYER_ID` 且 `!sight.sees(e)`（90% 已探索但当前在迷雾里的树木！），直接 $O(1)$ 跳过（无需调用 `defs.get(e.defId)` 或 `ownIds.has(e.id)`，因为非资源遗物只会在 `VISIBLE` 时进入 `PlayerView.visibleResources`）；
  - 合并更新 `deposits` 时，**优先做引用相等快路径 `if (previous === e)`**，且对于已冻结（`Object.isFrozen(e)`）的静态资源视图直接复用 `e` 而不再 `{ ...e }` 浅拷贝，彻底省去每 10 tick 3,500 次 14 字段对比与对象分配！
  - 消除合并循环内第二次重复调用 `defs.get(e.defId)`。
- **`inspectSources` & `HarvestRoutes`（`harvest-sites.ts` + `harvest-routes.ts`）**：
  - 在 `HarvestRoutes` 内缓存静态树木阻挡格（或快速识别树类 `defId` 集合），避免每 10 tick 对 3,500 棵完全未变的树重复调用 `defs.get` + `routes.block`；
  - 在 `inspect()` 中先检查最廉价条件，快速跳过不在工作区内的远方静态树木。

---

## 验收命令
- 在 `packages/sim/tests/ai-endgame-and-treasury.test.ts` 增补回归单测：
  1. `tick = 40` 启动的 F6 宗师 AI 会立即执行 `startCrew` 编组开局，且中局接管时能识别已探索迷雾中的金矿/资源点；
  2. 3v3 地图上距离 50 格的盟友遭围攻时，队友能触发协防优先级；
  3. 国内贸易枢纽配对市场选址距离 `>= 8` 格。
- 完成后运行：
  ```powershell
  pnpm typecheck
  pnpm --filter @empire/sim build
  pnpm vitest run packages/sim/tests/ai-endgame-and-treasury.test.ts packages/sim/tests/ai.test.ts packages/sim/tests/ai-economy.test.ts packages/sim/tests/m9-lively-ai.test.ts packages/sim/tests/civ-ai-personalities.test.ts
  ```
