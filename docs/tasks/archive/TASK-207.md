# TASK-207 — M23（5 线）：重度与冗余 VFX 剪枝 · Post-FX / 河面反射 / 草海 / 粒子 / 贴花 / 小地图 / 城墙堡墩 GPU 减负

## 背景与实机基准

M22 实机验收（#8）表明：虽然常规对局达 `212–238 FPS`，但在 **`epic_late_war`**（~384 单位同屏，1280x800）下，画面滑落至 **`38.9 FPS / 1% Low 20.0 FPS / P99 41.6 ms / max 50.1 ms / 1,366.8 draws`**。大量 GPU 填充率、离屏 RenderTarget 与 CPU/Buffer 上传消耗来自重型 Post-FX、高频河面反射重绘、高面数双面透明草海、未合批散装粒子以及每帧全量重绘的小地图与高模城墙堡墩。

本工单在不丢失**黄金时刻暖金光影、城墙堡墩与战场烟火质感**的前提下，对全部重度 VFX 与后处理通道做精准剪枝、合批、分层与自适应降载，并严格保持与 4 线（`TASK-206`）**零文件重叠**。

## 核心 GPU/CPU 瓶颈与减负方案（基于审计实证）

1. **Post-FX 与 SSAO/Grading 降载（`post-fx.ts`、`ssao-grade-pass.ts`）**：
   - **现状**：`SelectiveBloom`（`post-fx.ts:69-277`）向全场发光/金矿/火焰网格注入 `onBeforeRender` 钩子、动态创建 `proxy` `Mesh` 与临时 `ShaderMaterial` 掩码，并在 High/Ultra 上执行完整 `seeds` 场景渲染 + **11 个全屏模糊/合成通道**（`highPass` + `firstBlur` + 8 次可分离模糊 + `composite`）；HDR 渲染目标启用了 `samples: 2` MSAA `HalfFloatType`（`post-fx.ts:388-392`）；`ssao-grade-pass.ts:32-163` 执行半分辨率 10-tap 接触 AO + 全分辨率 4-tap 深度感知采样。
   - **方案**：
     - 精简 `SelectiveBloom`：在 `tier >= 1` / 中低画质自动禁用 `seeds` 副场景与 `onBeforeRender` 代理创建，高画质削减模糊金字塔层数（如 2 级降/升采样替代 4 级 + `firstBlur`）并消除每帧临时对象分配；
     - 在动态负载档位（`tier >= 1`）关闭 `HalfFloatType` MSAA（`samples: 0`）或切为轻量直出/单级辉光；
     - 在 `ssao-grade-pass.ts` 中为高负载/降级档位提供跳过 10-tap 接触 AO 的轻量 `grade-only` 快速路径，保留黄金时刻暖色调色与距离雾效。

2. **河面反射与水体着色器瘦身（`river-reflections.ts`、`river-water.ts`、`map-scenery.ts`）**：
   - **现状**：`RiverReflections` 每 `83–250ms` 渲染独立 `320 x H` 离屏 Pass（`river-reflections.ts:390-401`），为每个河岸实体克隆 `BankMesh` 与 `MeshBasicMaterial`（`211-236`）并逐个调用 `subject.root.updateMatrixWorld(true)`（`240`）与 `InstancedMesh` 矩阵拷贝；`map-scenery.ts:91-97` 为每棵近水树/石生成独立 `Group + template.clone()`；`river-water.ts` 每片元执行双 `2x2` `waveField`、多组 `fieldNoise`、`3x3` Voronoi 结冰（9 格评估）、`textureCubeUV` 与银行反射采样。
   - **方案**：
     - 按画质/压力档位节流并降分辨率（或关闭次级/中低档位全量离屏反射 Pass），静态河岸代理不再每帧重复 `updateMatrixWorld(true)`，并复用池化/共享材质替代逐色值新建 `MeshBasicMaterial`；
     - 为 `river-water.ts` 增加低复杂度着色器分支（减少 Voronoi 迭代次数与多余高频噪声采样），保留暖金高光与岸边泡沫可读性。

