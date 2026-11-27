# TASK-110: M11-W2 模拟核 — Shift 队列指令 · 批量训练 · 分资源采集统计 · 遇袭雷达事件

- **负责人**：Codex 1（`packages/sim` 模拟核）
- **前置契约（已落地并编译通过）**：
  - `packages/contracts/src/commands.ts`: `BaseCommandSchema.queued?: boolean`、`train.count: 1..15`
  - `packages/contracts/src/snapshot.ts`: `EntityRenderState.queuedWaypoints?: Vec2i[]`、`PlayerHudState.gatherersByResource?: ResourceBundle`、`SimEvent` 新增 `under_attack`
  - `packages/data/src/packs/base/entities/nature.ts`: 新增 `bamboo_grove`（翠竹林）与 `sakura_tree`（绯樱树）
- **严格文件写入边界（零重叠）**：
  - 仅允许修改/新增：
    - `packages/sim/src/types.ts`
    - `packages/sim/src/engine/order-queue.ts`（新建，单文件 `≤ 260` 行，职责单一）
    - `packages/sim/src/engine/{command-dispatcher.ts,engine-state.ts,movement-phase.ts,production-phase.ts,snapshot-builder.ts,unit-orders.ts}`
    - `packages/sim/src/systems/{economy.ts,combat.ts}`
    - `packages/sim/tests/rts-controls-and-queue.test.ts`（新建）
  - **严禁触碰**：`packages/sim/src/mapgen/**`、`packages/sim/src/ai/**`、`packages/data/**`、`packages/contracts/**`、`packages/client/**`、`packages/assets-gen/**`。

---

## 核心交付要求

### 1. 确定性 Shift 指令队列（`cmd.queued === true`）
1. 在 `packages/sim/src/types.ts` 扩展 `SimEntity.commandQueue` 联合类型，覆盖全部核心指令：
   - `{ kind: 'move'; x: number; y: number; formation?: FormationType }`
   - `{ kind: 'attack_move'; x: number; y: number; formation?: FormationType }`
   - `{ kind: 'gather'; targetId: EntityId }`
   - `{ kind: 'build'; targetId: EntityId }`
   - `{ kind: 'attack'; targetId: EntityId }`
   - `{ kind: 'repair'; targetId: EntityId }`
   - 每单位队列上限 `16` 条（超限确定性忽略）。
2. 在新建的 `packages/sim/src/engine/order-queue.ts` 中集中实现入队判断、队列推进与目标坐标解析：
   - 非队列指令（`!cmd.queued`）：维持现有行为并清空 `unit.commandQueue = []`（保留现有中立/野兽单目标攻击兼容）。
   - `cmd.queued === true`：
     - `move` / `attack_move` / `gather` / `attack_target` / `repair`：若单位当前处于忙碌态（`action !== 'idle'` 或存在未走完航点/有效目标/待执行队列），则追加进 `unit.commandQueue`；若当前闲置则立即执行。
     - `build`：**永远立即落基建并扣费**（支持 `Shift` 连续放多座房屋/农田）；对每个派出的建造者，若当前处于忙碌态则向其 `commandQueue` 追加 `{ kind: 'build', targetId: site.id }`，不打断当前建造/采集；若当前闲置则立即前往施工。
3. **自动推进队列（`advanceCommandQueue`）**：
   - 移动/A-Move 到达终点准备转 `idle` 时（`movement-phase.ts`），立即弹出并执行下一条有效队列指令。
   - 建筑完工或损毁时（`entity-lifecycle.ts` / `economy.ts`），所有正在建造该地基的村民优先弹出下一条队列指令（如顺次修建第二座房屋、或建完磨坊立刻去采果/伐木）。
   - 采集的资源节点耗尽时（`economy.ts`），若单位拥有显式 `commandQueue.length > 0`，**优先执行玩家排队的下一条指令**，而非自动找旁边同资源。
   - 攻击目标阵亡或修理建筑满血时，立即弹出下一条队列指令；队列中失效/已死亡的目标自动跳过直至找到有效指令或队列清空。
4. **快照导出 `queuedWaypoints`**：
   - 在 `snapshot-builder.ts` 中，**仅对 `entity.ownerId === viewerPlayerId` 的己方单位**（严守战争迷雾，不泄露敌方队列），将 `commandQueue` 前 12 条解析为世界毫瓦片坐标写入 `queuedWaypoints`（目标实体解析为其当前 `{ x, y }`）。

### 2. 分资源实时采集人数（`PlayerHudState.gatherersByResource`）
- 在 `snapshot-builder.ts` 为每位玩家统计 `{ food, wood, gold, stone }` 四个资源的实时作业人数（含陆地村民与渔船）：
  - 处于 `gathering` 且目标资源有效 → 计入对应 `resourceType`；
  - 处于 `returning` 且 `carryType` 有效 → 计入 `carryType`；
  - 处于走向有效 `gatherTargetId` 的移动状态 → 计入目标 `resourceType`；
  - 不统计建造者、闲置村民或已阵亡/驻防单位。

### 3. 遇袭雷达事件（`SimEvent` `'under_attack'`）
- 在 `combat.ts` 中，当玩家归属实体（`ownerId >= 0`）受到 `> 0` 点战斗伤害时，发出 `{ type: 'under_attack', tick, playerId: target.ownerId, entityId: target.id, x: target.x, y: target.y }`。
- 在 `EngineState` 中做确定性区域节流：按 `(playerId, Math.floor(x / 12000), Math.floor(y / 12000))` 键记录上次告警 Tick，同一区域 `100` ticks（5 秒）内最多触发一次，避免团战刷屏且 100% 确定性。

### 4. `train` 批量训练（`count: 1..15`）部分成交友好
- 检查 `command-dispatcher.ts` 中 `train` 指令处理：当玩家 `Shift+点击` 发送 `count: 5` 时，在资源与队列上限允许的范围内按最大可负担数量依次入队（例如只够造 3 个就入队 3 个，而非全部拒绝），全部无法负担时才推送 `command_rejected`。

---

## 验收标准与必跑命令
1. 新增 `packages/sim/tests/rts-controls-and-queue.test.ts`，覆盖：
   - 单位 `Shift` 多点行军队列顺序到达 + `queuedWaypoints` 快照仅对己方可见；
   - 村民 `Shift` 连续建造 2 座房屋后再排队采集资源，自动顺次完成不闲置；
   - 资源耗尽后优先执行显式排队指令而非盲目就近重采；
   - `gatherersByResource` 实时准确统计食/木/金/石人数（含渔船捕鱼）；
   - `under_attack` 遇袭事件触发与 100-tick 区域节流确定性；
   - `train count: 5` 批量与部分资源入队 + 重放 `stateHash` 100% 一致。
2. 必须通过：
   ```bash
   pnpm typecheck
   npx vitest run packages/sim/tests/rts-controls-and-queue.test.ts packages/sim/tests/sim.test.ts packages/sim/tests/living-gather.test.ts packages/sim/tests/naval-warfare.test.ts
   pnpm sim:arena --matches 2 --ticks 600
   ```
3. 严守 `AGENTS.md` 红线：零 `Math.random()` / `Date.now()`、零硬编码 `civId`/`defId`、修改文件均 `< 800` 行。
