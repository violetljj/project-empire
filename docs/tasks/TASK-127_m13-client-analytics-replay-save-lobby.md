# TASK-127: M13 完整对局闭环（战后曲线复盘 + 录像播放器 + IndexedDB 存读档 + 多国观战条 + 经典大厅规则 + M10B 指令 UI）

- **优先级**: P0（商业级 RTS 完整外围闭环 + Worker/UI 性能优化）
- **指派**: Codex 4 (`packages/client/src/{ui,app,worker,storage}/**` + `packages/client/tests/**`)

> 前置说明：Antigravity 已在 `@empire/contracts` 与 `@empire/data` 完成全部 M13 共享契约定义（`MatchAnalytics`、`ReplayDocument` 扩展规则字段、`upgrade_turret` 指令、`field_stakes`、`M10B_TURRET_UPGRADES`、`RenderSnapshot.season` / `treatyRemainingTicks`），并在 `SimEngine` 预留好 `getMatchAnalytics()` 与 `SimInitConfig` 新规则字段签名。本工单可 100% 独立编译验收，严禁触碰 `packages/client/src/render/**`（Codex 2）。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/client/src/ui/**`（建议新增独立模块：`postmatch-charts.ts`、`archive-modal.ts`、`observer-bar.ts`；单文件控制 `≤ 450` 行）
- `packages/client/src/app/**`（建议新增轻量辅助模块如 `replay-session.ts`，严禁把 `session-controller.ts` / `hud-controller.ts` 堆超 600 行）
- `packages/client/src/worker/**`
- `packages/client/src/storage/**`
- `packages/client/src/styles.css`
- `packages/client/index.html`（仅限极简占位如需）
- `packages/client/tests/**`（新增单测覆盖存读档序列化、新大厅规则构建、SVG 曲线与录像状态机）

> **严禁触碰**：`packages/client/src/render/**`（Codex 2）、`packages/client/src/assets/**`（Codex 2）、`packages/sim/**`（Codex 1 / Codex 5）、`packages/data/**`、`packages/contracts/**`。

---

## 必做清单

### 1. 战后多维数据曲线与详细复盘面板（`postmatch-modal.ts` + `postmatch-charts.ts`）
- 升级战后结算弹窗为三大清晰标签页（沿用现有朱漆鎏金/帝国编年史视觉语言，在 `1280×800` 与 `1024×768` 下均 **0 溢出**）：
  1. **总览排名**：保留现有势力/时代/积分/状态，补充各势力时代节点时间摘要；
  2. **时间轴曲线（纯原生 SVG，零外部图表库！）**：支持一键切换 **总积分 / 累计资源 / 军事人口 / 村民数量** 四条多文明对比折线图（按各势力 `TEAM_COLORS` 绘线 + 图例 + 清晰坐标轴，即使早期短局采样少也能优雅渲染）；
  3. **详细战损明细**：展示击杀/阵亡/拆毁建筑/损失建筑/贸易创收/巅峰人口。
- 底部新增 **「保存录像」** 按钮（直接写入本地录像库 + 可选下载 `.json`）。

### 2. 真 IndexedDB 局内存读档 & 录像库（`storage/indexeddb-storage.ts` + `ui/archive-modal.ts`）
- 将 `BrowserStorageAdapter` 升级为 **IndexedDB 主存（无 5MB 配额瓶颈）+ `localStorage` 自动降级**（保证无头测试/隐私模式零报错），保持 `IStorageAdapter` 契约 100% 兼容。
- **随时存读档（Deterministic Save/Load）**：
  - 利用 100% 确定性架构，一份存档 = `ReplayDocument`（完整 `seed`、`mapTemplateId`、`mapSizeTiles`、`players`、全部开局规则、`commandLog`、`finalTick`）+ 轻量展示元数据（存档名、保存时间、时长、地图、己方文明、类型 `'save' | 'replay'`）。
  - 读档时在 `sim.worker.ts` 中快速静默快进重放到 `finalTick`（同步恢复所有建筑/部队/资源到完全一致的 `stateHash`！）后无缝交还玩家继续操作！
  - 在主页导航（`home-screen.ts`）新增 **「存档与录像」** 入口，打开 `ArchiveModal`（支持继续存档、观看录像、导出 JSON、导入本地 `.json` 录像、删除条目）。
  - 在局内设置菜单（`F10` `settings-menu.ts`）或顶栏工具区增加 **「保存进度」** 快捷按钮（一键落盘并弹窗 Toast 确认）。

### 3. 局内确定性录像播放器 & 多国实时观战对比条（`ui/observer-bar.ts` + `worker/sim.worker.ts`）
- **录像回放模式（`init_replay` Worker 消息）**：
  - 在 `sim.worker.ts` 中启动纯回放引擎：清空所有 `engine.aiControllers`（不跑 AI，只按 `commandLog` 逐 tick 重放记录的真实指令，确保 100% 比特还原原局！）；
  - 底部/顶部浮现精炼的 **录像控制条**：播放/暂停、倍速切换（`0.5× / 1× / 2× / 4× / 8×`）、时间轴进度条（支持拖拽/点击跳转，向前直接快进，向后自动重建引擎秒级重放到目标 tick）、退出回放返回主页；
  - **视角切换器**：支持一键切换 **`上帝全图视角` (`viewerPlayerId = -1`)** 或任意 **`1..N 号文明迷雾视角`**（严禁修改模拟状态或触发指令）。
- **多国实时观战对比条（`ObserverBar`）**：
  - 在**录像回放**、**留场观战**、**`ai_watch` 沙盒**、或**玩家开启 AI 托管**时，右上/顶部可折叠展开一条紧凑精美的 **多国实时概览条**（显示各方文明色标、时代、积分、当前资源总览、人口，点击某国直接切换观察视角 / 在非回放托管态仅作只读概览不干扰主控指令）。
  - **UI 性能优化**：`ObserverBar` 内部按 250ms 节流刷新 DOM，避免 `4×–8×` 观战倍速下高频 DOM 抖动。

### 4. 帝国时代经典开局规则扩展 + M10B 战场操作 UI
- **遭遇战大厅（`skirmish-lobby.ts` / `lobby-roster.ts` / `roster-builder.ts`）**：
  - 在部署规则区（保持紧凑不溢出！）新增：
    - **起始时代**：黑暗（默认）/ 封建 / 城堡 / 帝王；
    - **起始资源**：标准（默认）/ 富足 / 死亡竞赛；
    - **地图探索**：标准迷雾（默认）/ 已探索 / 全图可见；
    - **停战期**：关闭（默认）/ 5 分钟 / 10 分钟；
    - **动态四季循环**复选框（默认关闭，开启后体验春夏秋冬与霜冬冰河封冻）。
  - 全部正确持久化到 `localStorage`（兼容旧存档）并透传至 `sim.worker.ts` → `new SimEngine(...)`。
- **M10B 战场指令接入（`command-panel.ts` + `hud-controller.ts`）**：
  - 建造栏「防御」分页纳入 **`field_stakes`（野战拒马桩）**（支持村民与步兵触发建造）；
  - 选中己方已完工的 `tower` / `castle` 建筑且尚未安装炮塔时，命令栏呈现 **三选一炮塔升级按钮**（读取 `registry.turretUpgrades`：`沸油锅` / `扭力弩台` / `加农炮台`，显示时代解锁与资源造价，点击发送 `upgrade_turret` 指令）；升级中或已安装时显示对应进度/徽记；
  - 顶部栏在启用四季或处于停战期时，展示紧凑轻量的 **当前季节胶囊**（春霖/盛夏/金秋/霜冬·冰封）与 **停战倒计时胶囊**（未启用时完全隐藏，零视觉负担）。

### 5. Worker 热路径瘦身优化（`packages/client/src/worker/sim.worker.ts`）
- 优化 `battleSnapshot()`：移除不必要的全量 `new Map(snapshot.entities...)` 临时重建，复用辅助查表；
- 支持 `get_analytics` 消息，在 `game_over` 事件发生时自动附带 `analytics: engine.getMatchAnalytics()` 发给 `PostmatchModal`（避免主线程轮询）。

---

## 验收标准与命令
1. 在 `packages/client/tests/` 补充单测：
   - 新大厅规则序列化/默认值/旧配置兼容；
   - `IndexedDB` 降级存储与存档/录像读写；
   - `postmatch-charts.ts` SVG 生成（空数据 / 多人数据零 NaN、零异常）。
2. 全量验证命令：
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm vitest run packages/client/tests/
pnpm qa:visual
pnpm squad:status --fast
```
- 要求：`0` TS 错误、`0` 控制台报错、`1280×800` 与 `1024×768` 下大厅/结算/顶栏 **0px 溢出**、`大文件告警: 0`！
