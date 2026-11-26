# TASK-019: 村民贴身交互距离、职业角色与资源倒地状态（M3.8）

- **负责线程**：Codex 1（确定性模拟核）
- **前置契约**：已由 Antigravity 落入 `@empire/contracts`（`VillagerRole`、`EntityRenderState.{resourceInitial, resourceFelled, villagerRole, interactTargetId}`）及 `packages/sim/src/types.ts`（`SimEntity.{villagerRole, resourceFelled}`）。
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/sim/src/systems/economy.ts`, `packages/sim/src/systems/movement.ts`, `packages/sim/src/engine/snapshot-builder.ts`
  - 允许新增：`packages/sim/tests/living-gather.test.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/src/engine.ts`, `packages/sim/src/scenarios/**`, `packages/client/**`

---

## 1. 核心目标

彻底消灭“村民隔着 1.7 格冲空气砍树/挖矿/割羊/隔空种田”的违和感，同时把村民职业身份、资源初始容量、资源已伐倒/倒地标志、当前交互目标 ID 确定性地输出到 `RenderSnapshot`。

## 2. 具体实现要求

1. **统一“贴边距离”交互判定（消除 `economy.ts` 与 `movement.ts` 重复硬编码）**：
   - 在 `packages/sim/src/systems/economy.ts` 导出确定性辅助函数，供 `economy.ts` 与 `movement.ts` 共用：
     - `isWithinInteractReach(actor: SimEntity, actorDef: EntityDef, target: SimEntity, targetDef: EntityDef): boolean`
     - `computeApproachGoal(actor: SimEntity, actorDef: EntityDef, target: SimEntity, targetDef: EntityDef, nav: NavGrid, team?: number): Vec2i | undefined`（或扩展 `movement.ts` 的 `approach()`）
   - 分类贴身规则（1 格 = `1000` 毫瓦片，村民半径约 `240–260`）：
     - **可通行农田（`targetDef.resourceNode?.isFarm`）**：允许村民走入 3×3 农田内部的工作点（基于 `actor.id` 确定性选偏离中心 `±450` 毫瓦片内的田埂点），互动距离为村民中心位于农田范围内（距中心 `≤ 1100` 毫瓦片）。
     - **圆形非阻挡资源（绵羊 `sheep` / 鹿 `deer` / 圣物）**：贴近至 `targetRadius + actorRadius + 240`（约 `0.78` 格中心距，视觉几乎贴身），不再使用 `radius + 1350`。
     - **阻挡型 1×1 资源（松树/橡树/棕榈/金矿/石矿/浆果）与建筑（建造/卸货）**：
       - 使用**外包围盒外缘距离（box-edge distance）**：`dx = max(0, |ax - tx| - halfX)`、`dy = max(0, |ay - ty| - halfY)`，满足 `dx² + dy² <= (actorRadius + edgeMargin)²`（资源取 `edgeMargin = 380`，建筑取 `edgeMargin = 420`）。
       - **停靠点贴边（Edge-Hugging）**：`movement.ts` 规划靠近不可通行目标的终点时，不再停在相邻瓦片的几何中心，而是在合法可站立空间内把终点向目标外缘再推进至贴边点（`edge + actorRadius + 70`），并用 `clearSweep` 确认不嵌墙；若目标四周只有对角格可通，也向内角贴边靠近，确保不死锁！
       - **多村民环绕分槽**：若多个村民同采一棵树/一座矿/建同一座房，按 `(actor.id % 8)` 在合法贴边候选点上优先分散选择，避免全部叠在同一个点。
2. **资源倒地标记（`resourceFelled`）**：
   - 在 `economy.ts` 中，只要村民到达互动距离开始采集 `tree`（`tags.includes('tree')`）或动物（`tags.includes('herdable') || tags.includes('huntable')`），立即置 `node.resourceFelled = true`（仅设为 `true`，不影响原资源量和障碍清除逻辑）。
3. **村民职业角色（`villagerRole`）**：
   - 在 `economy.ts` 中根据采集目标标签/建筑动作确定性更新 `e.villagerRole`（零硬编码 `defId`，全看 `tags` 与 `resourceType`）：
     - `building` → `'builder'`
     - `gathering`：`isFarm` → `'farmer'`；`tags.includes('tree')` → `'lumberjack'`；`tags.includes('herdable')` → `'shepherd'`；`tags.includes('huntable')` → `'hunter'`；`tags.includes('berries')` → `'forager'`；`resourceType === 'gold'` → `'gold_miner'`；`resourceType === 'stone'` → `'stone_miner'`
     - `returning`：保留当前 `villagerRole`（伐木工背木回城时依然是伐木工！若未设置则按 `carryType` 兜底映射）。
     - `idle` 且 `carryAmount === 0`：保持上次职业或归 `'idle'`（推荐：`idle` 且无携物归 `'idle'`，行动开始即切换，清晰明了）。
4. **快照与哈希输出（`snapshot-builder.ts`）**：
   - `EntityRenderState` 填充：
     - `villagerRole`: 仅当 `def.tags.includes('villager')` 时输出 `e.villagerRole ?? 'idle'`
     - `resourceInitial`: 仅当 `def.resourceNode?.initialAmount` 存在时输出
     - `resourceFelled`: 仅当 `e.resourceFelled` 为真时输出 `true`
     - `interactTargetId`: 正在 `gathering` → `e.gatherTargetId`；`building` / `attacking` → `e.targetEntityId`；`returning` → `e.dropOffTargetId`
   - 在 `computeStateHash` 中哈希 `e.resourceFelled ? 1 : 0`（保持 100% 确定性重放一致）。

## 3. Non-Goals（严格禁止过度工程）

- **不改** HPA* / FlowField / ORCA 底层算法文件（`packages/sim/src/nav/**` 只读不改）。
- **不改** 现有 AI 逻辑、战斗系统或单位移动速度。
- **严禁**写耗时超过 2 秒的巨型压测或模拟上千 Tick 的冗余测试；`living-gather.test.ts` 只需 **4–5 个精准单测**（砍树贴身距离 `< 1.05` 格 + `resourceFelled` 触发、采羊贴身距离 `< 0.9` 格 + `resourceFelled` 触发、种田走入农田内部、对角被围树木仍可采集不死锁、职业角色随采集/回城正确切换）。

## 4. 最小验收命令（跑通即交付）

```bash
pnpm vitest run packages/sim/tests/living-gather.test.ts packages/sim/tests/sim.test.ts packages/sim/tests/sandbox.test.ts
pnpm verify:fast
```
