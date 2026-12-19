# 模拟核逐 tick 性能基线

只想找出上次冻结带慢在哪一段，先跑 `pnpm sim:timing`（默认黑林 3v3，支持 `--case`、`--run`、`--json`），不重编、不重跑。[累计时间与分段口径](../sim-parity/README.md#冻结规则回归门禁)只描述旧规则的固定带；下面的原生实战计时才包含桌面 AI 与宿主。

## Windows 原生黑林 8 倍速

在仓库根目录构建，并把下列可执行文件路径指向共享 target。默认选择桌面规则 `desktop_v1`、黑林隘道、种子 1000、4 席 AI 观战和标配阵容，前 1 分钟取基线，64–72 分钟精确采样；中间用同一个模拟快进。全程用优化构建，不带 Bevy。

~~~powershell
node tools/job-lock/cli.mjs run --resource compile --name native-profile-build -- cargo build -p empire-host --example blackwood-phase-profile --profile profiling --jobs 8
node tools/job-lock/cli.mjs run --exclusive --name native-profile-quick -- node tools/sim-profile/native.mjs --engine E:/rtx/target/profiling/examples/blackwood-phase-profile.exe --quick
node tools/job-lock/cli.mjs run --exclusive --name native-profile -- node tools/sim-profile/native.mjs --engine E:/rtx/target/profiling/examples/blackwood-phase-profile.exe
~~~

默认报告在 `tmp/blackwood-phase-profile/`（可用 `--out` 覆盖），包括 `report.md`、`summary.json` 和逐 tick 的 `samples.json`。`--quick` 在相同输入下比较开关计时后的开局／64 tick 哈希。晚局走原生 TickClock 的 8 倍速及赶帧限制；模拟每秒 60 次取样，非消费 tick 不构建视图，但每 tick 的回放记账和事件消耗不变。不包含渲染、WebView 或渲染线程持有快照造成的争用。模拟核只报阶段边界，墙钟读数在宿主，计时不进入状态和存档。

做前后对照时先一次性生成 64:00 存档，后续用同一份存档，不再热身 76,800 tick。存档包含真实 AI、模拟系统及宿主的记忆状态，恢复走正常存档路径。准备时间单独计；`--checkpoint` 测量有 295 秒进程时限，报告记录包含恢复和开局窗口的总墙钟。发布列进一步拆成回放、视图构建、交换和事件。只测 64:00–72:00 时，在 `native.mjs --checkpoint DIR` 后加 `--late`，直接加载存档，不运行开局窗口。

~~~powershell
$env:EMPIRE_OBSERVE = '1'
node tools/job-lock/cli.mjs run --exclusive --name prepare-blackwood64 -- E:/rtx/target/profiling/examples/blackwood-phase-profile.exe --prepare E:/rtx/tmp/task-281/desktop-blackwood64
node tools/job-lock/cli.mjs run --exclusive --name time-blackwood64 -- node tools/sim-profile/native.mjs --engine E:/rtx/target/profiling/examples/blackwood-phase-profile.exe --checkpoint E:/rtx/tmp/task-281/desktop-blackwood64 --out E:/rtx/tmp/task-281/stage0
~~~

Legacy 回归设 `EMPIRE_RULESET=legacy`，使用单独的同规则存档，不能把 Legacy 和桌面存档混测。`--direct-opening` 输出与真实直启相同的初始哈希，不走四席观战参数。

## TypeScript 浏览器版基线

在仓库根目录运行。命令从当前 TypeScript 源码编译内存副本，执行三个场景，打印各阶段与单位规模统计。

```powershell
pnpm exec tsx tools/sim-profile/src/cli.ts --repeat 2 --out tools/sim-profile/out/report.json
```

可用 `--scene blackwood`、`--scene six-kingdoms` 或 `--scene large-battle` 单独复测。`--quick --control` 将各场景缩到开局 64 个 tick，用独立的无计时版本验证末状态哈希。`--control` 也可对完整窗口复测，用其总时间估计计时开销。`pnpm exec tsc -p tools/sim-profile/tsconfig.json` 单独检查工具的 TS 类型。

## 场景与采样

| 场景 | 开局 | 计时 tick（左闭右开） |
| --- | --- | --- |
| 黑林隘道 3v3 | 原录像的 seed 1000、160×160、六个宗师席位，重跑 AI 并复用人工输入，包括首 tick 交权。报告同步核对历史录像的校验点。 | `[4780, 9580)`，在 7180 前后各 2 分钟 |
| 六国乱世中局 | 大厅 `midgame` 预设，seed 202611、80×80、五个标准 AI 席位。按 Worker 流程临时托管本地主席完成快进后交还。 | `[4800, 10800)`，快进 4 分钟后测 5 分钟 |
| 帝王双桥决战扩编 | seed 1024，沿用 96×96 双桥沙盒的原有布局与开局攻击命令，给双方各补 384 人，开局合计 1152 人。 | `[0, 1800)`，开局攻桥 90 秒 |

预跑期间按 Worker 快进节奏清掉展示事件。计时保留正常录像和统计开销，按 4 倍速、已启用帧同步且渲染端及时确认的节奏，每 8 tick 构建一份席位 0 的增量快照。初始全量快照在计时前构建。计时覆盖模拟和增量快照构建，浏览器消息传输、渲染和计时器调度在采样边界之外。

## 口径

- `hooks.ts` 里的挂点通过 AST 找到准确的函数和方法，在内存副本里加入计时包装。嵌套阶段的时间归入最内层。`spatial-index` 计共享 `SpatialHashGrid` 的清空、更新、删除和半径查询，包括 ORCA 与战斗调用它的时间。各系统专用索引的耗时归入该系统。`other` 包括未挂点的系统、管线编排与计时开销。
- `ai-context` 包括构建迷雾过滤的玩家视图、公共实力评估、记忆和框架准备。微操、战术、战役、外交与终局按 TASK-234 拆分。`victory-diplomacy` 计的是权威模拟处理，`ai-diplomacy-endgame` 计的是 AI 生成决策。
- 每阶段对整个窗口统计均值、P50、P99、最大值。阶段未运行的 tick 记为 0，百分位取排序后向上取整的位置。`total` 是每 tick 整段墙钟时间，等于各阶段耗时之和。
- `unitCurve` 按 tick 开始时的存活单位数分入每 25 个一档，每档报告样本数与时间分布。曲线包含行军、交火和伤亡带来的负载变化。
- 4 倍速预算为 `1000 / (20 × 4) = 12.5 ms/tick`。`budget` 包含超限 tick 数、达标率和实测吞吐。
- `--repeat 2` 从相同输入创建两套独立模拟，每 16 tick 交替推进，每块轮换先后顺序。同一个 tick 区间在相邻时段测量，减少整轮之间的机器负载漂移。每套独立保留原有完整窗口，末状态哈希和单位数统计须一致。报告分别列出总时间均值、P50、P99 的 `max/min − 1` 偏差，验收口径为总时间均值小于 10%。各运行的最大值保留原始尖峰。

Rust 基线沿用同一场景、seed、窗口、存活单位口径和增量视图发布频率。以各阶段独占时间统计，保留冷启动窗口和所有超预算采样。
