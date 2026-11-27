# TASK-093 — 寻路与避障终极升级：彻底根治卡位与抖动

> **负责线**：Codex 1  
> **文件写入边界（严格零重叠）**：
> - `packages/sim/src/nav/**`
> - `packages/sim/src/systems/movement.ts`
> - `packages/sim/tests/nav-anti-stuck.test.ts`（新建专项回归压测）
> - 严禁修改 `packages/sim/src/mapgen/**`、`packages/sim/src/ai/**`、`packages/sim/src/engine.ts` 或 `packages/client/**`。

---

## 1. 背景与实机诊断根因

实机游玩反馈「寻路算法还是容易卡位置」。结合 `movement.ts`、`orca.ts`、`contact.ts`、`parked-path.ts`、`clearance.ts`、`building-approach.ts` 深度审计，已定位出 5 个核心卡位根因：

1. **ORCA × 地形切面「一票否决硬刹死锁」**：`OrcaSolver` 不感知静态墙/树/建筑角，避让友军时输出斜切障碍的速度，`terrainVelocity()` 仅尝试 `v / vx / vy` 三个方向，贴角即硬刹清零 `{0, 0}`，随即被 `resolveContacts()` 沿碰撞图链式刹停整排部队。
2. **静止友军如同混凝土柱子（无 Cooperative Yielding）**：闲置站岗的兵、挡在窄林口/矿脉口/城门边的村民完全不让路，仅靠移动单位单方面硬绕，在 1–2 格通道内极易完全堵死。
3. **脱困反应过慢（`state.since >= 26` = 1.3s）且容易左右振荡**：`bypass()` 仅按 `attempts % 2` 机械翻边，容易绕一下又弹回原障碍；`changedJob`（`movement.ts:455`）只要目标位置变动 1 毫瓦片就重算路线并重置 `state.since` 和 `state.escape`，导致追击/作业单位永远触发不了脱困。
4. **终点到达判定过于苛刻（`dist <= Math.min(24, a.speed)` = 0.024 格）**：群体编队移动到建筑/树林附近时，后排单位即使紧挨着同组已停稳的友军，也永远无法碰到精确的 `0.024` 格目标点，陷入死蹭前排与反复 26-tick 重算循环。
5. **近战围攻建筑 & 大体积单位挤槽**：`buildingAttackPath()` 按距离排序易把多名近战堆向同一面同一点；大半径单位（骑士/冲车/投石机 `radius 380..520`）在拐角、窄口和 192×192 / 224×224 大图跨图行军时仍易碰壁或耗时偏高。

---

## 2. 核心设计目标（赋予充分算法自由度）

请在严守 **100% 整型定点确定性（零 `Math.random` / 零非确定性遍历）**、**零穿模（不穿透建筑/树林/单位重叠）** 与 **不破坏 `navigation.test.ts` 210 人过门不变量** 的前提下，全权设计并落地更丝滑的寻路与避障系统（优先拆出职责清晰的 `nav/` 辅助模块，保持单文件 `≤ 600` 行）：

1. **静止友军主动礼让（Cooperative Yield Nudge）**：
   - 当移动单位在窄道/资源口/集结区被同阵营静止闲置（或非战斗站岗）友军阻挡且减速受阻时，向挡路友军施加短暂、确定性的切向/侧向微移让路（保证不侵入墙体、不取消其原有工作或守卫姿态、让出通道后即刻停稳）。
2. **地形感知多角度切线滑行（Terrain-Aware Multi-Angle Sliding）**：
   - 升级 `terrainVelocity()`：当首选速度 `v` 撞到障碍时，除轴向滑行外，按偏转角由小到大尝试定点数旋转切线方向（如 ±25°/±50°/±75°/±90°，左右优先顺序结合目标方向与确定性侧偏），并保留足够切向速度分量，使单位沿建筑外缘、树林凹角、崖边如水流般平滑溜过而非原地急刹。
3. **快速分级脱困 + 防振荡记忆（Fast Tiered Recovery）**：
   - 缩短无进展脱困阈值（如从 `26` ticks 降至 `10–12` ticks，同时区分排队过门 `ChokeTraffic` 正常等候与真实卡位）；
   - 记录近期绕行方向偏好，防止左右反复抽搐；连续脱困失败时优雅升级至局部绕行 `aroundParked` → 更换工作/攻击泊位 → `findClearancePath` 重规划。
4. **群体到达松弛（Group Arrival Relaxation）**：
   - 当单位处于行军最后一小段（`waypoints.length === 1`）且距离编队目标已足够近（或紧邻同组已停稳的友军无法再靠近、连续多 tick 零进展）时，顺滑判定入位停稳并结束死蹭（注意：采集/建造/维修/攻击等必须贴边交互的作业仍需保证在交互/攻击距离内！）。
5. **追击/作业路径防抖 + 围城四面分槽**：
   - `changedJob` 加入合理滞回阈值（如目标位移超过阈值或当前首段路线已失效才重算，且正在执行有效 `escape` 脱困时不粗暴清空脱困状态）；
   - 近战围攻建筑时参考附近已有友军/同目标围攻者，自动将进攻泊位分散到建筑可接近的四面空闲边缘，彻底避免 10 个剑士挤在城堡同一角互卡。
6. **224×224 超大地图寻路性能与稳健性**：
   - 确认 `HpaPathfinder`、`FlowField`、`clearance-path` 在 `224×224` 大图下无爆内存、无超慢退化（长距离跨图路径单次耗时 `< 3ms`）。

---

## 3. 验收标准（达标即交付，不钻牛角尖）

1. 新建 `packages/sim/tests/nav-anti-stuck.test.ts`，覆盖并全部通过以下高发实机折磨场景：
   - **窄林/建筑 2 格巷道双向对穿**：两队（各 8 人）迎面互穿 2 格通道，规定时间内 100% 通过零永久卡死；
   - **闲置友军堵口礼让**：闲置村民/步兵堵住 1.5–2 格窄口，后方部队移动指令能推开/礼让顺利通过；
   - **凹槽多村民采矿/伐木**：6–8 名村民同时采集凹形树林/矿脉并往返交货，零永久僵直且持续产出资源；
   - **大群体挤向角落建筑**：25 名混编步骑框选移动到建筑拐角，全员顺滑落位停稳、不持续无限抽搐蹭墙；
   - **10 名近战围攻 4×4 建筑**：自动分槽贴边围打，全部进入攻击状态零外圈发呆；
   - **224×224 超大地图跨图寻路**：长距离寻路成功、快速且 **100% 确定性重放哈希一致**。
2. 必跑验证全绿：
   - `pnpm --filter @empire/sim exec tsc --noEmit`
   - `pnpm exec vitest run packages/sim/tests/navigation.test.ts packages/sim/tests/nav-anti-stuck.test.ts packages/sim/tests/living-gather.test.ts packages/sim/tests/m8-anti-clipping-and-ai.test.ts`
   - `pnpm sim:arena --matches 2 --ticks 600`（100% DETERMINISTIC）
