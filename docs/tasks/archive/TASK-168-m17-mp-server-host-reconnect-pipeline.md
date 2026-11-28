# TASK-168：M17 联机中继服重塑 — 房主主控权威 · 断线宽限与确定性重连 · 多回合流水线与自适应步长 · 单端口托管

> **负责线**：Codex 1  
> **所属里程碑**：M17（联网联机体验全面升级）  
> **前置契约**：`@empire/contracts`（`packages/contracts/src/multiplayer.ts`）已由主控锁定并编译完成，可直接导入使用全部 v2 协议消息与字段。  
> **核心目标**：将 `tools/mp-server` 升级为真正适合与朋友公网稳定开黑的联机房间服：严格房主主控权限、30 秒断线宽限 + 100% 确定性重连追帧、2 回合流水线缓冲 + 自适应步长、以及单端口静态文件 + WebSocket 同服托管（`pnpm mp:host`）。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改 / 新增以下文件，**严禁触碰边界外任何文件**（特别是 `packages/contracts/`、`packages/client/`）：

- **修改**：
  - `tools/mp-server/src/room-manager.ts`（保持职责清晰 `≤ 450` 行）
  - `tools/mp-server/src/ws-server.ts`
  - `tools/mp-server/src/server.ts`
  - `tools/mp-server/src/cli.ts`
  - `tools/mp-server/tests/lockstep-server.test.ts`
  - `package.json`（仅新增 `"mp:host": "tsx tools/mp-server/src/cli.ts --static packages/client/dist"` 一行，不得改动其他脚本）
- **新增**：
  - `tools/mp-server/src/room-lockstep.ts`（建议 `≤ 320` 行：回合流水线调度、指令日志保存、自适应步长计算、断线宽限暂停与服务端注入确定性 `set_player_autopilot` 指令）

---

## 2. 必须实现的五大核心能力

### 2.1 严格的房主主控权威（Server-Authoritative Host Governance）
1. **房主独占操作（服务端强制校验，非房主一律返回 `forbidden` 错误）**：
   - `update_room_config`（地图/尺寸/胜利/出生分布/时代/资源/迷雾/人口/停战/四季/外交锁/lockTeams/adaptiveSync/reconnectGraceSec/turnTicks）；
   - `resize_room`（大厅阶段动态调整 2–8 席位；若缩容会裁掉已有真人席位，拒绝并返回明确中文提示）；
   - `kick_seat`（大厅阶段踢除指定非房主真人席位：向被踢者发送 `{ type: 'kicked', reason: '你已被房主请出房间。' }` 并断开其房间归属，广播最新 `room_state`）；
   - `transfer_host`（将房主权限移交至另一位已连接的真人席位，并广播 `room_state`）；
   - `update_seat` 中对 AI/空位席位的 `occupant` / `aiDifficulty` / `civId` / `team` 修改；
   - **队伍锁定（`config.lockTeams`，默认 `true`）**：当 `lockTeams === true` 时，**仅房主可修改任何席位（包括其他真人）的 `team`**，普通队员尝试改自己或他人队伍一律返回 `forbidden`（「当前由房主统一分配队伍」）；当 `lockTeams === false` 时允许队员改自己的 `team`；
   - **普通队员在大厅内仅可修改**：自己的 `civId`、自己的 `ready` 状态（以及 `lockTeams === false` 时自己的 `team`）；
   - **防暗改规则**：每当房主修改 `update_room_config` 或调整其他真人队伍时，自动把其他已准备队员的 `ready` 重置为 `false`（房主开局前需大家重新确认，或在 `room_state` 中清晰同步）。
2. **局内房主主控（`phase === 'playing'`，非房主一律返回 `forbidden`）**：
   - `set_match_pause`：房主随时暂停/继续对局（暂停时停止回合超时倒计时、广播 `match_control { paused: true, pauseReason: 'host', speed }`，恢复时广播 `match_control { paused: false, speed }` 并重启回合超时）；
   - `set_match_speed`：房主统一切换局内倍速（`1 | 1.5 | 2`），广播 `match_control` 给所有客户端同步节奏；
   - `force_ai_takeover`：当有队员断线处于宽限等待暂停中，房主可一键立即将该席位交给 AI 并继续对局，无需干等 30 秒。

### 2.2 100% 确定性断线宽限与指令日志重连（Zero-Desync Reconnect）
1. **私密 `reconnectToken`**：每位真人建房/入房时，服务端生成独立 `randomUUID()` 存放在服务端席位映射中（**严禁暴露在广播的 `NetSeatState` 中**），仅在私发给本人的 `room_state` / `match_started` / `reconnect_snapshot` 的顶层 `reconnectToken` 字段下发。
2. **完整回合日志 + 初始席位快照**：
   - 对局开始时保存 `initialSeats` 深拷贝（记录 tick 0 时刻各席位的 `occupant`/`civId`/`team`/`aiDifficulty`，保证重连方构建的初始 `SimEngine` 与全场完全比特一致）；
   - 完整保存每个已广播的 `turnBundles: LockstepTurnBundle[]`（从 `turn 0` 到最新回合）。
