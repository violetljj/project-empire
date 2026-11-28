# TASK-167：M16.5 工具链提速 — 智能并发验收中枢（`verify:smart` / `verify` / `accept`）+ `fast-vitest` & `client` 编译提速

> **负责线**：Codex 5  
> **所属里程碑**：M16.5（验收与自动化工具链极速化）  
> **状态**：待执行  
> **核心目标**：根治「`verify:fast` 标称 2-4s 实测 27.6s」「`pnpm verify` 5 个步骤纯串行跑 2 分钟」「重复编译 `tsc -b`」与「缺少按改动智能验收 / 多线一键 `accept` 仪表板」四大效率痛点。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改 / 新增以下文件，**严禁触碰边界外任何文件**（特别是 `tools/qa-visual/{cli,cdp,capture-group,overview,probes,villager}.mjs`、`tools/asset-validator/`、`tools/squad-status/`、`tools/data-lint/`、`packages/assets-gen/`、`packages/client/src/`）：

- **新增**：
  - `tools/verify-hub/src/planner.ts`（`≤ 220` 行：纯函数，将 `git diff` 改动路径映射为精准的最小验收计划）
  - `tools/verify-hub/src/cli.ts`（`≤ 320` 行：并发门禁调度器，支持 `--mode fast|smart|gate|accept|full`，实时展示各步骤耗时与一屏总览表）
  - `tools/verify-hub/tests/planner.test.ts`（单测覆盖各类改动映射与并发门禁计划）
- **修改**：
  - `tools/qa-visual/fast-vitest.config.mjs`
  - `packages/client/tsconfig.json`
  - `packages/client/package.json`
  - `package.json`

---

## 2. 实测卡点与具体提速改造方案

### 2.1 P0：解锁 `fast-vitest.config.mjs` 多线程（解决 17.5s 单核转译卡死）
- **根因**：`tools/qa-visual/fast-vitest.config.mjs:29` 硬锁了 `singleThread: true`，实测 9 个文件测试本身仅 `3.70s`，却有 `17.50s` 耗在单线程 Vite/TS 转译上！
- **改造要求**：
  - 将 `singleThread: true` 改为合理多线程池（如 `minThreads: 2, maxThreads: 4`，兼顾线程启动开销与多核转译加速），保留原有测试集与通过率，实测对比 `fast-vitest` 提速效果。

### 2.2 P0：消除 `packages/client` 重复 `tsc -b` 与无用 declarationMap 开销
- **现状**：
  1. `packages/client` 是最终叶节点 Vite 应用，没有下游包消费它的 `.d.ts.map`；但 `tsconfig.base.json` 开启了 `declarationMap: true` 和 `sourceMap: true`，导致每次改 1 个前端文件 `tsc -b` 都要重新生成并序列化大量 `@types/three` 声明映射（实测 18–19s）；
  2. `packages/client/package.json` 的 `"build": "tsc -b && vite build"` 导致 `pnpm verify` 先跑一遍 `pnpm typecheck`，接着 `pnpm build` 又重复跑一遍 `tsc -b`！
- **改造要求**：
  1. 在 `packages/client/tsconfig.json` 中保持与根 `tsconfig.json` Project References 兼容（`composite: true`、`emitDeclarationOnly: true`、`strict: true`、`noUncheckedIndexedAccess: true`），但关闭 `declarationMap: false` 与 `sourceMap: false`（Vite 自身负责运行时 sourcemap，TS 无需额外写几百份 `.d.ts.map`），实测缩短增量 `tsc -b` 耗时。
  2. 在 `packages/client/package.json` 中新增 `"build:vite": "vite build"`，保持 `"build": "tsc -b && vite build"` 单独调用时仍安全可靠；但在 `verify-hub`（`pnpm verify`）中，当 `typecheck` 已通过后，直接并行/后续调用 `vite build` 避免重复执行 `tsc -b`！

### 2.3 P0：建设统一并发验收调度中枢 `tools/verify-hub`（`verify:smart` / `verify` / `accept`）
在 `tools/verify-hub/src/planner.ts` 与 `cli.ts` 实现四种清晰模式（Windows PowerShell / Node 22 原生 `child_process.spawn` 零第三方依赖，严格兼容 Windows `cmd.exe /d /c` 或直接调 `node`/`.bin` 避免冗余 `pnpm` 嵌套冷启开销！）：

