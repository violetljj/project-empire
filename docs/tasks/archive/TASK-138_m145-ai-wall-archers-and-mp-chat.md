# TASK-138: M14.5 AI 石墙弓手城垛战术 + 多人联机局内聊天与经典嘲讽转发

- **指派**：Codex 1（模拟核 AI + 联机服务器）
- **优先级**：P1（与 TASK-136/137/139/140 全并行，100% 零文件重叠）

---

## 1. 严格文件边界（禁止越界）

- **仅允许读写**：
  - `packages/sim/src/ai/wall-archers.ts`（新建独立战术模块，控制 `≤ 220` 行）
  - `packages/sim/src/ai/tactics-m10b.ts` 或 `packages/sim/src/ai/military.ts`（薄壳调用接入，禁止臃肿堆砌）
  - `packages/sim/tests/ai-m145-wall-archers.test.ts`（新建确定性单测）
  - `tools/mp-server/src/room-manager.ts`（完善大厅与局内聊天/嘲讽转发及限流）
  - `tools/mp-server/tests/lockstep-server.test.ts`（补充局内聊天转发与限流单测）
- **严禁触碰**：`packages/client/**`、`packages/assets-gen/**`、`packages/contracts/**`、`packages/data/**`。
- **严禁执行**：`git commit` / `git push`。

---

## 2. 核心交付需求

### 2.1 AI 自动登石墙城垛与撤离战术（`packages/sim/src/ai/wall-archers.ts`）
- 严守 **AI 不作弊原则（仅读 `PlayerView`）** 与 **100% 确定性**（禁止 `Math.random()`，遍历顺序按 `id` 排序）：
  1. **守城登墙**：
     - 扫描己方已完成且健康度 `hp / maxHp > 0.35`、且当前 `garrisonCount < 2` 的 `stone_wall`；
     - 当该墙段附近（`≤ 12` 格）存在可见敌军（或己方处于防御预警状态且城墙靠近敌军方向）时，从附近（`≤ 10` 格）空闲或正在防御接敌的己方步弓手（`tags` 含 `'archer'` 且不含 `'cavalry'` / `'mounted'`、`mountedOnWallId === undefined`、`hp / maxHp > 0.35`）中挑选最近者，发出标准 `{ type: 'garrison', playerId, entityIds: [archerId], targetBuildingId: wallId }` 指令登墙；
     - 为避免反复上下墙抖动，按墙段/弓手记录确定性冷却（例如 `90` tick 冷却），每次战术评估最多调度 2 名弓手，零性能负担。
  2. **危墙撤离与进攻归队**：
     - 当已驻有弓手的石墙濒危（`hp / maxHp <= 0.25`），或周边 `16` 格内已无可见敌军且 AI 正在发起主动进攻集结（`attacking` / 突击状态）时，对该墙段发出标准 `{ type: 'ungarrison', playerId, buildingId: wallId }` 指令让弓手安全下墙参战。
- **单测要求（`packages/sim/tests/ai-m145-wall-archers.test.ts`）**：
  - 布置己方石墙 + 步弓手 + 逼近敌军，推进模拟若干 tick，断言 AI 自动发出登墙指令且弓手真实进入 `mountedOnWallId === wall.id`；
  - 将石墙打残至 `< 25%` 血量或清空敌军转入进攻，断言 AI 自动撤下墙上弓手；
  - 验证同种子重放 `stateHash` 100% 一致。

### 2.2 多人联机服务器局内聊天与防刷屏（`tools/mp-server/src/room-manager.ts`）
- 复用已在 `packages/contracts/src/multiplayer.ts` 定义好的 `chat` 协议（C2S `{ type: 'chat', text }` → S2C `{ type: 'chat', seatIndex, senderName, text }`）：
  1. 确保在 `lobby` 和 `playing` 两个阶段均支持向同房间全部在线玩家即时广播 `chat` 消息（剔除首尾空白、拒收空串、截断或校验 `<= 160` 字符）；
  2. 支持经典帝国快捷嘲讽码（如 `11` / `14` / `21` / `30`）原样安全透传，由前端统一渲染与播音；
  3. 增加轻量防刷屏速率限制（例如每连接滑动窗口 `2000ms` 最多 `5` 条消息，超出返回 `{ type: 'error', code: 'CHAT_RATE_LIMIT', message: '...' }` 而不踢下线）。
- 在 `tools/mp-server/tests/lockstep-server.test.ts` 新增断言：开局进入 `playing` 后双客户端互发消息与嘲讽码，双方均准确收到对应 `seatIndex` 与 `senderName`，且超频发送触发限流错误但不断连。

---

## 3. 验收命令（全部退出码 0）

- `npx vitest run packages/sim/tests/ai-m145-wall-archers.test.ts tools/mp-server/tests/lockstep-server.test.ts`
- `pnpm typecheck`
- `pnpm sim:arena --matches 2 --ticks 600`
- `pnpm squad:status --fast`
