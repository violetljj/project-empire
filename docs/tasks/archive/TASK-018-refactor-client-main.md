# TASK-018：反屎山重构 — `packages/client/src/main.ts` 模块拆解（1,559 行 → 各模块 ≤ 450 行）

- **指派方向**：Codex 4（前端架构与交互工程师 — 线程 `01a21836-d8e4-7862-89d9-058b36187cf1`）
- **文件写权限边界（严格零冲突）**：
  - 允许修改：`packages/client/src/main.ts`、`packages/client/src/app/**`（新建子模块）。
  - 严禁修改：`packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`packages/assets-gen/**`、`packages/client/public/assets/**`、`tools/**`（亦尽量不改动刚通过 7/7 视觉巡检的 `styles.css` / `render/**` / `ui/**`，纯做架构拆解！）。

## 1. 目标与原则
遵守 [AGENTS.md](../../../AGENTS.md) 第 6 节单文件复杂度红线，将当前 `1,559` 行的 `packages/client/src/main.ts` 拆解为清晰、低耦合、职责单一的控制器模块（每个文件 **`≤ 450` 行**），**视觉呈现与全部交互行为 100% 保持原样零回归**：
- 完整保留 `F9` / `?dev=1` 神模式调试抽屉与全部 5 大 URL 沙盒场景 (`?scenario=civ_parade / slope_march / siege_battle / eco_stress / ai_watch`)；
- 完整保留左键选兵/框选/双击同类/Alt框选村民、右键智能采集/建造/攻击/集结点、Shift连续摆放建造虚影、编队 `Ctrl+1~9`、全部热键（`H/. /T/B/A/S/Q..V/Space/Esc/F9`）、音效、漂浮飘字与 3D 调试叠加层。

## 2. 建议模块划分（放于 `packages/client/src/app/`）
1. `packages/client/src/app/game-state.ts`：集中管理前端会话共享状态（选中集合、编队、建造预览状态、鼠标状态、当前配置与快照引用）与公共辅助函数（如 `canPlaceBuildingPreview`、`formatCostHtml`、`pickEntityAtScreen`）。
2. `packages/client/src/app/hud-controller.ts`：负责顶部栏资源/文明/时代更新、选中信息卡（单体/多选）、生产队列、编队条与战术指令盘渲染及热键映射。
3. `packages/client/src/app/input-controller.ts`：负责画布指针事件（点击/框选/右键智能指令/中键平移/滚轮缩放/神模式笔刷）、键盘热键与边缘滚屏。
4. `packages/client/src/app/session-controller.ts`：负责 Web Worker 生命周期、`startMatch` / `startScenario`、事件音效与特效分发、录像 JSON 导出与 `DevDrawer` 回调绑定。
5. `packages/client/src/main.ts`：精简为极干净的组装入口与 `requestAnimationFrame` 主循环（`≤ 200` 行）。

## 3. 验收标准
1. 拆解后 `packages/client/src/main.ts` 与 `packages/client/src/app/*.ts` **每个文件均 `≤ 450` 行**。
2. 跑通全部构建与实机视觉巡检（0 报错、0 溢出、7/7 全绿）：
```powershell
pnpm verify:fast; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm --filter @empire/client build; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm qa:visual --extra-scenarios civ_parade,slope_march
```
