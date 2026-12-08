# TASK-277 · 遭遇战大厅：选文明、选对手、选难度

状态：2026-12-08 派发，排在 TASK-276 之后。负责人：Codex 模拟线程。主代理验收。

## 为什么

完整打一局，现在还卡在开局之前。四张首发地图已在 TASK-255 完成，大厅可以选图、选席位数和种子，但：
- 玩家不能选自己的文明。`skeleton_match.rs` 按内容表顺序分配，第一席永远是同一个国家。
- 对手的文明也不能选，不能设成随机。
- AI 一律是 `Standard`。`difficulty.rs` 里的 Casual、Hard、Grandmaster 三档，玩家用不上。

八个文明、六套机制都已上线，玩家却只能玩到其中一个。

## 分段

1. **大厅选项**（`lobby.ps1` 和 `lobby.rs`，沿用现有 WinForms 外观）：
   - 加「你的文明」，八国加「随机」；
   - 每个 AI 席位有自己的文明（八国加「随机」）和难度（休闲、标准、困难、宗师），默认值是随机和标准；
   - 团队图（如双河 2v2）显示队伍分组，不要求能改队伍；
   - 上一次的选择存到 `%APPDATA%` 下的设置文件，下次打开时恢复。
2. **开局接线**（`skeleton_match.rs`）：
   - `SkeletonMatch` 增加 `civs: Vec<Option<String>>` 和 `difficulties: Vec<AIDifficulty>`，`None` 表示随机；
   - 随机用对局种子派生，重放一致；
   - 直启环境变量增加 `EMPIRE_MAP_CIVS=xuanyao_dynasty,random,...` 和 `EMPIRE_AI_DIFFICULTY=standard,hard,...`，加入 `DIRECT_LAUNCH`；
   - 缺省行为与现在完全一致，所有现有基线不变。
3. **难度阶梯验收**（只调 `difficulty.rs` 的参数，不改 AI 结构）：
   - 每个相邻档位用 `sim-arena` 打 8 国轮换 × 3 种子，上一档对下一档胜率 ≥ 70%；
   - 休闲档 12 分钟内不得发起主力进攻，留给新玩家发育时间；
   - 宗师档不允许作弊，仍只读 `PlayerView`；
   - 报告给出四档的平均对局时长、首次进攻时间和胜率表。
4. **双河 2v2 超时**：TASK-255 遗留的 2v2 超时，如果在 TASK-276 修好黑林后仍然出现，就在本单处理，限 AI 侧。

## 文件边界

- **Allowed**：
  - `crates/empire-client/src/host/lobby.*`
  - `crates/empire-host/src/skeleton_match.rs` 及其测试
  - `crates/empire-sim/src/ai/difficulty.rs`、`crates/empire-sim/src/ai/**`（只限阶段 4）
  - `tools/sim-arena-rs/**`、`tmp/task-277/**`
- **Forbidden**：
  - HUD（`crates/empire-hud/**`）和渲染（`crates/empire-render/**`）；
  - 内容数值、霸权参数；
  - `Cargo.toml` 的 profile 和特性。

## 验收

- `cargo test -p empire-host -p empire-sim` 和 `cargo clippy -p empire-host -p empire-sim -p empire-client -- -D warnings`；
- 不设新环境变量的直启和 `pnpm sim:arena --matches 2 --ticks 600` 哈希不变；
- 大厅截图：单人、2v2 各一张；难度阶梯报告存入工单末尾。
