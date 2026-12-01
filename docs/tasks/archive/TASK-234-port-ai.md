# TASK-234 · Rust AI 自主对局

2026-12-01 归档。按 [CIVS.md §6](../../CIVS.md#6-实施顺序) 调整验收，桌面 Rust AI 需要自行经营、升到帝王、交战并运用终局条款。规则引擎的逐 tick 对照由 [TASK-235](TASK-235-fixed-rule-regression.md) 维护。

## 桌面入口

`Engine::new_live` 装载经济、规则、移动和战斗系统，并为配置中的 AI 席位初始化控制器。桌面 `host/match_files.rs` 走这个入口，内置黑林隘道的第二席启用标准 AI。控制器从雾过滤的 `PlayerView` 决策，指令由原有系统按席位顺序执行。历史录像走固定指令入口。

## 原生验收

两例均从黑暗时代、开阔平原 64×64、种子 1000 开局。圣盾为标准难度，苍穹为困难难度。AI 自行采集、兴建和晋升，圣盾在开放外交局第 25,909 tick 达到帝王。全程由 AI 发出指令。

| 对局 | 实测行为 | 原生命令回放 |
| --- | --- | --- |
| 开放外交 | 117 次阵亡后，苍穹提出以 200 金换和平，圣盾在 tick 25,950 接受 | 260 个检查点，边界 25,951 哈希 `2319214840` |
| 锁定外交的征服局 | 投降清理前 210 次阵亡。苍穹在 tick 32,306 投降，圣盾在 tick 32,310 接受，触发征服胜利 | 324 个检查点，边界 32,311 哈希 `886220384` |

两次独立运行各自生成了字节一致的录像。议和与征服用例分别有 19、22 次建造选址被拒，另各有一次资源不足被拒。文明平衡和 AI 的文明专属玩法留待 [TASK-240](../TASK-240-civ-mechanics.md)。

```powershell
cargo test --release -p empire-sim --lib --target-dir target/sim-lane --jobs 6 ai::tests::autonomous -- --ignored --nocapture
cargo clippy -p empire-sim --all-targets --target-dir target/sim-lane --jobs 6 -- -D warnings
```

稳定版 30 项常规模拟核单测和上述两条长测均通过。日志和两条回放由长测写入 `tools/sim-parity/out/native-ai`。

## 移植阶段记录

早期用于定位的 TS 冻结视图覆盖 16 张地图的 640 次开局决策、六国三种子的 1,996 次黑暗时代决策和黑林前 1,800 tick 的 1,080 次决策。冻结视图验证曾对齐 340 次独立决策，黑林一席的 167 次用时约 125 ms（含加载与校验）。这些结果记录迁移过程。交付以正式 Rust 入口的自主行为和原生回放验收为准。
