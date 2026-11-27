# TASK-082 — 升级 `pnpm sim:arena` 为多核并行 + 性能剖析 + AI/数值遥测 + A/B 对比实验室

- **负责人**：Codex 1
- **所属阶段**：M10 工程效率基建（面向复杂对局、智能 AI 压测与全量数值标定）
- **痛点与目标**：本机拥有 **18 核 CPU**，但当前 `tools/sim-arena/src/cli.ts` 单线程串行跑比赛且默认每局跑 3 遍（1 遍实跑 + 1 遍独立重跑 + 1 遍关 AI 录像重放），导致 8 文明双循环赛（56 局 × 6000 ticks）耗时过长、且缺少子系统耗时剖析、时间序列经济/军力遥测与改动前后 A/B 量化对比。本次升级将大规模 AI/平衡实验提速 **10×–25×**，并成为 AI 算法与数值调优的黄金工作台！

---

## 0. 严禁越界声明（零冲突多线协作）

- **仅允许修改 `tools/sim-arena/**`**（可附带极少量 `docs/DEV_TOOLKIT.md` 用法补充，但**绝对禁止修改 `packages/**`、`tools/balance-lab/**`、`tools/qa-visual/**`**！）。
- **单文件复杂度红线**：按职责拆分模块（`worker.ts`、`telemetry.ts`、`compare.ts`、`cli.ts`），单文件 ≤ 380 行。
- **100% 向后兼容**：无参数或旧参数（如 `pnpm verify` 中的 `pnpm sim:arena --matches 2 --ticks 600`）必须继续 100% 执行完整 3 遍确定性校验并输出原样绿色摘要！
- **严禁执行 `git commit`**。

---

## 1. 六大硬核能力升级

### 1.1 多核 `worker_threads` 并行调度器（`--workers N`）
- 新增 `tools/sim-arena/src/worker.ts` 与并发池：
  - 新增 `--workers N` 参数（单局默认 `1`，多局默认 `Math.min(Math.max(1, os.cpus().length - 2), fixtures.length, 12)`，也支持 `--workers 1` 强制串行调试）；
  - 注意 `tsx` 运行环境下 `Worker` 启动 TypeScript worker 的 Windows 兼容性：使用 `execArgv` 透传当前 tsx loader 或编译后的 `.js`/动态解析方案，确保 `pnpm sim:arena --matches 8 --ticks 1200 --workers 4` 在 Windows PowerShell + Node 24 下零报错稳跑！（务必实测通过！）
  - **严格输出顺序确定性**：无论 worker 谁先跑完，汇总表、胜率与 JSON 报告均严格按 `fixture` 原始序号排序，确保相同参数每次跑出的结果字节级一致。

### 1.2 极速实验模式（`--fast`）与按需确定性抽检（`--verify-replay <all|first|none>`）
- 默认（不带 `--fast`）：保持 `all`（每局完整独立重跑 + 关 AI 录像重放校验），守住 `pnpm verify` 确定性红线；
- **`--fast`**（等价 `--verify-replay none`）：跳过 2 遍冗余重放，直接把算法/数值压测吞吐翻 **3 倍**（叠加 12 核并行综合提速 **20×–30×**！）；
- `--verify-replay first`：仅对首局校验 100% 确定性，其余局极速跑完，兼顾安全与速度！

### 1.3 全地图模板、自定义尺寸与进度输出（`--template` / `--size`）
- 新增 `--template <id>`（默认 `open_plains`，支持 `blackwood_pass`、`golden_basin`、`twin_rivers`、`frostspine_highlands`、`silk_road_oasis`，以及 `--template all` 轮换全部地图模板测试跨地形 AI 适应力！）；
- 新增 `--size <N>`（默认 `64`，支持 `80` / `96` 等大地图压测）；
- 支持 `--stop-on-gameover`（默认在 `--fast` 或大长局开启可选：一旦某方征服胜利/奇观/圣地胜出即提前结束，记录真实决胜时间 `finishTick`！）。

### 1.4 深度对局遥测与时间序列采样（`tools/sim-arena/src/telemetry.ts`）
- 每隔 `--sample-every N`（默认 `600` ticks = 30s）自动采样并汇总每名玩家的硬核算法/平衡指标：
  - **经济健康度**：累计入账（食/木/金/石）、`res/min`、**村民闲置率（idleWorkerPct%）**、**期末资源浮存（resourceFloat）**、农田数与商车数；
  - **时代与科技进度**：黑暗→封建 / 城堡 / 帝王到达时间、已研科技数、当前经济政策（`economicPolicyId`）、繁荣度档位（`prosperityTier`）、是否采纳信条（`doctrineId`）；
  - **军事与战损**：兵力峰值、击杀/战损比、期末兵种构成分布（步/弓/骑/攻城占比）、控制古商道驿站/圣地数；
  - **执行效率**：`live ticks/s`、`ms/tick`、总耗时与加速比。

### 1.5 结构化 JSON 报告导出 & 一键 A/B 对比（`--json <path>` / `--compare <baseline.json>` / `--dump-replay <dir>`）
- **`--json <file>`**：写出完整机器可读 JSON（元数据、全局统计、各文明/各局明细与时间序列曲线）；
- **`--compare <baseline.json>`**：将本次结果与基线 JSON 做自动对齐对比，输出清晰的 Markdown 增减表（胜率 `Δ%`、`res/min Δ`、闲置率 `Δ%`、封建/城堡到达秒数 `Δs`、吞吐 `ticks/s Δ%`），让 AI 迭代与数值调优“一眼见真章”！
- **`--dump-replay <dir>`**：可选将每局（或 `--dump-replay-on-loss` 仅在 A 输局/超时局）的 `ReplayDocument` 导出为 JSON，无缝对接 `pnpm replay:doctor --file <replay.json>` 秒级排障！

### 1.6 热路径速度诊断（`--profile`）
- 开启 `--profile` 时，按阶段统计每局耗时拆分（`mapgenMs`、`stepTotalMs`、`p95TickMs`、`maxTickMs`、以及按每 600-tick 区间输出 `ticks/s` 衰减曲线，直观暴露中后期寻路/AI 卡顿拐点！）。

---

## 2. 验证与交付标准（必须全部实测通过）

1. 类型检查通过（零报错）：
   ```bash
   pnpm --filter @empire/sim-arena exec tsc --noEmit
   ```
2. 向后兼容默认确定性门禁通过：
   ```bash
   pnpm sim:arena --matches 2 --ticks 600
   ```
3. 实测多核并行 + 极速模式 + 剖析 + JSON 导出 + A/B 对比（并清理任何临时输出文件，禁止污染源码树！）：
   ```bash
   pnpm sim:arena --round-robin --ticks 1200 --fast --workers 8 --profile --json tools/qa-visual/out/arena-test.json
   pnpm sim:arena --round-robin --ticks 1200 --fast --workers 8 --compare tools/qa-visual/out/arena-test.json
   ```
   （测完请删掉 `tools/qa-visual/out/arena-test.json`。）
4. 回复时汇报实测的 **单核 vs 多核提速倍数（`live ticks/s` 与总耗时）**、新增文件行数与全部验收结果，严禁 `git commit`。
