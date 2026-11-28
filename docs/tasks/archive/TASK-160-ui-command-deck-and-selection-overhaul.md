# TASK-160：M16 对局底栏一体化重构 · 指令卡修复 · 战术图标分化 · 增量 DOM 与队列交互

> **负责线**：Codex 2  
> **所属里程碑**：M16（UI 视觉质感与前端交互全面重塑）  
> **状态**：待执行  
> **核心目标**：彻底解决当前对局底栏「134px 视觉割裂、指令卡右偏错位、未解锁专属建筑霸占 `Q` 键、资源跳变重建 DOM 吞点击、攻城战术图标雷同、生产队列无法点消」六大核心痛点，让对局 HUD 的一眼可读性追平文明选择页。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改 / 新增 / 删除以下文件，**严禁触碰边界外任何文件**（特别是 `index.html`、`styles.css`、`hud-topbar.css`、`hud-feedback.css`、`hud-controller.ts`、`input-controller.ts`、`skirmish-lobby.*`、`tech-tree*`、`settings-menu.*`）：

- **修改**：
  - `packages/client/src/app/command-panel.ts`（拆分后严格控制在 `≤ 600` 行，**严禁超过 `800` 行**）
  - `packages/client/src/app/selection-panel.ts`
  - `packages/client/src/ui/hud-dock.css`
  - `packages/client/src/ui/svg-icons.ts`
- **新增**：
  - `packages/client/src/app/command-card.ts`（建议 `≤ 320` 行：指令卡 DOM 创建、增量状态补丁、资源缺口渲染、锁态/冷却态同步）
  - `packages/client/tests/command-panel.test.ts`（聚焦排序/热键/增量更新/图标分化的快速单测）
- **删除（合并去重）**：
  - `packages/client/src/ui/hud-bottom.css`（全部有效规则整合进 `hud-dock.css`，同时移除 `command-panel.ts` 顶部 `import '../ui/hud-bottom.css';`）

### 跨模块接口保持兼容（不得改动签名）
- `command-panel.ts` 必须完整保留现有导出：`activeCommandHotkeys`、`invalidateCommands`、`resetCommandPanel`、`clearCommandSelection`、`mountBuildTabs`、`bindBuildTabs`、`renderCommandButtons`。
- `selection-panel.ts` 必须完整保留现有导出：`renderSelectionDetails(sel, p0, snapshot, setMarkup)`。
- `svg-icons.ts` 保留所有现有 `HudIconKey` 并新增 `'attackGround'`（不得删除已有 key）。

---

## 2. 必须根治的六大问题与具体实现要求

### 2.1 P0：消灭 134px 视觉割裂——底栏重排为「左下联排一体化指挥台」
- **现状问题**：`hud-dock.css` 将 `#command-panel` 放在最左、`#selection-panel` 孤悬底栏正中，两者相隔 ~134px；选中村民后眼睛被迫在左下建城卡和底中头像之间来回扫，且 `.sel-status-line`（“采集中 / 行军中”）仅 `11px` 极不醒目。
- **方案要求**：
  1. 重排 `#orders-dock` 为紧凑的**左下联排集群**（`display: flex; align-items: flex-end; justify-content: flex-start; gap: 8px;`，`#selection-panel` 在左作为身份与状态锚点，`#command-panel` 紧贴其右 8px 承接可下达命令），将中右侧大片视野彻底留给战场直至 `#minimap-panel`。
  2. 响应式宽度自洽：在 `1280×800` 与 `1024×768` 下，`#selection-panel`（常规 `250–284px`，`≤1120px` 时 `232–244px`）+ `8px` + `#command-panel`（4 列）与右下 `#minimap-panel` 之间必须保留充足留白，**绝不重叠、绝不溢出视口（0px overflow）**。
  3. **强化当前状态可读性**：升级 `#sel-inspector .sel-status-line` 为 `12.5px–13px` 清晰状态徽条（不再是 11px 灰字），按单位当前动作赋予语义边色与微底色（用安全 fallback 避免依赖其他 CSS 任务）：
     - 采集/耕作/贸易中：翠绿（`var(--status-work, #79d39b)`）
     - 行军/建造/修理中：鎏金（`var(--status-march, var(--gold-hi))`）
     - 攻击/交战中：赤红（`var(--status-combat, #e8695c)`）
     - 待命/空闲：琥珀提醒（`var(--status-idle, #f0bb5a)`）
     让玩家选村民 0.3 秒一眼确认「选了谁 · 正在采集中 / 携带 N 食物」并无缝向右扫到建造键。