3. **草原草海减面、去阴影采样与空间分块（`meadow-grass.ts`、`meadow-draw-list.ts`）**：
   - **现状**：`createTuftGeometry`（`meadow-grass.ts:18-101, 337, 477-485`）每丛草高达 **9 片草叶 × 7 顶点 = 63 顶点 / 45 三角面**，全图高达 `8,800` 实例 = **~396,000 双面透明 PBR 三角面**（每片草支付完整 IBL + 16-tap PCF 方向光阴影查询 + 雾效！）；且每当镜头平移（`inView` 格变化）或迷雾更新，`MeadowDrawList.update`（`meadow-draw-list.ts:83-127`）全量扫描所有 `8,800` 丛草并重传 4 组 `DynamicDrawUsage` 实例化属性（每实例 `22` floats）。
   - **方案**：
     - 将草丛几何体压简为轻量交叉/渐变草片（例如 3–5 叶 / `9–15` 三角面，保留随风摆动顶点动画与色域），关闭高开销 `MeshStandardMaterial` 16-tap PCF 阴影采样或改用廉价漫反射/半球光着色器；
     - 对 `MeadowDrawList` 按空间网格/Chunk 分块管理（或基于稳定前缀/区块剔除），使镜头平移仅开关/更新可见区块，禁止每次移屏重扫全图 8,800 丛草并全量上传缓冲；同时适当收紧高密度草丛上限以进一步减轻填充率压力。

4. **战斗 VFX 合批池化与重型环境微粒剪枝（`vfx-system.ts`、`battle-embers.ts`、`battle-smoke-fx.ts`、`solid-debris-batch.ts`、`atmosphere-fx.ts`、`sunlight-atmosphere.ts`、`ground-wear.ts`、`living-ambience.ts`）**：
   - **现状**：
     - `vfx-system.ts:253, 389, 419, 460, 488-491, 614-637`（`MAX_PARTICLES = 199`）仍为烟团（`createPuff`）、飞溅（`scatter`）、脚印（`stepInk.clone()`）、冲击环（每波 `new MeshBasicMaterial`）创建**独立 `THREE.Mesh` 并逐个加入/移出 `scene`**，在激战中直接贡献上百个零散 Draw Call 与大量材质编译/GC；
     - `SunlightMotes`（`sunlight-atmosphere.ts:20-121`）对飘浮尘埃点精灵开启 `lights: true, receiveShadow: true`，在顶点端查 3 次迷雾、片元端做 16-tap PCF 阴影遮罩（`getShadowMask()`）；
     - `LivingAmbience`（`living-ambience.ts:104-174, 299-342`）每帧遍历全部 `towns` 全量上传 `smoke` `instanceMatrix` 与 `plume` 缓冲，且为飞鸟每帧做地形高度射线步进；樱花花瓣（`SakuraPetals`）每片元 3 次 `texelFetch(vision)`；
     - `AtmosphereFx.addBuilding`（`atmosphere-fx.ts:141-216`）为每栋建筑生成 `4x4` 细分地面贴花网格并运行 2D 噪声片元着色器 + `CustomBlending`。
   - **方案**：
     - **彻底消除 `VfxSystem` 散装 `THREE.Mesh` Draw Call 爆炸**：将烟雾 puff、冲击波环、脚印贴花改造为固定容量的 `InstancedMesh` / 复用 billboard 批次（零运行时 `Mesh`/`Material` 分配，`vfx-system.ts` 保持 `≤ 720` 行，新增批次模块 `≤ 450` 行）；
     - 剥离 `SunlightMotes` 的 `lights: true` 与 `receiveShadow: true`（改用低开销顶光着色 + 单次迷雾采样），剪枝低优先级尘埃/樱花实例密度并在负载升高时自动停更/隐藏；
     - 为 `LivingAmbience` 城镇炊烟增加脏标记/距相机外跳过更新及飞鸟地形采样缓存；简化 `AtmosphereFx` 建筑地面融地贴花细分数与噪声复杂度（确保不破坏 `ground-wear.ts` 的 `townYardStyle` 质地）。

5. **小地图静态/动态分层缓存（`minimap.ts`）**：
   - **现状**：`minimap.ts:234-319, 349-380` 中 `prefixEnd` 遇到第一个单位即停止，而单位通常位于标记列表前段，导致场上任意单位每 `50ms` 移动都会把整张 `backdrop.canvas` 拷贝到 `chart.canvas` 并重绘几乎全部图标与单位（且当存在信号弹/敕令或平移视口时，每 RAF 帧重拷一次整张画布）。
   - **方案**：将静态层（地形 + 建筑 + 资源点，仅在建筑/迷雾/资源变化时重绘）与动态单位/信号层彻底拆分（或基于脏域与 `10Hz` 节流绘制动态点），消除每帧/每 `50ms` 的整表重绘。

