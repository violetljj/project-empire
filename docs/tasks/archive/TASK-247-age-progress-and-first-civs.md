# TASK-247 · 时代进度与圣盾 × 苍穹机制

状态：2026-12-04 随 [TASK-251](./TASK-251-vertical-slice-closeout.md) 验收归档。

状态：进行中，2026-12-03 并入 [TASK-251](./TASK-251-vertical-slice-closeout.md) 的 P0 连续执行（契约 `109f53fe` 已审定，约定见 TASK-251）。原：接在 TASK-246 之后。取代已归档的 [TASK-240](archive/TASK-240-civ-mechanics.md)，其契约审定的六个模块参数沿用。负责人：Codex（模拟与宿主）。依据 [GDD §0.4](../../GDD.md#04-时代进度) 与 [CIVS.md §4.1–§4.2](../../CIVS.md#41-圣盾王国west_europe-以土地养骑士)，通用规则见 [ARCHITECTURE §3.9](../../ARCHITECTURE.md#39-竖切片工单通用规则task-244-至-task-250)。

## 目标

1. **统一时代进度**：每家一个时代进度值，内容包声明它由什么填：繁荣度（TASK-244）、劫掠值、名望、商贸规模，可组合。到阈值后由玩家确认升时代；`AgeBranch` 的分支选择在这一刻发生。
2. **圣盾**：繁荣度填进度；`Estate` 庄园辐射农田与什一税；`AgeBranch` 进城堡时代选骑士团或修道会；`Influence` 只能在影响范围内建造。
3. **苍穹**：劫掠值加食物填进度；`Herd` 畜群繁殖与宰杀，骑兵造价扣马；`Plunder` 劫掠值；`Packable` 建筑收拢成车队、搬走、展开。
4. 机制都落在 TASK-244 的居民与工位、TASK-245 的编队之上。比如庄园加成作用在农田工位的产出上，苍穹骑兵按编队训练、按人头扣马。
5. **宿主视图**：沿用 TASK-240 审定的 HUD `mechanics` 字段，再加时代进度和它的来源构成。
6. **内容数据**：按 [审片意见](../../art/civs/REVIEW.md) 把苍穹的农田、磨坊换成牧场与宰杀点，删掉苍穹的石墙、石门。烽火、落马再上马不在本工单。

## 文件边界

- Allowed：新目录 `crates/empire-sim/src/mechanics/**`、`crates/empire-sim/src/economy/**`（只限挂接点）、`crates/empire-host/**`、`packages/data/src/packs/desktop/**`、`packages/contracts`（只限本工单字段，单独提交）。
- Forbidden：`crates/empire-render/**`、`crates/empire-hud/**`、`crates/empire-sim/src/ai/**`、`packages/sim`。

## 验收

- 场景 `EMPIRE_SCENARIO=two_civs`：同一张图上一边圣盾、一边苍穹，用固定指令带各自升到城堡时代。日志里能数到庄园加成、分支选择、宰杀、劫掠、迁营各至少一次。
- 两国第 10 分钟的状态快照交主代理，检查画面能否认出文明（CIVS §5 第 2 条）。
- 重放两次哈希一致；旧内容包的固定指令对照不回退。
