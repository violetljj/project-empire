# TASK-007：攻城战、防卫火力、僧侣圣物与数据驱动禁限体系

- **指派方向**：Codex（核心仿真算法 — 线程 `01a217e0-0d74-7543-925c-6d2e389b1f05`）
- **文件写权限边界**：
  - 允许修改：`packages/sim/src/engine.ts`、`packages/sim/src/systems/combat.ts`、`packages/sim/src/systems/relic-monk.ts`（新建）、`packages/sim/src/types.ts`、`packages/sim/tests/siege-monk.test.ts`（新建）。
  - 严禁修改：`packages/sim/src/ai/**`、`packages/contracts/**`、`packages/data/**`、`packages/client/**`、`packages/assets-gen/**`、`tools/sim-arena/**`。

## 1. 核心功能需求（100% 遵守确定性红线 & 零硬编码文明分支）

### A. `SimEngine` 严格执行文明/前置/专属规则（纯数据驱动）
在 [engine.ts](file:///e:/rtx/packages/sim/src/engine.ts) 中加固命令校验，严禁 `if (civId === ...)`：
1. `build` 命令：拒绝 `civ.disabledEntityIds.includes(cmd.buildingDefId)` 的建造请求（派发 `command_rejected` 或静默拒绝并保留资源）。
2. `train` 命令：
   - 若目标建筑 `building.defId === 'castle'`，自动将 `civ.uniqueUnitId` 加入其可训练列表（同时仍支持 `bDef.production.trainableIds`）。
   - 拒绝 `civ.disabledEntityIds.includes(cmd.unitDefId)`。
3. `research` 命令：
   - 若目标建筑 `building.defId === 'castle'`，允许研发 `civ.uniqueTechIds` 中的科技。
   - 拒绝 `civ.disabledTechIds.includes(cmd.techId)`。
   - 强制校验 `tech.requiresTechIds` 已全部研发完成。

### B. 攻城武器最小射程、溅射衰减与建筑自卫反击（[combat.ts](file:///e:/rtx/packages/sim/src/systems/combat.ts)）
1. **最小射程约束 (`weapon.minRangeMilli`)**：
   - 如投石车（`mangonel`，`minRangeMilli: 2000`）或配重投石机（`trebuchet`，`minRangeMilli: 4000`），当与指定目标距离 `< weapon.minRangeMilli` 时不可直接开火（若是强制目标应停止攻击或重新拉距；自动索敌 `findNearestEnemy` 跳过最小射程内的敌人）。
2. **溅射伤害确定性计算**：
   - 保持 `applyProjectileImpact` 的定点整数确定性：遍历实体的顺序必须按 `id` 升序排列（不得依赖不确定遍历序）；对中心距离超过半径一半的目标施加 `60%` 整数衰减（`Math.max(1, Math.trunc((dmg * 60) / 100))`），中心命中维持 `100%`。
3. **防御建筑主动火力 & 驻军箭矢加成**：
   - `town_center`、`watch_tower`、`castle` 已拥有 `combat.weapons`（建筑本身无 `locomotion`，目前已在 `stepCombatSystem` 遍历中）：确保防御建筑在空闲待命时自动锁敌并按 `reloadTicks` 齐射（且 `attacker.garrisonedIds.length` 加成抛射物 `burstCount` 正常工作，同时确保不向友军或隐匿单位无效开火）。

### C. 僧侣治疗与圣物采集系统（新建 `packages/sim/src/systems/relic-monk.ts`）
请对照 [entities.ts](file:///e:/rtx/packages/data/src/packs/base/entities.ts) 中的 `monk`、`relic`、`monastery` 定义：
1. **状态字段扩展**（[types.ts](file:///e:/rtx/packages/sim/src/types.ts)）：
   - `SimEntity` 新增确定性可选字段：`carryingRelicId?: EntityId`（僧侣携带中的圣物标志/原实体 ID）与 `relicCount?: number`（修道院内供奉圣物数，或复用整型计数）。
2. **自动治疗与指令治疗**：
   - `monk` 单位拥有 `tags: ['monk', 'healer']` 与 `combat: undefined`。
   - 当己方闲置（或 `moving` 停止后 `idle`）僧侣周围 `4000` 毫瓦片范围内存在己方受伤生物单位（`hp < maxHp`，排除 `building`、`siege`、`dead`）时，每 `10` ticks 确定性回复 `+3 HP`（不超过 `maxHp`），并面向治疗目标。
3. **圣物拾取、修道院供奉与被动产金**：
   - 当玩家下达 `gather` 指令让 `monk` 对准 Gaia `relic` 时：僧侣走近后拾起圣物（移除或隐藏地面圣物实体，记录 `monk.carryingRelicId`，触发返回最近已完工己方 `monastery`）。
   - 僧侣抵达 `monastery` 后将圣物放入供奉（`monastery.relicCount = (monastery.relicCount ?? 0) + 1`）。
   - 每 `40` ticks（每 2 秒），每个已完工 `monastery` 按其 `relicCount` 为所属玩家增加 `+1 * relicCount` 黄金（相当于 `+30 黄金/分钟/圣物`）。
   - 若供奉有圣物的 `monastery` 或携带圣物的 `monk` 阵亡，将对应数量的 `relic` 重新掉落生成在原地周围可行走瓦片上，供双方再次争夺！

## 2. 验收标准
1. 新增全面单元测试 [packages/sim/tests/siege-monk.test.ts](file:///e:/rtx/packages/sim/tests/siege-monk.test.ts)：
   - 验证禁用实体/科技被 `SimEngine` 拒绝、前置科技校验生效、城堡可训专属精锐与研发独特科技。
   - 验证 `mangonel` 最小射程与溅射衰减、`watch_tower` 驻军额外箭矢、同种子重放哈希 100% 一致。
   - 验证 `monk` 治疗伤兵、拾取 `relic` 放入 `monastery` 持续产金、修道院被摧毁后圣物重新掉落。
2. 全部校验 100% 通过：
```powershell
pnpm --filter @empire/sim typecheck; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm --filter @empire/sim test; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm sim:arena --matches 2 --ticks 600
```