6. **城墙角墩几何体瘦身与局部矩阵上传（`wall-bastions.ts`）**：
   - **现状**：`bastionGeometry`（`wall-bastions.ts:18-117, 139-239`）通过 `~60+` 次倒角 `block()` 拼接高模石塔（单座城墩高达 **~2,000+ 三角面**），且有动画状态时每帧触发整段 `instanceMatrix.needsUpdate = true`。
   - **方案**：在保留阶梯基座、檐口与垛口剪影及石材 PBR 贴图的前提下，将角墩几何体精简至 **~150–300 三角面**，对动态矩阵改用 `addUpdateRange` 并跳过静止态上传。

## 工程红线与约束

1. **接口契约零破坏**：严禁更改 `PostFx`、`RiverReflections`、`AtmosphereFx`、`LivingAmbience`、`VfxSystem` 暴露给 `world-renderer.ts` 的构造函数与公共方法签名；严禁破坏 `MinimapRenderer`（`session-controller.ts`）、`townYardStyle`（`building-foundations.ts`）、`createWallBastion`/`WallBastion`（`building-lifecycle-fx.ts`）、`setRiverFreeze`（`season-visuals.ts`）、`createRiverMaterial`（`terrain-builder.ts`）的导出签名。
2. **文件规范**：`vfx-system.ts`、`post-fx.ts` 等文件改造后须保持 **`≤ 720` 行**，所有新拆出的辅助模块 **`≤ 450` 行**；所有 `dispose()` 路径必须完整释放新增 GPU 资源，零内存泄漏、零临时文件残留。

## 严格文件写入边界（零重叠）

**仅允许修改 / 新增以下文件**：
- `packages/client/src/render/{post-fx,ssao-grade-pass,river-reflections,river-water,map-scenery,meadow-grass,meadow-draw-list,vfx-system,battle-embers,battle-smoke-fx,solid-debris-batch,atmosphere-fx,sunlight-atmosphere,ground-wear,living-ambience,minimap,wall-bastions}.ts`（及同目录新增 `≤ 450` 行独立辅助模块，如 `vfx-billboard-batch.ts`）
- `packages/client/tests/m23-vfx-gpu-diet.test.ts`（新增单测：覆盖 `VfxSystem` 实例化合批零增长/池上限、`MeadowGrass` 面数预算与分块局部更新、`Minimap` 静动态分层缓存、`WallBastions` 低面数几何边界与资源 `dispose`）

**严禁修改**：`packages/client/src/render/{world-renderer,entity-frame,render-budget,living-motion,perf-governor,battle-lighting,shadow-proxy,soft-shadows,wall-batches,gather-program-warmup,linked-program-warmup}.ts`、`packages/client/src/assets/**`、`packages/client/src/app/**`、`packages/client/src/worker/**`、`packages/sim/**`、`packages/data/**`、`packages/contracts/**`。

## 验收命令

1. `pnpm typecheck`
2. `pnpm vitest run packages/client/tests/m23-vfx-gpu-diet.test.ts packages/client/tests/m22-battlefield-atmosphere.test.ts packages/client/tests/meadow-draw-list.test.ts packages/client/tests/minimap-cache.test.ts packages/client/tests/battlefield-render-passes.test.ts`
3. `pnpm squad:status`（确认 0 大文件告警、0 临时文件告警）
4. `pnpm qa:visual --extra-scenarios epic_late_war`（0 报错 / 0 WebGL 警告 / 黄金时刻视觉完好；对比基线 `38.9 FPS / 1% Low 20.0 FPS / 1,366.8 draws`，显著压低 Draw Calls 与 GPU 耗时并拉升平均 FPS / `1% Low FPS`）

完成后请简洁回报：每项 VFX/Post-FX/草海/小地图/堡墩的减负对比（三角面/Pass/Draw Call/上传频次变化）、文件行数及 `qa:visual --extra-scenarios epic_late_war` 实测结果。
