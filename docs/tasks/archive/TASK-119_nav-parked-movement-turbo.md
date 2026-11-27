# TASK-119: 寻路避障、parked-path 与移动系统极速优化（Nav & Movement Turbo）

- **优先级**: P0（M12-Turbo 解决中后期 17× 降速的第一大瓶颈）
- **指派**: Codex 2 (`packages/sim/src/nav/**` + `packages/sim/src/systems/movement.ts`)
- **验收目标**: V8 Profile 实测显示 `aroundParked` (`10.7%`) + `clearSweep` (`5.9%`) + `MovementSystem.step` (`5.3%`) + `ORCA` (`1.7%`) 合计吃掉中后期 **23.6% CPU**。本任务在不引入任何卡死回归、保持 100% 确定性的前提下，将该部分开销压低 **3× 以上**。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/sim/src/nav/**`
- `packages/sim/src/systems/movement.ts`
- `packages/sim/tests/nav-perf-regression.test.ts`（新增性能/防卡死回归单测）

> **严禁触碰**：`packages/sim/src/engine.ts`、`packages/sim/src/engine/**`、`packages/sim/src/systems/{fog,influence,building-auras,economy,combat,wildlife}.ts`（Codex 1）、`packages/sim/src/ai/**`（Codex 5）、`tools/**`（Codex 4）。

---

## 实测热点与必做优化清单

1. **彻底消除 `aroundParked`（`packages/sim/src/nav/parked-path.ts` + `parked-workspace.ts`）每次调用的堆分配**：
   - 现状问题：每次调用 `aroundParked()` 都新建 `new Map<number, Disc[]>()`、`new Uint8Array(nav.width * nav.height)`（128² 地图 16KB/次！）、`nearTiles` 稀疏数组、`parked` 数组，并且扫描全部 `agents.values()` 计算 `largest`！
   - 优化方案：
     - 在 `ParkedWorkspace` 中持久化复用：
       - **代际戳（generation-stamped）空间栅格**（`cellGen: Uint32Array(W*H)` + 池化 bucket 数组或链式索引，零 `Map` 分配、零 `fill(0)` 清空）；
       - **代际戳 `clearanceGen` + `clearanceFlags` + `nearTiles` 池**（O(1) 递增代际即可开始新搜索，零 `new Uint8Array(W*H)` 分配！）；
       - 复用 `Disc` 对象池与临时坐标对象，消除热循环内的 `{ x, y }` 短命对象分配。
     - `aroundParked()` 接受可选的 `largestRadius` 参数（由 `MovementSystem.step` 直接传入已算好的 `largestRadius`），省去每次扫描全部 `agents.values()`！
     - 为同一 `nav.revision` + `(mask, team, radius)` 的地形净空瓦片标志（`flags & 4`）提供轻量缓存（或利用 `nav.openChunk` 快速跳过整块 16×16 开阔区），避免连续多次搜索重复检测 `(2*pad+1)²` 邻域瓦片。

2. **解决被堵单位每 12 tick 疯狂空转 `aroundParked`（`motion-recovery.ts` + `movement.ts`）**：
   - 现状问题：`movement.ts:302` 只要 `ctx.tick - state.since >= 12` 就触发 `recoverMotion()`，而被森林/建筑/人群彻底堵死的单位每 12 tick 就跑完 **8,192（粗搜）+ 16,384（细搜）= 24,576 次格点扩展** 并返回 `[]`，12 tick 后又重来一次，中后期几十个单位集体把主线程拉垮到 117 ticks/s！
   - 优化方案（100% 确定性，零卡死退化）：
     - 在 `Motion` 状态中记录失败退避（或直接利用已参与哈希的 `state.attempts` + `state.since`！注意：若新增 `Motion` 字段，必须在 `MovementSystem.hashEntity()` 同步写入哈希，保证 100% 确定性重放！）。
     - 渐进退避：前 `2` 次恢复仍保持 `12` tick 敏锐响应（完全不影响门洞穿行、编队靠泊与 `nav-anti-stuck` 测试）；当 `state.attempts >= 3` 且上次 `aroundParked` 失败时，触发间隔渐进放宽（例如 `Math.min(48, 12 * (1 + Math.min(3, state.attempts - 2)))`，且一旦 `ctx.nav.revision` 改变或重新开始移动立即重置退避）。
     - 当 `state.attempts >= 4` 且粗搜 `search(160)` 已耗尽预算仍无可行入口/路径时，直接跳过 16,384 预算的细搜 `search(40)`，回退至 `bypass()` / `findClearancePath()`，避免在彻底封死的口袋里反复做 40 毫瓦片细搜！
     - 保持 `Motion` 对已有 `hashEntity` 字段的完整确定性。

3. **`clearSweep`（`packages/sim/src/nav/clearance.ts`）与 `NavGrid` 热路径提速**：
   - 内联 `pointBoxSq`（无需创建对象），将 `r2 = radius * radius` 提到外层；
   - 大跨度扫描循环中复用坐标变量替代每步新建 `{ x, y }`；
   - 检查 `blockedQuad` / `isWalkable` 热路径是否有不必要的边界分支或冗余除法，在完全等价数学结果的前提下做极简内联优化。

4. **`MovementSystem.step`（`packages/sim/src/systems/movement.ts`）与 `ORCA`（`nav/orca.ts`）降 GC 与减冗余**：
   - 跨 tick 复用 `approachers` 数组与 `crews` 的 `Map` + 数组池（不再每 tick 为每个被采集/被攻打目标重新 `new Map` + `[e.id]`）；
   - `this.occupied` 延迟构造时复用对象池（不再每帧用 `{ ...body, moving: false }` 浅拷贝分配大量临时对象）；
   - 检查 `OrcaSolver.closestVelocity`（V8 Profile 占 **1.7%**）：消除内层循环的数组/对象分配，保持整数/定点数学 100% 等价与确定性。

---

## 工程红线与验收命令
- 100% 确定性：严禁 `Math.random()` / `Date.now()` / `performance.now()`，严格 TypeScript（`strict: true` + `noUncheckedIndexedAccess: true`），单文件 `≤ 600` 行。
- 新增 `packages/sim/tests/nav-perf-regression.test.ts` 验证：
  1. 拥挤森林/门洞/围墙堵死场景下的确定性重放一致性（两次运行 `stateHash` 100% 相同）；
  2. 被堵单位不会在 120 ticks 内重复暴走细搜，但通道打开后立即恢复通行且不卡死。
- 完成后运行全部导航与运动测试确保 **0 回归**：
  ```powershell
  pnpm typecheck
  pnpm --filter @empire/sim build
  pnpm vitest run packages/sim/tests/nav-anti-stuck.test.ts packages/sim/tests/nav-perf-regression.test.ts packages/sim/tests/movement.test.ts packages/sim/tests/sim-determinism.test.ts
  ```
  （同时跑通所有 `packages/sim/tests/*nav*` 测试！）
