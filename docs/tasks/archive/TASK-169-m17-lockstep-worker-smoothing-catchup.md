# TASK-169：M17 帧同步 Worker 运行时升级 — 20 Hz 平滑分帧播放 · 重连极速追帧 · 暂停/倍速与防分叉自检

> **负责线**：Codex 2  
> **所属里程碑**：M17（联网联机体验全面升级）  
> **前置契约**：`@empire/contracts`（`packages/contracts/src/multiplayer.ts`）已由主控锁定并编译完成。  
> **核心目标**：根治联机模式下“每 150ms 一次性爆跑 3 tick 导致画面一卡一顿”的顽疾，升级为丝滑的 20 Hz 逐 tick 平滑消费；实现断线重连后的无渲染极速追帧（保证重连方与在线方 `stateHash` 100% 比特一致）；全面接入每包自适应 `bundle.ticks`、房主暂停/倍速控制与不同步诊断录像导出。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改 / 新增以下文件，**严禁触碰边界外任何文件**（特别是 `packages/contracts/`、`tools/mp-server/`、`packages/client/src/net/`、`packages/client/src/ui/`、`packages/client/src/app/`）：

- **修改**：
  - `packages/client/src/worker/lockstep-runtime.ts`
  - `packages/client/src/worker/sim.worker.ts`（注意控制行数，不得超过 `800` 行红线！）
- **新增**：
  - `packages/client/tests/lockstep-runtime.test.ts`

---

## 2. 必须实现的四大核心能力

### 2.1 P0：20 Hz 平滑逐 Tick 播放缓冲（根治 6.6 Hz 突发卡顿！）
- **现状问题**：`lockstep-runtime.ts:56-60` 每次收到 1 个 `turn_bundle` 就在同 1 毫秒内同步 `for (i = 0; i < 3; i++) advance()`，单位坐标一下子跳 150ms 然后僵住 150ms 等下一包，肉眼观感明显不如单人流畅。
- **改造方案**：
  1. 在 `LockstepRuntime` 中维护一个轻量的**待播放包队列**（`queue: LockstepTurnBundle[]`）与当前正在播放包的剩余 tick 游标（`activeBundle` / `activeTickOffset` / `activeBundleTicks`）：
     - `enqueue(bundle: LockstepTurnBundle)`：校验 `bundle.turn === expectedEnqueueTurn` 与连续性，入队（忽略已应用旧回合）；
     - `stepOneTick(advance, onHash): boolean`：每次只推进 **1 个逻辑 tick**！仅在当前包的 `offset === 0` 时注入 `bundle.commands`（过滤 `debug_*`），其余 tick 传 `[]`；支持每包动态步长 `const ticks = bundle.ticks ?? this.turnTicks`；每逢 `engine.tick % 30 === 0` 触发 `onHash(tick, computeStateHash())`；当一个包跑完 `ticks` 后平滑切换到队列下一包。
     - 保留原有同步 `apply(bundle, advance, onHash)` 方法（等价于 `enqueue` 后循环 `stepOneTick` 跑完该包），确保向后兼容且可用于追帧！
     - 暴露只读属性 `queuedTicks: number`（队列剩余未执行总 tick 数）供 Worker 自适应调速。
  2. 在 `sim.worker.ts` 中为 `lockstep` 挂载独立轻量播放调度器（`scheduleLockstepPlayback()`）：
     - 正常状态下，按 `SIM_TICK_MS / lockstepSpeed`（如 `1× = 50ms`，`1.5× = 33.3ms`，`2× = 25ms`）每隔 1 拍消费 1 tick 并推送 `snapshot`；
     - **抗网络抖动微调**：当 `queuedTicks > currentTurnTicks + 2`（网络抖动积压了 ≥2 个包）时，自动将单拍间隔轻柔缩短至 `~0.75×`（积压严重 `> 12 ticks` 时进一步缩短至 `~0.4×`）快速平滑追平缓冲，绝不硬跳帧也不无限堆积延迟！
     - 当收到 `{ type: 'match_control', paused, speed }` 消息时：
       - 更新 `lockstepSpeed = speed`、`lockstepPaused = paused`；
       - `paused === true` 时停止消费新 tick（保留已入队包不丢弃）；`paused === false` 时立即恢复 20 Hz 平滑播放。

