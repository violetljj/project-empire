# TASK-184: M19 帧率断崖与顿挫根治（B 线：阴影刷新节流 · 零重建动态稳帧 · 消灭 Shader/RT 顿挫）

- **负责线程**：Codex 2 (`01a217ea-a142-78b1-853c-c0870f0b5b4c`)
- **阶段**：M19（流畅度根治 + RTS 操控与存读档完善）
- **状态**：进行中

---

## 1. 根因诊断（帧率锯齿断崖与周期顿挫的渲染管线元凶）

实机排查发现除贴图 VRAM 外，渲染主循环存在 4 个导致断崖掉帧与 100–400ms 顿挫的直接元凶：
1. **每 50ms 暴力失效阴影 + 拖屏逐帧重绘百万面阴影**：`world-renderer.ts:282` 每次收到 20Hz 快照都调用 `lighting.invalidateShadows()`；`battle-lighting.ts:150` 在 `panSquared > 1` 时强制**每帧重绘 2560²/4096² `PCFSoftShadowMap`**，而在 M18-W2 全员高模后，单次阴影 Pass 就要光栅化 150 万–350 万三角面！且 `world-renderer.ts:756` 在开阴影时取消了城墙视锥裁剪。
2. **`PerfGovernor` 切换档位触发整套 RenderTarget + ShadowMap 销毁重建**：`world-renderer.ts:721` 触发 `applyEffectiveQuality()` → `post.applyProfile()` 会反复 `rt.dispose()` 销毁并重建 2×MSAA RGBA16F HDR Target、12 张 Bloom Mip Target 与 ShadowMap，每一次自动降档/升档都会人为制造 **200–500ms 卡死顿挫**，且恢复阈值过敏感导致反复锯齿抖动！
3. **`createNode()` 主线程 `Box3.setFromObject` + 单帧爆发建节点无节流**：8 人局同时升代/暴兵时，一帧内同步克隆几十个高模 + 扫描全部顶点算包围盒 + 同步编译 Shader，制造肉眼可见的卡顿掉帧。
4. **`PerfGovernor` 阈值与高/中档默认负荷过重**：在 205 高模时代，`high` 档默认 `maxPixelRatio: 1.25` + `2560` 阴影 + `2×MSAA` + `SSAO` + `SelectiveBloom` + 66ms 阴影刷新，在中端独显/核显上极易顶满 GPU 带宽，且一旦掉帧又被 `dtSec > 0.14` 过滤掉真实卡顿帧！

## 2. 核心改造目标

1. **阴影管线大幅减负与平滑化（`battle-lighting.ts`）**：
   - 将阴影正交视锥留边从 `+2` 格扩大到 `+6` 格（`shadowExtent`），拖动镜头在 `4.5` 格以内（`panSquared <= 20`）复用已有阴影贴图，**绝不在连续拖屏时逐帧重绘阴影**！仅在间隔达到 `shadowIntervalMs` 或大跳镜头（`panSquared > 20`）时刷新，且避免因单纯 20Hz 快照心跳在画面无动态变化时高频重绘。
   - 默认阴影分辨率与节拍调优：`medium` `1536 / 160ms`，`high` `2048 / 120ms`，`ultra` `3072 / 66ms`；且在连续拖拽平移期间自动将刷新间隔拉宽到 `max(shadowIntervalMs, 180ms)` 保持拖屏丝滑。
2. **零重建、无顿挫的动态稳帧治理器（`perf-governor.ts` + `post-fx.ts`）**：
   - **彻底禁止 `PerfGovernor` 运行时销毁/重建 `WebGLRenderTarget` 或 `ShadowMap`！**
   - 区分「用户手动切换画质预设（允许重建 RT/ShadowMap）」与「`PerfGovernor` 动态稳帧降负（**零 RT 销毁重建**，只通过轻量实时开关/标量调节：关闭 Bloom、关闭 SSAO、拉长阴影刷新间隔 `1.8×/2.8×`、拉长水面反射间隔或关闭反射、降低草地密度 `0.55×/0.2×`、关闭浮尘微粒、以及用 `renderer.setViewport` / 轻量动态分辨率系数而不频繁销毁 backbuffer）」。
   - 改进 `PerfGovernor.sample()`：不再盲目丢弃 `>140ms` 卡顿帧（钳位到 `120ms` 参与统计），同时跟踪 **EMA 帧时间 + 顿挫尖峰率（`>40ms` 帧占比）**；更果断地降压（`<40 FPS` 持续 `1.5s` 或出现连续顿挫即平稳减负），更稳重地恢复（`>58 FPS` 持续 `8s` 且无尖峰才缓慢恢复），彻底消灭锯齿震荡！
   - 适当优化 `QUALITY_PROFILES.high` 默认值：`maxPixelRatio: 1.0`（1080p/2K 屏避免 1.25× 过采样白耗 56% 填充率，保留 `ultra` 为 `1.5`）、`shadowSize: 2048`、`shadowIntervalMs: 120`。
3. **`world-renderer.ts` 轻量化接线（⚠️ 严格维持 `≤ 780` 行，绝不超 800 行！）**：
   - `createNode()` 优先读取 `model.userData.cachedBounds`（由 TASK-183 预计算；无则回退 `new THREE.Box3().setFromObject(model)`），彻底免除主线程 10 万面顶点遍历。
   - 在 `renderFrame()` 每帧空闲预算内分批调用 `(this.assets as { warmupTextures?: (r: THREE.WebGLRenderer, n?: number) => boolean }).warmupTextures?.(this.renderer, 4)`，平摊首次入镜贴图上传开销，消除首次滚屏瞬卡。
   - 城墙合批 `this.walls.frame(...)` 始终传入视锥裁剪（或适当扩大裁剪边），不再因开阴影而全图无裁剪渲染城墙。
   - 仅在有真实可见实体位移/建毁/动画变化时才 `invalidateShadows()`，不要每次 20Hz 快照无脑标脏。
   - 区分 `applyEffectiveQuality(allowRebuild: boolean)`：仅用户切画质传 `true`，`perf.sample` 动态稳帧传 `false`（走零重建路径）。
4. **单测验收（`packages/client/tests/perf-governor.test.ts`）**：
   - 验证高帧率稳态不抖动、连续低帧/尖峰卡顿快速平滑降负、恢复迟滞防震荡、以及动态稳帧路径绝不触发 `RenderTarget`/`ShadowMap` 销毁重建。

## 3. 严格文件边界

- **仅可写入**：
  - `packages/client/src/render/battle-lighting.ts`
  - `packages/client/src/render/perf-governor.ts`
  - `packages/client/src/render/post-fx.ts`
  - `packages/client/src/render/world-renderer.ts`（**严格控制在 `≤ 780` 行**）
  - `packages/client/tests/perf-governor.test.ts`（新建或更新）
- **禁止修改**：`asset-manager.ts`、`entity-frame.ts`、`render-budget.ts`、`input-controller.ts`、`command-panel.ts` 等其他线程文件。

## 4. 验收命令

```powershell
pnpm --filter @empire/client exec vitest run tests/perf-governor.test.ts
pnpm verify:fast
pnpm squad:status --fast
```

要求单测全绿、`world-renderer.ts` 无大文件告警、完成后简洁汇报改动的稳帧指标与效果。
