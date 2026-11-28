# TASK-170：M17 联机网络层与会话控制 — 2 回合输入管线 · 自动断线重连 · 局内房主控速暂停 · 同步诊断导出

> **负责线**：Codex 4  
> **所属里程碑**：M17（联网联机体验全面升级）  
> **前置契约**：`@empire/contracts`（`packages/contracts/src/multiplayer.ts`）已由主控锁定并编译完成。  
> **核心目标**：升级客户端网络传输与局内联机会话，接入 2 回合重叠输入管线消除高延迟停顿、实现自动退避重连 + 刷新恢复会话、落地局内房主专属暂停/调速与断线等待控制条、邀请链接自动入房、以及不同步一键导出诊断录像。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改 / 新增以下文件，**严禁触碰边界外任何文件**（特别是 `packages/contracts/`、`tools/mp-server/`、`packages/client/src/worker/`、`packages/client/src/ui/multiplayer-lobby.*`、`packages/client/src/ui/mp-chat-bar.*`）：

- **修改**：
  - `packages/client/src/net/lockstep-client.ts`
  - `packages/client/src/app/multiplayer-session.ts`
  - `packages/client/src/app/session-controller.ts`（仅做轻量接线，严禁膨胀超过 `800` 行）
  - `packages/client/src/ui/network-status.css`
- **新增**：
  - `packages/client/tests/lockstep-client.test.ts`

### 跨模块接口约定（与 `TASK-169` / `TASK-171` 严格对齐）
- 与 `TASK-171`（`MultiplayerLobby`）：保留 `MultiplayerLobby` 现有 `RoomActions` 签名：`connect(address, request)`（其中 `request` 现可为 `create_room` / `join_room` / `reconnect_room`）、`send(message)`、`leave()`，保证零编译冲突！
- 与 `TASK-169`（`sim.worker.ts`）：Worker 接收：
  - `{ type: 'init_lockstep', room, localPlayerId, initialSeats?, catchUpBundles?, paused?, speed? }`
  - `{ type: 'match_control', paused, speed }`
  - Worker 发送 `{ type: 'lockstep_catchup', done, total }`。
- `sessionStorage` 会话键名统一约定为 **`empire.mp.session`**，JSON 格式为：
  `{ address: string; roomCode: string; seatIndex: number; reconnectToken: string; playerName: string; savedAt: number }`（供 `TASK-171` 大厅自动读取展示“恢复上次对局”入口！）。

---

## 2. 必须实现的五大核心能力

### 2.1 P0：2 回合输入流水线 + 自适应步长节拍 + 暂停停发（`lockstep-client.ts`）
- **核心改动**：
  1. 从 `match_started` / `reconnect_snapshot` 读取 `pipelineDepth = room.pipelineDepth ?? LOCKSTEP_PIPELINE_DEPTH`（默认 2）、`turnTicks = room.config.turnTicks`、`speed = room.speed ?? 1`、`paused = !!room.paused`；
  2. **流水线提前提交**：收到 `turn_bundle`（`turn = T`, `ticks = K`）时，不再等执行完再发 `T + 1`，而是计算目标提交回合 **`targetTurn = T + pipelineDepth`**（首次从 `currentTurn` / `pipelineDepth` 起算），按 `stepMs = (K * SIM_TICK_MS) / speed` 稳定节拍定时发送 `turn_commands { turn: nextSendTurn, commands }`！
  3. **暂停态冻结发包**：收到 `match_control { paused, speed }` 时立即更新内部 `paused` 与 `speed`；当 `paused === true` 时暂停 `flushTimer` 不再推进提交（已排队玩家指令安全保留在 `pending` 中或禁用输入），`paused === false` 时立即恢复节拍！
  4. **RTT 回报**：`ping` 心跳消息附带上次测得的 `rttMs`（`{ type: 'ping', sentAt, rttMs: this.lastRttMs }`），供服务端动态调整自适应 `bundle.ticks` 与广播各席位延迟。
  5. **协议版本附带**：在 `create_room` / `join_room` / `reconnect_room` 发送前自动补齐 `protocolVersion: LOCKSTEP_PROTOCOL_VERSION`（若未填写）。
  6. **便捷指令封装**：提供 `setMatchPause(paused)`、`setMatchSpeed(speed)`、`forceAiTakeover(seatIndex)` 轻量发送方法。

