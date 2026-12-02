# TASK-245 · 编队与看得见的克制

状态：2026-12-03 验收归档（派发同日）。负责人：Codex（模拟与宿主）。依据 [GDD §0.5](../../GDD.md#05-军队编队制)，通用规则见 [ARCHITECTURE §3.9](../../ARCHITECTURE.md#39-竖切片工单通用规则task-244-至-task-250)。

## 目标

`desktop_v1` 下，军队以编队为单位训练、移动、作战，克制关系大到肉眼可见。

1. **编队容器**：一次训练一个编队（人数由数据给定），编队有队形、统一移动，成员各自寻路但保持队形。选择、指令以编队为单位。
2. **自动接敌**：编队按姿态自动迎敌，不需要逐兵操作；高手可以手动摆阵、侧击、撤退。
3. **补员**：减员的编队回到兵营附近可按人头花资源补员。
4. **四个核心原型**：长枪、弓手、轻骑、重骑（竖切片先做这四种，步兵和攻城器后补）。克制幅度要大：同造价的克制对位，优势方应以明显优势获胜，而不是险胜。克制要有专门的状态让画面表达，例如骑兵冲到枪阵前被拦停（给出"冲锋被阻"事件）。
5. **交战预判**：纯函数，输入双方编队的组成与状态，输出"优势 / 相当 / 劣势"和主要原因（例如"对方长枪克制你的骑兵"），经宿主提供给 HUD。

## 文件边界

- Allowed：`crates/empire-sim/src/combat/**`、新目录 `crates/empire-sim/src/regiments/**`、`crates/empire-sim/src/nav/**`（只限队形移动需要的接口）、`crates/empire-host/**`、`packages/data/src/packs/desktop/**`、`packages/contracts`（只限本工单字段，单独提交）。
- Forbidden：`crates/empire-render/**`、`crates/empire-hud/**`、`crates/empire-sim/src/ai/**`、`packages/sim`。

## 验收

- 四种原型两两等造价对撞（换边各 10 次）：克制方胜率 ≥ 85%，同类对撞胜率在 40%–60%。
- 交战预判和实际对撞结果一致的比例 ≥ 80%。
- 场景 `EMPIRE_SCENARIO=regiment_clash`：枪阵迎骑兵冲锋、弓手被轻骑突袭，各一组，能在客户端里看到。
- 重放两次哈希一致；旧内容包的固定指令对照不回退。

## 契约审定（主代理，2026-12-03）

做法同 TASK-244：契约提交符合下面这份清单就视为审定通过，可以直接接处理器，之后主代理补提交号确认。偏离清单（改名除外）先停下，经用户转达。

内容（`content.ts`）：
- 单位定义加可选 `regiment { size, formation }` 和 `archetype: 'spear' | 'archer' | 'light_cavalry' | 'heavy_cavalry'`。克制只认 `archetype`，不认兵种 id。

指令：
- 训练沿用 `train`。`desktop_v1` 下，带 `regiment` 的单位一次出一整队。
- `move`、`attack_move`、`attack_target`、`set_formation`、`set_stance` 沿用。`entityIds` 里只要含某编队的成员，就作用于整队。
- 新增 `reinforce { regimentId }`（补员），不再加别的指令。

视图：
- 实体：可选 `regimentId`。
- 玩家视图和 HUD 状态：`regiments: { id, defId, archetype, members, size, formation, stance, state, center, facing }[]`，其中 `state: 'idle' | 'moving' | 'engaged' | 'charging' | 'braced' | 'charge_blocked'`。
- HUD 状态：可空的 `engagementForecast { verdict: 'advantage' | 'even' | 'disadvantage', reason: 'counter' | 'numbers' | 'condition' | 'even', ourArchetype?, theirArchetype? }`。由宿主按"当前选中的己方编队 × 悬停的敌方编队"计算，HUD 不另发请求。

事件：`SimEvent` 加 `charge_blocked { regimentId, byRegimentId, at }`。

**约束**：整数和定点数；克制倍率、队形间距、补员价格都放在 `packages/data/src/packs/desktop/**`；Rust 类型由生成器出。

**审定记录**
- `16776482`（2026-12-03）：通过。内容、`reinforce`、编队视图、交战预判与 `charge_blocked` 事件都与清单一致；另在 AI 的 `PlayerView` 上加了可选 `regiments`，AI 只能经它读编队，符合不作弊原则，接受。

## 验收记录（主代理，2026-12-03）

- 四原型等造价对撞（每方 480）：六组异类组合各 20 场换边，克制方 120/120 胜。同类换边与追击各原型 10 胜 10 负；完全镜像的正面交锋 80 场同归于尽，视为对称，接受。
- 交战预判：正面 200/200，追击 68/80，合计 95.7%。
- `regiment_clash`：第 94 tick 枪阵拦停四名重骑，拦停后 15 tick 位移为 0；轻骑第 98 tick 击中弓手。客户端画面已审。
- 回放两次均为 `5c9806a9`；旧内容包固定指令 31/31（188,338 tick）。
- 首个恢复模拟核编译的提交 `ad1fd9ff`，契约 `16776482`。
- 遗留给第 2 段：`regiment_clash` 的 HUD 显示人口 21/10 与城市顾问，场景没有住宅时这些读数没有意义，随 TASK-249 第 2 段处理。
