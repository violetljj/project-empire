# TASK-068: M9B-5 地图生态细节、微缩沙盘多层岩土底座与高地自然过渡升级

## 目标
紧接你刚刚大获全胜的性能优化（`TASK-060` 攻城战 166.6 FPS！）与丝滑动作升级（`TASK-063`），配合玩家「地图资产也需要优化升级」的需求，在不损帧率、绝不引入地面鼓包/闪烁的前提下，全面提升 **大地图微缩沙盘边缘、河岸水陆生态、崖壁露头过渡与大厅体验** 的电影级工艺细节！

## 文件边界（严格零重叠 — 与 Codex 1/2/3/5 零冲突！）
- **允许写**：
  - `packages/client/src/render/{riverbank-props,river-water,terrain-builder,world-renderer,scenery-fog,battle-lighting,post-fx,ssao-grade-pass,render-budget}.ts`
  - `packages/client/src/assets/asset-manager.ts`
  - 可选新建 ≤ 250 行独立性能/生态辅助模块（严守 `world-renderer.ts < 790` 行，全仓大文件告警 `0`！）
- **严禁写**：`packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`packages/assets-gen/**`、`packages/client/src/ui/**`。
- **严禁自行 `git commit`**。

## 核心视觉与深度性能优化规格（二期榨干性能空间 + 地图生态升级）

### A. 深度渲染性能二期压榨（目标：Draw Call 砍半、零 GC 卡顿、大团战稳飙 180–240 FPS！）
1. **静态模型同材质合批 + 材质/Shader 共享去重 (`asset-manager.ts`, `scenery-fog.ts`, `world-renderer.ts`)**：
   - 在 `asset-manager.ts` 加载静态无骨骼、无分层受损需求的建筑/城墙/道具 `.glb` 时，按材质自动合并冗余子网格（跳过带 `Canopy_/Ore_Tier_/Rock_Tier_/Berry_Cluster_` 与城门可动门扇/风车旋转件），把多部件建筑从 5–12 个 Draw Call 压到 1–2 个！
   - 审核 `scenery-fog.ts` 与 `entity-death-fx.ts` / `world-renderer.ts`：最大化共享未受击/完好实体的只读材质与已编译 ShaderProgram（减少 WebGL 状态切换与首帧卡顿），仅在受击闪白或溶解坍塌时按需切换/克隆！
2. **精准阴影投射减负 (`world-renderer.ts`, `battle-lighting.ts`)**：
   - 对贴地低矮物体与微小装饰（`farm`、野花草簇 `prop_flowers_grass`、树桩 `prop_tree_stump`、地面贴花、光环圈、微小携物、VFX 粒子）彻底关闭 `castShadow = false`（视觉零损失，阴影 Pass 顶点数与 Draw Call 骤降！）；
   - 对相机视锥+阴影投影外推盒之外的实体关闭阴影遍历，杜绝屏外百棵树拖垮阴影 Pass。
3. **热循环零 GC 分配消除微卡顿 (`world-renderer.ts`, `render-budget.ts`, `living-motion.ts`)**：
   - 全面排查 `requestAnimationFrame` 与 `syncSnapshot` 热路径：消除每帧 `new THREE.Vector3/Quaternion/Box3`、临时对象字面量、数组展开 `[...map.values()]` 产生的垃圾回收微停顿（micro-stutter）！
4. **大厅弹窗帧率体验与实时画质档位 (`world-renderer.ts`, `post-fx.ts`)**：
   - 修正 `lobby` 下 `qa:visual` 报告 `47.6 FPS` 的问题：保持 `requestAnimationFrame` 正常满帧驱动 UI，仅在弹窗遮罩打开时跳过昂贵的重绘/阴影/SSAO，或让大厅保持 `≥ 120 FPS` 顺滑零迟滞！
   - 如有进一步空间，可优化 `terrain-builder.ts` / `ssao-grade-pass.ts` 片段着色器分支与纹理采样次数，在 `report.json` 中打印或对比 Draw Calls 与 FPS 提升！

### B. 地图生态与博物馆级沙盘底座升级（零性能退化、零鼓包、零闪烁）
1. **博物馆级微缩沙盘地质切面底座 (`terrain-builder.ts` — `skirtMat`)**：
   - 告别单调横条纹泥墙！把地图四周切面升级为精致的**多层地质剖面**：顶部薄层草皮/雪冠垂缘 → 中层暖褐腐殖土与小砾石颗粒 → 下层深灰层理基岩与自然斜向岩缝高光；
2. **生动河岸生态与清澈浅滩波光 (`riverbank-props.ts`, `river-water.ts`)**：
   - 用**纯 `InstancedMesh` 单批次（仅 1–2 个 Draw Call！）**沿河岸水线自然簇生摇曳芦苇/水草丛与圆润河滩鹅卵石，浅水区增强岸边轻柔白色水沫波纹与清澈河床沙砾透视（严守迷雾遮蔽不穿帮！）；
3. **高地崖壁与道路融地精修 (`terrain-builder.ts`)**：
   - 优化高低坡崖壁处草地与岩石露头的自然破碎过渡，强化斜阳在崖壁岩脊与官道边缘碎石上的微立体法线（严守零鼓包、零 Z-fighting 闪烁红线！）。

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm qa:visual --extra-scenarios siege_battle,eco_stress,slope_march
```
- 亲自打开审看 `01_main_1280x800.png`、`06_siege_battle.png`、`07_eco_stress.png`、`08_slope_march.png`：确认沙盘地质切面精致、河岸生态生动、0 报错、0 溢出、**`main ≥ 190 FPS`、`siege_battle ≥ 180 FPS`、`eco_stress ≥ 200 FPS`、`lobby ≥ 120 FPS`**、`world-renderer.ts < 790` 行！
