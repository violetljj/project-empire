# TASK-186: M19 按住鼠标右键拖动视角 + 全情境 RTS 动态预览光标系统

- **负责线程**：Codex 4 (`01a21836-d8e4-7862-89d9-058b36187cf1`)
- **阶段**：M19（流畅度根治 + RTS 操控与存读档完善）
- **状态**：进行中

---

## 1. 背景与痛点

玩家实机反馈三大核心手感缺失：
1. **缺少按住鼠标右键拖动视角功能**：目前仅中键支持旋转/平移，右键按下立刻触发指令或仅在选中陆军时触发拉线展阵，无法按住右键丝滑拖动地图视角。
2. **缺少直观的悬停预览鼠标图标变化**：目前 `battlefield-picking.ts` 只切浏览器默认 `pointer`/`crosshair`，玩家操控单位悬停在敌方、树木、矿脉、浆果、鱼群、工地、受损建筑、城墙/冲车/运输船、商驿、集结点时，缺乏专业 RTS 的专属动态光标反馈（剑/斧/镐/锤/盾/金币/集结旗/抓手等）。
3. **拾取热路径 GC 与强制重排卡顿**：`battlefield-picking.ts:7-38` 每次 `pointermove` 都调用 `canvas.getBoundingClientRect()` 并对全图几百个实体反复 `.clone()` 分配 `Vector3` 与投影对象，高刷鼠标下直接造成主线程掉帧顿挫！

## 2. 核心改造目标

1. **按住鼠标右键平滑拖动视角（`input-controller.ts` + `formation-drag.ts` + `game-preferences.ts` + `settings-menu.ts`）**：
   - 在 `game-preferences.ts` 与 `settings-menu.ts`（「操控」标签）新增真实生效偏好 **`rightDragMode: 'pan' | 'formation'`**，默认 **`'pan'`**（选项：`右键拖动视角（Shift+右键展阵）` vs `右键拉线展阵（空选拖视角）`）。
   - **右键行为状态机（`input-controller.ts`）**：
     - 当处于 `pendingBuildDefId` / `attackOrder` / `flareMode` / `devDrawer brush` 时：右键短按仍立即取消当前模式（保持零延迟 RTS 肌肉记忆）；若按住右键拖动 `≥ 6px`（或处于正常视角态），平滑进入 `'right-pan'` 模式，调用 `world.cameraRig.panByScreenDelta(dx, dy, rect.height)` 丝滑拖动镜头并显示抓手光标！
     - 当 `rightDragMode === 'pan'`（默认）：
       - 按住右键直接拖动（位移 `≥ 6px`）→ **平滑拖动视角**，松开右键不误发移动/攻击指令！
       - 短按右键（位移 `< 6px`）→ 松开瞬间正常下达右键上下文指令（移动/攻击/采集/建造/设集结点）！
       - 选中陆战部队时按住 **`Shift + 右键` 或 `Alt + 右键` 拖动** → 依旧可丝滑拉出 3D 展阵线！
     - 当 `rightDragMode === 'formation'`：选中陆军时右键拖动展阵，未选陆军（空选/选中建筑/选中村民）时按住右键拖动依然丝滑拖动视角！
     - 拖动视角期间暂停边缘滚屏与悬停实体拾取；`blur`/`pointercancel`/`Escape` 干净取消无粘连。
2. **接入 `game.attackOrder === 'set_rally'` 左键落点支持（`battlefield-orders.ts`）**：
   - `game-state.ts` 已由 Antigravity 扩展 `attackOrder` 包含 `'set_rally'`。
   - 在 `battlefield-orders.ts` 的 `issuePrimaryOrder` 中处理 `attackOrder === 'set_rally'`：对所有选中的己方生产建筑发送 `set_rally` 指令（自动附带点击位置下命中的 `targetEntity?.id` 如资源/敌军/工地/市场/友军），播放音效与金色落点光波，并退出 `'set_rally'` 模式（`Shift` 可连续设置）。
