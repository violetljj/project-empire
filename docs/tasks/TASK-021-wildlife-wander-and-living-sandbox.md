# TASK-021: 野生动物温和漫游与活体沙盒即视场景（M3.8）

- **负责线程**：Codex 3（轻量模拟子系统 & 沙盒配置）
- **前置契约**：`SimEntity.resourceFelled` 已由 Antigravity 加入 `packages/sim/src/types.ts`。
- **严格文件边界（零重叠）**：
  - 允许新增：`packages/sim/src/systems/wildlife.ts`, `packages/sim/tests/wildlife.test.ts`
  - 允许修改：`packages/sim/src/engine.ts`（仅引入并调用 `stepWildlifeSystem`）、`packages/sim/src/scenarios/sandbox-scenarios.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/src/systems/{economy,movement}.ts`, `packages/sim/src/engine/snapshot-builder.ts`, `packages/client/**`

---

## 1. 核心目标

让地图上的绵羊与梅花鹿在未被采集时拥有温和自然的“吃草漫步”生命感（被村民开始采集/放倒后立即静止倒地），并微调 `eco_stress` 沙盒场景布局，让浏览器打开 `?scenario=eco_stress&dev=1` 1 秒内就能同屏检阅砍树、采矿、采浆果、猎鹿、牧羊、种田、造房全套 M3.8 活体交互！

## 2. 具体实现要求

1. **轻量确定性野生动物系统（`packages/sim/src/systems/wildlife.ts`，目标 `≤ 130` 行）**：
   - 仅作用于：`ownerId === GAIA_PLAYER_ID`、标签包含 `'herdable'` 或 `'huntable'`、`action !== 'dead'`、`!resourceFelled` 且 `(resourceRemaining ?? 0) > 0` 的实体。
   - **完全确定性，不扰动现有 `engine.rng` 序列**：用纯整型哈希（如 `mix(seed, entity.id, tick)`）决定游荡时机与方向。
   - **被采集时立刻停止**：检测是否有存活单位的 `gatherTargetId === animal.id`（或 `animal.resourceFelled === true`）；若有，立即清空 `animal.waypoints = []`，不再乱跑导致村民追不到！
   - **温和吃草漫步**：
     - 记住动物出生点（通过 `Map<EntityId, Vec2i>` 或轻量模块状态存放在 `SimEngine` / 系统实例里；为了无全局状态污染，写成小巧的 `WildlifeSystem` 类挂在 `SimEngine` 上或从 `map.placements` 偏移限制），只在出生点半径 `2.2` 格范围内漫游。
     - 每隔 `80–140` 帧（4–7 秒，错开个体相位）挑选 1 个可通行点（`nav.isWalkable` 校验）缓慢走 `0.8–1.6` 格；单帧步长约 `22` 毫瓦片（约 `0.44` 格/秒，悠闲吃草节奏），同步更新 `x, y, z, facingMilliDeg`。
     - 严禁走入水体或不可通行建筑/树木格。
2. **接入 `packages/sim/src/engine.ts`**：
   - 仅增加 1 个 `WildlifeSystem` 字段与 `step()` 中的 1 行调用（在 `stepEconomySystem` 之后、`this.state.motion.step` 之前），保持 `engine.ts` 精简（`≤ 280` 行）。
3. **升级 `eco_stress` 与 `siege_battle` 沙盒展示（`packages/sim/src/scenarios/sandbox-scenarios.ts`）**：
   - 确保 `eco_stress` 里：
     - 8 种作业（松树伐木、橡树伐木或浆果、金矿、石矿、猎鹿、牧羊、种田、建房）位置紧凑集中于城镇中心 `16..31` 视野内，方便一屏看清全部贴身互动、职业外观、树倒、矿缩、动物侧卧、脚手架建造！
     - 额外放 2 只未指派采集的自由漫步绵羊/梅花鹿在草地上（如 `(24, 18)` 与 `(18, 29)`），一进场景就能看到动物悠闲吃草走动。
   - 保持 `packages/sim/tests/sandbox.test.ts` 全部通过（保留原有场景 ID 与重放一致性）。

## 3. Non-Goals（严格禁止过度工程）

- **不做**狼追咬村民、牧羊归属权切换、鹿群逃逸恐慌群体行为等复杂新玩法（留给后续里程碑）。
- **不改** AI 控制器、经济采集距离、或 `snapshot-builder.ts`。
- `wildlife.test.ts` 只需 **3 个秒级单测**（`< 0.5s`）：未被采集的羊/鹿会确定性慢步且不出活动半径；重放两遍最终 `stateHash` 100% 一致；一旦 `resourceFelled = true` 或被村民指定采集立刻原地静止。

## 4. 最小验收命令（跑通即交付）

```bash
pnpm vitest run packages/sim/tests/wildlife.test.ts packages/sim/tests/sandbox.test.ts packages/sim/tests/sim.test.ts
pnpm sim:arena --matches 2 --ticks 600
pnpm verify:fast
```
