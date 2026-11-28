# TASK-206 — M23（4 线）：开局预加载与着色器全预热 · 静态阴影分离/代理扩覆盖 · 远距 LOD 与骨骼减传 · Worker 快照瘦身

## 背景与实机基准

M22 实机验收（#8）中，常规场景已达 `212–238 FPS`，但仍暴露两类核心性能瓶颈：
1. **重度混战帧率与毛刺**：`epic_late_war`（~384 单位，1280x800）基线仅为 **`38.9 FPS / 1% Low 20.0 FPS / P99 41.6 ms / max 50.1 ms / 1,366.8 draws`**；
2. **首次亮相与切屏卡顿**：`techtree` `1% Low 31.4 FPS / max 45.8 ms`、`lobby` `1% Low 48.0 FPS`，以及进入对局后新兵种/时代建筑/大型贴图首次入镜触发 WebGL Shader 编译与大纹理首传造成的瞬间掉帧。

本工单负责从**加载期预热、阴影渲染架构、骨骼与远距 LOD、Worker 帧快照增量传输**四个维度进行系统性降载，并严格守住 **`renderScale: 1`（绝不降分辨率糊屏）** 与与 5 线（`TASK-207`）**零文件重叠**底线。

## 核心性能热点与改造要求

1. **开局加载帘背后确定性预加载 + Shader/纹理全预热（消除首次亮相 1% Low 尖刺）**：
   - **现状问题**：
     - `asset-manager.ts:136-189` 当 `openingAgesOnly = true` 时跳过所有 `castle` / `imperial` 模型（`isLateModel`），且只对已缓存模型入队预热；
     - `asset-manager.ts:355-357` 与 `texture-dedup.ts:201-254` 限制运行期每帧仅传 `1` 张纹理且硬限制 **`<= 128x128 RGBA8`**，导致 256/512/1024 PBR 漫反射/法线图集全留到实体首次入镜时才同步上传卡顿；
     - `world-renderer.ts:204-205, 306-310` 与 `gather-program-warmup.ts` 仅预编译了农民、树木、`buildGhost`、基础 VFX 模板，遗漏了阵营蒙皮单位（`SkinnedMesh` + `MAT_TEAM_COLOR` + `normalMap`/`aoMap`/迷雾）、刚体建筑变体、船只，以及 `wall-batches.ts:161, 208` 直到第 2 个同类实体生成时才编译的 `poseMaterial`；
     - `session-controller.ts:556-570` 在调用 `curtain?.reveal()` 掀开加载帘前，未执行参战文明核心 Shader `renderer.compile()` 与纹理 pre-upload。
   - **改造要求**：
     - 在加载帘（`loading-curtain`）遮罩期内，先加载对局参战文明的核心单位/建筑模型，解除 pre-reveal 预热阶段的 `128x128` 尺寸封印并批量推送核心纹理至 GPU；
     - 通过独立的预热辅助模块，对参战文明代表性蒙皮单位（含 `MAT_TEAM_COLOR`）、刚体建筑、批次合批材质（`WallBatches` `poseMaterial`）及常用环境/水中材质执行一次 `renderer.compile()` / dummy 变体预热后再 `curtain.reveal()`；
     - 优化 `asset-manager.ts:621-664` 回退占位几何体，改用共享/缓存的基础几何实例，消除每单位 `new BoxGeometry/ConeGeometry` 分配。

2. **静态方向光阴影分离缓存与低模阴影代理扩覆盖**：
   - **现状问题**：
     - `battle-lighting.ts:130-176` 与 `render-budget.ts:59-73` 将全场景共用在单张 `2048`/`3072` 阴影贴图上；只要有任意单位移动（`ShadowActor.updateMatrixWorld` 调用 `invalidateMovingShadows()`）或镜头平移（`panSquared > PAN_LIMIT_SQ`），每 `120–160ms` 就要将静止的建筑、树木、山石与全地形重绘进 Shadow Map；
     - `shadow-proxy.ts:150-183` 仅对 `building_*` 且三角面 `> 1200` 的建筑生成低模代理，导致 `<1200` 面的建筑、城墙/城门、全量 `resource_*` 树矿、桥梁（`prop_*`）和远距单位直接用高模投射阴影；
     - `soft-shadows.ts:1-66` 对全图所有受影材质强制走 5-tap 边缘探测 + 16-tap Vogel disk PCF。
   - **改造要求**：
     - 将 `shadow-proxy.ts` 覆盖范围扩大至全部建筑、城墙/城门、资源树矿及桥梁，并对小型地面点缀物及远距小单位彻底剥离 `castShadow`（仅保留地面接触软影贴花）；
     - 升级 `battle-lighting.ts` / `render-budget.ts`（可抽取独立静态阴影缓存辅助模块）：降低静态投射物随镜头微动/单位小步移动的重绘频次（如静态建筑/树林与高频动态单位错峰或仅在相机越出缓存保护盒/静态拓扑变化时重绘，动态移动步频与重绘受负载自适应节流），并允许 `soft-shadows.ts` 在中低负载/高单位压力档位切换更轻量的低 tap PCF 路径，保住黄金时刻明暗轮廓。

