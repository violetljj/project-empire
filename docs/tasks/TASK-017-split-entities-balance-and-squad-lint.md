# TASK-017：拆解 `entities.ts` (1,804 行) + 用 `balance:lab` 修复基础克制三角 + `squad:status` 反屎山告警

- **指派方向**：Codex 3（数据治理、数值平衡与工具工程师 — 线程 `01a21814-10d9-7ca3-9106-00db19fa29c4`）
- **文件写权限边界（严格零冲突）**：
  - 允许修改：`packages/data/src/packs/base/entities.ts`、`packages/data/src/packs/base/entities/**`（新建）、`tools/squad-status/**`。
  - 严禁修改：`packages/sim/**`、`packages/client/**`、`packages/assets-gen/**`、`packages/contracts/**`、`tools/balance-lab/**`、`tools/data-lint/**`。

## 1. 任务 A：拆解 1,804 行 `entities.ts`（严守单文件 ≤ 450 行）
将 `packages/data/src/packs/base/entities.ts` 按领域拆分为清晰目录结构：
- `packages/data/src/packs/base/entities/buildings.ts`（若仍偏长可按 `eco-buildings.ts` + `mil-buildings.ts` 拆至每文件 `≤ 450` 行）
- `packages/data/src/packs/base/entities/units.ts`（常规步兵/弓手/骑兵/攻城/僧侣）
- `packages/data/src/packs/base/entities/unique-units.ts`（8 大文明城堡专属精锐）
- `packages/data/src/packs/base/entities/nature.ts`（森林、矿脉、浆果、羊、鹿、圣物等 Gaia 实体）
- `packages/data/src/packs/base/entities.ts`：精简为薄汇总入口，保持原样导出 `BASE_ENTITIES`（所有现有导入方零改动）。

## 2. 任务 B：用 `balance:lab` 修复首个基础兵种克制失衡
刚才首跑 `pnpm balance:lab --mode matchups --budget 600 --units militia,spearman,archer,knight` 暴露出明显失衡：
- `spearman`（长枪兵，总造价 60）对所有对手 **100% 胜率 (6/6)**，连打民兵都能剩 84% 血；
- `archer`（弓箭手，总造价 70）对所有对手 **0% 胜率 (0/6)**！

请在拆解后的 `units.ts` 中科学微调基础兵种数值（造价/生命/近远护甲/近远攻/射程/攻速/护甲克制加成），目标实现经典 RTS 健康克制循环：
- **长枪兵 (`spearman`)**：低基础近攻/较低生命，但保留高额 `cavalry` 额外伤害 → **稳克骑士 (`knight`) / 轻骑 (`scout_cavalry`)**，但**被民兵 (`militia`) 和弓箭手 (`archer`) 明确克制**；
- **弓箭手 (`archer`)**：提升射速或远程火力与有效射程 → **有效压制长枪兵与民兵**，但**被标枪散兵 (`skirmisher`) 与重装骑士 (`knight`) 克制**；
- **民兵 (`militia`)**：稳赢长枪兵与散兵，打不过重装骑士和远程弓手群；
- **骑士 (`knight`)**：稳吃民兵、弓手、散兵，被等造价长枪兵有效克制；
- 运行 `pnpm balance:lab --mode matchups --budget 600 --units militia,spearman,archer,knight` 时 **0 项极端失衡告警**（所有兵种胜率落在 `25%–75%` 健康区间），且再跑一次 6 兵种（含 `skirmisher,scout_cavalry`）验证克制关系符合直觉！
- 注意确保不破坏 `packages/sim/tests/sim.test.ts`、`siege-monk.test.ts`、`ai.test.ts` 中任何现有测试断言。

## 3. 任务 C：升级 `tools/squad-status` 反屎山自动体检
在 `tools/squad-status/src/status.ts` 中新增 **代码规模与洁净度巡检**：
1. 扫描 `packages/` 与 `tools/` 下源码文件（`.ts/.tsx/.py/.css/.mjs`，排除 `dist/node_modules/__pycache__`），列出所有超过 **`800` 行** 的文件（打印行数与路径告警；若全仓为 0 个则显示 `大文件告警: 0`）；
2. 扫描是否存在疑似未清理的临时测试/压测目录（如 `.task*-benchmark`、`cli-check-*`、`emit-smoke-*`）并告警；
3. 在 `tools/squad-status/tests/status.test.ts` 中补齐对应单元测试。

## 4. 验收标准
```powershell
pnpm verify:fast; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm data:lint; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm balance:lab --mode matchups --budget 600 --units militia,spearman,archer,knight; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm squad:status; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm vitest run tools/squad-status/tests/status.test.ts packages/data/tests/registry.test.ts packages/sim/tests/sim.test.ts packages/sim/tests/siege-monk.test.ts
```
