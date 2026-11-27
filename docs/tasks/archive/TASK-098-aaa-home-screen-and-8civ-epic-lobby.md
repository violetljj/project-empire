# TASK-098 — AAA 级游戏主页（3D 实景巡航）· 8 文明史诗大厅 · Worker/外交/结算解锁

> **负责线**：Codex 3（完成 TASK-095 后无缝接棒）  
> **文件写入边界（严格零重叠）**：
> - `packages/client/index.html`
> - `packages/client/src/main.ts`
> - `packages/client/src/worker/sim.worker.ts`
> - `packages/client/src/app/{session-controller,hud-controller,input-controller}.ts`
> - `packages/client/src/ui/home-screen.ts` & `packages/client/src/ui/home-screen.css`（新建）
> - `packages/client/src/ui/{skirmish-lobby,diplomacy-modal,postmatch-modal,settings-menu}.ts`
> - `packages/client/src/ui/campaign-dialogs.css`
> - `tools/qa-visual/{cli.mjs,probes.mjs}`
> - 严禁修改 `packages/sim/**`、`packages/client/src/render/**`、`packages/assets-gen/**`。

---

## 1. 背景与玩家体验痛点

1. **缺少游戏主页**：目前打开网页直接进入一场正在进行的 1v1 对局，缺少完整 RTS 作品的仪式感与导航入口；
2. **对战规模与地图尺幅锁死**：`sim.worker.ts` 锁死了最多 4 人和 `128×128` 地图，`skirmish-lobby.ts` 下拉仅到 `ffa4` 与 `96×96`，无法发挥我们 8 大文明与 `224×224` 史诗山河的震撼体验！
3. **拉墙虚化预览接线**：将 `input-controller.ts` 拖拽拉墙接入 TASK-096 提供的 `world.updateWallGhost(...)`。

---

## 2. 详细设计与实现要求

### A. AAA 级游戏主页（`home-screen.ts` + `home-screen.css`）
1. **3D 实景动态背景（Live Diorama Backdrop）**：
   - 打开 http://127.0.0.1:5173/（**无 URL 参数时**），后台正常启动一个展示用沙盒/全景 3D 场景（例如 `age_evolution` 或高设计感全景地貌，迷雾设为可见、暂停逻辑推进以免消耗 CPU 或保持慢速 1× 活体炊烟飞鸟），调用 `world.cameraRig.setShowcaseOrbit?.(true)` 开启电影级慢速 360° 环绕巡航！
   - 隐藏游戏内 `#hud`（顶部资源栏/底部指令盘/小地图），全屏呈现精致优雅的 **靛蓝/曜石 × 鎏金帝国主页覆盖层**（跟随 `indigo`/`obsidian` 主题无缝切换！）。
2. **主页布局与核心入口（大气克制、零杂乱、1280×800 与 1024×768 零溢出）**：
   - **左侧英雄导航栏**（留出右侧广阔视野欣赏旋转的 3D 活体城邦与山河！）：
     - 皇冠/圣盾鎏金徽章 + **`代号：帝国`** / `PROJECT EMPIRE` + 副标题（`确定性实时战略 · 八大文明史诗争霸`）；
     - **主按钮（醒目鎏金）**：**`遭遇战部署`**（打开升级后的 8 文明大厅，配置文明/模式/地图后开战）；
     - **快捷按钮**：**`快速开局`**（按上次配置或默认配置一键秒进实战）；
     - **次级功能入口**：
       - **`文明百科与科技树`**（直接打开交互式 8 文明图鉴与科技树弹窗）；
       - **`沙盒阅兵场`**（展开精美的内置沙盒画廊卡片：`时代跃迁与奇观阅兵场`、`八大文明大阅兵`、`M10A 帝国深度对决`、`铁蹄与城墙攻防战`、`AI 宗师自动观战`、`高低坡行军`，点击即玩！）；
       - **`音画与主题设置`**（直接切换 `靛蓝 / 曜石` 主题、开关配乐与音量）；
   - **右下角精致版本与操作提示徽章**（如「滚轮缩放 · 按住滚轮拖动旋转视角 · `F6` AI 副官 · `F9` 调试台」）。