### 2.2 P0：彻底修复指令卡右偏 Bug + 合并 `hud-bottom.css` + 克制暗漆材质与字号层级重塑
- **设计标杆**：请直接对照参考样张 `E:\rtx\tmp\ui-review-20261128-empire\command-panel-study.png`（右侧「同尺寸设计试排」）。
- **根因**：`hud-dock.css` 中 `.cmd-btn { justify-content: flex-end; }`（Flex 纵轴底对齐）被 `hud-bottom.css` 的 `#command-grid .cmd-btn { display: grid; ... }` 继承且缺少 `grid-template-columns: minmax(0, 1fr)`，导致 CSS Grid 将整个内容列硬推贴在右侧边框上；同时旧版每张普通指令卡都堆了金属高光渐变 + 内描边 + 外黑框 + 阴影，六个按钮并排像六枚同样贵重的勋章，导致真正重要的文明专属与选中激活态失去强调空间；字号仅 `11.5px / 10px` 挤作一团极费眼。
- **方案要求**：
  1. 将 `hud-bottom.css` 合并进 `hud-dock.css` 并删除 `hud-bottom.css`，建立底栏样式单一真相源。
  2. `#command-grid .cmd-btn` 明确声明 `display: grid; grid-template-columns: minmax(0, 1fr); grid-template-rows: auto auto auto; justify-content: stretch; justify-items: center; align-items: center;`，确保头像/图标、标题、费用在玄黑与青黛双主题、1280×800 与 1024×768 下全部**严格水平居中**。
  3. **材质克制降噪（告别“六枚贵重金属盒”）**：
     - 普通指令卡采用**沉稳扁平暗漆面 + 极轻细线分隔/微圆角底面**，移除廉价泛滥的立体金属高光与盒中盒重阴影；
     - 把**鎏金顶边、暖金微光与立体强调**严格留给：**激活态（`.active`）、悬停态（`:hover`）与已解锁文明专属卡（`.cmd-unique:not(.is-locked)`）**！
  4. **中文可读性字号跃升**：
     - 指令标题提升至 **`13px–13.5px` Medium/SemiBold 象牙白**（战术指令卡可达 `13.5–14px`，建造/生产多列紧凑态 `12.5–13px`，绝不再退回 11.5px）；
     - 副标题/费用提升至 **`11px–12px`** 清晰对比灰/彩色资源字，与标题拉开 `≥ 2px` 层级差，让动词和价格一扫即读。
  5. 明确区分两种不可用态：
     - **时代未解锁（`.is-locked`）**：深暗沉底 + 右上角精致锁印 + 底部展示所需时代（如 `城堡时代`），无刺眼高亮；
     - **资源不足（`.cant-afford:not(.is-locked)`）**：图标适度降饱和但清晰可辨，底部完整显示资源费用且仅缺口资源高亮赤红（`.cost-item.lack`），悬停 tooltip 展示“缺 X”。

### 2.3 P0：战术指令分组排布 + 解锁优先排序 + 黄金热键归位 + 头部停止键 `[S]` 标识
- **现状问题**：
  - 军事/攻城单位的「行动指令（攻击移动/停止待命/轰击地面）」和「部队阵形（方阵/散阵/分翼）」混排在两行里，眼睛要交叉找；
  - `addVillagerCommands()` 将 `[...uniques, ...buildMenu[tab]]` 直接拼接，导致未解锁的城堡时代专属建筑（如 `黑曜石神坛`）排在第 1 格抢走 `Q` 键，把黑暗时代最常用的 `房屋` 挤到 `W`；且热键池 `Q W E R F G Z X C V` 跳过了 `A S D`；顶部 `停止` 按钮没有标明 `S`。
