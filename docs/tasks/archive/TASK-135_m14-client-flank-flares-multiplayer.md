# TASK-135: M14 客户端——右键拖拽排阵与石墙登兵交互、盟友四向信号指挥、确定性多人联机大厅与帧同步宿主

- **优先级**: P0（M14 玩家端完整实操闭环：拖拽展阵 + 盟友协同 + 浏览器开黑联机）
- **指派**: Codex 4 (`packages/client/src/{ui,app,worker,net}/**` + `packages/client/tests/**`)

> 前置说明：Antigravity 已在 `@empire/contracts` 定义并编译好 M14 全部协议（`multiplayer.ts` 全部 `ClientNetMessage` / `ServerNetMessage` / `NetRoomState` / `LockstepTurnBundle`、`move`/`attack_move` 的 `lineEnd`/`facingMilliDeg`、`map_flare` 的 `intent`/`note`、`EntityRenderState.mountedOnWallId`、`tactical_callout`），并在 `WorldRenderer` 预留好 `updateFormationPreview(start?, end?, count?)` 公开方法（由 Codex 2 同步实现 3D 表现）。本工单严禁触碰 `render/**` / `assets/**` / `audio/**` / `sim/**`。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/client/src/net/**`（新增：`lockstep-client.ts`）
- `packages/client/src/ui/**`（新增：`multiplayer-lobby.ts`、`multiplayer-lobby.css`、`flare-wheel.ts`；单文件控制 `≤ 450` 行）
- `packages/client/src/app/**`
- `packages/client/src/worker/**`（新增：`lockstep-runtime.ts` 保持 `sim.worker.ts` 清爽）
- `packages/client/src/styles.css`
- `packages/client/tests/**`（新增 `lockstep-runtime.test.ts`）

> **严禁触碰**：`packages/client/src/{render,assets,audio}/**`（Codex 2）、`packages/sim/**`（Codex 1 / Codex 5）、`packages/data/**`、`packages/contracts/**`、`tools/**`。

---

## 必做清单

### 1. 右键拖拽排阵（Draw-to-Flank）与石墙登兵交互（`app/input-controller.ts` + `app/battlefield-orders.ts`）
- **右键拖拽展阵**：
  - 当选中己方陆军战斗单位时，**按住鼠标右键拖动 `>= 1.5` 格**：
    - 拖动过程中实时调用 `world.updateFormationPreview(startWorld, endWorld, unitCount)` 展示地面排阵预览；
    - 松手时隐藏预览，计算垂直向前朝向 `facingMilliDeg`，发出带 `lineEnd` 与 `facingMilliDeg` 的 `move`（按 `A` 攻击移动态时发 `attack_move`，按住 `Shift` 支持队列 `queued: true`）！
    - 短按右键（移动距离 `< 1.5` 格）100% 保留原有精准点击移动/攻击/采集/驻守逻辑！
- **石墙登兵直观操作**：
  - 当选中己方远程步兵（`archer` 标签且非骑兵）**右键点击己方已完工的 `stone_wall`** 时，发送 `garrison` 指令令其登上城垛；点击已驻守的石墙可在命令栏一键「撤离城墙」（`ungarrison`）。

### 2. 盟友四向战术信号指挥 & 战报事件栏（`ui/flare-wheel.ts` + `app/session-controller.ts`）
- 玩家触发地图信号（点击顶栏「信号」按钮或快捷键）进入信号模式后，或在信号按钮旁提供清晰的 **4 种战术意图切换**（`📍 标记` / `⚔ 集火进攻` / `🛡 速来协防` / `💰 请求资源`），点击地面发送带 `intent` 的 `map_flare` 指令；
- 当收到带 `intent` 或 `note` 的 `map_flare` 事件（尤其是盟友 AI 发出的进攻/求援/进贡回复战报！）时，在事件播报栏以醒目盟友徽章展示（如 `⚔ 苍穹汗国：收到协同进攻信号，正在集结出击！`），点击该条播报直接镜头跳转至信号位置！

### 3. 确定性多人联机大厅与帧同步客户端（`net/lockstep-client.ts` + `ui/multiplayer-lobby.ts` + `worker/lockstep-runtime.ts`）
1. **主页入口（`home-screen.ts`）**：在主菜单新增 **「多人联机房间」** 按钮（保持主页 1280×800 与 1024×768 零溢出、优雅排版）。
2. **联机房间大厅（`ui/multiplayer-lobby.ts`）**：
   - 支持配置联机服务器地址（默认 `ws://127.0.0.1:8787`，自动持久化到 `localStorage`，兼容 `wss://` 公网/穿透地址）与玩家昵称；
   - **创建房间**（可选 2–8 席位）或 **输入 6 位房间码加入**；连接失败时弹出友好提示卡片（明确提示可在项目目录运行 `pnpm mp:server` 一键启动本地房间服，严禁抛未捕获异常！）；
   - 房间内实时同步 `NetRoomState`：显示大号可一键复制的房间码、席位列表（真人/AI/空位、文明选择、队伍 1–4、AI 难度、准备勾）、房主可切换地图/尺寸/开局规则、附带极简房间聊天框与房主「开始联机对局」按钮。
3. **Worker 确定性帧同步宿主（`worker/lockstep-runtime.ts` + `worker/sim.worker.ts`）**：
   - 收到 `match_started` 后，用房间内完全一致的 `seed` / `config` / `seats` 在本地 Worker 初始化 `SimEngine`（`viewerId = yourSeatIndex`！**关键：让客户端不再硬编码只操作 `playerId: 0`，联机模式下所有本地发送指令自动使用 `localPlayerId = yourSeatIndex`，单人模式下仍为 `0`！**）；
   - 本地玩家指令不再直接喂给本地 `SimEngine.step()`，而是发往 `LockstepClient.sendTurnCommands(turn, cmds)`；
   - 收到服务端权威 `turn_bundle` 后按 `turnTicks`（默认 3 tick）精准推进本地 `SimEngine`，每 `30` tick 上报一次 `hash_report(tick, stateHash)`；
   - 收到 `player_disconnected({ seatIndex, replacedByAI: true })` 时，在确定性回合边界将断线席位切换为 `StarterAIController` 继续运行并 Toast 通知；
   - 收到 `desync_detected` 时在顶部显示醒目同步告警；
   - 顶部栏在联机模式下显示轻量 **联机状态胶囊**（`🟢 联机 · 18ms` / 房间码），单人模式下完全隐藏！

---

## 验收标准与命令
1. 在 `packages/client/tests/lockstep-runtime.test.ts` 新增单测：验证两个本地 `LockstepRuntime` 实例通过同一串 `LockstepTurnBundle`（含双方交叉指令）推进后 `stateHash` 100% 相等，并验证断线切 AI 接管与本地席位 `localPlayerId` 隔离；
2. 全量验证命令：
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm vitest run packages/client/tests/
pnpm qa:visual
pnpm squad:status --fast
```
- 要求：`0` TS 错误、`0` 控制台报错、`1280×800` 与 `1024×768` 主页/联机弹窗/HUD **0px 溢出**、`大文件告警: 0`！
