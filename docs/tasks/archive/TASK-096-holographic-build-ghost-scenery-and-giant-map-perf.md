# TASK-096 — 3D 虚化全息建造预览 · 地图视觉叙事渲染 · 大图 20× 性能优化

> **负责线**：Codex 4  
> **文件写入边界（严格零重叠）**：
> - `packages/client/src/render/**`（优先新建独立模块：`build-ghost.ts`、`map-scenery.ts`，**严禁**让 `world-renderer.ts`、`terrain-builder.ts` 或 `building-lifecycle-fx.ts` 超过 `800` 行红线！）
> - `packages/client/src/app/battlefield-orders.ts`（仅当需要向 `updateBuildGhost` 透传预览参数时微调）
> - 严禁修改 `packages/sim/**`、`packages/client/src/ui/**`、`packages/client/index.html`、`packages/client/src/main.ts`、`packages/client/src/app/{session-controller,hud-controller,input-controller}.ts`。

---

## 1. 核心目标

一次解决玩家反馈的 3 大渲染体验短板，并为即将上线的主页与 8 国 224×224 超大地图铺平 60–200 FPS 高帧率底座：

### 目标 A：电影级「真实 3D 模型虚化全息建造预览」（彻底告别绿红方块！）
1. **新建独立模块 `packages/client/src/render/build-ghost.ts`**（并从 `building-lifecycle-fx.ts` 移除旧方块 `BuildingGhost` 或改作薄导出，帮 `building-lifecycle-fx.ts` 瘦身！）：
   - **加载真实 3D 建筑模型**：根据当前待建 `defId` + 本地玩家当前 `archStyle` 与 `age`（及 `evolution-model` 映射），从 `AssetManager` 获取真实建筑 `.glb` 克隆作为虚化预览模型（按 `defId/archStyle/age` 缓存复用，切换建筑时 0 卡顿、释放无内存泄漏）；缺失资产优雅降级到线框占位。
   - **双通道干净半透明全息虚化材质（无内部穿帮三角形！）**：
     - 普通 `transparent: true` 叠加会让复杂建筑内部穿帮发脏；请采用**深度预写通道（Depth Pre-Pass `colorWrite: false, depthWrite: true`）+ 半透明全息着色通道（Fresnel 菲涅尔边缘泛光 + 柔和透明度 ~0.58 + 微弱呼吸脉动）**，实现《帝国时代 IV》级别通透、精致、高级的玻璃全息建筑预览！
     - **合法建造**：温润翡翠绿 / 鎏金微亮轮廓光；
     - **非法建造**：醒目朱砂红半透明 + 红色警示轮廓光。
   - **贴地逐格蓝图地基网格**：
     - 在建筑底座贴合地形绘制精致的逐格（`tilesX × tilesY`）蓝图网格与四角准星；
     - 若局部某格不可建（踩树/踩水/阻挡/高差 > 1），该格单独高亮红框，一眼看清哪里挡住！
   - **细节贴合**：农田随地形坡度自动贴坡；斜坡建筑预览底部自动延展半透明石砌台基轮廓；城门预览时若检测到相邻已建城墙，自动旋转 90° 预览正确门洞朝向！
   - **批量拉墙虚化预览接口**：在 `WorldRenderer` 上提供公开方法：
     ```ts
     updateWallGhost(cells: ReadonlyArray<{ tileX: number; tileY: number; valid: boolean }>, defId?: string | null): void
     ```
     支持拖拽拉墙时同时在整条墙体路径上展示一排虚化墙段模型（复用水池缓存，零每帧新建几何体），传空数组即隐藏。
   - 保持 `updateBuildGhost(tileX, tileY, tilesX, tilesY, visible, isValid = true, defId?: string | null)` 向下兼容，未传 `defId` 时自动读取 `game.pendingBuildDefId`。

