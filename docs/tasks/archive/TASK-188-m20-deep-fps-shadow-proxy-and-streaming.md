# TASK-188: M20 性能终极大优化（消除预热卡顿 · 建筑阴影代理降面 90% · 分时代流式懒加载 · 大混战稳帧 150+ FPS）

- **负责线程**：Codex 1 (`01a217e0-0d74-7543-925c-6d2e389b1f05`)
- **阶段**：M20（性能终极大优化 + Draco 瘦身 + 新经济 AI 平衡 + 微操/引导 + 3 文化军事建筑 + 桌面封装）
- **状态**：进行中

---

## 1. 背景与实测瓶颈诊断

M19 已完成贴图指纹去重与零 RT 重建稳帧，但最新 `qa:visual` 与 8 人实机反馈显示性能仍需进一步大优化：
1. **首屏/换场 `warmupTextures` 掉帧反噬**：刚测出的 `qa:visual` 中，`main` 仅 `48.8 FPS`、`age_evolution` 仅 `54.2 FPS`、`siege_battle` 仅 `41.3 FPS`（而 `villager` 一旦预热完成立刻飙回 `216 FPS`）——说明开局连续多帧集中 `initTexture` 上传大贴图仍在严重拖慢 GPU 队列！
2. **百万面建筑阴影光栅化开销**：每栋 30k–104k 面的建筑和奇观都在 Shadow Pass 里完整重绘全部细碎砖瓦与雕花，8 人大城同屏阴影光栅化高达 150 万–350 万三角面。
3. **8 文明 4 时代全量模型开局一次吃满内存/显存**：黑暗时代开局时 `ensureArchStylesLoaded` 把 8 个文明的 7×7 奇观、5×5 城堡、城堡/帝王主城全一次性解码进内存与显存，导致进局慢且 8 人局显存压力居高不下。
4. **大兵团混战骨骼与快照热路径开销**：`siege_battle` 与百人混战时大量 `SkinnedMesh` 同步更新骨骼并投射阴影，且同 tick 批量创建多个高模节点会制造瞬时尖峰。

## 2. 核心优化目标（硬核可量化）

1. **修复并精细化 GPU 贴图预热（`asset-manager.ts` + `world-renderer.ts`）**：
   - 将 `warmupTextures` 改为**严格时间预算 + 仅空闲帧执行**：每帧最多上传 **1 张** 贴图且总耗时预算 `< 1.5ms`；当 `frameDt > 0.014`（帧率低于 ~70 FPS）或镜头正在拖拽平移时**直接跳过预热**，绝不抢占渲染帧时间！优先预热当前视口内可见实体引用的贴图。
2. **分时代流式懒加载模型（`asset-manager.ts`）**：
   - `ensureArchStylesLoaded` 接受可选参数 `openingAgesOnly = true`（开局只阻塞加载 `dark`、`feudal` 及无时代限制的 `generic`/`nature`/`props`/基础单位），**把 8 国 `castle`/`imperial` 建筑、城堡、奇观移入后台空闲流式加载队列**（每 250ms 空闲加载 1 个，或在 `createEntityVisual` 首次请求某未加载高时代模型时立刻触发高优按需加载，并在加载完成时通知 `WorldRenderer` 自动无缝热替换）。
   - 注意兼容 `qa:visual` 沙盒场景（如 `age_evolution`/`civ_parade`/`siege_battle` 开局即有城堡/帝王实体时可按需识别当前快照已有实体立刻优先加载，不出现长期占位块）。
3. **高模建筑轻量阴影代理（新建 `packages/client/src/render/shadow-proxy.ts`，`≤ 280` 行）**：
   - 针对静态高模建筑（三角面 `> 6,000` 且非城门/农田），在原型级基于精确包络/分层高度自动构建 **极简低面数阴影代理体（约 12–60 面，还原主建筑台阶+主体+屋脊/塔尖轮廓）**：
     - 高模本体关闭 `castShadow = false`（依然 `receiveShadow = true` 接收高精自影与单位投影）；
     - 轻量阴影代理体仅在阴影 Pass 生效（`castShadow = true, receiveShadow = false`，美颜 Pass 零颜色/零深度写入或通过 Three.js 零代价机制跳过美颜绘制），将大城阴影 Pass 三角面直降 **85%–95%**，肉眼几乎看不出地面投影差异！
   - 当镜头拉远（`frustumHeight > 30`）或处于稳帧降负档时，小单位自动关闭动态阴影改用已有的地面 `ContactShadows` 接触软影，进一步消除大混战阴影开销。
4. **大兵团骨骼分级降频与快照热路径零分配（`entity-frame.ts` + `render-budget.ts` + `world-renderer.ts`）**：
   - 当视口内动态单位 `> 24` 个时，按镜头中心距离分级调度骨骼 `mixer.update`（最近 24 个全帧更新，25–70 个半频更新，70+ 个 1/3 频更新），大幅压降 `siege_battle` 与百人混战的 CPU/GPU 蒙皮压力。
   - 清理 `world-renderer.ts` `createNode()` / `syncSnapshot()` 中的热路径临时对象分配（复用地环颜色等），且对单帧涌入的**视口外迷雾新节点**做分帧创建预算，避免 8 AI 同时升代时单帧卡顿。
   - 保持 `world-renderer.ts` 严格 **`≤ 780` 行**（零大文件告警！）。
5. **硬性性能验收目标**：
   - 跑 `pnpm qa:visual --extra-scenarios age_evolution,siege_battle` 验证：
     - `01_main`：**≥ 150 FPS**（从 48.8 FPS 彻底翻身！）
     - `06_age_evolution`：**≥ 140 FPS**（从 54.2 FPS 彻底翻身！）
     - `07_siege_battle`：**≥ 110 FPS**（从 41.3 FPS 彻底翻身！）
     - `0` 报错 / `0px` 溢出，视觉阴影自然无破损。

## 3. 严格文件边界

- **仅可写入**：
  - `packages/client/src/render/shadow-proxy.ts`（新建，`≤ 280` 行）
  - `packages/client/src/assets/asset-manager.ts`
  - `packages/client/src/assets/texture-dedup.ts`
  - `packages/client/src/render/battle-lighting.ts`
  - `packages/client/src/render/world-renderer.ts`（**严格 `≤ 780` 行**）
  - `packages/client/src/render/entity-frame.ts`
  - `packages/client/src/render/post-fx.ts`
  - `packages/client/src/render/render-budget.ts`
  - `packages/client/tests/asset-manager-perf.test.ts`
  - `packages/client/tests/perf-governor.test.ts`
- **禁止修改**：`building-lifecycle-fx.ts`、`scenery-surface.ts`、`command-panel.ts`、`session-controller.ts`、`package.json` 或任何 `.glb` 模型文件。

## 4. 验收命令

```powershell
pnpm exec vitest run packages/client/tests/asset-manager-perf.test.ts packages/client/tests/perf-governor.test.ts
pnpm verify:fast
pnpm qa:visual --extra-scenarios age_evolution,siege_battle
pnpm squad:status --fast
```

要求全部单测绿灯、三大实机场景 FPS 达标、`world-renderer.ts <= 780` 行零告警，完成后简洁回报优化前后 FPS、阴影三角面降幅与实测数据。
