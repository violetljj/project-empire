# TASK-209 — M24 路线 2（Codex 2）：RTS 操控闭环、全建筑驻军交互、HUD/科技树与战后/录像 UX 升级

- **负责人**：Codex 2
- **所属阶段**：M24 全仓深度问题清零与系统纵深强化
- **核心目标**：修复全部非石墙建筑的手动进驻/全员出城与驻军角标缺失；遵循“任何热键操作必须有清晰可见 UI 入口”原则补齐顶栏闲置军事按钮与暂停菜单读档入口；解耦 `WASD` 镜头移动与 `QWERASDF` 指令键冲突；修复 `Shift+双击` 误清选兵、拆毁倒计时暂停冻结、`1024×768 + 110%` 缩放顶栏溢出、`161` 项科技树窄屏拥挤与重复；升级多建筑联合指令、右键取消队列、`Tab` 分队轮切、全局全选键、以及交互式战后曲线与录像快捷键。

---

## 0. 严格文件写入边界（零重叠 & 反“屎山”红线）

### 仅允许修改 / 新增以下文件
- `packages/client/index.html`
- `packages/client/src/app/{input-controller,keyboard-input,battlefield-orders,battlefield-picking,command-panel,command-card,selection-panel,hud-controller,game-state,game-preferences}.ts`
- `packages/client/src/render/{camera-rig,battle-overlay,queue-path-visuals}.ts`
- `packages/client/src/ui/**`（**绝对禁止修改 `archive-modal.ts` 与 `multiplayer-lobby.ts`**，该 2 文件由 Codex 4 独占！）
- `packages/client/tests/m24-controls-ux.test.ts`（新建专项控制与 UI 单测，**≤ 450 行**）

