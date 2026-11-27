# TASK-124: 帝国时代式高级遭遇战大厅（出生分布 + 逐席位独立 AI 强度/文明/队伍 + 人口上限/外交锁定）

- **优先级**: P0（用户明确要求的高自由度遭遇战自定义，对齐《帝国时代》系列大厅体验）
- **指派**: Codex 4 (`packages/client/src/ui/**`, `packages/client/src/app/session-controller.ts`, `packages/client/src/worker/**`)
- **验收目标**:
  1. 支持 **3 种出生分布模式**（`同队同侧` / `敌我交错` / `完全随机`），100% 种子确定性；
  2. 支持 **逐席位独立配置**：开局前可为每一位 AI（盟友与对手）**单独指定 AI 强度（休闲/标准/困难/宗师）**、**文明（8 国或随机）**、**队伍（1–4 队）**，同时支持玩家 1 号席位勾选「开局直接 AI 托管（可选难度）」用于零延迟托管/纯观战；
  3. 接入已原生支持的高级局规开关：**人口上限（100 / 150 / 200 / 300）** 与 **锁定外交（开/关）**；
  4. 保持既有羊皮纸+暖金+深靛视觉语言与 8 国肖像墙门面，在 `1280×800` 与 `1024×768` 下均 **0 溢出、0 报错**，并通过 `pnpm qa:visual` 视觉巡检！

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/client/src/ui/skirmish-lobby.ts`
- `packages/client/src/ui/lobby-roster.ts`（新增：逐席位配置面板与状态同步，控制单文件 `≤ 450` 行）
- `packages/client/src/ui/campaign-dialogs.css`（大厅样式微调）
- `packages/client/src/app/session-controller.ts`
- `packages/client/src/worker/sim.worker.ts`
- `packages/client/src/worker/roster-builder.ts`（新增：纯函数确定性席位与出生分布构建器，便于单测）
- `packages/client/src/worker/roster-builder.test.ts`（新增 Vitest 单测；注意检查根目录 `vitest.config.ts` 是否包含 `packages/client`，若不包含则放到 `packages/sim` 之外已在 vitest 覆盖的路径或顺查 vitest 配置，严禁触碰 `packages/sim/**`！）

> **严禁触碰**：`packages/sim/**`（由 Codex 1 / Codex 5 独占进行 `TASK-122` / `TASK-123`）、`packages/math/**`、`packages/contracts/**`、`packages/data/**`、`tools/**`。

---

## 具体功能与交互设计

### 1. 出生分布模式（`SpawnLayout = 'together' | 'interleaved' | 'random'`）
- 在 `SkirmishLaunchConfig` 与 `ClientToWorkerMsg['init']` 新增 `spawnLayout: SpawnLayout`（默认 `'together'`）：
  - **`together`（同队同侧，默认）**：按 `team` 分组排序，同队席位连续排列在地图圆环相邻出生点（如 3v3 中 1 队占 0,1,2，2 队占 3,4,5），方便盟友协防与通商；
  - **`interleaved`（敌我交错）**：各队席位交替排布在地图圆环上（如 3v3 中 0=1队, 1=2队, 2=1队, 3=2队...），人人双面受敌、节奏更紧张；
  - **`random`（完全随机）**：用 `SeededRng(seed ^ 0x51a9c3)` 确定性 Fisher-Yates 洗牌出生槽位映射（注意：玩家人类主控始终保持 `playerId = 0`，通过打乱非玩家席位或旋转/映射 `map.playerStarts` 数组让玩家与各 AI 真正随机落点，且同种子 100% 可复现！）。
  - **关键实现细节**：`SimEngine` 根据 `map.playerStarts[pCfg.playerId]` 放置每个玩家的基地，而前端视图、HUD、视角默认以 `playerId = 0` 为人类主控！因此只需在 `sim.worker.ts` 生成 `map` 后，根据 `spawnLayout` 确定性重排 `map.playerStarts`（或给每个 `playerId` 分配对应的 `playerStarts` 槽位顺序），就能在**不改动 `SimEngine` 与 `playerId = 0` 人类席位**的前提下完美支持 `together` / `interleaved` / `random` 与任意非对称队伍！
- UI 呈现：在「出征部署」中提供三段式按钮组：`同队同侧` / `敌我交错` / `完全随机`（1v1 模式下可提示“组队/混战生效”，2v2/3v3/4v4 与 FFA 均可选）。

### 2. 逐席位独立配置（像《帝国时代》一样自由捏局）
- 新增 `LobbySeatConfig`：
  ```ts
  export interface LobbySeatConfig {
    civId: string;           // 具体 civId 或 'random'
    team: number;            // 0..3（显示为 第 1 队 .. 第 4 队）
    difficulty: AIDifficulty;// AI 席位独立强度；若 1 号位开启开局托管，也复用此强度
    autopilot?: boolean;     // 仅 1 号位：勾选后开局 tick 0 立即激活 AI 托管（零延迟！）
  }
  ```
- **交互顺滑、不繁琐**：
  - 保留原有的「对战规模（1v1/2v2/3v3/4v4/FFA4/FFA6/FFA8）」、「一键全局 AI 难度」和「8 国肖像墙」；
  - 切换对战规模时自动生成对应数量的 `seats`（2~8 席），1 号位与肖像墙双向同步，首位对手与旧字段同步；
  - 点击「一键全局 AI 难度」按钮时，将所有 AI 席位的 `difficulty` 统一设为该档位；若用户单独改了某个 AI 的难度，全局难度显示“自定义”或取消高亮，互不打架；
  - 在「出征部署」内提供紧凑清晰的 **「参战席位配置」表格/列表**（每行 1 个席位：颜色圆点 + 席位角色 `我方/盟友/对手` + 文明下拉框 + 队伍下拉框 + 难度下拉框；1 号位支持勾选「开局即 AI 托管」）；
  - 当 1 号位勾选 `autopilot: true` 时，`sim.worker.ts` 在 `init` 创建 `SimEngine` 后立即在开局发出 `{ type: 'set_player_autopilot', playerId: 0, enabled: true, difficulty: seat0.difficulty, mode: 'full' }`（`pendingCommands.push(...)` 在第 0 帧立刻执行！零延迟、完美执行 `startCrew`！）。

### 3. 更多帝国时代式开局局规选项
- **人口上限（`maxPopulationCap`）**：下拉可选 `100` / `150` / **`200`（默认）** / `300`，直接透传给 `new SimEngine(..., { maxPopulationCap })`；
- **锁定外交（`diplomacyLocked`）**：复选框开关（默认 `false`），直接透传给 `new SimEngine(..., { diplomacyLocked })`；
- **旧缓存向后兼容**：`restoreSkirmishConfig()` 对旧版 `localStorage` 存档缺失的新字段（`spawnLayout`、`seats`、`maxPopulationCap`、`diplomacyLocked`）自动平滑补齐，绝不报错或重置旧设置。

---

## 工程红线与验收标准
- 单文件 `≤ 450` 行（将席位构建与 UI 渲染拆到 `roster-builder.ts` 与 `lobby-roster.ts`，切勿把 `skirmish-lobby.ts` 塞成上帝文件）；
- 严守 TypeScript 严格模式（`strict: true` + `noUncheckedIndexedAccess: true`）；
- `1280×800` 与 `1024×768` 下大厅弹窗不溢出、按钮不遮挡、滚动自然；
- 完成后执行验收并确保全绿：
  ```powershell
  pnpm typecheck
  pnpm --filter @empire/client build
  pnpm vitest run
  pnpm qa:visual
  ```
