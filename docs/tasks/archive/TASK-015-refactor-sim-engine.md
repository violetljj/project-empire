# TASK-015：反屎山重构 — `packages/sim/src/engine.ts` 职责拆解（1,213 行 → 各模块 ≤ 450 行）

- **指派方向**：Codex 1（核心仿真工程师 — 线程 `01a217e0-0d74-7543-925c-6d2e389b1f05`）
- **文件写权限边界（严格零冲突）**：
  - 允许修改：`packages/sim/src/engine.ts`、`packages/sim/src/engine/**`（新建子模块）。
  - 严禁修改：`packages/data/**`、`packages/contracts/**`、`packages/client/**`、`packages/assets-gen/**`、`tools/**`、`packages/sim/src/ai/**`、`packages/sim/src/systems/**`、`packages/sim/src/scenarios/**`。

## 1. 目标与原则
遵守 [AGENTS.md](../../../AGENTS.md) 第 6 节单文件复杂度红线，将当前 `1,213` 行的 `packages/sim/src/engine.ts` 干净拆解为职责单一、每个文件 **`≤ 450` 行** 的模块化结构，同时保持：
1. **对外公开 API 100% 不变**（`SimEngine` 类签名、导出方法、字段、构造函数不变）；
2. **确定性与行为 100% 字节级一致**（所有现有单测、`sim:arena`、`replay:doctor --self-test` 全部绿灯，不破坏任何既有检查点与哈希）。

## 2. 建议模块划分（放于 `packages/sim/src/engine/`）
1. `packages/sim/src/engine/command-dispatcher.ts`：集中处理 `executeCommand` 全部指令分发（移动/攻击/采集/建造/训练/科技/升时代/驻军/编队/市集交易与 `debug_*` 指令）。
2. `packages/sim/src/engine/snapshot-builder.ts`：集中处理 `computeStateHash`、`getPlayerView`、`getRenderSnapshot`、`exportReplay`。
3. `packages/sim/src/engine/entity-lifecycle.ts`（按需）：集中处理实体生成 `spawnEntityAtTile`、死亡清理 `killEntity`、人口与属性重算 `rebuildResolvedDefs` / `recomputePopulations`。
4. `packages/sim/src/engine.ts`：精简为清晰的仿真核总编排器（`≤ 450` 行）。

## 3. 验收标准
1. 拆分后 `packages/sim/src/engine.ts` 及 `packages/sim/src/engine/*.ts` **每个文件均 `≤ 450` 行**。
2. 跑通全部校验 0 报错：
```powershell
pnpm verify:fast; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm vitest run packages/sim/tests/sim.test.ts packages/sim/tests/siege-monk.test.ts packages/sim/tests/sandbox.test.ts; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm replay:doctor --self-test
```
