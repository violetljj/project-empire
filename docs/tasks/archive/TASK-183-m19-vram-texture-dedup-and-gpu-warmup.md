# TASK-183: M19 帧率断崖与顿挫根治（A 线：全库内嵌贴图 VRAM 去重 · 几何 Bounds 预缓存 · 视口可见裁剪优化）

- **负责线程**：Codex 1 (`01a217e0-0d74-7543-925c-6d2e389b1f05`)
- **阶段**：M19（流畅度根治 + RTS 操控与存读档完善）
- **状态**：进行中

---

## 1. 根因诊断（实机 8 人局断崖掉帧与剧烈顿挫的头号元凶）

M18/M18-W2 升级 205 个高模与 22 套 1024px/2048px 真 PBR 材质后，8 文明同场对局时出现严重显存与主线程卡顿：
1. **重复内嵌贴图显存爆炸（~2.5–3.2 GB VRAM 爆显存换页）**：205 个 `.glb` 各自内嵌了相同 22 套 PBR 材质球的副本，Three.js `GLTFLoader` 对每个 GLB 都创建独立的 `THREE.Texture` GPU 对象，8 文明全载入会产生 500–800 张内容高度重复的 1024px RGBA8+Mipmap 贴图，直接突破中端显卡显存引发 PCIe 换页，导致帧率断崖跌至 30–55 FPS 并剧烈顿挫。
2. **首次入镜 GPU 贴图上传 + 同步 CPU `Box3.setFromObject` 卡顿**：新建单位/建筑或升代换模时，未预计算的 `boundingBox` 会在主线程遍历 5 万–10 万面顶点，且贴图在实体首次入镜帧才同步上传 GPU，造成 80–300ms 瞬时卡顿。
3. **高密场景远距实体与 `EntityFrame` 动画/投影开销**：大量高模单位/建筑同屏或刚进视口边界时，未做合理的骨骼降频、静态局部包围盒缓存与 GPU 贴图复用。

## 2. 核心改造目标

1. **新建 `packages/client/src/assets/texture-dedup.ts`（`≤ 260` 行）并接入 `asset-manager.ts`**：
   - 在 `loadModel()` 加载每个 GLB 完成后，对模型材质里的 `map`、`normalMap`、`roughnessMap`、`metalnessMap`、`aoMap`、`emissiveMap` 做**极速指纹去重**（利用 `ImageBitmap`/`HTMLImageElement` 尺寸 + 采样像素指纹 + `colorSpace` + `wrapS/T` + `flipY` + `repeat` 生成确定性内容键，对 `ImageBitmap` 用 1 个复用的 `32×32` 离屏 `OffscreenCanvas`/`HTMLCanvasElement` 抽样哈希，耗时 `<0.3ms`/张）。
   - 命中已缓存贴图时，释放重复 `THREE.Texture` 并直接指向共享 `THREE.Texture` 实例（注意：在 `sessionAssets()` 切局 dispose 时须安全兼容，不破坏共享缓存，或者提供 `getDedupStats()` / `releaseSessionTextures` 保护）；同时对重复的 `MeshStandardMaterial` 做只读参数级共享或显存上限控制（如在非 `ultra` 档限制 `anisotropy <= 4`）。
   - **目标**：8 文明全加载时唯一 GPU 贴图数量下降 `≥ 65%`（显存暴降 1–2 GB+）。
2. **原型级包围盒预计算与零扫描缓存（`asset-manager.ts`）**：
   - 在 `loadModel()` 完成后，一次性计算好原型 `root` 的局部 `Box3`（并提前为所有静态 `BufferGeometry` 调用 `computeBoundingBox()` / `computeBoundingSphere()`），存入 `root.userData.cachedBounds = box.clone()`；`cloneModel()` 复制 `cachedBounds` 到克隆体 `userData.cachedBounds`（按 `entry.scale` 缩放）。这样 `world-renderer.ts` 创建节点时可直接 `O(1)` 读取 `cachedBounds`，彻底消灭主线程扫描 10 万面顶点！
   - 提供 `warmupTextures(renderer: THREE.WebGLRenderer, maxPerStep?: number): boolean` 分帧 GPU 贴图预上传接口（每次只调用 `renderer.initTexture(tex)` 上传 4–6 张待上传贴图，避免开局和首次滚屏时集中上传导致卡顿），并记录在 `WeakSet<THREE.Texture>` 中避免重复上传。
3. **`entity-frame.ts` & `render-budget.ts` 帧时间平滑化**：
   - 在 `render-budget.ts` 增加高模实体分档视距/屏幕占比判断（如中远景骨骼降频从 1/2 改为按镜头 `frustumHeight` 自适应 1/2 ~ 1/3 采样；且在视口外严格停更 `mixer` 与 `evolution`/`surface` 帧更新）。
   - 保证 `entity-frame.ts` 全程零临时对象分配（`new THREE.Vector3` / `new THREE.Box3` 零 GC）。
4. **单测验收（`packages/client/tests/asset-manager-perf.test.ts`）**：
   - 覆盖贴图内容指纹去重（同内容两张贴图复用同一实例、不同内容或不同 `colorSpace` 不误合并）、`cachedBounds` 正确缓存与缩放、`warmupTextures` 分批增量上传且不重复上传。

## 3. 严格文件边界

- **仅可写入**：
  - `packages/client/src/assets/texture-dedup.ts`（新建，`≤ 260` 行）
  - `packages/client/src/assets/asset-manager.ts`
  - `packages/client/src/render/entity-frame.ts`
  - `packages/client/src/render/render-budget.ts`
  - `packages/client/tests/asset-manager-perf.test.ts`（新建）
- **禁止修改**：`world-renderer.ts`、`battle-lighting.ts`、`perf-governor.ts`、`post-fx.ts`、`input-controller.ts` 等其他线程文件。

## 4. 验收命令

```powershell
pnpm --filter @empire/client exec vitest run tests/asset-manager-perf.test.ts
pnpm verify:fast
```

要求全部单测与 `verify:fast` 绿灯，单文件不超标，完成后简洁汇报去重机制、缓存改动与实测结果。
