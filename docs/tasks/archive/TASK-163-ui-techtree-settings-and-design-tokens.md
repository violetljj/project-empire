# TASK-163：M16 科技树高密度重组与筛选搜索 · 设置滑块进度修复 · 全局设计令牌校准

> **负责线**：Codex 1  
> **所属里程碑**：M16（UI 视觉质感与前端交互全面重塑）  
> **状态**：待执行  
> **核心目标**：彻底修复设置面板与调音台滑块金色进度条永久卡死在 50% 的真 Bug；重塑文明科技树的信息密度、暗漆融底肖像、即时筛选/搜索与结构化检视栏，合并重复 CSS 补丁债，并校准青黛/玄黑双主题的全局语义令牌。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改 / 删除以下文件，**严禁触碰边界外任何文件**（特别是 `index.html`、`hud-*`、`command-panel.ts`、`selection-panel.ts`、`skirmish-lobby.*`、`home-screen.*`、`campaign-dialogs.css`）：

- **修改**：
  - `packages/client/src/ui/tech-tree.css`
  - `packages/client/src/ui/tech-tree-modal.ts`（注意：现有 510 行，改动后严格控制在 `≤ 680` 行，绝不超 `800` 行）
  - `packages/client/src/ui/settings-menu.css`
  - `packages/client/src/ui/settings-menu.ts`
  - `packages/client/src/styles.css`（**仅限** `:root` / `[data-theme="indigo"]` / `[data-theme="obsidian"]` 令牌段与通用基础控件；**严禁触碰**顶部 `@import` 顺序与底部 `#boot-splash` 规则段！）
- **删除（合并去重）**：
  - `packages/client/src/ui/tech-tree-modal.css`（将全部有效规则合并进 `tech-tree.css` 并移除 `tech-tree-modal.ts` 的 `import './tech-tree-modal.css';`）

---

## 2. 必须根治的四大问题与具体实现要求

### 2.1 P0：修复设置面板 & 顶栏调音台全部滑块金色轨道冻结 50% Bug（`settings-menu.ts` + `settings-menu.css`）
- **根因**：`settings-menu.css:40` 使用 `linear-gradient(..., var(--val, 50%), ...)` 绘制滑块已填充的金色轨道，但 `settings-menu.ts` 从未给任何 `<input type="range">` 写入 `--val` CSS 变量！导致音量、镜头速度、缩放速度、界面缩放等所有滑块的金色填充条永远僵死在正中 50%。
- **方案要求**：
  1. 在 `settings-menu.ts` 中编写统一辅助函数 `syncRangeTrack(input: HTMLInputElement)`，按 `(Number(input.value) - min) / (max - min) * 100` 精确写入 `input.style.setProperty('--val', `${pct}%`)`。
  2. 在所有 `<input type="range">` 的**初始化同步、用户输入 `input`/`change` 事件、恢复默认设置、以及订阅偏好变更回调**中全部调用 `syncRangeTrack()`（覆盖主设置弹窗全部 4 个标签页 + 顶栏悬浮调音台的全部滑块！）。
  3. 检查并微调 `settings-menu.css` 滑块在禁用/静音态下的视觉衰减效果，确保拖动丝滑跟手、视觉真实驱动引擎。

### 2.2 P0：合并 `tech-tree-modal.css` 进 `tech-tree.css`（消除双层 CSS 债）
- 将 `tech-tree-modal.css` 中有效样式与 `tech-tree.css` 整合并清理重复选择器，删除 `tech-tree-modal.css` 与 `tech-tree-modal.ts` 的重复 import，保证科技树样式只有唯一权威来源。

### 2.3 P1：科技树全面升维——消灭「文明专属」4 行撑高空洞 · 暗漆融底 · 筛选搜索 · 结构化检视栏
- **现状问题**（`05_techtree.png` 实锤）：
  - **最严重的结构性排版浪费**：「文明专属」一行中，城堡时代有 4 项、黑暗时代为空、封建/帝王各 1 项，导致整行 4 列被生生撑高到 **4 张卡高**，留下大片黑洞空白，直接把常用的「房屋」和基础经济建筑推到了屏幕最下沿！
  - `.tt-portrait` 带着刺眼的米白底框浮在暗黑漆面上；
  - 没有按类别筛选或关键词搜索入口，查找某个兵种/科技需要漫长滚动；
  - 底部 `#tt-inspector` 把所有信息压成单行纯文本，扫读困难；且普通卡片滥用金属光泽框，失去重点层级。