3. **两阶段断线处理 + 服务端注入确定性托管指令（关键！）**：
   - **关键不变量**：AI 接管与人类重连夺回控制权**必须作为标准 `set_player_autopilot` 指令由服务端直接注入下一个 `turn_bundle.commands`**，确保全员与后续重连追帧方在完全相同的 tick 执行，**100% 杜绝重连分叉**！
   - **阶段 A（宽限暂停期，`reconnectGraceSec > 0` 且还有其他在线真人）**：
     - 真人断线时，保留其 `reconnectToken` 与席位，不立刻判死；标记 `seat.connected = false`，广播 `player_disconnected { seatIndex, replacedByAI: false, graceRemainingMs }`；
     - 自动将房间置为 `paused = true, pauseReason = 'reconnect'` 并广播 `match_control`，同时挂上宽限倒计时定时器（以及定期心跳更新或让客户端按 `pauseRemainingMs` 倒计时）。
   - **阶段 B（宽限到期 或 房主触发 `force_ai_takeover` 或 `reconnectGraceSec === 0`）**：
     - 标记 `seat.aiReplaced = true`（保留其 `reconnectToken`，允许稍后仍可重连回来！）；
     - 将 `{ type: 'set_player_autopilot', playerId: seatIndex, enabled: true, mode: 'full', difficulty: seat.aiDifficulty }` 排入待注入系统指令队列，写入下一个 `turn_bundle.commands`；
     - 广播 `player_disconnected { seatIndex, replacedByAI: true }`，若无其他等待重连者且非房主手动暂停，则自动解除暂停（`match_control { paused: false, speed }`）并调用 `advanceIfReady()` 立即恢复推进！
   - **重连流程（`reconnect_room`）**：
     - 校验 `roomCode`、`reconnectToken` 与协议版本；若房间存在且匹配到原席位：
       - 若原旧 socket 仍未关，先干净解绑旧 session；
       - 绑定新 session、恢复 `seat.connected = true`、取消该席位宽限计时器；
       - 若之前已被 AI 接管（`seat.aiReplaced === true`），置 `seat.aiReplaced = false` 并将 `{ type: 'set_player_autopilot', playerId: seatIndex, enabled: false, mode: 'full', difficulty: seat.aiDifficulty }` 排入下一回合系统指令，让玩家无缝拿回操作权！
       - 发送 `reconnect_snapshot { room, initialSeats, yourSeatIndex, reconnectToken, bundles, currentTurn }` 给重连者，并向全房广播 `player_reconnected { seatIndex, name }` 与最新 `room_state`；
       - 若因此所有在线真人都已就位且之前是 `pauseReason === 'reconnect'`，自动解除暂停并发出 `match_control`！

### 2.3 多回合输入流水线（`pipelineDepth = 2`）+ 自适应步长（`bundle.ticks`）
1. **2 回合输入流水线**：
   - `start()` 时在 `room.state.pipelineDepth = LOCKSTEP_PIPELINE_DEPTH`（`2`）下，开局预先广播空启动包 `turn 0`（`startTick = 0`, `ticks = initialTicks`）与 `turn 1`（`startTick = initialTicks`, `ticks = initialTicks`），使服务端等待收集的第一批玩家指令为 **`nextTurn = 2`**！
   - 这样客户端在执行 `turn 0/1` 的同时就提前提交 `turn 2/3`，网络 RTT 与本地模拟完全重叠，彻底消除公网一顿一顿的停顿感。（注：支持测试通过构造参数或配置传入 `pipelineDepth = 1` 以便兼容原有单步测试场景或同步更新测试！）
2. **每包显式 `bundle.ticks` + 自适应 RTT 调节**：
   - 客户端在 `ping` 中携带最近 `rttMs`，服务端更新对应 `seat.rttMs`；
   - 当 `config.adaptiveSync === true` 时，服务端根据所有已连接真人的最高 `rttMs` 带滞回平滑计算下一包 `ticks`（例如：`maxRtt < 45ms → 2 ticks (100ms)`；`45..110ms → 3 ticks (150ms)`；`110..180ms → 4 ticks (200ms)`；`> 180ms → 5 ticks (250ms)`，每变动一次冷却至少 10 回合防抖），并在每个 `turn_bundle` 中显式写入 `ticks` 与精确累加的 `startTick`（`nextStartTick += bundleTicks`）！
   - 当 `config.adaptiveSync === false` 时，恒定使用 `config.turnTicks`。

### 2.4 协议版本握手 + 单端口静态资源同服托管（`pnpm mp:host`）
1. **协议版本校验**：`welcome` 返回 `protocolVersion: LOCKSTEP_PROTOCOL_VERSION`；`create_room` / `join_room` / `reconnect_room` 若携带不匹配的 `protocolVersion`，立即返回 `error { code: 'version_mismatch', message: '客户端与房间服协议版本不一致，请刷新或同步版本。' }`。
2. **单端口静态托管（`ws-server.ts` + `server.ts` + `cli.ts`）**：
   - `createWebSocketServer` / `createMpServer` 支持可选 `{ staticDir?: string }`：
     - 当收到普通 HTTP GET（非 WebSocket Upgrade）且配置了 `staticDir` 时，安全托管该目录下的打包前端静态文件（默认 `/` → `index.html`，防 `..` 目录穿越，正确返回 `.html/.js/.mjs/.css/.json/.png/.jpg/.webp/.svg/.glb/.wasm/.mp3/.wav/.ico` MIME 头与合理的静态缓存头）；未配置 `staticDir` 时保持原 `426 Upgrade Required`；
     - `cli.ts` 支持 `--port`、`--host`、`--static <dir>`，启动时打印清晰的本机局域网访问地址（枚举非回环 IPv4）与 WebSocket 地址；
     - `package.json` 新增 `"mp:host": "tsx tools/mp-server/src/cli.ts --static packages/client/dist"`。

---

## 3. 验收命令与汇报要求

```powershell
pnpm typecheck
pnpm vitest run tools/mp-server/tests/lockstep-server.test.ts
```
请确保单测全面覆盖：房主权限拦截（非房主不可改规则/队伍锁/扩缩容/踢人/暂停/调速/AI 接管）、断线宽限暂停与重连追帧（含 AI 接管后再重连夺回控制权）、2 回合流水线与自适应 `ticks` 步长累加、协议版本校验、以及单端口静态文件 + WebSocket 共存。完成后简洁汇报改动与测试结果。
