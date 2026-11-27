# TASK-134: M14 盟友 AI 信号协同指挥 + 零外部依赖确定性帧同步联机中继服（`tools/mp-server`）

- **优先级**: P0（3v3/4v4 盟友 AI 联合作战体验 + 真多人联机房间的确定性服务端）
- **指派**: Codex 5 (`packages/sim/src/ai/**` + `tools/mp-server/**`)

> 前置说明：Antigravity 已在 `@empire/contracts` 定义并编译好：
> - `PlayerView.alliedFlares`（含 `tick, playerId, intent: 'ping' | 'attack' | 'defend' | 'resources', x, y, note?`）；
> - `SimCommand` `map_flare` 支持 `intent` 与 `note`；
> - `packages/contracts/src/multiplayer.ts` 完整 Zod 协议（`ClientNetMessageSchema`, `ServerNetMessageSchema`, `NetRoomState`, `LockstepTurnBundle`, `LOCKSTEP_TURN_TICKS = 3`）；
> - 根目录 `package.json` 已添加 `"mp:server": "tsx tools/mp-server/src/cli.ts"`。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/sim/src/ai/**`（建议新增独立模块 `packages/sim/src/ai/ally-coordination.ts`）
- `packages/sim/tests/ai-m14-ally-coordination.test.ts`（新增盟友信号协同单测）
- `tools/mp-server/**`（全新包：`package.json`、`tsconfig.json`、`src/ws-server.ts`、`src/room-manager.ts`、`src/cli.ts`、`tests/lockstep-server.test.ts`）

> **严禁触碰**：`packages/sim/src/{engine.ts,types.ts,engine/**,systems/**,nav/**}`（Codex 1）、`packages/contracts/**`、`packages/data/**`、`packages/client/**`（Codex 2 / Codex 4）。

---

## 必做清单

### 1. 盟友 AI 听指挥 + 主动发战报（`packages/sim/src/ai/ally-coordination.ts`）
严格遵守 **零硬编码 `civId` / 100% 迷雾诚实（仅读 `PlayerView.alliedFlares`）**：
1. **响应盟友信号指令（每 20–40 tick 轻量检查，零性能回退）**：
   - **`intent === 'attack'`**（最近 600 tick 内有效）：若己方机动兵力 `>= 4` 且本土无紧急危情，立刻抽出主力/机动分队向信号坐标发起 `attack_move` 协同进攻，并回发一条确认 `map_flare`（`intent: 'ping'`, `note: '收到协同进攻信号，正在集结出击！'`，每信号仅回复一次防刷屏！）；
   - **`intent === 'defend'`**（最近 500 tick 内有效）：立刻调派附近空闲机动部队向信号坐标驰援（突破常规 48 格救援半径限制，全图响应求援！），并回发确认 `note: '已派援军赶往支援！'`；
   - **`intent === 'resources'`**（最近 600 tick 内有效）：若己方有市场（或满足进贡前置）且某项资源宽裕（如食物/木材/黄金 `>= 650` 且不卡升代），自动向发信号的盟友发出一笔 `tribute`（`200` 单位最宽裕资源，同类请求 900 tick 冷却防被薅空），并回发 `note: '已调拨补给运往盟友国库！'`。
2. **AI 主动发起战术通联**：
   - 当 AI 自己组织 `>= 8` 人的主力大军开始推进敌方核心目标，或己方主城遭 `>= 4` 敌军压境告急时，若本局有互为盟友的其他势力（通过 `view` / 多人模式判断），以 `>= 1200` tick 冷却向盟友发出带清晰中文 `note` 的 `map_flare`（`intent: 'attack'` 或 `'defend'`），让玩家与盟友 AI 真正形成活生生的联合作战！

### 2. 轻量零外部依赖确定性帧同步联机中继服（`tools/mp-server/`）
- **严禁引入外部重型依赖**：使用 Node 22 原生 `node:http` + `node:crypto` 实现干净、合规的 **RFC 6455 WebSocket 服务端**（`src/ws-server.ts`，支持文本帧收发、分片/长帧 126/127 编码、Ping/Pong、优雅关闭与并发多客户端），再封装 `src/room-manager.ts` 与 `src/cli.ts`（默认监听 `0.0.0.0:8787`，支持 `--port` / `PORT` 环境变量）！
- **房间与帧同步核心逻辑（严格用 `@empire/contracts` Zod Schema 校验所有入站消息！）**：
  1. **大厅阶段**：
     - `create_room`：生成 6 位易读大写房间码（如 `EMP4K9`），房主占 `seat 0`，其余席位初始化为 `open` 或 `ai`（默认 2 席位含 1 `open` 方便双人测试，可调整至 2–8 席位）；
     - `join_room`：自动分配第一个 `open` 席位（若满则返回 `room_full` 错误），广播最新 `room_state`；
     - `update_seat`：普通玩家可改自己席位的 `civId` / `team` / `ready`；房主还可配置任意空/AI 席位的 `occupant: 'ai' | 'open'`、`aiDifficulty`、`civId`、`team`；
     - `update_room_config`：仅房主可改地图/规则/种子，并重置非房主 `ready`；
     - `start_match`：仅房主触发，将所有剩余 `open` 席位自动填为 `ai`（或剔除未占空位保持至少 2 方），切至 `phase: 'playing'`，向每名客户端发送 `match_started`（含 `yourSeatIndex`）并立刻广播 `turn 0`（`startTick: 0, commands: []`）启动第一回合！
  2. **确定性 Lockstep 回合引擎**：
     - 每回合跨度 `turnTicks`（默认 `3` tick = `150ms`）；
     - 收集当前所有已连接真人席位的 `turn_commands`（**严格服务端权威校验：`cmd.playerId === senderSeatIndex`，防止越权伪造他人指令！**）；
     - 集齐全部在线真人本回合指令（或单个掉线/超时保底触发）后，按 `seatIndex` 升序合并确定性指令数组，向全体客户端广播 `turn_bundle`；
     - **实时防不同步（Desync Guard）**：收集 `hash_report(tick, stateHash)`，同一 `tick` 若出现两个真人客户端上报不同 `stateHash`，立刻向全房广播 `desync_detected`；
     - **断线热托管不炸房**：任一真人玩家断开连接时，标记该席位 `connected = false`、立刻广播 `player_disconnected({ seatIndex, replacedByAI: true })` 并不再阻塞后续回合推进（客户端自动将该席位无缝切为同难度确定性 AI，保证其余玩家继续打完！）；
     - **延迟探测 & 聊天**：支持 `ping` → `pong` 与 `chat` 房间广播。

---

## 验收标准与命令
1. 新增 `packages/sim/tests/ai-m14-ally-coordination.test.ts`：验证盟友 AI 响应 `attack` / `defend` / `resources` 信号发出进攻、驰援、进贡与确认回复，且不会响应敌方信号；
2. 新增 `tools/mp-server/tests/lockstep-server.test.ts`：起真实本地随机端口 WebSocket 服务端，连接 2 个真实 WebSocket 客户端（Node 22 全局原生 `WebSocket`！），完整跑通：建房 → 房间码加入 → 选文明准备 → 开局 → 双方提交 `SimCommand` 驱动两个真实 `SimEngine` 同步推进 30+ tick 并验证最终 **`stateHash` 100% 比特一致** → 模拟一方伪造他人 `playerId` 被拦截 → 模拟 `desync_detected` → 模拟一方断线 `player_disconnected` 后另一方继续推进不卡死！
3. 全量验证命令：
```powershell
pnpm typecheck
pnpm --filter @empire/sim build
pnpm vitest run packages/sim/tests/ai-m14-ally-coordination.test.ts tools/mp-server/tests/lockstep-server.test.ts
pnpm test:fast
```
- 要求：零新外部 npm 依赖、全绿、`大文件告警: 0`！
