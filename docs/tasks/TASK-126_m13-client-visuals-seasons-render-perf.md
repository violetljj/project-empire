# TASK-126: M13 渲染视觉与 WebGL2 性能升级（3D 炮塔挂件、野战拒马与密林隐蔽特效、动态四季与冰封河面、大地图帧率压榨）

- **优先级**: P0（M13 视觉沉浸 + 前端渲染性能优化）
- **指派**: Codex 2 (`packages/client/src/render/**` + `packages/client/src/assets/**`)

> 前置说明：Antigravity 已在 `@empire/contracts` 与 `@empire/data` 定义并编译好 M13 全部渲染快照字段（`RenderSnapshot.season`、`seasonProgress`、`waterFrozen`、`EntityRenderState.turretUpgrade`、`pendingTurretUpgrade`、`turretUpgradeProgress`、`stealthed`）及 `field_stakes` 实体定义。仓库 `packages/client/public/assets/manifest.json` 中早已内置并校验通过 `field_stakes.glb`、`turret_boiling_oil.glb`、`turret_springald.glb`、`turret_cannon.glb` 四个现成 PBR 高模！本工单严禁触碰 `ui/**` / `app/**` / `worker/**`，纯靠阅读 `RenderSnapshot` 独立完成全部 3D 表现与渲染提速。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/client/src/render/**`（建议新增独立模块：`turret-visuals.ts`、`season-visuals.ts`，**严禁使 `world-renderer.ts` 超过 800 行！当前已 769 行，请把新逻辑全放独立模块，在 `world-renderer.ts` 只加 ≤ 20 行薄调用，最好顺手再瘦身一点！**）
- `packages/client/src/assets/**`（仅在需要为 `turret_*` / `field_stakes` 补充优雅降级占位时改动）

> **严禁触碰**：`packages/client/src/{ui,app,worker,storage}/**`（Codex 4）、`packages/client/tests/**`、`packages/sim/**`（Codex 1 / Codex 5）、`packages/data/**`、`packages/contracts/**`。

---

## 必做清单

### 1. M10B 3D 城防炮塔挂件与战场反馈（独立模块 `packages/client/src/render/turret-visuals.ts`）
- **真 3D 炮塔顶装挂载**：
  - 当 `EntityRenderState.turretUpgrade` 出现（`boiling_oil` / `springald` / `cannon`）时，通过 `assets.createPropVisual('turret_' + turretUpgrade)` 加载对应已内置的 PBR `.glb`（缺失时安全降级程序几何），精准挂载到塔顶/城堡主塔顶锚点（根据建筑 `modelHeight` 与 `footprintTilesX` 适配高度与比例，且同步应用阵营色材质与迷雾着色器 `sceneryFog`）。
  - 在升级建造中（`pendingTurretUpgrade` + `turretUpgradeProgress`）显示半透明全息建造预览或木架进度表现；完工瞬间触发火花/金尘脉冲！
  - `boiling_oil` 开火时或检测到近距火焰溅射时增强暖橙滚油飞溅视觉。
- **密林隐蔽（`stealthed`）清晰可读视觉**：
  - 当单位 `entity.stealthed === true` 时，给友方/观战视角下的单位应用柔和的半透明林荫隐匿态（降低不透明度或叠加幽绿叶影边缘光环），显形首击时瞬间恢复实色并爆一圈金色伏击闪光，让玩家一眼识别“我的部队正在树林埋伏中”！
- **野战拒马桩（`field_stakes`）自然落地**：
  - 确保 `field_stakes` 走 `assets` 加载 `field_stakes.glb` 且贴合坡度法线、无多余大底座或穿模。

### 2. 动态四季光影、粒子与霜冬冰封河面（独立模块 `packages/client/src/render/season-visuals.ts`）
- 根据 `snapshot.season`（`spring | summer | autumn | winter`）、`snapshot.seasonProgress`（`0..1`）和 `snapshot.waterFrozen` 平滑驱动场景表现（当 `snapshot.season === undefined` 时 **100% 零改动、零开销**，保持原电影级白昼光影分毫不差！）：
  - **春霖 (`spring`)**：清透略带微润绿意的光照色温 + 轻量斜织细雨粒子（复用到镜头视口附近的小池化点/线段，严禁每帧新建几何体！）；
  - **盛夏 (`summer`)**：标准明亮黄金日光；
  - **金秋 (`autumn`)**：暖琥珀金色调 + 柔和飘落的金红秋叶粒子（与现有樱花/微粒共用轻量 GPU/实例化渲染预算）；
  - **霜冬 (`winter`)**：冷冽冬日阳光色温 + 轻盈飘雪粒子 + **霜冬浅滩/河面结冰表现**：当 `waterFrozen === true` 时，平滑切换/叠加半透明冰青色反射冰层到水面材质（或动态调整 `river-water.ts` uniform `uFreezeFactor` `0→1`），让玩家一眼直观看出“河流已封冻，可以直接踏冰奇袭！”。

### 3. WebGL2 渲染性能压榨（大地图 160²–224² & 8 国混战保 200+ FPS）
请先审视 `world-renderer.ts`、`render-budget.ts`、`living-motion.ts`、`terrain-fog.ts`、`ground-instances.ts`、`faction-pennants.ts`、`scenery-instances.ts` 的每帧热点，落地真实低风险优化：
1. **静态建筑/资源零重复矩阵更新**：仅在实体位置/缩放/旋转/施工进度发生真实变化时调用 `updateMatrixWorld(true)`，静止的数千棵树与已完工建筑在非变化帧跳过子树矩阵遍历！
2. **视锥外与超远距离骨骼/活体动画降频**：对屏幕视锥外的实体跳过 `LivingMotion` 逐帧骨骼姿态计算与旗帜/炊烟粒子更新；超远俯瞰视角下对大批量单位按偶数/奇数帧交错更新微动。
3. **热循环零 GC 池化**：消除 `world-renderer.ts` / `season-visuals.ts` / `turret-visuals.ts` 渲染帧内临时 `new THREE.Vector3()` / `new THREE.Color()` / `new THREE.Matrix4()` / 临时数组分配，统一改为类成员复用 scratch 变量。
4. **保持代码洁净**：将 `world-renderer.ts` 控制在 **`≤ 760` 行**（严禁触碰 800 行大文件告警红线！）。

---

## 验收标准与命令
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm qa:visual --extra-scenarios civ_parade,siege_battle
pnpm squad:status --fast
```
- 要求：`0` TypeScript 报错、`0` 控制台/WebGL 报错、`0` 溢出、`qa:visual` 平均 FPS 不低于现有基准（target `≥ 190 FPS`）、`大文件告警: 0`！
