# TASK-074: 研发与视觉验收效率工具链涡轮增压（批量审片 4× 提速 · 定向视觉巡检 · DrawCall 遥测）

## 背景与目标
响应玩家反馈「近期验收和测试效率还可以再往上提速，工具好用才能事半功倍」，对仓库现有三大高频效率工具做精准涡轮升级（精简务实、绝不过度工程，确保全工具现有测试 100% 通过）：

## 文件边界（严格零重叠 — 与 Codex 1/2/3/4 零冲突！）
- **允许写**：
  - `packages/assets-gen/src/inspect-asset.ts`
  - `packages/assets-gen/blender/inspect_model.py`（或对应审片渲染脚本）
  - `tools/qa-visual/cli.mjs`（及 `tools/qa-visual/fast-vitest.config.mjs`、相关辅助文件）
  - `docs/DEV_TOOLKIT.md`
- **严禁写**：`packages/sim/**`、`packages/client/src/**`、`packages/data/**`、`packages/contracts/**`、`packages/assets-gen/blender/gen_*.py`、`packages/assets-gen/blender/unit_motion.py`、`manifest.json`。
- **严禁自行 `git commit`**。

## 核心提效改造清单

### 1. `pnpm assets:inspect` 单进程批量审片（提速 3×–4×！）
- 让 `pnpm assets:inspect --id oak_tree,gold_mine,farm,villager` 支持逗号分隔（或多个 `--id`）的批量资产 ID；
- **关键提速**：不再为每个 ID 冷启动一次 Blender 5.3.0，而是将整批 ID 传给**同一次 Blender 进程循环渲染**并逐一输出 `packages/assets-gen/previews/inspect_<id>.png`！完全向后兼容单个 `--id <id>` 用法。

### 2. `pnpm qa:visual` 增加 `--only` 定向快巡 + WebGL 渲染指标遥测
- 新增 `--only <names>` 参数（例如 `pnpm qa:visual --only main,siege_battle` 或 `--only main,villager`），只跑指定场景，将日常定向视觉验收从 15–35 秒压缩到 **4–7 秒**！（默认不传 `--only` 仍保持既有全量巡检行为 100% 兼容）；
- 若页面可安全读取（例如 `window.__EMPIRE_DEBUG__` 或 canvas/renderer 轻量探针，不改动客户端代码也可优雅缺省），在 `report.json` 中保留完整帧率、溢出与报错汇总，并支持 `--no-overview` 快速跳过大图拼接进一步省时。

### 3. `verify:fast` 覆盖最新核心回归测试且保持 `< 5s`
- 检查 `tools/qa-visual/fast-vitest.config.mjs`：把新建的轻量高频单测（`m8b-civ-buildings-and-units.test.ts` 与 `m9-lively-ai.test.ts`）纳入 `verify:fast`（确保总耗时仍控制在 ~3–5 秒内，快且准！）。

### 4. 更新手册 [docs/DEV_TOOLKIT.md](../../docs/DEV_TOOLKIT.md)
- 简洁补充 `pnpm assets:sync`、批量 `pnpm assets:inspect --id a,b,c` 与定向 `pnpm qa:visual --only main,siege_battle` 用法示例。

## 验收命令
```powershell
pnpm verify:fast
pnpm assets:inspect --id farm,gold_mine
pnpm qa:visual --only main,siege_battle
```