- **方案要求**：
  1. **根治「文明专属」撑高空洞（核心排版手术）**：
     - 当单个时代单元格内包含 `≥ 2` 张卡时（如城堡时代 4 项专属），单元格内部改为 **紧凑 2 列微网格（`grid-template-columns: repeat(2, minmax(0, 1fr))`）或更紧凑的横向双排流**，把 4 项专属的高度直接压半（4 层 → 2 层）！
     - 同时把核心常用基础行（城镇/经济/军事）与文明专属行的垂直排布做到极致紧凑（或将文明专属作为紧凑顶部横向条带/不撑破首屏），确保一打开科技树，**「文明专属」与「房屋/农田/城镇中心」等高频基础条目全部清晰同屏、零大片空洞，单屏可见 3–4 行以上**！
  2. **暗漆融底肖像 + 材质克制**：消除 `.tt-portrait` 的刺眼米白方底，改用深墨径向暗底 + 内阴影暗角；普通科技卡改用沉静扁平暗漆面（无滥用金属浮雕），仅在**文明专属 / 悬停 / 选中**时呈现典雅鎏金边框；标题字号清晰提升至 `12.5–13px`，价格与副信息 `11px` 拉开层级。
  3. **即时筛选胶囊 + 搜索框**：在科技树文明页签下方（或同栏右侧紧凑排布）增加：
     - 5 枚轻量筛选按钮：`全部` / `建筑` / `兵种` / `科技` / `专属`（默认 `全部`）；
     - 1 枚即时搜索框（`placeholder="搜索建筑、兵种或科技…"`，带一键清空 `×`），支持实时过滤中文名称与简述；命中 0 项时展示友好空态提示，切换文明时平滑保持或重置合理状态。
     - **注意**：默认打开时必须处于 `全部` 且无搜索词，确保 `qa:visual` 立即检测到 `.tt-card[data-kind="tech"]`！
  4. **结构化底部检视栏（`#tt-inspector`）**：悬停或点击任意卡片时，底栏不再输出一长串平铺文本，而是分块呈现：`[名称 + 时代/专属徽标]` · `[彩色资源花费芯片]` · `[核心属性/克制/效果摘要]` · `[前置/互斥条件]`，紧凑占高不超过 2 行，绝不挤压主矩阵区。

### 2.4 P1：全局双主题设计令牌校准（`packages/client/src/styles.css`）
- 仅在 `:root`、`:root[data-theme="indigo"]`、`:root[data-theme="obsidian"]` 令牌段补充清晰的语义状态色与禁用态层级变量：
  - `--status-work`（采集/运转翠绿）、`--status-march`（行军/建设鎏金）、`--status-combat`（交战赤红）、`--status-idle`（待命琥珀）；
  - 校准玄黑（`obsidian`）与青黛（`indigo`）主题下的 `--slate` / `--slate-lo` / 禁用态边框对比度，使未解锁态既克制又不至于糊成黑块。
- **严禁触碰** `styles.css` 顶部的 `@import` 语句与 `#boot-splash` 启动页样式！

---

## 3. QA 兼容性红线（严禁破坏）

- 必须保留 `#tech-tree-modal[open]`、全部 8 个可见 `button[data-civ]`、`.tt-card[data-kind="tech"]`、`#tt-inspector`。
- 打开科技树与设置弹窗在 `1280×800` 与 `1024×768` 下均必须 `0px` 视口溢出。

---

## 4. 验收命令与汇报要求

完成后依次执行以下验收命令并全部通过：
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm qa:visual
```
验收时请用肉眼检查 `tools/qa-visual/out/` 新生成的 `05_techtree.png` 与 `01_main_1280x800.png`（确认：① 科技树肖像融入暗漆无白块、单屏可见 3–4 行、顶部筛选/搜索栏与底部结构化检视栏清晰美观；② 设置面板/调音台全部滑块 `--val` 真实随值变化；③ 0 报错 / 0px 溢出）。完成后简洁汇报修改文件、关键变更与验收结果。