- **方案要求**：
  1. **军事/攻城战术盘语义分组**（严格对齐 `command-panel-study.png` 右侧设计）：当选中军事/攻城单位展示战术指令时，使用清晰的轻量分组标题行（如 `行动指令` 与 `部队阵形`，附细横线，零额外堆砌盒子）：
     - 第一组「行动指令」：`A 攻击移动`、`S 停止待命`、`T 轰击地面`（以及载具卸载 `U` / 主动战技 `F` 等归入对应行动区）；
     - 第二组「部队阵形」：`Q 方阵队形`、`W 散阵躲避`、`E 分翼包抄`（若有野战筑城如拒马桩可单列轻量分组或紧随其后）。
  2. **村民建造解锁优先排序**：各建造页签内按 **① 已解锁文明专属建筑 → ② 已解锁常规建筑 → ③ 未解锁建筑（按时代升序）** 排序。
  3. **锁定卡绝不浪费黄金热键**：未解锁的未来时代建筑不消耗热键槽（不显示 `Q/W/E/R`，也不注册到 `activeCommandHotkeys`），让黑暗时代经济页签的 `Q=房屋 / W=农田 / E=伐木场 / R=磨坊` 顺手自然。
  4. 优化建造模式热键池为连贯左手区 `Q W E R A D F G Z X C V`（自动避开 `reserved` 与 `S`）；`mountBuildTabs()` 在 `#btn-cmd-stop` 内补充清晰 `<kbd class="cmd-key-pill">S</kbd>`，并在建造页签旁提供轻量 `B` 切换提示。

### 2.4 P0：拆分 `command-card.ts` 并实现增量 DOM 补丁（根治闪烁与吞点击）
- **现状问题**：`command-panel.ts` 达 767 行且将资源值拼入 `cmdKey`，导致每次村民交资源都触发 `cmdGridEl.innerHTML = ''` 整盘销毁重建，造成卡片悬停动画弹回、图标闪烁，且在 `pointerdown`→`click` 之间若资源跳变会**直接吞掉玩家点击**。
- **方案要求**：
  1. 抽离 `packages/client/src/app/command-card.ts`，封装 `CommandButton` 类型、分组标题渲染、结构键计算、按钮创建与原位增量同步 `patchCommandTile()`。
  2. 将刷新分为两层：
     - **结构变更键（`structureKey`）**：仅包含选中实体类型/数量签名、当前建造页签、时代、已研科技、互斥分支、按钮列表 ID/分组/标题/锁定态；仅当结构变化时才重建 DOM 与 `activeCommandHotkeys`。
     - **高频状态同步（`syncCommandStates()`）**：当仅资源、队列计数、生产进度、冷却时间、当前激活模式变化时，**不销毁任何 `<button>`**，直接原位更新 `.cant-afford`、`.active`、`aria-pressed`、`.cmd-btn-cost` 缺口高亮、`.cmd-btn-badge`、`--progress` 与最新 tooltip 内容！

### 2.5 P0：重构战术指令 & 三阵形图标为高轮廓极简几何符号（`svg-icons.ts`）
- **现状问题**（`command-panel-study.png` 左图实锤）：
  - 「攻击移动」和「轰击地面」共用同一把剑；
  - 「方阵 / 散阵 / 分翼」由 8~9 枚发亮小盾构成，缩到按钮尺寸后金属高光比阵形轮廓还抢眼，完全丧失图形直觉。
