# TASK-187: M19 存档与读档系统全面完善（槽位命名覆盖 · 快存快读 · 进度条还原 · 相机编队保留 · 首页续玩）

- **负责线程**：Codex 5 (`01a219ea-fd3d-7792-89ab-7e6b380adf0b`)
- **阶段**：M19（流畅度根治 + RTS 操控与存读档完善）
- **状态**：进行中

---

## 1. 背景与痛点

玩家实机反馈「存档读档的功能也不够完善」，深度体检发现 6 个真实交互与体验短板：
1. **局内缺乏直观存读档操作台**：`ArchiveModal` 只能查看旧记录，没有「**保存当前战局**」输入框与**一键覆盖已有存档槽**，也没有「进度存档 / 对局录像」分类筛选与改名功能。
2. **缺少经典 RTS 快捷存读档**：只有隐蔽的 `Ctrl+S`（且每次无脑堆新记录 `'战场存档'`），缺少 **`F5` 快速保存（覆盖专属快速存档槽）**、**`F8` 快速读取最新快存/自动存档**、以及 **`Ctrl+L` 打开存档列表**，且缺少直观按钮入口。
3. **长局读档无进度反馈，体感像卡死**：我们刚把对局拉长到 1–2 小时，而 `replay-runtime.ts:restore()` 目前同步无回调跑完几万 tick，加载幕布完全卡住不动。
4. **读档丢失玩家战场状态**：恢复存档后相机回到默认主城位置，玩家的 **视角焦点/缩放/朝向** 与 **1–9 部队编队（`controlGroups`）** 全部丢失！
5. **导入 JSON 强制变只读录像**：`archive-modal.ts:69` 导入文件写死 `kind: 'replay'`，导致跨设备导出再导入的存档无法继续游玩！
6. **首页无「继续上次进度」快捷入口**：退出或刷新页面后不能从主界面一眼看到并一键续玩最近进度。

## 2. 核心改造目标

1. **增强存档存储与富元数据（`packages/client/src/storage/match-archive.ts`）**：
   - 新增专属常量 `QUICKSAVE_ID = 'quicksave'`（排序置于 `AUTOSAVE_ID` 旁置顶，显示「快存」/「自动」徽章）。
   - `ArchiveSummary` 新增向后兼容可选富字段：`age?: AgeId`、`playerCount?: number`、`population?: number`、`populationCap?: number`、`camera?: { x: number; z: number; zoom: number; azimuth?: number; pitch?: number }`、`controlGroups?: Record<string, number[]>`、`kindTag?: 'auto' | 'quick' | 'manual'`。
   - `MatchArchive` 新增：`saveOrOverwrite(replay, kind, options?: { id?: string; name?: string; meta?: ... })`（支持覆盖指定槽位 ID 或新建自定义命名存档）、`rename(id, newName)`、`latestSave(): Promise<ArchiveSummary | null>`（返回最新可续玩进度给首页/快速读档使用）。
   - 保持对历史旧版 IndexedDB 记录 100% 兼容（无新字段时优雅展示）。
2. **存档/录像弹窗全面升级（`archive-modal.ts` + `archive-modal.css`）**：
   - 顶部新增 **「全部 / 进度存档 / 对局录像」** 三段筛选 Tab + 快捷搜索/计数。
   - **当处于对局中打开时**，顶部展示清晰的 **「保存当前进度」条**：预填智能默认名（如 `开阔平原 · 圣盾王国 · 城堡 12:30`），支持自定义命名「新建存档」；列表里每条手动存档行新增 **「覆盖保存」**（局内可见）与 **「重命名」** 按钮，带二次防误触提示。
   - 每行清晰展示富摘要徽章（自动/快存/进度/录像 + 地图 + 文明 + 时代 + 人口 + 时长 + 保存时间）。
   - **导入 JSON 兼容续玩与回放**：导入有效 JSON 时自动识别或保留可续玩能力——对任何非终局记录或导入的录像，每行均支持「继续存档」和「观看录像」（或在导入时允许选择作为「存档导入」/「录像导入」，且存档行也可一键「以录像观看」复盘！）。
