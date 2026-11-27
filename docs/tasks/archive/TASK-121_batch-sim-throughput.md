# TASK-121: 批量高速对战引擎（`sim:arena` + `sim:batch` 多核千局吞吐升级）

- **优先级**: P0（M12-Turbo 支撑“动辄几千把测试”的高吞吐批跑工具链）
- **指派**: Codex 4 (`tools/sim-arena/**` + `tools/balance-lab/**`)
- **验收目标**:
  1. 解除过低的默认并发上限（当前 18 核 CPU 上 `sim:arena` 封顶 12 核、`sim:batch` 封顶 8 核），提升至 `min(availableParallelism() - 2, 16)`；
  2. `sim:arena --fast`（不验重放且不导录像时）直接启用 `SimEngine` 的 `retainHistory: false` 快速路径，彻底跳过每 10 tick 的 `structuredClone(commands)`、每 100 tick 的全状态哈希计算、以及终局 `getRenderSnapshot(0)` 与 `exportReplay()` 开销；
  3. 消除 `sim:batch` worker 启动时重复通过 `tsx` 即时转译整个 `packages/sim/src` 的冷启动损耗（优先加载预编译 `@empire/sim` / `@empire/data` `dist/`，保持 `sim:quick` / `sim:batch` 零回归）；
  4. 增强大批量压测可观测性：`sim:arena` 与 `sim:batch` 在跑数十至数千局时输出清晰的实时进度、预估剩余时间（ETA）、吞吐率（`ticks/s` 与 `matches/s`）以及囤金/残局终结率摘要。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `tools/sim-arena/**`
- `tools/balance-lab/**`

> **严禁触碰**：`packages/sim/**`（由 Codex 1/2/5 独占）、`packages/data/**`、`packages/client/**`。
> 注意：`SimInitConfig.retainHistory?: boolean` 已由主控在 `packages/sim/src/types.ts` 与 `packages/sim/src/engine.ts` 接入，默认 `true`。

---

## 具体改造清单

1. **`tools/sim-arena/src/match.ts` + `statistics.ts` + `telemetry.ts` 快速结算零冗余路径**：
   - 在 `runMatch(job)` 中：
     - `const recordReplay = job.verify || Boolean(job.dumpReplay);`
     - 创建引擎时传入 `retainHistory: recordReplay`！
     - 当 `!recordReplay` 时：
       - **不调用** `live.getRenderSnapshot(0)`（该调用会构造 4,683 个实体的完整渲染快照！）和 `live.exportReplay()`；
       - 直接用 `const finalHash = live.computeStateHash()` + `const gameOver = live.officialResult` 完成结算与胜负裁定（检查 `adjudicate()`，让其支持直接接收 `officialResult` 或 `events` 数组，确保与录制模式结果 **100% 完全一致**！）；
       - `checkpoints` 填 `0`（因为跳过了每 100 tick 检查点），并在 `sim-arena` CLI 汇总中清晰标注。
   - 核查 `Telemetry.observe()`（`tools/sim-arena/src/telemetry.ts`）与 `DepositCounter.sample()`（`statistics.ts`）：
     - `Telemetry.capture()` 在采样点仍遍历 `engine.entities.values()`，改为仅遍历 `engine.entities.roster.actors`（或跳过死尸与 4,200 棵树！）大幅加速每 600 tick 采样；
     - 检查 `DepositCounter.sample()` 是否每 tick 扫描全表，若是则优化为仅追踪活体村民，确保 `delivered`、`workerTicks`、`idleWorkerTicks` 统计与原版 **100% 一致**！
   - 保持 `job.verify === true` 与 `--dump-replay` 路径 100% 兼容（`retainHistory: true` 完整录制与双通道重放校验）。

2. **多核默认并发上限升级 + 实时 ETA 进度**：
   - `tools/sim-arena/src/options.ts:87`：默认 `--workers` 由 `Math.min(Math.max(1, cpus().length - 2), 12)` 升级为 `Math.min(Math.max(1, availableParallelism() - 2), 16)`（同时更新 `help` 文本）；
   - `tools/sim-arena/src/cli.ts:65-69`：大批量运行（`count >= 8`）时进度日志包含已完成数、百分比、已耗时、预估剩余时间（ETA）与实时平均局速；
   - `tools/sim-arena/src/report.ts` / `cli.ts`：在文明总表或汇总中保留清晰终局统计（正式胜率、到时领先、平均升代时间、平均末期资源余量/囤金中位数或均值可选增列，注意不要破坏 `--json` / `--compare` 既有字段兼容性！）。

3. **`tools/balance-lab/src/batch/` 多核与冷启动提速**：
   - `tools/balance-lab/src/batch/cli.ts:95`：将默认并发上限从 `8` 提升至 `Math.min(16, Math.max(1, availableParallelism() - 2), defaultWorkers)`；
   - `tools/balance-lab/src/batch/engine.ts:56-60`：定时 RTS 对局（`!config.untilVictory`）也改用 `retainHistory: false`（`new SimEngine(registry, { ...init, retainHistory: false })`），消除 36,000 ticks 的命令克隆与每 100 tick 哈希计算浪费！
   - 检查 `tools/balance-lab/src/batch/engine.ts` 与 `tools/balance-lab/src/batch/worker.mjs` + `tools/balance-lab/tsconfig.quick.json`：评估为何 `batch/engine.ts` 用相对路径指向 `packages/sim/src`；若在不破坏 `--shard` `shardSourceDigest()` 与测试的前提下，能直接通过 workspace 包 `@empire/sim` / `@empire/data` 或编译产物加速 worker 启动则优化之（若测试强制源码直连，则保留清晰说明并优化其余热路径）。
   - 检查 `tools/sim-arena/src/pool.ts`：当 `dist/` 产物存在或可跳过重复 loader 解析时优化 worker 启动，并保持 `pnpm sim:arena` 零报错。

---

## 工程红线与验收命令
- 严格 TypeScript（`strict: true` + `noUncheckedIndexedAccess: true`），单文件 `≤ 500` 行，不破坏任何现有 CLI 参数与 `--json` / `--compare` 兼容契约。
- 跑通所有 `tools/sim-arena` 与 `tools/balance-lab` 测试，并实跑验证命令：
  ```powershell
  pnpm typecheck
  pnpm vitest run tools/sim-arena tools/balance-lab
  pnpm sim:arena --matches 2 --ticks 600
  pnpm sim:arena --matches 4 --ticks 1200 --fast --workers 4
  pnpm sim:batch --mode rts --matches 2 --ticks 1200 --workers 2
  ```
