# TASK-029: M4B 前端实操大闭环（多方大厅 · 外交进贡 · 拖拽拉墙 · 警钟/修理/城门/贸易 · 战报与战后结算）

- **负责线程**：Codex 3（前端玩法交互与 UI 集成）
- **前置契约**：
  - `@empire/contracts` 与 `packages/sim` 已完整实现 M4 后端全部命令与快照字段；
  - `packages/client/src/worker/sim.worker.ts` 已由 Antigravity 升级支持 `matchFormat: '1v1' | '2v2' | 'ffa4'`、`victoryMode: 'standard' | 'conquest' | 'regicide'`；
  - `packages/client/src/audio/sound-engine.ts` 已由 Antigravity 预置全部 M4 音效公开方法，可直接安全调用！
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/client/index.html`, `packages/client/src/ui/skirmish-lobby.ts`, `packages/client/src/ui/hud-topbar.css`, `packages/client/src/ui/campaign-dialogs.css`, `packages/client/src/app/{command-panel,battlefield-orders,input-controller,hud-controller,session-controller,game-state}.ts`
  - 允许新增：`packages/client/src/ui/diplomacy-modal.ts`, `packages/client/src/ui/postmatch-modal.ts`, `packages/client/src/ui/event-ticker.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/**`, `packages/assets-gen/**`, `packages/client/src/audio/**`, `packages/client/src/render/**`, `packages/client/src/ui/{settings-menu.ts,settings-menu.css,theme.ts}`

---

## 1. 核心目标

彻底打通“后端有功能，玩家摸不到”的最后一公里，把 M4 外交、进贡、多方混战、贸易马车、动态物价、拖拽拉墙、城门锁定、村民修理、城镇警钟、自动续耕、战况播报与战后结算全部做到**丝滑顺手、风格完全融入当前深蓝鎏金/朱漆羊皮纸多主题 UI**！

## 2. 六大必须落地的前端体验闭环

1. **多方大厅升级（`skirmish-lobby.ts` + `session-controller.ts`）**：
   - 新增「**对战规模**」切换：**`1v1 单挑` / `2v2 同盟战` / `4 人混战 (FFA)`**；
   - 新增「**胜利规则**」切换：**`标准（奇观/圣物）` / `纯征服` / `弑君模式`**；
   - 传给 worker `init` 的 `matchFormat` 与 `victoryMode`（默认保持 `1v1` + `standard`，不影响现有 `qa:visual`）。
2. **局内动态外交与进贡面板（新建 `diplomacy-modal.ts`，顶部栏新增 `外交` 按钮 & 快捷键 `F3`）**：
   - 列出本局全部势力（阵营色圆点 + 文明名 + 当前时代 + 积分 + 存亡状态）；
   - 对非己方玩家提供三态切换按钮：**`同盟` / `中立` / `敌对`**（发送 `set_diplomacy` + `sound.playDiplomacyHorn(stance)`）；
   - 提供快捷 **进贡 +100 `食/木/金/石`** 按钮（发送 `tribute` + `sound.playTributeCoins()`，标注市场税率）；
   - 顶部栏同时提供轻量 **`信号`（Map Flare，快捷键 `Alt+F` 或按钮进入信号模式，左键地图发 `map_flare`）**！
3. **经典经济与城防指令闭环（`command-panel.ts` + `battlefield-orders.ts` + `input-controller.ts`）**：
   - **城镇中心**：新增 **`警钟避难 / 解除复工`** 按钮（发送 `town_bell`，按 `townBellActive` 亮起状态 + `sound.playTownBell()`）；
   - **磨坊 / 农田**：新增 **`农田自动续耕`** 开关按钮（发送 `toggle_auto_reseed`，反映 `p0.autoReseedFarms`）；
   - **城门 (`palisade_gate` / `stone_gate`)**：新增 **`锁定城门 / 解锁城门`** 按钮（发送 `toggle_gate_lock`，反映 `entity.gateLocked` + `sound.playGateToggle()`）；
   - **市场 (`market`)**：买卖按钮实时展示 `snapshot.marketPrices` 动态物价（如 `买100食 (103金)`）+ 训练 **`贸易马车`**；
   - **村民建造面板**：经济页与军事页完整呈现新建的 **`木门`、`石门`、`哨站`**；
   - **智能右键上下文（`battlefield-orders.ts`）**：
     - 选中村民右键**受损的己方/盟友建筑或攻城器械** → 自动发 `repair`！
     - 选中 `trade_cart` 右键**盟友市场或中立古商驿 (`neutral_market`)** → 自动发 `trade`！
   - **拖拽连续拉城墙（`input-controller.ts`）**：当正在摆放 `palisade_wall` 或 `stone_wall` 时，按住左键拖拽画一条直线/L 形路径，松手后自动沿合法空格批量下发 `build` 命令并给出建造预览脉冲（最多单次 20 格，告别一格一点！）。
4. **奇观 / 圣物倒计时横幅（`hud-controller.ts`）**：
   - 当 `snapshot.victoryCountdown` 存在时，在顶部中央优雅浮现鎏金倒计时条（如 `圣盾王国 · 帝国奇观胜利倒计时 04:52`）。
5. **右上角轻量战况播报流（新建 `event-ticker.ts`）**：
   - 监听 `snapshot.events` 展示最近 4 条简明事件（时代晋升、外交改变、资源进贡、地图信号、倒计时启动、建筑完工），8 秒自动淡出；带坐标的事件支持**点击直接平滑移动镜头到事发点**！
6. **战后胜负结算面板（新建 `postmatch-modal.ts`）+ 音效与动态战乐联动**：
   - 监听 `game_over` 事件弹出仪式感结算框（胜利/战败标题 + 胜利原因 + 对局时长 + 各势力得分/时代/存活表 +「再来一局」「留场观战」按钮）并播放 `sound.playVictoryFanfare(won)`；
   - 在 `session-controller.ts` 根据近 5 秒战斗事件密度向 `sound.setCombatIntensity(0..1)` 传递实时战场烈度，用户首次交互调用 `sound.startMusic()`。

## 3. Non-Goals（严格禁止过度工程）

- **严禁**破坏现有 CSS 主题变量或导致 `1024×768` / `1280×800` 顶部栏或底栏溢出（必须严格 `0px overflow`！）。
- **严禁**修改 `packages/sim/**`、`packages/client/src/render/**` 或 `packages/client/src/audio/**`。
- 保持每个新 UI 文件简洁克制（`≤ 280` 行），避免 `hud-controller.ts` 或 `command-panel.ts` 膨胀超 600 行。

## 4. 最小验收命令（跑通即交付）

```bash
pnpm verify:fast
pnpm squad:status
pnpm qa:visual --extra-scenarios eco_stress,siege_battle
```