1. **`smart` 模式（`pnpm verify:smart` — 日常开发默认门禁，目标 5–15s）**：
   - 自动读取 `git status --porcelain=v1` + `git diff --name-only HEAD` 识别改动分区：
     - 仅改 `docs/`：仅跑 `squad:status`（`<1s`）！
     - 仅改 `packages/client/`（UI/渲染）：仅并发跑 `tsc -b packages/client/tsconfig.json` + `vitest run packages/client/tests`（无慢测，极速！）+ 提示可附加 `--visual` 跑针对性 `qa:visual --only home,main,villager --fast`；
     - 改了 `packages/sim/` 或 `packages/math/`：并发跑 `tsc -b packages/sim/tsconfig.json` + 受影响单测 + `sim:arena --matches 2 --ticks 600`；
     - 改了 `packages/data/`：并发跑 `tsc -b packages/data/tsconfig.json` + `data:lint --strict` + `packages/data/tests`；
     - 改了 `packages/assets-gen/` 或 `public/assets/`：并发跑 `assets:validate` + `data:lint --strict`；
     - 改了 `packages/contracts/` 或 `tools/` 或跨多区：自动合并对应区的精准检查，绝不漏检，也绝不跑无关重包！
   - 若工作区干净（0 改动），退回轻量 `verify:fast` 体检并提示。

2. **`gate` 模式（`pnpm verify` — 里程碑合并标准门禁，目标 120s → 30–45s）**：
   - **并发阶段 A**（充分利用多核同时跑）：
     - `typecheck`（`tsc -b tsconfig.json`）
     - `test:fast`（全部快测套件）
     - `sim:arena`（`--matches 2 --ticks 600` 确定性重放）
     - `assets:validate`（全库 GLB 校验）
     - `data:lint --strict`（全量数据静态体检）
     - `squad:status`（大文件/临时目录卫生体检）
   - **构建阶段 B**（阶段 A 的 `typecheck` 绿灯后执行）：
     - 仅运行 `pnpm --filter @empire/client build:vite`（以及其他需 JS 产物的包如已由 `tsc -b` 完成则无需重复编译！确保 `dist/` 产物 100% 完整更新）。
   - 支持 `--full`（`pnpm verify:full`）：在阶段 A 将 `test:fast` 替换为完整 `pnpm test`（含 17 套重型慢测），供发版/大里程碑终审使用。

3. **`accept` 模式（`pnpm accept` — 多线 Codex 完工一键总验收仪表板）**：
   - 专为 4~5 线并行开发完工后的一键验收设计：
     - 并发执行 `squad:status` + `data:lint --strict` + `assets:validate` + 智能 `smart` 代码检查；
     - 若检测到 `packages/client/` 有改动（或传了 `--visual`），自动衔接跑 `pnpm qa:visual --no-overview`（或 `--extra-scenarios ...` 透传），最后打印一份**一屏验收总表**（每项状态 ✅/❌、耗时秒数、失败日志尾部摘要、以及视觉截图目录路径），有任何一项失败返回非 0 退出码。

4. **`package.json` 接入（保持全部旧脚本名称兼容）**：
   - 保留 `verify:fast`（改为更快调度或并行 `typecheck` + 优化后的 `fast-vitest`）；
   - 将 `verify` 接入 `tsx tools/verify-hub/src/cli.ts --mode gate`；
   - 新增 `"verify:smart": "tsx tools/verify-hub/src/cli.ts --mode smart"`、`"verify:full": "tsx tools/verify-hub/src/cli.ts --mode full"`、`"accept": "tsx tools/verify-hub/src/cli.ts --mode accept"`。

---

## 3. 验收命令与汇报要求

```powershell
pnpm vitest run tools/verify-hub/tests/planner.test.ts
pnpm verify:smart
pnpm verify:fast
pnpm verify
```
完成后汇报修改文件、单测结果，以及 `verify:smart`、`verify:fast`、`verify` 的实测耗时数据（对比改造前 `verify:fast=27.6s`、`verify=~120s`）。
