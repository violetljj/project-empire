# Rust 与 TypeScript 模拟核对照

在仓库根目录执行 `node tools/sim-parity/maps.mjs`。脚本用 TypeScript 生成地图，再用同一份内容注册表、模板、地图尺寸和种子独立跑 Rust。比较完整 `MapDocument`，遇到差异时输出首个字段路径和两边的值。计时覆盖各自的地图生成函数。

默认对照覆盖全部 16 个模板。每个模板使用 `0`、`1`、`42`、`-17`、`4294967295` 五个种子，依次匹配 2、3、4、6、8 个玩家。可用 `--template blackwood_pass --seed 42 --players 6` 重跑一例。`--width` 和 `--height` 可覆盖模板默认尺寸。`--repeat` 可在同一进程重复比较。

`node tools/sim-parity/engine-empty.mjs` 使用 TS 生成引擎核心夹具和注册表，输出到 `tools/sim-parity/out/`。它用真实 `SimEngine` 完成开局装配和指令分发，并保留空子系统对局的驻军、迷雾、统计、录像与时钟。夹具记录 600 tick 的 601 个边界哈希以及 100 tick 间隔的录像校验点，便于区分每 tick 的发布边界与录像校验时刻。

```powershell
node tools/job-lock/cli.mjs run --name parity --resource compile -- cargo test -p empire-sim --jobs 8 --lib engine_empty_ts_600 -- --ignored --nocapture
node tools/job-lock/cli.mjs run --name parity --resource compile -- cargo test -p empire-client --jobs 8 --bin empire-client native_match_publishes_consecutive_ticks_on_the_host_clock -- --ignored
```

桌面客户端通过 `EMPIRE_CONTENT_REGISTRY` 和 `EMPIRE_MATCH_CONFIG` 分别读取上述目录生成的 `registry.json` 和 `engine-config.json`，以配置中的第一席位发布视图。省略这两个环境变量时启动黑林隘道，`EMPIRE_FAKE_UNITS` 可启动假会话。

空开局性能使用同一份引擎夹具。先生成夹具并完成构建，等编译和链接结束后再计时。TS 脚本分别采集管线置空与保留驻军、迷雾、统计的核心阶段，Rust 保留核心阶段及排队指令检查。两边均保留录像校验点，预热 200 tick 后采 2,400 tick。阶段探针另跑一轮并校验末哈希，避免探针干扰整 tick 的样本。

```powershell
node tools/sim-parity/engine-empty.mjs
node tools/job-lock/cli.mjs run --name parity --exclusive -- cargo test --release -p empire-sim --jobs 8 --lib opening_80_tps_budget -- --ignored --nocapture --test-threads=1
node tools/sim-parity/engine-profile.mjs
```

经济对照使用 `crates/empire-sim/src/economy/fixtures/trajectory.mjs` 录制八个文明的实际 TS 指令和边界哈希。`economy-profile` 重放同一批指令，并测量经济阶段。定位首差时，`economy-trace.mjs` 会关闭 TS 的自动决策，确认固定指令能复现原边界，然后导出分叉前后两帧的实体、实体哈希和资源余额。

```powershell
node crates/empire-sim/src/economy/fixtures/trajectory.mjs
node tools/sim-parity/economy-trace.mjs tools/sim-parity/out/economy/aurelian_empire.json 11423
node tools/job-lock/cli.mjs run --name parity --exclusive -- cargo run -p empire-sim --jobs 8 --release --example economy-profile -- tools/sim-parity/out/registry.json tools/sim-parity/out/economy/aurelian_empire-boundary-11423.json
```

终局规则的隔离轨迹使用相同地图、席位与指令，两边只推进规则相关阶段。迷雾性能工具则读取 TASK-219 两个实战窗口的视野源和席位状态，计时包含 Rust 迷雾更新，每个未运行迷雾的 tick 计零。