- **方案要求**（直接参考 `command-panel-study.png` 右侧极简高轮廓风格，采用温润象牙金/淡金单双色纯净矢量，告别小盾高光堆砌！）：
  1. 新增 **`attackGround`** 图标：斜落炮弹/投射体 + 地面椭圆涟漪/弹着准心；
  2. 重绘 **`attackMove`** 图标：锐利斜向突进箭矢/矛头（一眼读出“向前进攻”）；
  3. 重绘 **`stop`** 图标：方正锚点 + 四角定位框（一眼读出“原地警戒待命”）；
  4. 重绘三大阵形图标：
     - **`formationBox`**：干净整齐的 3×2 实心方阵块；
     - **`formationStaggered`**：清晰的五点菱形疏散点阵（防溅射）；
     - **`formationFlank`**：两条对称向外弯绕的双翼夹击箭头；
  5. 在 `command-panel.ts` 中将「轰击地面」的 `fallbackIconKey` 改为 `'attackGround'`。

### 2.6 P1：选中面板队列点击取消 + 多选兵种分组筛选 & 分色血条（`selection-panel.ts`）
- **队列取消**：当选中的是己方单栋建筑且非只读/观战/结局态时，为 `#sel-queue` 的当前生产项（`.queue-head`）与等候项（`.queue-chip`）赋予 `data-cancel-queue-index="<idx>"` 与悬停 `×` 提示；在 `selection-panel.ts` 绑定一次事件委托监听，点击时调用 `sendCommand({ type: 'cancel_train', playerId: p0.playerId, buildingId: first.id, queueIndex })` 并播放轻提示音效。
- **多选增强**：当 `sel.length > 1` 时：
  1. 在 `#sel-grid` 顶部增加紧凑的**兵种汇总筛选条**（按 `defId` 分组，例如 `村民 ×3`、`骑士 ×5`，若超过 1 种类型则显示；点击某类芯片仅保留该兵种在 `game.selectedIds`，`Shift+点击` 剔除该兵种，随后调用 `invalidateCommands()` 立即刷新视图）；保留原有 `.unit-tile` 单体格与 `input-controller.ts` 点击联动。
  2. 为每个 `.unit-tile-hp > div` 按血量百分比添加 `warn`（`≤55%`）/ `crit`（`≤28%`）类并配色（绿 / 琥珀 / 赤红），告别一律绿色血条。

---

## 3. QA 兼容性红线（严禁破坏）

必须保持以下 DOM ID / 属性 / 选择器完整可用（`tools/qa-visual/` 强依赖）：
- `#selection-panel`、`#sel-title`、`#sel-sub`、`#sel-inspector`、`.sel-status-line`、`[data-stat="carry"] > span:last-child`、`#sel-queue`、`#sel-grid`、`.unit-tile[data-eid]`
- `#command-panel`、`#command-grid`、`#vil-build-tabs`、`#btn-cmd-stop`、`#cmd-tooltip`
- `#command-grid button[aria-label^="房屋"]:not(:disabled):not(.cant-afford)`（且点击后 `aria-pressed="true"`）
- `#minimap-panel`、`#minimap-canvas`、`#map-scale`、`#btn-center-tc`

---

## 4. 验收命令与汇报要求

完成后依次执行以下验收命令并全部通过：
```powershell
pnpm typecheck
pnpm vitest run packages/client/tests/command-panel.test.ts
pnpm --filter @empire/client build
pnpm qa:visual --extra-scenarios siege_battle
```
验收时请用肉眼查看 `tools/qa-visual/out/` 新生成的 `01_main_1280x800.png`、`02_villager_1280x800.png`、`03_narrow_1024x768.png` 与 `06_siege_battle.png`（确认：① 指令卡严格居中不再贴右墙；② 房屋位于 `Q` 而非被城堡建筑占用；③ 左下 `#selection-panel` 与 `#command-panel` 一体化无 134px 割裂且 1024×768 无重叠；④ 投石车「攻击移动」与「轰击地面」图标清晰可辨；⑤ 0 报错 / 0px 溢出）。完成后简洁汇报修改文件、关键变更与验收结果。