3. **全情境 RTS 高清 SVG 动态预览光标系统（新建 `packages/client/src/ui/battlefield-cursors.ts`，`≤ 280` 行）**：
   - 预生成并缓存成 CSS `url("data:image/svg+xml,...") x y, fallback` 字符串常量（**零 DOM 节点、零重排、只在光标键变化时才写一次 `canvas.style.cursor`**），风格统一采用「暗金描边 + 高辨识实色剪影」32×32 高清图标：
     - `default`：默认指针
     - `pan`：抓手/四向罗盘（右键/中键拖视角时）
     - `attack`：双剑交叉 / 红金准星（单位悬停敌方单位/建筑/凶猛野兽，或 `attack_move` / `attack_ground` 模式）
     - `chop`：伐木斧（村民悬停树木/竹林/樱花树）
     - `mine`：矿镐（村民悬停金矿/石矿/富矿）
     - `gather`：采集镰/果篮（村民悬停浆果/农田/绵羊/鹿/野猪）
     - `fish`：鱼叉/渔网（村民或渔船悬停近海/深海鱼群）
     - `build`：建造锤（村民悬停未完工工地，或合法建筑放置预览模式）
     - `repair`：修理锤/扳手（村民悬停受损友军建筑/攻城器）
     - `garrison`：入盾/登墙箭头（合资格单位悬停石墙/冲车/运输船）
     - `trade`：金币袋（商队悬停中立商驿/盟友市场/国内商贸枢纽）
     - `heal` / `convert`：翠绿圣十字（僧侣悬停受伤友军）/ 金色法杖光环（僧侣悬停敌军或圣物）
     - `rally`：金色集结战旗（`set_rally` 模式，或选中生产建筑悬停地图/资源/目标时）
     - `land`：抢滩锚标（满载运输船悬停可登陆海岸）
     - `move`：轻盈翠金行军箭标（选中己方单位悬停空地）
     - `invalid`：红禁标（非法建造落点 / 满员载具 / 非法登陆点）
4. **零 GC、零强制重排拾取重构（`battlefield-picking.ts`）**：
   - 彻底消除 `pickEntityAtScreen` 中每帧调用 `canvas.getBoundingClientRect()`（改为复用传入的缓存 `canvasRect`）；
   - 复用模块级 scratch `THREE.Vector3` 和 `{ x: 0, y: 0 }` 投影对象，**零 `.clone()` 堆分配**；
   - 对 `updateHoverFeedback` 做轻量帧节流（合并到每帧最多更新 1 次或 `16ms` 节流）并缓存上一次光标键 `lastCursorKey`，避免高刷鼠标 500Hz 轰炸主线程！
5. **单测验收（`packages/client/tests/input-cursor-and-pan.test.ts`）**：
   - 覆盖右键短按发指令 vs 右键长拖平移视角（不误发指令）、`Shift+右键` 展阵不冲突、全情境光标映射（攻击/伐木/采矿/采集/捕鱼/建造/修理/登墙/贸易/僧侣/集结/非法）与 `set_rally` 左键下单。

## 3. 严格文件边界

- **仅可写入**：
  - `packages/client/src/ui/battlefield-cursors.ts`（新建，`≤ 280` 行）
  - `packages/client/src/app/input-controller.ts`
  - `packages/client/src/app/battlefield-picking.ts`
  - `packages/client/src/app/battlefield-orders.ts`
  - `packages/client/src/app/formation-drag.ts`
  - `packages/client/src/app/game-preferences.ts`
  - `packages/client/src/ui/settings-menu.ts`
  - `packages/client/tests/input-cursor-and-pan.test.ts`（新建）
- **禁止修改**：`game-state.ts`、`command-panel.ts`、`world-renderer.ts`、`asset-manager.ts`、`archive-modal.ts` 等其他线程文件。

## 4. 验收命令

```powershell
pnpm --filter @empire/client exec vitest run tests/input-cursor-and-pan.test.ts tests/command-panel.test.ts
pnpm verify:fast
```

要求单测与 `verify:fast` 全部绿灯，完成后简洁汇报光标种类、右键拖视角体验与拾取零 GC 改造结果。