```powershell
node tools/sim-parity/rules.mjs
node tools/job-lock/cli.mjs run --name parity --resource compile -- cargo test -p empire-sim --jobs 8 --lib isolated_rules_match_typescript -- --ignored
pnpm exec tsx --tsconfig tools/sim-profile/tsconfig.json tools/sim-parity/fog-scenes.ts
node tools/job-lock/cli.mjs run --name parity --exclusive -- cargo run -p empire-sim --jobs 8 --release --example fog-profile -- tools/sim-parity/out/fog-blackwood.json tools/sim-parity/out/fog-six-kingdoms.json
```

`math-vectors.mjs` 从 TS 导出 `crates/empire-sim/tests/fixtures/math-vectors.bin` 所用的定点数学对照数据。`trig.mjs` 生成 Rust 三角函数查找表。

### 整局指令带与席位决策

`match-matrix.mjs` 走正式地图、沙盒初始化、六国乱世规则与黑林 3v3 开局。TS 记录每 tick 哈希、指令和原始席位决策。Rust 复用同一份地图、内容注册表和指令带。脚本按先后检查所有边界，遇到首差立即退出该局。`--diagnose` 会复跑首差前缀，输出对应实体、移动哈希和席位资源。诊断阶段可额外传逗号分隔的实体 ID，获得分叉 tick 移动阶段前后的坐标与路点。

```powershell
node tools/job-lock/cli.mjs run --name parity --resource compile -- cargo build --release -p empire-sim --jobs 8 --example economy-profile
$engine = 'target/release/examples/economy-profile.exe'
pnpm exec tsx --tsconfig tools/sim-profile/tsconfig.json tools/sim-parity/match-matrix.mjs --suite maps --engine $engine
pnpm exec tsx --tsconfig tools/sim-profile/tsconfig.json tools/sim-parity/match-matrix.mjs --suite sandbox --engine $engine
pnpm exec tsx --tsconfig tools/sim-profile/tsconfig.json tools/sim-parity/match-matrix.mjs --suite endgame --case 216002 --engine $engine --diagnose
pnpm exec tsx --tsconfig tools/sim-profile/tsconfig.json tools/sim-parity/match-matrix.mjs --suite blackwood --engine $engine
```

地图和沙盒每例默认 600 tick。六国与黑林默认跑到决胜或 45 分钟。用 `--ticks` 缩短，`--recorded-only` 复用对应指令带。输出在 `tools/sim-parity/out/match-matrix/`。黑林使用归档中的玩家操作重新开局，归档校验点的差异单独报告。

## 冻结规则回归门禁

`fixtures/fixed-rules/` 保留已完成逐 tick 对照的 TS 指令带、每个边界的哈希、官方结果和配套内容注册表。基准的地图、规则参数、文明与实体定义一并冻结，桌面版内容更新后仍按定版资料重放。`manifest.json` 记录原始录制文件的 SHA-256，以及 gzip 和解压后 JSON 的长度与 SHA-256。

| 固定场景 | 例数 | 每例 tick 数 |
| --- | ---: | ---: |
| 地图 | 16 | 600 |
| 沙盒 | 11 | 600 |
| 六国 216001、216002、216003 | 3 | 27,706、41,442、48,990 |
| 黑林 3v3 | 1 | 54,000 |

全量覆盖 188,338 tick 和 188,369 个边界。三局六国均重放到官方结算。黑林这份完整录制由归档中的玩家操作在 TS 重新开局生成，同一归档的历史校验点在 tick 100 已有差异。门禁固定的是已完成 TS / Rust 逐 tick 对照的 54,000 tick 重录。

默认通过 job-lock 队列在共享缓存里增量构建 release 回放器（compile，8 jobs），复制本次可执行文件后单独排 sim 票，释放共享 target。内置回放器从标准输入接收指令带，省去 31 份展开文件。指定 `--engine` 走旧版兼容的文件接口。短局和长局各默认 4 路，最多同时 8 例。默认核对初始、每 100 tick 和末尾哈希及官方结算；`--every-tick` 核对每个边界。报告写到 `tools/sim-parity/out/fixed-rules/run-*/`。

