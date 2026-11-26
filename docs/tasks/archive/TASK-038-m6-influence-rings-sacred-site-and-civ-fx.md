# TASK-038: 空间影响圈可视化 · 神圣遗址占领圣环 · 文明特效反馈（M6）

- **负责线程**：Codex 4（Three.js 渲染与 VFX 首席技术美术）
- **前置协同**：
  - Codex 1 正在实现建筑协同影响圈（磨坊/铁匠铺/大学/市场/城堡）、神圣遗址（`sacred_site`）占领与 8 文明规则触发事件 `civ_bonus_triggered`；
  - Codex 2 正在用 `pbr_craft.py` 打造全新 `sacred_site.glb` 与重制 `sheep`/`farm`/`blacksmith`/`monastery` 等 10 件 Wave 4 资产；
  - 你的任务是让**建筑协同光环、神圣遗址争夺与文明机制触发**在 3D 战场和小地图上拥有一眼惊艳、绝不杂乱的视觉反馈！
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/client/src/render/world-renderer.ts`, `packages/client/src/render/building-lifecycle-fx.ts`, `packages/client/src/render/vfx-system.ts`, `packages/client/src/render/minimap.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/**`, `packages/assets-gen/**`, `packages/client/src/ui/**`, `packages/client/src/app/**`, `packages/client/src/audio/**`

---

## 1. 四大核心 3D 视觉交付

1. **建筑空间影响圈可视化（`world-renderer.ts` / `building-lifecycle-fx.ts`）**：
   - 当玩家**选中**或**正在摆放预览**具有影响圈的建筑（`mill` 半径 `4.5` 格翠绿农耕圈、`blacksmith`/`university` 半径 `4.5` 格暖金协同圈、`market` 半径 `5.0` 格琥珀商贸圈、`castle`/`watch_tower`/`town_center` 半径 `7.0` 格克制柔蓝防卫网圈）时，在地面优雅呈现一圈贴合坡地的柔和发光细虚线环（未选中时不显示，保持平时画面纯净！）；
   - 当建筑拥有 `entity.influenceBonusPct > 0` 且被选中或悬停时，在血条旁/浮标清晰展示简洁暖金徽记如 `+15%` / `+20%`。
2. **神圣遗址（`sacred_site`）3D 领地圣环与占领进度**：
   - 在每个可见的 `sacred_site` 地面铺设一个半径 `2.2` 格的柔和发光圣环：中立为古老淡琥珀色，被某方占领后切换为该玩家阵营色并伴随缓缓上升的金色微尘；
   - 当 `entity.sacredCaptureProgress` 在 `(0, 1)` 之间时，在 `renderWorldOverlay` 于遗址上方绘制清晰雅致的鎏金占领进度条（如 `占领中 65%`）；
   - 收到 `sacred_site_captured` 事件时在遗址处爆发一道神圣金光环与上升光柱！
3. **文明独门机制触发 3D 光效（`world-renderer.ts` + `vfx-system.ts`）**：
   - 收到 `civ_bonus_triggered` 事件（带坐标 `x, y` 且在可见视野内）时，播放轻量高辨识度反馈（掠夺/返税/商贸触发 `spawnTradeCoins` 金箔 + 柔和金色上浮短字如 `+75金` / `烈阳赐福!`）。
4. **小地图神圣遗址与农田清晰度升级（`minimap.ts`）**：
   - 将地图上的 `sacred_site` 绘制为醒目的**带白边菱形星标**（中立为暖琥珀色，被占领后立即变为占领方阵营色），与中立商驿清楚区分！

## 2. Non-Goals（严格禁止过度工程）

- **严禁**让平时未选中建筑时满屏乱飘圆圈（仅选中或建造预览时显示影响圈！）。
- **严禁**让 `world-renderer.ts` 超过 `780` 行（保持全仓大文件告警 `0`！）。
- 保持 `qa:visual` **8/8 PASS · 0 报错 · 平均 FPS ≥ 120**。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm verify:fast
pnpm squad:status
pnpm qa:visual --extra-scenarios eco_stress,siege_battle,slope_march
```
