# TASK-244 · 居民与工位：经济底盘

状态：2026-12-03 验收归档（最终提交 `873fa55c`）。负责人：Codex（模拟与宿主）。依据 [GDD §0.3](../../GDD.md#03-城市与劳动)，通用规则见 [ARCHITECTURE §3.9](../../ARCHITECTURE.md#39-竖切片工单通用规则task-244-至-task-250)。

## 目标

`desktop_v1` 规则集下，城市自己运转：玩家只规划建筑，居民自己生、自己上工、遇袭自己躲。

1. **居民由住宅生出**：住宅有空位、粮食库存为正时，按数据给定的间隔长出居民；城镇中心不再训练村民。
2. **自动上工**：每座生产建筑声明工位数；空闲居民按优先级和距离自动就近上岗。指令：设置某建筑的工位数、设置优先级。
3. **征召**：指令把指定范围内的居民转为民兵或修墙工，对应工位停工；解散后回原岗。
4. **遇袭避难**：敌军接近时居民自动进最近的可避难建筑，威胁解除后回岗（复用 `economy/shelter.rs`）。
5. **轻物流**：搬运者实际行走交货；离仓储点越近周转越快，相邻摆放给加成。路被堵或搬运者避难时，只让那一座建筑减产或停产，不连锁。不做多级中间品。
6. **住宅升级与需求**：住宅按需求满足度逐级升级（三级），提高容量与税收。需求首批三项：粮食充足、靠近市集、有防护（城镇中心、塔楼或城墙覆盖）。全城得出一个**繁荣度**，供 TASK-247 的时代进度使用。
7. **宿主视图**：每座建筑的工位占用、居民数、住宅等级、全城需求缺口列表和繁荣度。

## 文件边界

- Allowed：`crates/empire-sim/src/economy/**`（新逻辑建议放在 `economy/residents/`）、`crates/empire-host/**`、`packages/data/src/packs/desktop/**`、`packages/contracts`（只限本工单字段，单独提交）。
- Forbidden：`crates/empire-render/**`、`crates/empire-hud/**`、`crates/empire-sim/src/ai/**`、`packages/sim`。

## 验收

- 场景 `EMPIRE_SCENARIO=city_life`：一份固定指令带建出圣盾的小城镇（住宅、农田、伐木场、矿场、市集），之后无人操作 10 分钟，居民数稳定增长、工位按优先级填满，至少一座住宅升到三级。
- 同一场景在第 5 分钟让一队敌兵袭击：居民避难、生产暂停；敌兵撤走后居民回岗，人口在数据给定的时间内恢复到袭击前水平。
- 重放两次哈希一致；旧内容包的固定指令对照不回退。

## 契约审定（主代理，2026-12-03）

**入口**：主代理就是本仓库的 Claude 会话，由用户转达。审定结论只记在本节，不另开渠道。

**预审定的形状**：契约提交符合下面这份清单，即视为审定通过，可以直接接处理器。之后主代理在本节补一行提交号确认，Codex 不必等这一行。偏离清单的字段或指令（改名除外），先停下，经用户转达给主代理。

指令（`commands.ts`，snake_case，和现有指令同一风格）：
- `set_worker_slots { buildingId, slots }`：slots 不超过数据给定的上限。
- `set_work_priority { buildingId, priority: 'low' | 'normal' | 'high' }`
- `draft { center, radius, role: 'militia' | 'repair' }`：返回的征召组 id 写进视图。
- `disband { draftGroupId }`
- 复用已有的 `toggle_auto_shelter`，不新增避难指令。

视图（`snapshot.ts` 的实体视图与玩家视图，全部可空或可选，旧规则集下不出现）：
- 建筑：`workers { assigned, slots, priority }`、`output: 'normal' | 'slowed' | 'stopped'` 加停产原因 `'blocked' | 'sheltered' | 'no_workers'`。
- 住宅：`residents`、`capacity`、`houseTier: 1 | 2 | 3`、`unmetNeeds: ('food' | 'market' | 'protection')[]`。
- 居民：`residentState: 'idle' | 'working' | 'hauling' | 'drafted' | 'sheltered'`。
- 玩家：`prosperity`（千分比整数）、`needGaps: { need, houses }[]`、`residentCounts`（按上面五种状态计数）。
- 内容包与 `MatchConfig`：`ruleset: 'legacy' | 'desktop_v1'`，缺省为 `legacy`。

**约束**：所有数值是整数；居民和住宅的参数只放在 `packages/data/src/packs/desktop/**`；Rust 类型由生成器出，不手写。

**审定记录**
- `8d9bef32`（2026-12-03）：通过，四条指令和全部视图字段与清单一致。没有 TS 版 `MatchConfig`，`ruleset` 落在内容包和 `ReplayDocument` 上，缺省为旧规则，主代理接受。`ai/**` 内只有为穷尽匹配和结构体补字段的 7 行机械改动，不算越界。
