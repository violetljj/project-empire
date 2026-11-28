# TASK-162：M16 遭遇战大厅精修 · 首页快速开战上下文 · 战役样式表去重合并

> **负责线**：Codex 4  
> **所属里程碑**：M16（UI 视觉质感与前端交互全面重塑）  
> **状态**：待执行  
> **核心目标**：在保留文明选择页「看图就懂怎么玩」高分美术基因的基础上，根治遭遇战大厅右栏被底栏腰斩的问题、补强文明档案的专属图标与紧凑特性排布、合并重复 CSS 补丁债，并升级首页「快速开始」预览与键盘导航体验。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改以下文件，**严禁触碰边界外任何文件**（特别是 `tech-tree*`、`settings-menu.*`、`styles.css`、`index.html`、`hud-*`、`command-panel.ts`、`selection-panel.ts`）：

- `packages/client/src/ui/campaign-dialogs.css`
- `packages/client/src/ui/skirmish-lobby.css`
- `packages/client/src/ui/skirmish-lobby.ts`
- `packages/client/src/ui/home-screen.ts`
- `packages/client/src/ui/home-screen.css`

### 跨模块接口保持兼容（不得破坏）
- `skirmish-lobby.ts` 必须完整保留 `export function renderCivRules(...)` 及其签名（被 `tech-tree-modal.ts` 直接导入复用）。
- 单个文件严格控制在 `≤ 600` 行（不得超过 `800` 行红线）。

---

## 2. 必须根治的四大问题与具体实现要求

### 2.1 P0：根治遭遇战大厅右栏「全体 AI 难度」被底部渐隐栏腰斩 + 表单质感追平人物立绘（`04_lobby.png` 实锤）
- **现状问题**：在 `1280×800` 桌面端，`skirmish-lobby.css` 右栏 `.lobby-scroll` 内部垂直间距偏松，导致「全体 AI 难度」标题刚好卡在 `.lobby-launch::before` 底部渐隐遮罩处被腰斩成半行；且当视线从极具辨识度的文明人物立绘移到右侧文字、表单控件与按钮时，表单排版、字号层级与材质细节明显掉了一截。
- **方案要求**：
  1. **表单排版与材质升级**：用克制的暗漆平面、清晰的分段标题（保留 `Noto Serif SC` 仪式感大标题，表单标签提清晰度至 `12px`、选项主字 `13px` 减少扁小发糊感）、统一精致的选中态鎏金边框（仅选中的选项与「开始战役」主按钮享金色重心，普通表单按钮克制沉稳不滥用金属反光），让右侧配置台质感追平左侧文明美术！
  2. **彻底消除首屏腰斩**：收紧右栏区段节奏与地图卡片留白，把地图微缩预览画布放大到更易读的 `92×92`~`96×96`，让 `1280×800` 首屏内「对局赛制 / 地图选择 / 全体 AI 难度」完整清晰收口，绝不半截腰斩！
  3. 为 `.lobby-scroll` 增加精致的动态滚动状态反馈（当下方仍有进阶规则/席位微调时，呈现轻柔渐隐边界 + 紧凑的“向下展开进阶规则与席位”微型提示条；滚动到底后自动淡出，绝不遮挡正文点击）。

### 2.2 P1：升级文明档案栏——消灭 70% 纯黑空带 + 专属建筑/兵种补实体图标
- **现状问题**：文明选择页右侧立绘与玩法徽章表现极佳（8/10），但下方「核心特性」单条撑满整行留下大片空黑，且「专属建筑 / 专属兵种」只有纯文字标签缺少实体缩略图。
- **方案要求**：
  1. 将文明档案里的「核心特性」列表升级为更紧凑均衡的 2 列卡片网格（或收敛阅读行宽并配细鎏金前缀徽点），彻底消灭右侧大面积死黑空白，同时减少纵向占用为上方立绘留出更舒展的舞台。
  2. 在「专属建筑 / 专属兵种」卡片（`.lobby-sig`）左侧嵌入对应的 2D 实体小图标（复用现有 `assets` 或直接引用 `assets.getIconUrl(defId, civ.archStyle, ...)` ——注意检查 `skirmish-lobby.ts` 构造参数或从 `../app/game-state.js` 安全获取 `assets`；无图标时优雅降级不破图），让玩家一眼把文明特色建筑/兵种与战局命令卡建立视觉记忆！

### 2.3 P0：合并 `campaign-dialogs.css` 与 `skirmish-lobby.css` 的重复规则债
- **现状问题**：`campaign-dialogs.css` 与 `skirmish-lobby.css` 同时定义了 `.lobby-civ-card`、`.lobby-dossier`、`.lobby-signatures`、`.lobby-map-btn`、`.lobby-launch-btn` 等大段相互覆盖的样式，维护极易踩坑。
- **方案要求**：
  1. 将全部 `.lobby-*` 与遭遇战大厅专属样式统一收敛至 `skirmish-lobby.css` 作为单一真相源；
  2. `campaign-dialogs.css` 仅保留跨弹窗共享的通用战役弹窗壳体、关闭键、标题栏、纹章肖像等基础样式（不得影响科技树、设置、外交、存档等复用 `campaignDialog()` 的弹窗！）。

### 2.4 P1：首页「快速开始」配置预览 + 方向键导航 + 键帽精修（`home-screen.ts` / `home-screen.css`）
- **方案要求**：
  1. **上次对局预览**：首页渲染或每次返回主页时，安全读取 `localStorage` 中 `SKIRMISH_STORAGE_KEY`（与 `lobby-roster.ts` 保持同一 key，容错 `JSON.parse` 失败），若存在上次保存的配置，则在「快速开始」按钮副标题中动态展示清晰预览（如 `圣盾王国 · 草原驿道 · 1v1` 或对应文明/赛制摘要），无记录时回退原有默认副标题。
  2. **完整键盘导航**：当首页可见且无弹窗打开时，支持 `ArrowUp` / `ArrowDown` 在主菜单按钮间循环移动焦点（带鎏金左侧指示条与清晰 `:focus-visible` 态），`Enter` / `Space` 直接触发。
  3. 精修首页底部快捷提示条的 `<kbd>` 键帽与层级呼吸感，保持开阔的 3D 城邦背景视野不被遮挡。

---

## 3. QA 兼容性红线（严禁破坏）

`tools/qa-visual/probes.mjs` 强校验以下内容，必须 100% 满足：
- 首页 `#home-screen` 可见按钮必须保留精确中文文案：`遭遇战`、`快速开始`、`文明百科`、`沙盒阅兵场`、`游戏设置`（且均不被遮挡、可点击、视口 0px 溢出）。
- 遭遇战大厅必须保留 `#skirmish-lobby-modal[open]`、全部 8 个可见 `button[data-civ]`、`#lobby-launch-btn`（且弹窗本身 0px 视口溢出）。
- 科技树/设置/存档等共用 `campaign-dialogs.css` 的弹窗样式不得出现坍塌或错位。

---

## 4. 验收命令与汇报要求

完成后依次执行以下验收命令并全部通过：
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm qa:visual
```
验收时请用肉眼检查 `tools/qa-visual/out/` 新生成的 `00_home_1280x800.png`、`04_lobby.png`、`05_techtree.png`（确认：① 遭遇战大厅右栏「全体 AI 难度」完整展示不再被底栏腰斩；② 左栏文明特性紧凑无大片空黑、专属卡带图标；③ 首页快速开始质感升级且 0px 溢出；④ 科技树未受 `campaign-dialogs.css` 清理影响；⑤ 0 报错 / 0px 溢出）。完成后简洁汇报修改文件、关键变更与验收结果。