3. **远距 LOD 与骨骼矩阵 / `boneTexture` GPU 上传解耦节流**：
   - **现状问题**：
     - `entity-frame.ts:107-124, 188-279` 与 `living-motion.ts:254-299, 354-384` 中，只要单位发生平移/转向，`LivingMotion` 就调用 `root.invalidateMatrix()` 递增 `root.matrixVersion`，导致即使该帧因 `crowdStride`（`due === false`）跳过了骨骼姿态计算，渲染端仍强行触发 `skeleton.update()` 重新向 GPU 上传整张 `boneTexture`！
     - `RenderBudget` 仅调节动画 Mixer 采样频率，缺乏**几何/材质/骨骼距离 LOD**（远处极小单位依然保留高精度 `normalMap`/`aoMap` 与逐帧地形法线采样）。
   - **改造要求**：
     - 将根节点位移矩阵更新（`matrixVersion`）与骨骼姿态更新（独立 `poseVersion`）解耦：`skeleton.update()` / `boneTexture` 上传仅在骨骼姿态真实步进时触发，且远距/视锥外或小屏占比单位进一步降低骨骼更新与贴图细节（例如远距冻结动画姿态并剥离高开销法线/AO 细节或切简化代理、节流远距地形 `getNormalAtWorld`）。

4. **Worker `RenderSnapshot` 增量传输瘦身（`sim.worker.ts`）**：
   - **现状问题**：
     - `sim.worker.ts:277, 303-327` 目前仅对 `e.kind !== 'unit'` 的静态实体做增量省略，导致 **400–800 个单位**（即便驻扎/静止/未变化）及其 `productionQueue`、`waypoints` 与完整 `players.researchedTechIds` 每 `50ms` 仍被全量序列化与 `structuredClone`。
   - **改造要求**：
     - 扩展 `sim.worker.ts`（通过独立 `≤ 450` 行增量协议辅助模块）对静止或关键字段未变的 `unit` 及未变更的 `players` 静态列表（如 `researchedTechIds`）进行跨帧 delta 省略并在主线程/消费侧无感还原（**保持对外 `RenderSnapshot` 结构不变**），显著降低 600–800 单位时的 `structuredClone` 与 GC 尖刺。

5. **画质红线与大文件红线**：
   - **`perf-governor.ts:126-141` 必须始终保持 `renderScale: 1`**（严禁降低内部分辨率缩放）；
   - `asset-manager.ts`、`session-controller.ts`、`world-renderer.ts` 均须继续控制在 **`≤ 720` 行**，所有新增子系统必须拆至独立新模块（每个 **`≤ 450` 行**）。

## 严格文件写入边界（零重叠）

**仅允许修改 / 新增以下文件**：
- `packages/client/src/assets/{asset-manager,model-prototype,texture-dedup}.ts`（及同目录新增 `≤ 450` 行辅助模块）
- `packages/client/src/app/{session-assets,session-controller}.ts`
- `packages/client/src/worker/sim.worker.ts`（及同目录新增 `≤ 450` 行增量快照辅助模块）
- `packages/client/src/render/{world-renderer,entity-frame,render-budget,living-motion,perf-governor,battle-lighting,shadow-proxy,soft-shadows,wall-batches,gather-program-warmup,linked-program-warmup}.ts`（及同目录新增 `≤ 450` 行辅助模块，如静态阴影缓存、LOD 与预热模块）
- `packages/client/tests/m23-gpu-lod-snapshot.test.ts`（新增单测：覆盖 `boneTexture`/`poseVersion` 解耦节流、扩展阴影代理生成、预热管线去 128px 限制、Worker 单位 delta 瘦身还原一致性及 `renderScale === 1` 不变量）

**严格接口保持**：不得改变 `world-renderer.ts` 调用 `PostFx`、`RiverReflections`、`AtmosphereFx`、`LivingAmbience`、`VfxSystem` 的现有构造与方法签名，不得改变 `perf-governor.ts` 暴露给 `post-fx.ts` 的 `QUALITY_PROFILES` / `QualityProfile` 兼容契约，不得改变 `session-controller.ts` 与 `MinimapRenderer` 的调用接口。

**严禁修改**：`packages/client/src/render/{post-fx,ssao-grade-pass,river-reflections,river-water,map-scenery,meadow-grass,meadow-draw-list,vfx-system,battle-embers,battle-smoke-fx,solid-debris-batch,atmosphere-fx,sunlight-atmosphere,ground-wear,living-ambience,minimap,wall-bastions}.ts`、`packages/sim/**`、`packages/data/**`、`packages/contracts/**`。

## 验收命令

1. `pnpm typecheck`
2. `pnpm vitest run packages/client/tests/m23-gpu-lod-snapshot.test.ts packages/client/tests/m22-render-scale-perf.test.ts packages/client/tests/m21-perf-stability.test.ts packages/client/tests/m21-snapshot-coalescing.test.ts packages/client/tests/perf-governor.test.ts packages/client/tests/asset-manager-perf.test.ts packages/client/tests/living-motion.test.ts packages/client/tests/wall-batches.test.ts`
3. `pnpm squad:status`（确认 0 大文件告警、0 临时文件告警）
4. `pnpm qa:visual --extra-scenarios epic_late_war`（0 报错 / 0 WebGL 警告 / `renderScale: 1`；对比基线 `38.9 FPS / 1% Low 20.0 FPS / 1,366.8 draws` 与 `techtree` `1% Low 31.4 FPS`，明显降低 draws、拉升 `epic_late_war` 与 `techtree` `1% Low FPS` 并消除切屏卡顿）

完成后请简洁回报：预热/静态阴影/骨骼解耦/Worker 瘦身各模块改动点、文件行数变化，以及 `qa:visual --extra-scenarios epic_late_war` 实测平均 FPS / `1% Low FPS` / `P99 ms` / Draw Calls 对比。
