# TASK-165：M16.5 工具链提速 — `assets:validate` 20× 流式头校验 + `assets:build` 多核并发

> **负责线**：Codex 1  
> **所属里程碑**：M16.5（验收与自动化工具链极速化）  
> **状态**：待执行  
> **核心目标**：将 `pnpm assets:validate` 195 个 GLB 校验从 **4.84s 压缩至 < 0.35s（15–20× 提速）**，并为 `pnpm assets:build` 多生成器构建解锁有界并发多核调度。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改 / 新增以下文件，**严禁触碰边界外任何文件**（特别是 `package.json`、`tools/squad-status/`、`tools/qa-visual/`、`packages/assets-gen/blender/*.py`）：

- **修改**：
  - `tools/asset-validator/src/cli.ts`
  - `packages/assets-gen/src/blender-runtime.ts`
  - `packages/assets-gen/src/build-assets.ts`
  - `packages/assets-gen/src/check-output.ts`
- **新增**：
  - `tools/asset-validator/tests/validator.test.ts`

---

## 2. 实测卡点与具体提速改造方案

### 2.1 P0：`assets:validate` 改为「仅读 GLB 20 字节头 + JSON Chunk」+ 异步有界并发（`4.84s → < 0.35s`）
- **根因**：`tools/asset-validator/src/cli.ts:34` 用 `fs.readFileSync(filePath)` 将全库 195 个 1–5MB 真 PBR GLB（数百 MB 的贴图与顶点二进制 payload）全部同步读进内存，而校验逻辑**只用到了开头的 JSON Chunk（约 5–30 KB）**！
- **改造要求**：
  1. 抽离导出可测试的 `parseGlbJsonHeader(filePath: string)`（异步）与 `inspectGlbHeader(filePath: string)`：
     - 使用 `fs.promises.open(filePath, 'r')` 先读取 **20 字节 GLB 头**；
     - 校验 `magic === 0x46546c67`、`version === 2`、chunk0 类型 `0x4e4f534a` 以及 `totalLength` / `jsonChunkLen` 边界（防止坏文件越界或 OOM，同时确认文件实际大小 `stat.size >= 20 + jsonChunkLen` 且 `stat.size >= declaredTotalLen`）；
     - **仅读取 `jsonChunkLen` 字节**（从 offset `20` 开始）并 `JSON.parse`，**完全跳过后续几十 MB 的 BIN Chunk**！
  2. 全量校验时使用有界异步并发（如并发度 `16`），结果仍按 manifest 原顺序输出保证日志确定性。
  3. 新增实用 CLI 参数（保持无参运行行为 100% 向后兼容）：
     - `--only id1,id2`：增量只校验指定资产 ID（不存在时报错退出）；
     - `--quiet` / `-q`：静默隐藏 195 行 `PASS` 刷屏，仅输出失败明细与最终汇总行（含耗时 ms），供并行验收总控调用。
  4. 同步检查 `packages/assets-gen/src/check-output.ts`：如果 `checkModelOutput` 也整文件读取 GLB 解析 JSON，同样改为只读 header + JSON chunk（保留文件大小与坏包检查）。

### 2.2 P1：`assets:build` 多生成器有界并发调度（`blender-runtime.ts` + `build-assets.ts`）
- **现状**：当一次构建命中多个独立 Blender 脚本（如同时重导建筑与单位、或全量构建）时，`buildModels()` 用 `spawnSync` 单核串行等待。
- **改造要求**：
  1. 在 `blender-runtime.ts` 新增异步版本 `runBlenderScriptAsync(bin, script, args)`（保留原有 `runBlenderScript` 同步导出以免破坏任何外部引用），带完整错误堆栈和 `[blender-gen]` 日志转发。
  2. 在 `build-assets.ts` 中新增 `--jobs <N>` 参数（默认 `Math.min(3, Math.max(1, Math.floor(os.cpus().length / 4)))`，`--jobs 1` 强制串行），当 `jobs.size > 1` 且并发数 `> 1` 时并发执行互不冲突的 Blender 生成器脚本（每个生成器仍写入自己独立的模型输出路径，且在全部完成后再统一进入图标渲染与原子 `publish()`），保证零竞态与失败完整回滚。

### 2.3 P1：补充 `tools/asset-validator/tests/validator.test.ts`
- 用临时目录构造最小合法/非法 GLB 字节流（在 `finally` 中自动清理，绝不污染工作区），快速验证：
  - 合法 GLB 通过且不依赖读取 BIN chunk 全部内容；
  - 截断文件、错误 magic、超面数上限、接地 `minY` 超差、缺 `MAT_TEAM_COLOR`、缺动画轨均精确报出错误；
  - `--only` 过滤生效。

---

## 3. 验收命令与汇报要求

```powershell
pnpm typecheck
pnpm vitest run tools/asset-validator/tests/validator.test.ts
pnpm assets:validate --quiet
pnpm assets:validate --only villager,house_west_europe_feudal
```
完成后汇报修改文件、单测结果，以及 `pnpm assets:validate` 提速前（`4.84s`）与提速后的实测耗时对比（目标 `< 0.5s`）。
