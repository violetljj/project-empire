# TASK-161：M16 顶栏降噪 · 遇袭警报与战报分轨防重叠 · 国力榜视觉克制 · Tooltip 与输入零回流

> **负责线**：Codex 5  
> **所属里程碑**：M16（UI 视觉质感与前端交互全面重塑）  
> **状态**：待执行  
> **核心目标**：根治右上角「遇袭 · Tab」覆盖战报的实机碰撞 Bug，降低顶栏与国力榜视觉噪声让玩家一眼聚焦核心战况，修复窄屏截断、UI 缩放下的 Tooltip 错位，以及 `pointermove`/滚屏的每帧布局回流。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改以下文件，**严禁触碰边界外任何文件**（特别是 `command-panel.ts`、`selection-panel.ts`、`hud-dock.css`、`hud-bottom.css`、`svg-icons.ts`、`styles.css`、`skirmish-lobby.*`、`tech-tree*`、`settings-menu.*`）：

- `packages/client/index.html`（**仅限** `<header id="top-bar">` 与 `<aside id="event-ticker">` / 右上角通知栈结构；**严禁触碰** `#bottom-dock` 与 `#boot-splash`！）
- `packages/client/src/ui/hud-topbar.css`
- `packages/client/src/ui/hud-feedback.css`
- `packages/client/src/ui/power-scoreboard.css`
- `packages/client/src/ui/imperial-policy.css`
- `packages/client/src/app/hud-controller.ts`
- `packages/client/src/app/gatherer-counts.ts`
- `packages/client/src/app/under-attack-tracker.ts`
- `packages/client/src/ui/event-ticker.ts`
- `packages/client/src/ui/rich-tooltip.ts`
- `packages/client/src/app/input-controller.ts`

---

## 2. 必须根治的五大问题与具体实现要求

### 2.1 P0：根治右上角「遇袭 · Tab」与 `#event-ticker` 战报碰撞重叠
- **现状问题**（攻城实机截图实锤）：`under-attack-tracker.ts` 将 `#btn-under-attack` 追加在 `.field-controls` 内并采用 `position: absolute; top: calc(100% + 6px); right: 0;`，直接叠压在 `#event-ticker`（如“紫宸拜占庭进入帝王时代”）的正上方，互相遮挡。
- **方案要求**：
  1. 在 `index.html` 的 `#hud` 内（原 `#event-ticker` 位置）建立统一的右上角纵向信息栈 `<div id="hud-alert-stack" aria-label="战况与警报">`，将 `#event-ticker` 放入其中；
  2. 修改 `under-attack-tracker.ts`，将 `#btn-under-attack` 挂载到 `#hud-alert-stack` 的首位（`prepend`，若容器不存在则回退 `.field-controls`），在 `hud-feedback.css` 中改为正常文档流（`position: relative; pointer-events: auto;`），当遇袭警报出现时，`#event-ticker` 自然平滑下移让出独立跑道，**数学级杜绝遮挡**！
  3. 当同时存在多个独立遇袭战线（`fronts.length > 1`）时，在 `#btn-under-attack` 内展示紧凑战线数徽标（如 `×2`），增强多线受袭告警价值。

### 2.2 P1：战况播报分类色标与可读性提升（`event-ticker.ts` + `hud-feedback.css`）
- 为 `EventTicker` 每条播报按事件语义添加 `data-tone`（`combat` 赤红、`milestone` 鎏金、`diplomacy` 青蓝、`economy` 翠绿），通过柔和左侧色带与图标/强调色让玩家 0.3 秒扫读区分「敌军进攻 / 时代跃迁 / 外交动态 / 科技完成」，并适当控制最多同时可见条数与优雅淡出，不侵入战场中央。

### 2.3 P1：收敛右下角国力榜视觉权重（`power-scoreboard.css`）
- **现状问题**：开局与日常对局阶段，`#power-scoreboard` 右侧两条高饱和色条过亮，在视觉上盖过了玩家更需要一眼确认的“选中单位与采集状态”。
- **方案要求**：
  1. 调低常态下国力榜的面板视觉响度（更沉静的暗漆底面、更轻的边线、`opacity: .84` 常态，悬停/聚焦时平滑回到 `1.0`）；
  2. 收细阵营对比条高度与饱和度（柔和发光而非刺眼高饱和纯色条），保持文字清晰可读但不再抢夺主操作焦点。

