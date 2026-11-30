# Rust 与 TypeScript 模拟核对照

在仓库根目录执行 `node tools/sim-parity/maps.mjs`。脚本用 TypeScript 生成地图，再用同一份内容注册表、模板、地图尺寸和种子独立跑 Rust。比较完整 `MapDocument`，遇到差异时输出首个字段路径和两边的值。计时覆盖各自的地图生成函数。

默认对照覆盖全部 16 个模板。每个模板使用 `0`、`1`、`42`、`-17`、`4294967295` 五个种子，依次匹配 2、3、4、6、8 个玩家。可用 `--template blackwood_pass --seed 42 --players 6` 重跑一例。`--width` 和 `--height` 可覆盖模板默认尺寸。`--repeat` 可在同一进程重复比较。

`node tools/sim-parity/engine-empty.mjs` 使用真实 TS 引擎生成开局、指令、录像和视图夹具，输出到 `tools/sim-parity/out/`。未注册的子系统阶段为空，保留驻军、迷雾、录像和比赛统计。以下两条分别核对 600 tick 的 601 个边界和桌面宿主的 20 TPS 发布。

```powershell
cargo test -p empire-sim --lib --target-dir target/sim-lane --jobs 6 engine_empty_ts_600 -- --ignored
cargo test -p empire-client --bin empire-client --jobs 6 native_match_publishes_consecutive_ticks_on_the_host_clock -- --ignored
```

`math-vectors.mjs` 从 TS 导出 `crates/empire-sim/tests/fixtures/math-vectors.bin` 所用的定点数学对照数据。`trig.mjs` 生成 Rust 三角函数查找表。