3. **游戏完整闭环导航**：
   - 点击开战进入实战后，关闭主页、`setShowcaseOrbit(false)`、显示 `#hud` 并正常开始对局；
   - 在设置菜单（`settings-menu.ts`）与战后结算弹窗（`postmatch-modal.ts`）增加 **`返回主页`** 按钮，实现 `主页 ⇄ 大厅/百科/沙盒 ⇄ 实战 ⇄ 结算 ⇄ 返回主页` 的完整商业级游戏闭环！
4. **开发者 / 自动化直达兼容（极其关键！）**：
   - URL 带 **`?scenario=...`**、**`?play=1`**、**`?dev=1`** 时，自动跳过主页直接进入实战/沙盒，确保所有既有快捷调试链接无缝工作！

### B. 8 文明史诗大厅与 Worker 全面解锁
1. **扩展 `MatchFormat`（`sim.worker.ts` & `skirmish-lobby.ts`）**：
   - 支持全套对战规模：
     - `1v1`（2 文明单挑）
     - `2v2`（4 文明双人同盟战）
     - `3v3`（6 文明三人同盟战）
     - `4v4`（**8 文明四对四史诗团战**）
     - `ffa4`（4 文明混战）
     - `ffa6`（6 文明混战）
     - `ffa8`（**8 文明全员大混战！**）
   - 解除 `sim.worker.ts:149` 的 `Math.min(128, ...)` 硬上限 → 提升至 **`Math.min(224, ...)`**（契约最大 256）；
   - 自动为 2–8 席分配**不重复的文明**（当 8 人同场时，正好让全部 8 大文明同台竞技，各自使用 `TEAM_COLORS[0..7]` 皇家八色与独立队伍/阵营名！），同时支持大厅里选择我方文明与首位宿敌文明（或“全随机八国”）。
2. **地图尺寸梯度与智能推荐（`skirmish-lobby.ts`）**：
   - 提供完整 7 档尺幅：`64×64 紧凑`、`80×80 标准`、`96×96 宏大`、`128×128 辽阔`、`160×160 史诗 (6–8人推荐)`、`192×192 广袤`、`224×224 帝国版图 (8国终极战)`；
   - 切换对战规模时若当前地图过小（如选 `3v3 / ffa6` 时 `< 128`，或选 `4v4 / ffa8` 时 `< 160`），自动贴心切换至推荐尺幅并提示，避免 8 国挤爆小图！
   - 展示新增的 2 张史诗新地图（《山河王座》《群岛峡湾》）并优化 8 张地图按钮网格排布。
3. **8 势力外交与战后结算 UI 适配**：
   - 检查并优化 `diplomacy-modal.ts`、`postmatch-modal.ts`、`campaign-dialogs.css`，确保 8 个文明同时列出时滚动自然、行高紧凑、无任何横向/纵向溢出裁切！
4. **拉墙批量虚化接线（`input-controller.ts`）**：
   - 在 `previewWall` 中同步调用 `game.world?.updateWallGhost?.(...)` 展示整排虚化墙段，在 `cancelWallDrag` 中传 `[]` 清空。

### C. `tools/qa-visual` 主页与全流程适配
1. 更新 `tools/qa-visual/cli.mjs` 与 `tools/qa-visual/probes.mjs`：
   - 新增 **`home`** 检查项（访问无参数根路径 `/` 截拍主页 1280×800，断言 0 报错、0 溢出、主页可见、3D 背景正常渲染）；
   - `main` / `villager` / `narrow` / `lobby` / `techtree` 访问 `/?play=1`（或从主页点击进入），保证既有全部巡检用例 100% 绿灯！

---

## 3. 验收标准（达标即交付，不钻牛角尖）

1. 无参访问 `/` 优雅展示 3D 巡航主页；点击「快速开局」或「遭遇战部署 → 4v4 / 8国混战 · 192×192」可正常开打 8 大文明史诗大战；支持随时「返回主页」无内存/Worker 泄漏。
2. 必跑验证全绿：
   - `pnpm --filter @empire/client exec tsc --noEmit`
   - `pnpm --filter @empire/client build`
   - `pnpm qa:visual --only home,main,narrow,lobby --extra-scenarios age_evolution`（0 报错、0 溢出）
