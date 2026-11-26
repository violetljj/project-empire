# TASK-014：录像医生 (`replay:doctor`) + 内容脚手架 (`pack:scaffold`) + 多线总控体检 (`squad:status`)

- **指派方向**：Codex 3（效能与工程基建工程师 — 线程 `01a21814-10d9-7ca3-9106-00db19fa29c4`）
- **文件写权限边界（严格零冲突）**：
  - 允许修改：`tools/replay-doctor/**`（新建）、`tools/pack-scaffold/**`（新建）、`tools/squad-status/**`（新建）、根目录 `package.json`（仅增量追加脚本，严禁修改或删改现有脚本）。
  - 严禁修改：`packages/**`、`tools/balance-lab/**`、`tools/data-lint/**`、`tools/asset-validator/**`。

## 1. 目标：补全“开发—调试—扩展—协作”四环复用工具链，并统一接入根 `package.json`

### A. `tools/replay-doctor/src/cli.ts`（确定性录像回放与分叉二分诊断仪）
支持运行：
- `tsx tools/replay-doctor/src/cli.ts --self-test`（自动生成一份内置短对局录像、验证 100% 重放一致，并人为注入 1 处状态分叉验证二分定位功能正常工作！）
- `tsx tools/replay-doctor/src/cli.ts --file <replay.json> [--emit-test <out.test.ts>]`
- `tsx tools/replay-doctor/src/cli.ts --compare <replayA.json> <replayB.json>`

功能要求：
1. 按 `@empire/contracts` 的 `ReplayDocumentSchema` 校验并重放录像，核对全部 `checksums`。
2. 当发现 `stateHash` 分叉时，用**二分定位 / 检查点缩小**精准锁定首个分叉 `tick`，并输出玩家资源与实体级字段 Diff（例如哪一个实体 `id/defId` 的 `x/y/hp/action/carryAmount` 首先出现差异）。
3. 支持 `--emit-test <path>` 将一份 `ReplayDocument` 压缩生成一份可直接由 Vitest 运行的独立回归测试源码。

### B. `tools/pack-scaffold/src/cli.ts`（声明式内容安全脚手架生成器）
支持运行：
- `tsx tools/pack-scaffold/src/cli.ts --kind <unit|building|tech|landmark> --id <snake_id> --name <中文名> [--age dark|feudal|castle|imperial] [--civ <civId>] [--out <filePath>]`
功能要求：
1. 生成严格符合 `@empire/contracts` 中 `EntityDefSchema` / `TechDefSchema` 且用 Zod 现场 `parse()` 校验通过的 TypeScript 声明对象代码；
2. 同步打印该新内容对应的 `ModelAssetEntry` 清单草稿与最小 Vitest 校验用例片段；默认打印到 stdout，传 `--out` 时写入指定路径（不覆盖现有内容包源文件）。

### C. `tools/squad-status/src/cli.ts`（2 秒多线协作工程体检仪表盘）
支持运行：`tsx tools/squad-status/src/cli.ts [--fast]`
功能要求：
1. 解析 `git status --porcelain`，按多线职责分区统计当前改动文件（`contracts`, `data`, `sim/core`, `sim/ai`, `assets-gen`, `client`, `tools`, `docs`），清晰展示工作区干净度与改动分布；
2. 统计 `packages/client/public/assets/manifest.json` 当前模型数、贴图数、图标数；
3. 读取 `tools/qa-visual/out/report.json`（若存在）打印最近一次视觉巡检时间、通过项数、平均 FPS 与 0 报错状态；
4. 若传入 `--fast`，顺带调用 `pnpm verify:fast` 并打印总耗时与绿灯/红灯结论。

### D. 根目录 `package.json` 脚本统一接入
在根 `package.json` 的 `scripts` 中增量新增（保持既有所有脚本 100% 原样）：
- `"data:lint": "tsx tools/data-lint/src/cli.ts"`
- `"balance:lab": "tsx tools/balance-lab/src/cli.ts"`
- `"replay:doctor": "tsx tools/replay-doctor/src/cli.ts"`
- `"pack:scaffold": "tsx tools/pack-scaffold/src/cli.ts"`
- `"squad:status": "tsx tools/squad-status/src/cli.ts"`
- `"assets:inspect": "pnpm --filter @empire/assets-gen exec tsx src/inspect-asset.ts"`

## 2. 验收标准
1. 跑通以下全部命令 0 报错：
```powershell
pnpm replay:doctor --self-test; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm pack:scaffold --kind unit --id royal_halberdier --name 皇家戟兵 --age castle; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm squad:status --fast
```
2. `pnpm verify:fast` 保持 100% 绿灯通过。