`pnpm sim:regress` 即 `--reuse-passed`，仅用于本机迭代。每次仍验证两层 SHA-256 与指令带结构；再按回放程序、执行脚本、注册表、用例、检查密度及 Node 系统环境匹配本地记录。凭据损坏或上次失败则重跑。日志中的 `reused` 不是新执行，`hashChecks` 和 `fresh ticks` 只数本次实跑；凭据不用于证明跨机可信。日常 smart 对模拟源码只跑可复用的短带。直接执行下方不带复用参数的命令和 `pnpm verify` 均实跑，不复用。

长带每推进 3,000 tick 打印一次已完成 tick、总 tick 和耗时。`--progress-every <ticks>` 可调整间隔或在单个短带上显示进度。旧版预编译回放器仍可用于完整校验，进度行由支持该选项的回放器提供。

`pnpm sim:timing` 不启动 Cargo，默认分析最新实跑通过的 `blackwood-blackwood-3v3`（可加 `--case <id>`、`--run <run-目录>` 或 `--json`）。逐段按累计时间做差，按实际 tick 数折算，末段不足整块也可比。历史中位数只计同注册表、tick 数与检查数的最近六次非复用成功用例，可跨二进制、并发负载和套件，并非版本提速结论。新报告拆为 `queueMs`、`buildMs` 和 `replayMs`，`elapsedMs` 为后两项之和；旧报告缺项不会填成零。

```powershell
node tools/sim-parity/fixed-rules.mjs
$engine = 'target/release/examples/economy-profile.exe'
node tools/sim-parity/fixed-rules.mjs --engine $engine --suite short
node tools/sim-parity/fixed-rules.mjs --engine $engine --case endgame-216003 --long-jobs 1
```

`freeze-fixed-rules.mjs --from <录制目录> --out <输出目录>` 用于打包原始录制。每个原始路径见清单的 `source` 字段。日常回归直接读取仓库里的冻结资料。

开局控制器的查验直接向 Rust 席位传入同边界的迷雾 `PlayerView`，与 TS 原始指令对照。已录制指令带负责保持两边进入下一决策时的边界一致。计时从视图已生成后开始，仅统计席位的决策。

```powershell
pnpm exec tsx --tsconfig tools/sim-profile/tsconfig.json tools/sim-parity/match-matrix.mjs --suite maps --case open_plains --ticks 300
$env:EMPIRE_OPENING_TRACE = (Resolve-Path 'tools/sim-parity/out/match-matrix/maps-open_plains-300.json').Path
node tools/job-lock/cli.mjs run --name parity --resource compile -- cargo test -p empire-sim --jobs 8 --lib dark_age_opening_matches_typescript_decisions -- --ignored --nocapture
```

### WASM 固定指令对照

使用与锁文件相同的 [wasm-bindgen 0.2.130](https://github.com/wasm-bindgen/wasm-bindgen/releases/tag/0.2.130)，按原生通道规则构建。`WasmMatch` 接受与 Rust 原生一致的内容注册表、对局配置和 JSON 指令，可读状态哈希、事件和录像。`--with-ts` 从已构建的 TS kernel 重放同一条带，交错测量两者的 `step`。

```powershell
node tools/job-lock/cli.mjs run --name parity --exclusive -- cargo rustc --release -p empire-sim --target wasm32-unknown-unknown --jobs 8 --features wasm --lib --crate-type cdylib
wasm-bindgen target/wasm32-unknown-unknown/release/empire_sim.wasm --target web --out-dir tools/sim-parity/out/wasm
node tools/sim-parity/wasm-check.mjs --with-ts tools/sim-parity/out/wasm/empire_sim.js tools/sim-parity/out/match-matrix/registry.json tools/sim-parity/out/match-matrix/maps-open_plains-300.json
```
