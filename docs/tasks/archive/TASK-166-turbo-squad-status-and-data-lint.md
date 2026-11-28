# TASK-166：M16.5 工具链提速 — `squad:status` 10× 提速与多线边界审计 + `data:lint` 瘦身

> **负责线**：Codex 4  
> **所属里程碑**：M16.5（验收与自动化工具链极速化）  
> **状态**：待执行  
> **核心目标**：将 `pnpm squad:status` 从 **3.90s 压缩至 < 0.45s（~10× 提速）**，新增 `--json` 与多线工单文件边界自动审计能力；同步排查并提速 `pnpm data:lint`。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改以下文件，**严禁触碰边界外任何文件**（特别是 `package.json`、`tools/qa-visual/`、`tools/asset-validator/`、`packages/assets-gen/`、`packages/client/src/`）：

- `tools/squad-status/src/status.ts`
- `tools/squad-status/src/cli.ts`
- `tools/squad-status/tests/status.test.ts`
- `tools/data-lint/src/cli.ts`
- `tools/data-lint/src/lint.ts`

---

## 2. 实测卡点与具体提速改造方案

### 2.1 P0：`squad:status` 根治全盘盲扫与串行读盘（`3.90s → < 0.45s`）
- **根因**：`tools/squad-status/src/status.ts`：
  1. `skippedDirs` 只排除了 `.git` / `node_modules` / `dist` / `__pycache__`，没有排除包含数千个贴图/音频/预览图/临时截图的重资产目录（`packages/client/public`、`packages/assets-gen/previews`、`packages/assets-gen/concepts`、`packages/assets-gen/textures`、`tools/qa-visual/out`、根目录 `tmp`、`.codex`）；
  2. `scanWorkspace()` 在 `while` 循环里逐个目录串行 `await readdir`、逐个源码文件串行 `await readFile`，完全没有并发！
- **改造要求**：
  1. **精准跳过重型静态资源目录**：在跳过基础依赖目录外，精准跳过已知非源码媒体/产物路径（如 `packages/client/public`、`packages/assets-gen/previews`、`packages/assets-gen/concepts`、`packages/assets-gen/textures`、`tools/qa-visual/out`、根目录 `tmp`、`.codex`），同时**严格保留**对 `packages/` 与 `tools/` 源码树的 `>800` 行扫描以及所有 `temporaryDirName`（如 `.task017-benchmark`、`cli-check-*`、`emit-smoke-*`）告警检查——**原有 4 个单测必须 100% 原样通过！**
  2. **高并发异步扫描**：将目录枚举与 `.ts/.tsx/.py/.css/.mjs` 文件行数统计改为有界并发（如并发度 `32`），并用高效的换行字节计数（`Buffer` 扫 `0x0a`/`0x0d` 或精简字符串计数）避免大正则分配，同时保持与原 `\r\n|[\r\n]` 物理行数统计规则 100% 精确一致！
  3. **结构化数据 + `--json` 模式**：
     - 在 `status.ts` 抽离结构化返回函数（如 `scanWorkspaceReport(root)` 返回 `{ largeFiles, temporaryDirs }`），`scanWorkspace(root)` 保持原有字符串返回签名供单测兼容；
     - 在 `cli.ts` 支持 `--json` 参数，输出标准 JSON（含 `changes`、`manifest`、`visual`、`largeFiles`、`temporaryDirs`、`elapsedMs`），供 `pnpm accept` 汇总调用。
  4. **多线工单越界快检（`--changed-areas` / `summarizeChangedPaths`）**：
     - 保留简洁人类可读表格，同时新增 `--files` 轻量选项打印每个改动分区的具体改动文件数与热点大文件提醒（`750–800` 行临界观察提示仅作信息行，不误报为 `>800` 行告警）。

### 2.2 P1：`data:lint` 启动与体检提速（`tools/data-lint/src/{cli,lint}.ts`）
- 排查 `pnpm data:lint` 耗时 2.12s 的来源（如重复读取大 JSON、同步逐个 `existsSync`、冗余全量模型解析等）：
  - 若 `lint.ts` 对 195 个资产路径做重复同步遍历或无缓存查表，改为一次性异步并发或 `Set` 查表；
  - 保留 `--strict` 全部校验规则、文案格式与退出码 100% 一致，并输出实际耗时（ms）。

---

## 3. 验收命令与汇报要求

```powershell
pnpm vitest run tools/squad-status/tests/status.test.ts tools/data-lint/tests/lint.test.ts
pnpm squad:status
pnpm squad:status --json
pnpm data:lint --strict
```
完成后汇报修改文件、单测结果，以及 `squad:status`（原 `3.90s`）和 `data:lint --strict`（原 `2.12s`）的实测耗时对比。