### 严禁修改（Hard Forbidden）
- **`packages/client/src/ui/archive-modal.ts`**、**`packages/client/src/ui/multiplayer-lobby.ts`**
- `packages/client/src/app/{session-controller,multiplayer-session,save-load-controller}.ts`
- `packages/client/src/render/{battlefield-feedback,evolution-kits,projectile-visuals,building-lifecycle-fx,world-renderer,render-budget}.ts`
- `packages/client/src/{audio,worker,net,storage,assets}/**`
- `packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`tools/**`
- **复杂度与反屎山红线**：`packages/client/src/app/command-panel.ts` 现已 `783` 行，**严禁突破 `800` 行**！若需新增多建筑/驻军/删除按钮构建逻辑，请将纯构建辅助函数拆分到 `packages/client/src/ui/` 下的轻量模块（`≤ 450` 行）再由 `command-panel.ts` 薄壳调用。**严禁执行 `git commit`**。

---

## 1. P0 — 全建筑驻军、可见 UI 入口与操控核心缺陷修复

1. **全防御/驻军建筑手动进驻、全员出城与世界角标（`battlefield-cursors.ts:78-82`, `battlefield-orders.ts:442`, `command-panel.ts:313-316, 686-699`, `battle-overlay.ts:73`）**：
   - **右键驻扎（`battlefield-cursors.ts:78-82`）**：放开 `canBoardCarrier`，允许己方合法标签单位（依据 `targetDef.garrison.allowedTags`）右键进驻**所有**拥有 `targetDef.garrison` 的已建成己方建筑（`town_center`, `watch_tower`, `keep_tower`, `castle`, `stone_bastion`, `theodosian_bastion`, `harbor_fort`, `stone_wall`）；
   - **修复误传 `targetEntity.ownerId` 与双响提示（`battlefield-orders.ts:442`）**：发送 `garrison` 命令时 `playerId` 必须使用 `game.localPlayerId`（与其它命令一致，禁止直接信任 `targetEntity.ownerId`），同时避免一次登墙触发重复音效/提示；
   - **「全员出城」按钮（`command-panel.ts:313-316, 686-699`）**：只要选中拥有 `def.garrison` 的己方建筑（无论单选还是多选同一类型/驻军建筑），均渲染可见的「全员出城 / 撤离城墙」指令卡（`ungarrison`，当 `garrisonCount === 0` 时置灰显示 `空置`）；
   - **世界头顶角标（`battle-overlay.ts:73`）**：移除 `entity.kind === 'unit'` 限制，使城镇中心、箭塔、城堡、棱堡、石墙驻军时同样在头顶显示 `驻军 N` / `载员 N` 角标。

2. **补全「仅快捷键、无可见 UI」违规项（`index.html`, `hud-controller.ts`, `settings-menu.ts`）**：
   - **顶栏闲置军事单位按钮（`index.html:43`, `hud-controller.ts`, `hud-topbar.css`）**：紧邻 `#btn-idle-vil` 新增 `#btn-idle-mil` 按钮与计数（显示闲置军事单位数量，点击调用 `selectNextIdleMilitary()` 并高亮 `has-idle`，标注快捷键 `,`）；
   - **暂停菜单「读取进度 / 档案」入口（`settings-menu.ts:209-215, 250-260, 408`, `keyboard-input.ts`）**：在 `.sp-game-actions` 内新增「读取进度 / 档案」按钮（快捷键提示 `Ctrl L` / `F8`）；由于 `session-controller.ts` 与 `archive-modal.ts` 属 Codex 4 边界，点击该按钮在关闭菜单后通过 `hooks.onLoad?.()` 或派发自定义事件（如 `window.dispatchEvent(new CustomEvent('empire:open-archive'))`）由 `keyboard-input.ts`（持有 `session`）调用 `session.openArchive()` 即可，**零越界**；同时顺手修复 `settings-menu.ts:408` 恢复默认音量 `0.85` 与底层默认 `0.62` 不一致的问题（统一为 `0.62`）。

3. **`WASD` 镜头平移与 `QWERASDF` 指挥热键解耦（`camera-rig.ts:176-179`, `keyboard-input.ts:155`, `settings-menu.ts`, `game-preferences.ts`, `hotkey-help-modal.ts`）**：
   - 在 `game-preferences` 与 `settings-menu.ts`「操控」页新增按键方案选项（如「方向键平移（经典 RTS，不抢 QWERASDF 指令键）」与「WASD + 方向键平移（命令热键生效时优先指令 / 或独立切分）」），默认保证在经典 RTS 模式下**`QWERASDF` 指令键与镜头平移互不抢键**；并在 `hotkey-help-modal.ts` 完整列出镜头平移键、框选修饰键与全套新热键。

4. **`Shift+双击` 清选、HUD 遮挡漏选与单位删除/拆毁倒计时（`input-controller.ts:380-427`, `battlefield-picking.ts:210-219`, `command-panel.ts:617, 645-672`）**：
   - `Shift + 双击` 必须**追加**屏内同型实体而不是清空已有选区（`selectAllVisibleOfType` 增加 `append?: boolean` 或移除无条件 `game.selectedIds.clear()`）；
   - `selectAllVisibleOfType`（`battlefield-picking.ts:217`）过滤掉 `e.action === 'dead' || e.hp <= 0`，不再使用易受顶栏/队列条/提示框遮挡误杀的 `document.elementFromPoint(p.x, p.y) === canvas`，改用视口边界 `rect` 判定（允许忽略纯粹浮层 HUD 覆盖）；支持双击己方建筑全选屏内同型建筑，以及 `Ctrl + 左键单击` 同等效全选屏内同型；
   - **非国王单位删除（`command-panel.ts:645`）**：当选中不含国王的己方单位时同样提供「遣散 / 删除」（`Del`，二次确认后发 `delete_entity`），解决满人口卡兵痛点；
   - **拆毁倒计时真实过期**：暂停（`speed === 0`）期间通过定时器（`setTimeout` 触发 `invalidateCommands()` + `updateHud()`）让 `3.5s` 二次确认到期后自动复位，不再僵死显示「确认拆毁」。

5. **`Alt+拖拽` 边界与纯军事框选键（`input-controller.ts:418-425`）**：
   - 若 `Alt + 拖拽` 框内无农民（例如全选军事单位），不要直接清空已选或陷入空选，若同时有其他修饰/或仅在存在匹配农民时过滤农民（并给出清晰说明）；新增纯军事单位框选修饰键（如 `Ctrl + Alt + 拖拽` 或可在偏好中切换，避免与 `Ctrl+左键` 冲突），使关闭 `preferMilitary` 时仍能单手框出纯军团。

6. **科技树弹窗 `161` 项窄屏拥挤重构（`tech-tree-modal.ts:159-205, 279`, `tech-tree.css:3, 74, 231`）**：
   - 修复 `tech-tree-modal.ts:199-200` 共享科技（如 `town_watch` / `heated_shot`）因 `researchesAt` 匹配多栋建筑而在矩阵多行重复出现的问题（每项科技只归属其主宿主行，或按主宿主去重）；
   - 补入 `field_stakes` 到「城防 · 工事」分支；
   - 拆分过载行（如将「时代 · 地标」拆为「封建/城堡/帝王地标」或分组，将「城防 · 工事」拆为「城墙 · 箭塔」与「城堡 · 棱堡 · 奇观」），并在 `1024×768` 下收紧 `.tt-banner` / `.tt-rules-panel` / `#tt-inspector` 占比确保 `.tt-matrix-scroll` 拥有充足可视高度；
   - 为 `.tt-card` 接入 `#rich-tooltip` / 结构化悬停提示。

7. **顶栏溢出、按键提示误导与浮层重叠（`hud-topbar.css`, `index.html:48`, `dev-drawer.css:8, 18`, `command-panel.ts:390`, `diplomacy-modal.ts:189`, `command-card.ts:98-102`）**：
   - 优化 `hud-topbar.css` 在 `1024px` + `uiScale=110%` 下的弹性收紧与 `.match-conditions` 截断，确保 `.session-controls` 与倍速按钮零裁切、零溢出；
   - 修复 `index.html:48` 暂停按钮 `data-tip-key`（标注 `Pause / P` 并在 `keyboard-input.ts` 让 `T` 在仅选无轰击能力单位/默认视图优先打开科技树或保留明确独立按键、修复 `P` 冲突）；
   - 调整 `dev-drawer.css` 位置与 `.field-controls` / `#event-ticker` 不遮挡错位；
   - 解除炮塔升级（`command-panel.ts:390`）与进贡（`diplomacy-modal.ts:189`）对缺资源时的原生 `disabled = true`，改用 `.cant-afford` 保持点击后清脆拒绝反馈与提示；
   - 修复 `clearCommandTiles()` 重建指令卡时（如按 `B` 切建造分页或点确认拆毁）无条件隐藏 Tooltip 导致悬停说明消失的缺陷，重建后对当前悬停按钮恢复展示提示。

---

## 2. P1 — 高价值 RTS 体验精修与交互补全

1. **队列右键直消 & 多建筑联合操控（`command-panel.ts`, `selection-panel.ts`, `production-strip.ts`）**：
   - 在指令卡角标与 `#production-strip` 上支持**右键直接取消**最后一项排队生产（多选生产建筑时同步定位有该队列的建筑取消）；
   - 选中多座相同/不同生产建筑、城镇中心、城门或农田/磨坊时，释放「联合研发」、「联合警钟」、「联合自动续耕」、「联合锁门/解锁」与「联合炮塔升级」按钮。
2. **经典 RTS 轮选与全选热键（`keyboard-input.ts`, `hotkey-help-modal.ts`）**：
   - 增加 `Shift + .` 全选闲置村民、`Ctrl + Shift + A` 全选全部己方军事单位（排除村民/国王）、闲置商车/僧侣/斥候轮选、以及 `Tab` 在混合编队中切换子兵种焦点组（`selection-panel.ts` 同步高亮当前子组与 `Shift` 排队点数 `排队 +N 项` 提示）；
   - 为选中村民提供 `G`（或指令按钮）就近避难 / 城镇中心「全员避难复工」快捷切换。
3. **Shift 队列路径分色（`queue-path-visuals.ts`）**：
   - 为攻击/采集/建造等不同排队航点区分高辨识颜色标记与节点序号/数量展示。
4. **战后数据交互 & 录像播放器升级（`postmatch-charts.ts`, `postmatch-modal.ts`, `observer-bar.ts`）**：
   - `postmatch-charts.ts` 增加 SVG 指针悬停十字准线与实时数值 Tooltip（显示精确时间点与各势力数值对比），`postmatch-modal.ts` 补齐分资源累计采集与村民峰值指标；
   - `observer-bar.ts` 增加 `16×` 倍速选项与录像快捷键（`Space` 播放/暂停、`←/→` 快退/快进、`[/]` 调速）。

---

## 3. 新增专项单测（`packages/client/tests/m24-controls-ux.test.ts`）

使用 Vitest + jsdom/DOM mock 覆盖并断言以下关键能力（**≤ 450 行**）：
1. `canBoardCarrier` 允许步弓/农民进驻 `town_center`、`watch_tower`、`castle`、`stone_bastion`、`harbor_fort` 等全系列 `def.garrison` 建筑；`battlefield-orders.ts` 发送 `garrison` 使用 `localPlayerId`。
2. 选中城堡/哨塔/城镇中心时渲染「全员出城」按钮；多选 2 座城门或 2 座城镇中心时仍正常显示锁门/警钟与研究按钮。
3. `Shift + 双击` 保留原选区并追加屏内同型单位；`selectAllVisibleOfType` 过滤死亡单位且不被 HUD 元素遮挡截断。
4. `WASD` 与 `QWERASDF` 解耦偏好切换有效；非国王单位存在删除（`Del`）二次确认按钮；`command-card` 队列角标右键可触发取消队列；炮塔/进贡缺钱保留 `.cant-afford` 提示反馈；科技树对共享科技不重复输出且包含 `field_stakes`。

---

## 4. 验收命令（交付前全部跑通）

```powershell
pnpm typecheck; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm vitest run packages/client/tests/m24-controls-ux.test.ts packages/client/tests/command-panel.test.ts packages/client/tests/input-cursor-and-pan.test.ts packages/client/tests/m21-hud.test.ts packages/client/tests/postmatch-charts.test.ts; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm qa:visual --extra-scenarios civ_parade
```

完成后请简洁回报：操控/驻军/科技树/HUD/战后录像改造摘要、单测结果以及 `pnpm qa:visual` 实机帧率与 0 报错/0 溢出确认。