### 2.2 P0：自动指数退避断线重连 + `sessionStorage` 刷新恢复（`lockstep-client.ts` + `multiplayer-session.ts`）
1. **会话凭证持久化**：
   - 收到带 `reconnectToken` 的 `room_state` / `match_started` / `reconnect_snapshot` 时，将 `{ address, roomCode, seatIndex, reconnectToken, playerName, savedAt: Date.now() }` 写入 `sessionStorage.setItem('empire.mp.session', ...)`；
   - 当主动 `leave()`、收到 `kicked`、或对局正常结束时，清空 `sessionStorage` 中的 `empire.mp.session`。
2. **局内断线自动退避重连**：
   - 若正在进行联机对局（`game.multiplayer && !game.matchEnded`）且 WebSocket 意外断开（非主动退房、非被踢、非 `turn_timeout` 主动退出）：
     - 先将本地置为 `readOnly = true` 并显示顶部重连状态条（「连接已中断，正在第 1/5 次自动重连…」+「手动重试」按钮）；
     - 自动按 `1s → 2s → 4s → 8s → 12s` 最多重试 5 次连接原 `address` 并发送 `{ type: 'reconnect_room', roomCode, reconnectToken }`；
     - 收到 `reconnect_snapshot` 后：立即清除告警条、恢复 `game.readOnly = false`、将 `{ type: 'init_lockstep', room, localPlayerId: yourSeatIndex, initialSeats, catchUpBundles: bundles, paused: room.paused, speed: room.speed }` 交给 `session-controller` 重建并极速追帧！追帧期间展示简洁进度条（「正在同步战局进度 68%…」）。

### 2.3 P0：局内房主主控暂停 / 倍速 + 断线宽限倒计时横幅（`multiplayer-session.ts` + `session-controller.ts`）
1. **房主判断**：在 `MultiplayerSession` 中维护 `myClientId`（来自 `welcome`）与 `currentRoom`（持续同步 `room_state` / `match_started` / `reconnect_snapshot`），暴露 `isHost: boolean`！
2. **顶栏暂停/倍速按钮权限接管（`session-controller.ts`）**：
   - 在联机模式下，点击顶栏暂停（`P` / `speed=0`）或倍速（`1× / 2×`；`4×/8×` 在联机禁用或自动钳制为 `2×` 并轻提示）：
     - **房主**：直接发 `set_match_pause` / `set_match_speed` 给服务端，由服务端广播 `match_control` 统一切换全房速度与暂停状态；
     - **非房主队员**：明确提示「联机对局的暂停与倍速仅由房主控制」，并始终按服务端下发的 `match_control` 同步顶栏激活高亮！
3. **局内联机横幅（`#mp-banner` 位于顶栏正下方居中，`network-status.css`）**：
   - 房主暂停时显示：「⏸ 房主已暂停对局」（房主可见「继续对局」按钮）；
   - 有队友断线等待重连时显示：「⏳ X 号玩家断线，等待重连（剩余 XXs）」，**仅房主**可见「立即由 AI 接管并继续」按钮（触发 `force_ai_takeover`）；
   - 有人重连回来时弹出温和提示「✅ 玩家 X 已重新连回战局」。

### 2.4 P1：不同步一键导出诊断录像 + URL 邀请链接直达
1. **Desync 诊断按钮**：收到 `desync_detected` 时，在告警条里附带一个「导出同步诊断录像」按钮，点击后向 Worker 请求导出当前确定性录像 JSON 并触发浏览器下载 `desync-tick-<N>.json`（可直接喂给 `pnpm replay:doctor` 定位首个分叉 tick）。
2. **邀请链接自动解析（`session-controller.ts`）**：
   - 页面启动时若 URL 带 `?room=XXXXXX`（以及可选 `&mp=ws://...` 或自动推导同源 `ws(s)://${location.host}`），进入主页后自动弹出多人联机大厅并预填房间码与服务器地址（通过调用 `online.lobby` 的 DOM 输入框或公开预填方法，注意做安全可选判断以免依赖 `TASK-171` 新增私有方法——直接设置 `#mp-code-input` 与 `#mp-address` 的 `.value` 并派发 `input` 事件是最零耦合的稳妥做法！）。
3. **顶栏 `#net-status` 升级**：清晰展示 `房主/联机 · XX ms · 房间码`，延迟 `> 120ms` 琥珀警示、`> 220ms` 赤红警示，鼠标悬停展示当前步长/同步模式。

---

## 3. 验收命令与汇报要求

```powershell
pnpm typecheck
pnpm vitest run packages/client/tests/lockstep-client.test.ts
pnpm --filter @empire/client build:vite
```
完成后简洁汇报修改文件、单测覆盖点与验证结果。