### 2.2 P0：断线重连无渲染极速追帧（Fast-Forward Catch-Up）
1. **严格复用初始席位构建 Tick-0 引擎**：
   - `LockstepRuntime` 构造函数支持可选第 3 参数 `initialSeats?: NetSeatState[]`（当存在时，使用 `initialSeats` 构建开局 `SimEngine` 的玩家/AI 阵容，保证哪怕中途有人断线转 AI，重连者在 tick 0 建出来的初始世界也与所有人 100% 比特一致！）。
2. **支持 `init_lockstep` 携带 `initialSeats` 与 `catchUpBundles`**：
   - 扩展 `sim.worker.ts` 的 `ClientToWorkerMsg`：
     - `init_lockstep`: 增加可选 `initialSeats?: NetSeatState[]`、`catchUpBundles?: LockstepTurnBundle[]`、`paused?: boolean`、`speed?: number`；
     - 新增 `match_control`: `{ type: 'match_control'; paused: boolean; speed: number }`；
     - 扩展 `WorkerToClientMsg`：新增 `{ type: 'lockstep_catchup'; done: number; total: number }`（向主线程汇报追帧进度，如每追 40 个回合回报一次）！
   - 当 `init_lockstep` 带有 `catchUpBundles`（长度 `> 0`）时：
     - 先发 `postReady()`（或先极速批量应用所有 `catchUpBundles`，每 40 包向主线程发一次 `lockstep_catchup` 进度，**中间不发任何 3D 渲染 snapshot**，纯 CPU 跑满，通常几百回合只需几十到几百毫秒！）；
     - 追帧期间**不上报中间历史 `hash_report`**（避免向服务端刷屏几百条旧 tick 哈希），追完最后一个包后立即推送 1 帧最新 `snapshot` 并开启正常 20 Hz 播放！
     - 追帧结束后如果在追帧期间又到达了新 `turn_bundle`，无缝入队紧接播放。

### 2.3 P1：服务端注入托管指令的确定性兼容
- 现在服务端会把 AI 接管 / 人类重连夺回控制权的 `set_player_autopilot` 指令直接写进 `turn_bundle.commands`。
- `LockstepRuntime` 需确保：
  - `bundle.commands` 中的 `set_player_autopilot` 正常透传给 `engine.step(commands)` 执行（不被过滤，仅过滤 `debug_*`）；
  - 保留 `replaceDisconnectedSeat()` 兼容接口，但仅当收到旧式 `player_disconnected { replacedByAI: true }` 且未由服务端注入时作为保守兼容，避免重复注入（最好加一个简单幂等判断或在 `sim.worker.ts` 中对 `replacedByAI: false` 不注入 AI 托管！注意：**宽限期 `replacedByAI: false` 绝对不能切 AI**！）。

### 2.4 P1：不同步诊断录像导出支持
- 确认联机模式在 `sim.worker.ts` 中收到现有 `export_replay` 请求时，能正常导出包含完整确定性指令历史与规则的 `ReplayDocument`（供 `TASK-170` 前端在 `desync_detected` 时一键导出、直接丢进 `pnpm replay:doctor` 定位分叉 tick！）。

---

## 3. 验收命令与汇报要求

```powershell
pnpm typecheck
pnpm vitest run packages/client/tests/lockstep-runtime.test.ts
pnpm --filter @empire/client build:vite
```
请在 `packages/client/tests/lockstep-runtime.test.ts` 中至少验证：
1. **双端实时跑 + 第 2 人断线转 AI + 第 2 人通过 `initialSeats + bundles` 重连追帧并夺回控制权**，三方最终 `stateHash` 100% 比特一致；
2. **动态变步长包序列（如 `ticks: 2 → 4 → 3`）** 在突发执行与 20 Hz 逐 tick 平滑消费下产生 100% 相同 `stateHash`；
3. 追帧 `fastForward` 正确跳过旧包并拒绝乱序包。

完成后简洁汇报改动文件与验证结果。
