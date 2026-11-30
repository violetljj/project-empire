# Rust 与 TypeScript 模拟核对照

在仓库根目录执行 `node tools/sim-parity/maps.mjs`。脚本用 TypeScript 生成地图，再用同一份内容注册表、模板、地图尺寸和种子独立跑 Rust。比较完整 `MapDocument`，遇到差异时输出首个字段路径和两边的值。计时覆盖各自的地图生成函数。

默认对照覆盖全部 16 个模板。每个模板使用 `0`、`1`、`42`、`-17`、`4294967295` 五个种子，依次匹配 2、3、4、6、8 个玩家。可用 `--template blackwood_pass --seed 42 --players 6` 重跑一例。`--width` 和 `--height` 可覆盖模板默认尺寸。`--repeat` 可在同一进程重复比较。

`node tools/sim-parity/engine-empty.mjs` 使用 TS 生成引擎核心夹具和注册表，输出到 `tools/sim-parity/out/`。它用真实 `SimEngine` 完成开局装配与指令分发，仅把该实例的子系统管线替换为空函数，保留录像、校验点和 tick 推进。夹具记录 600 tick 的 601 个边界哈希以及 100 tick 间隔的录像校验点，便于区分每 tick 的发布边界与录像校验时刻。

`math-vectors.mjs` 从 TS 导出 `crates/empire-sim/tests/fixtures/math-vectors.bin` 所用的定点数学对照数据。`trig.mjs` 生成 Rust 三角函数查找表。
