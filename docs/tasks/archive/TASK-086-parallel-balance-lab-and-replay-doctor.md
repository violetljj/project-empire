# TASK-086 — 测试与诊断工具链第二波提速：多核 `balance:lab civ-economy` + `replay:doctor` M10A/AI 诊断升级 + `DEV_TOOLKIT.md` 同步

- **负责人**：Codex 2
- **所属阶段**：M10 测试与数值调试效率升级（紧接 `TASK-081` 极佳表现！）
- **背景**：刚才 `balance:lab --mode audit` 仅 `6.38s` 就挖出了 `777` 处护甲泄露和地标 3 秒建造 Bug，但 `balance:lab --mode civ-economy` 仍是单核串行跑 8 个文明（1800 ticks 要 `16.5s`，如果跑 7200 ticks 就要 1 分钟+）；同时 `replay:doctor` 尚不支持新 M10A 玩家/实体状态字段与 AI 决策密度诊断。

---

## 0. 严禁越界声明（零冲突多线协作）

- **仅允许修改 `tools/balance-lab/**`、`tools/replay-doctor/**`、`docs/DEV_TOOLKIT.md`**。
- **绝对禁止修改 `packages/**`、`tools/sim-arena/**`、`tools/qa-visual/**`**（Codex 1/3/4/5 正在各自目录并行施工）。
- **严禁执行 `git commit`**。

---

## 1. 三项高杠杆工具升级

### 1.1 `tools/balance-lab` 多核并行 `civ-economy` 与长周期经济测试（提速 5×–7×！）
- 升级 `tools/balance-lab/src/economy.ts`（复用你在 `audit-matrices.ts` 里已经验证过的 `worker_threads` 模式！）：
  - 新增 `--workers N`（默认 `Math.min(8, Math.max(1, os.cpus().length - 2))`，支持 `--workers 1` 串行调试）并行跑 8 个文明的模拟；
  - 新增 `--difficulty <level>`（默认 `standard`，支持用 `grandmaster` 测顶级 AI 在各文明的真实发育极限！）与 `--json <path>` 导出结构化结果，便于前后对比；
  - 表格新增关键经济/M10A 列：**闲置农工占比%**、**繁荣度档位**、**经济政策**与**封建/城堡到达秒数**，并严格按文明 ID 字母序输出，确保与单核结果 100% 字节一致！

### 1.2 `tools/replay-doctor` M10A 状态差异定位 & 对局健康诊断（`--summary`）
- 升级 `tools/replay-doctor/src/diff.ts` 与 `cli.ts`：
  - 当录像出现分叉时，差异对比自动覆盖 M10A 新增状态（`economicPolicyId`、`policyCooldownTicks`、`doctrineId`、`prosperityScore`、`prosperityTier`、`waystationOwnerId`、`waystationCaptureProgress`、`tradeCargoResource`、`landmarkAgeTarget`、`veteranRank`），秒级指出到底哪个字段先分叉！
  - 新增 **`--summary`** 模式（极实用！）：读取任意由 `F9` 调试台或 `sim:arena --dump-replay` 导出的录像 JSON，免重放/轻量解析输出一份**对局诊断简报**（各玩家命令类型频次分布、APM/每分钟指令数、经济政策切换时间轴、升代与信条时刻、卡顿/空窗最长的指令断层窗口），方便排查 AI 抽风或微操断流！

### 1.3 更新权威工具手册 [`docs/DEV_TOOLKIT.md`](file:///e:/rtx/docs/DEV_TOOLKIT.md)
- 简洁清晰地把最新一批极速利器写进单一真相源文档（不要写废话，聚焦场景速查与精确命令）：
  - `pnpm balance:lab --mode audit`（全维定量数值审计）与多核 `--mode civ-economy --workers 8 --difficulty grandmaster`；
  - `pnpm sim:arena --round-robin --fast --workers 12 --profile --json ... --compare ...`（Codex 1 刚交付的 18 核并行 + A/B 对比参数，请快速读一眼 `tools/sim-arena/src/options.ts` 对齐精确参数名！）；
  - `pnpm replay:doctor --file <replay.json> --summary`；
  - `pnpm assets:sync [--portraits id1,id2]`（秒级清单同步与头像补绘）。

---

## 2. 验证与交付标准（必须全部通过）

1. 类型检查与工具单测全部通过：
   ```bash
   pnpm exec tsc --noEmit -p tools/balance-lab/tsconfig.json
   pnpm exec tsc --noEmit -p tools/replay-doctor/tsconfig.json
   pnpm exec vitest run tools/balance-lab/tests/
   ```
2. 实测多核 `civ-economy` 提速对比 + `replay:doctor` 自检通过：
   ```bash
   pnpm balance:lab --mode civ-economy --ticks 1800 --workers 8
   pnpm replay:doctor --self-test
   ```
3. 回复时汇报实测耗时（对比原先 16.5s 的提速倍数）、`replay:doctor` 测试结果与改动清单，严禁 `git commit`。