3. **长局读档流式进度条与现场无缝还原（`replay-runtime.ts` + `sim.worker.ts` + 新建 `packages/client/src/app/save-load-controller.ts` `≤ 350` 行）**：
   - `ReplayRuntime.seek()` / `restore()` 支持 `onProgress?: (done: number, total: number) => void`（每 ~300 tick 或 ~100ms 回调一次）；在 `sim.worker.ts` 恢复存档时通过 `{ type: 'restore_progress', done, total }` 推送给主线程，驱动 `LoadingCurtain` 平滑显示 `正在还原战局进度 58%（18:20 / 31:40）`。
   - 保存进度时一并捕获当前 `cameraRig` 状态（`target.x`, `target.z`, `frustumHeight`, `azimuth`, `pitch`）和 `game.controlGroups`（`1..9` 编队）；读档完成后在 `onReady` 精准还原视角位置与全部存活编队成员，并暂停等待玩家按下继续或平滑接管！
   - 注意：`session-controller.ts` 目前 `770` 行（临界大文件观察区！），**严禁把新逻辑堆进 `session-controller.ts`**！请将新增的快存/快读/覆盖/现场还原编排抽入新建模块 `packages/client/src/app/save-load-controller.ts`（`≤ 350` 行），`session-controller.ts` 仅做薄壳委托，**严格维持 `session-controller.ts <= 780` 行**！
4. **快捷键与首页一键续玩（`keyboard-input.ts` + `home-screen.ts` + `match-recordings.ts`）**：
   - 绑定 **`F5`** 快速保存（覆盖 `quicksave` 槽并弹出成功提示）、**`F8`** 快速读取最近快存/自动存档（防误触或瞬读提示）、**`Ctrl+S`** 打开保存/快速存盘、**`Ctrl+L`** 打开存档管理弹窗（联机/回放只读态安全禁用写档并给出友好提示）。
   - 在 `home-screen.ts` 的「存档与录像」按钮旁/下方增加轻量 **「继续上次进度」** 快捷按钮（仅当存在本地存档时自动显现并显示地图/文明/时长摘要，点击一键续玩！无存档时自动隐藏，不破坏首页构图）。
5. **单测验收（`packages/client/tests/match-archive.test.ts`）**：
   - 覆盖自定义命名保存、覆盖槽位、重命名、快存/自动存档置顶排序、`latestSave()`、富元数据（时代/人口/相机/编队）持久化与旧数据兼容、导入续玩、以及 `ReplayRuntime.restore` 进度回调与状态哈希一致性。

## 3. 严格文件边界

- **仅可写入**：
  - `packages/client/src/storage/match-archive.ts`
  - `packages/client/src/app/save-load-controller.ts`（新建，`≤ 350` 行）
  - `packages/client/src/app/match-recordings.ts`
  - `packages/client/src/app/session-controller.ts`（**严格维持 `≤ 780` 行**）
  - `packages/client/src/app/keyboard-input.ts`（仅快存/快读/打开存档快捷键）
  - `packages/client/src/ui/archive-modal.ts`
  - `packages/client/src/ui/archive-modal.css`
  - `packages/client/src/ui/home-screen.ts`
  - `packages/client/src/worker/sim.worker.ts`
  - `packages/client/src/worker/replay-runtime.ts`
  - `packages/client/tests/match-archive.test.ts`
- **禁止修改**：`game-state.ts`、`input-controller.ts`、`world-renderer.ts`、`asset-manager.ts`、`command-panel.ts` 等其他线程文件。

## 4. 验收命令

```powershell
pnpm --filter @empire/client exec vitest run tests/match-archive.test.ts
pnpm verify:fast
pnpm squad:status --fast
```

要求单测与 `verify:fast` 全部绿灯、`session-controller.ts` 无大文件告警，完成后简洁回报改动与验收结果。