### 2.4 P1：顶栏信息降噪 + `1024×768` 窄屏完整可读 + 按钮表意清晰
- **采集人数角标降噪（`gatherer-counts.ts` + `hud-topbar.css`）**：
  - 采集者为 `0` 时给 `.gatherer-count` 添加 `.is-zero`（极低对比静音灰或收敛为细点，悬停资源格时完整显现），`> 0` 时以清晰暖金徽标呈现，消除一排 `0` 带来的数字杂讯；
  - 人口即将触顶（`population >= populationCap - 2 && population < populationCap`）为 `.population` 单元格加 `.near-cap` 琥珀温润提醒，触顶保持 `.capped` 赤红告警。
- **窄屏国策按钮防“神秘符号化”（`hud-topbar.css` + `imperial-policy.css`）**：
  - 修复 `≤1180px` 时 `#btn-imperial-policy .policy-abbr` 被 `display: none` 隐藏导致只剩神秘 `[图标 ✦0]` 的问题；窄屏下紧凑保留短文字与清晰间距，同时确保 `1024×768` 下 `#top-bar` 严格 **0px 横向溢出**。
- **右上角工具键清晰化（`index.html` + `hud-topbar.css` + `hud-controller.ts`）**：
  - 保持 `#btn-lobby`、`#btn-tech-tree`、`#btn-mute` DOM ID 与功能完全不变（`qa:visual` 强依赖点击 `#btn-lobby`），优化 `#btn-lobby` 样式排版让「新对局」文案或视觉语义在 1280×800 下清晰可辨而非误解为攻击键；`1024×768` 窄屏时优雅紧凑且不越界。

### 2.5 P1：修复 `rich-tooltip.ts` 缩放定位 + 消除 `input-controller.ts` 热路径布局回流
- **`rich-tooltip.ts`**：
  - 读取 `parseFloat(getComputedStyle(document.documentElement).zoom || '1')`（或 `visualViewport` 安全校正），修正用户在设置中调整「界面缩放 (`110% / 125%`)」时 Popover Tooltip 漂移或被视口边缘裁切的问题；
  - 优化 Tooltip 排版层级（标题、快捷键键帽、正文字距与副元信息色差）。
- **`input-controller.ts`**：
  - 缓存 `canvasRect` 与 `topBarHeight`（在 `window.resize` 与 `ResizeObserver` 回调中刷新，零时懒初始化），**彻底移除** `pointermove` 内高频调用的 `canvas.getBoundingClientRect()` 和 `scrollAtViewportEdge()` 每帧读取的 `topBarEl.offsetHeight`，降低低配机与内置浏览器主线程强制同步布局（forced reflow）抖动。

---

## 3. QA 兼容性红线（严禁破坏）

- 保留 `#top-bar`、`#civ-crest-btn`、`#res-food`、`#res-wood`、`#res-gold`、`#res-stone`、`#res-pop`、`#btn-idle-vil`、`#btn-mute`、`#btn-tech-tree`、`#btn-lobby`、`#event-ticker`、`#btn-under-attack`、`#victory-countdown`、`#toast-banner`。
- 所有 `#top-bar` 内可见按钮在 `1280×800` 与 `1024×768` 下均必须 `0px` 视口溢出。
- 不改动任何文件使其超过 `800` 行红线。

---

## 4. 验收命令与汇报要求

完成后依次执行以下验收命令并全部通过：
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm qa:visual --extra-scenarios siege_battle
```
验收时请用肉眼检查 `tools/qa-visual/out/` 新生成的 `01_main_1280x800.png`、`03_narrow_1024x768.png` 与 `06_siege_battle.png`（确认：① 攻城场景右上角「遇袭 · Tab」与 `#event-ticker` 战报分轨清晰零重叠；② 顶栏 0 采集角标清爽、1024×768 国策键与工具键不神秘不溢出；③ 国力榜视觉沉稳不喧宾夺主；④ 0 报错 / 0px 溢出）。完成后简洁汇报修改文件、关键变更与验收结果。
