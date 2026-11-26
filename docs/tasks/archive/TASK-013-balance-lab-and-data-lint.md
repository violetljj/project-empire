# TASK-013：自动化数值平衡实验室 (`balance:lab`) 与声明式数据静态体检仪 (`data:lint`)

- **指派方向**：Codex 1（仿真与数值工具工程师 — 线程 `01a217e0-0d74-7543-925c-6d2e389b1f05`）
- **文件写权限边界（严格零冲突）**：
  - 允许修改：`tools/balance-lab/**`（新建）、`tools/data-lint/**`（新建）。
  - 严禁修改：`package.json`（根目录 `package.json` 脚本由 Codex 3 统一接入）、`packages/**`、`tools/qa-visual/**`、`tools/sim-arena/**`。

## 1. 目标：为即将到来的 M4~M7 玩法与内容大爆发打造可复用的“零拍脑袋”数值与数据护栏

### A. `tools/data-lint/src/cli.ts`（声明式内容静态体检仪，执行耗时 < 1 秒）
支持运行：`tsx tools/data-lint/src/cli.ts [--strict]`
1. 加载 `@empire/data` 的 `BASE_CONTENT_PACK`（构建 `ContentRegistry`）并读取 `packages/client/public/assets/manifest.json`（若存在）。
2. 执行全量一致性校验：
   - **引用完整性（Error 级别）**：
     - 所有文明的 `uniqueUnitId`、`uniqueTechIds`、`disabledEntityIds`、`disabledTechIds`、`startingUnits` 均存在于注册表；
     - 所有科技的 `requiresTechIds` 与 `researchedAtIds` 均存在，且科技 DAG 无循环依赖；
     - 同一文明下不存在“启用科技 A 依赖被禁用前置科技 B”的死链；
     - 所有建筑的 `production.trainableIds` 与 `production.researchableIds` 均存在。
   - **数值健康度（Error / Warning 级别）**：
     - 非 Gaia 单位/建筑必须有正数 `maxHp` 与合法成本；
     - 战斗单位武器 `reloadTicks > 0`、`minRangeMilli <= maxRangeMilli`；
     - 扫描所有非资源实体的 3D 模型和图标在 `manifest.json` 中的覆盖率，输出清晰清单（缺口列为 Warning；`--strict` 模式下 Warning 也可退出非零）。
3. 输出清晰的终端体检报告（总实体数、科技数、文明数、资产覆盖率百分比、Error/Warning 列表），0 Error 时退出码 `0`。

### B. `tools/balance-lab/src/cli.ts`（自动化兵种克制矩阵 & 八文明经济体检仪）
支持运行：
- `tsx tools/balance-lab/src/cli.ts --mode matchups [--budget 1000] [--units militia,spearman,archer,skirmisher,knight,imperial_camel]`
- `tsx tools/balance-lab/src/cli.ts --mode civ-economy [--ticks 1800]`
- `tsx tools/balance-lab/src/cli.ts --mode all`

功能要求（100% 确定性无头运行，不依赖 DOM/WebGL）：
1. **等造价团战克制矩阵 (`matchups`)**：
   - 对选定战斗单位池两两配对，按同等总资源预算（如 `1000` 总资源，`food+wood+gold+stone`，每方至少 1 单位，最多 20 单位）在干净平坦小地图（如 `32×32`）面对面生成并下达 `attack_move` 交战（最多 800 ticks 决胜）。
   - 统计双边胜负、剩余血量百分比与耗时，输出**直观的 Markdown 克制胜率热力表**，并自动标记潜在失衡项（例如克制方反输、或单位在全部对位中胜率 > 85% / < 15%）。
2. **8 文明经济与发育曲线对比 (`civ-economy`)**：
   - 使用标准确定性种子对全部 8 个文明分别跑短时标准 AI 发育（默认 `1800` ticks = 90 秒，可调），对比输出表格：文明名、农民数、累计资源总值、当前时代、人口、军力数量与耗时，方便秒查新被动/科技是否导致某文明经济畸形。
3. 附带单元测试 `tools/balance-lab/tests/tools.test.ts` 或通过 CLI 实跑验证！

## 2. 验收标准
以下两条命令均 0 报错通过，且输出清晰直观的报表：
```powershell
tsx tools/data-lint/src/cli.ts; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; tsx tools/balance-lab/src/cli.ts --mode matchups --budget 600 --units militia,spearman,archer,knight
```
同时确保 `pnpm verify:fast` 保持全绿。