### 目标 B：地图视觉叙事与宏尺度山河质感升级
1. **新建 `packages/client/src/render/map-scenery.ts`**（将 `world-renderer.ts` 中的 `scatterSceneProps` 抽离出去顺便给 `world-renderer.ts` 瘦身！）：
   - 兼容并优雅加载 TASK-095 新增的 5 件环境叙事道具（用 `assets.hasModel(...)` 安全探测，缺失时不报错）：
     - **`prop_stone_arch_bridge`**：优先架设在 `dirt` 古道与 `shallow_water` 浅滩交汇的渡口处（辅以 `prop_bridge_wood` 用于野渡），数量按地图尺幅弹性放宽（`4–12` 座）；
     - **`prop_waystone_milestone`**：沿着 `dirt` 古道边缘与路口间隔规律矗立；
     - **`prop_ancient_ruins`**：围绕 `sacred_site` 神圣遗址、中央高台或 `relic` 圣物外圈错落点缀，营造古国遗风；
     - **`prop_cliff_outcrop`**：自动检测高程差 `≥ 1` 的山坡/崖缘，顺坡点缀崖岩露头，打破生硬网格斜坡；
     - **`prop_hedgerow_bush`**：自动检测树林与草地交界处（林缘过渡带），成簇点缀低矮灌木倒木，柔化森林边界；
   - **全量 `InstancedMesh` 合批 + 战争迷雾同步**：按地图面积（至 `224×224`）自适应铺设密度，同时使用 `InstancedMesh` 合批（复用 `ground-instances.ts` / `riverbank-props.ts` 的零额外 Draw Call 思路），保证 `224×224` 大图帧率依然飙高！
2. **地表宏尺度生物群系色温层次 (`terrain-builder.ts`)**：
   - 在地表着色器中增加大尺度柔和地形色温带（阳坡暖翠绿、谷底/林荫深苔绿、古道两侧轻微压实草边、高地风化暖灰过渡），让拉远俯瞰整张大地图时像一幅立体手绘油画舆图而非单一平铺贴图。

### 目标 C：224×224 超大地图性能与镜头视野 + 主页 3D 巡航镜头接口
1. **`terrain-builder.ts` 迷雾增量脏矩形提速（20×）**：
   - 当前 `updateFog` 第 717–737 行每次探索度变化都会全图三遍扫描 `w * h`（224×224 单次即 135 万次循环！）。改为只对探索变化的脏边界框 `[minX-3..maxX+3, minZ-3..maxZ+3]` 局部更新 Alpha 羽化带，彻底消除大图探索时的 CPU 掉帧尖峰！
2. **`camera-rig.ts` 大图视野适配 + 主页巡航接口**：
   - 根据 `Math.max(mapWidth, mapHeight)` 动态扩展 `maxZoom`（小图 `44`，`128+` 大图至 `58–66`），同步按需放宽 `FAR` 裁切面与 `ORBIT_DISTANCE`（确保 224×224 高俯瞰零裁切、阴影正常）；
   - 新增简洁公开方法：
     ```ts
     setShowcaseOrbit(enabled: boolean): void
     ```
     开启后（供主页 3D 实景背景使用），`update(dt)` 自动以优雅缓慢的角速度（如 `0.065 rad/s`）绕 `target` 360° 电影级环绕巡航，且略微降低俯仰角呈现宏伟建筑剪影；关闭后无缝交还玩家键盘与滚轮控制！

---

## 3. 验收标准（达标即交付，不钻牛角尖）

1. 文件复杂度零超标：确认 `world-renderer.ts`、`terrain-builder.ts`、`building-lifecycle-fx.ts` 及所有新文件全部 `< 790` 行（`pnpm squad:status` 大文件告警 `0`）。
2. 必跑验证全绿：
   - `pnpm --filter @empire/client exec tsc --noEmit`
   - `pnpm --filter @empire/client build`
   - `pnpm qa:visual --only main,narrow,age_evolution --extra-scenarios age_evolution`（0 报错、0 溢出、`main` 维持高帧率）。
