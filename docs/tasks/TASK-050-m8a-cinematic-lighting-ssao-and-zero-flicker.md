# TASK-050: M8A 次世代电影级光影大换血（SSAO + 黄金时刻对比 + 色彩分级）与零闪烁分层管线

## 目标
彻底解决实机画面两大视觉痛点：
1. **「光影效果不尽如人意，画面还是比较廉价」**：推翻目前“50° 顶光 + 过曝三层环境光 (1:1 零对比度) + 缺乏环境光遮蔽 (SSAO) + 发白塑料草地”的扁平光照，重构为对标《帝国时代 IV / 庄园领主》的**黄金时刻斜射主光 + 冷暖 4:1 明暗雕塑感 + WebGL2 深度图 SSAO/接触微影 + 电影级冷暖分离调色与暗角 + 丰润油画质感地表**！
2. **「偶有贴图闪烁问题」**：系统性清查并根治全场景所有地表贴花、选中圈、影响圈、脚手架地基、建筑石台基盖板与地形交界处的 Z-fighting 闪烁！

## 文件边界（严格零重叠）
- **允许写**：
  - `packages/client/src/render/battle-lighting.ts`
  - `packages/client/src/render/post-fx.ts`
  - `packages/client/src/render/ssao-grade-pass.ts`（新建，≤ 350 行，保持 `post-fx.ts` 精简！）
  - `packages/client/src/render/terrain-builder.ts`
  - `packages/client/src/render/atmosphere-fx.ts`
  - `packages/client/src/render/selection-rings.ts`
  - `packages/client/src/render/building-lifecycle-fx.ts`
  - `packages/client/src/render/camera-rig.ts`
- **严禁写**：`world-renderer.ts`、`resource-visuals.ts`、`evolution-visuals.ts`、`living-motion.ts`、`packages/sim/**`、`packages/assets-gen/**`。
- **严禁自行 `git commit`**。

## 核心技术规格

### 1. 电影级黄金时刻光影体系 (`battle-lighting.ts`)
- **黄金时刻斜射主阳**：将 `BATTLE_SUN_OFFSET` 从过高顶光 `(-28, 50, 32)`（~50°）调整为雕塑感极强的斜射黄金时刻光线，例如 `(-40, 31, 25)`（~33° 仰角），暖金色主光 `0xffd79e`、强度 `3.15`，使建筑屋檐、城垛、树木、山丘与士兵投出立体深邃的清晰阴影！
- **4096×4096 高清阴影贴图**：升级 `sun.shadow.mapSize.set(4096, 4096)`（结合现有 texel-snapping 与 tight frustum），`shadow.intensity = 1.0`，`shadow.radius = 2.0`，精细调校 `bias` 与 `normalBias` 实现零阴影痤疮 + 零悬浮漂移！
- **4:1 暖主光 × 冷天光雕塑对比**：
  - 砍掉过曝的平光填充：`scene.environmentIntensity` 从 `1.02` 降至 `0.48`（优化 PMREM 天空球使其天顶呈清澈钴蓝、地平暖金、地表暗苔绿，提升金属高光层次）；
  - `HemisphereLight` 改为清冷天蓝 `0x7ca6d8` × 深暖影土 `0x362d22`，强度降至 `0.34`（无环境贴图时 `0.78`）；
  - 辅助补光改为背侧冷蓝轮廓光（Rim Light `0x9bc4ee`, `0.28`），在阴影面勾勒出精致立体轮廓而不冲淡阴影深度！

### 2. WebGL2 深度图 SSAO + 接触微影 + 电影级色彩分级 (`ssao-grade-pass.ts`, `post-fx.ts`)
- 复用 `PostFx` 已有 `sceneDepth` 深度缓冲（**零额外场景几何绘制 Pass**！）：
  - **高效半分辨率屏幕空间环境光遮蔽 (SSAO / Contact AO)**：基于正交相机线性深度重建视图空间位置与屏幕偏导法线，采样 8–10 个螺旋旋转核（交错噪声 + 深度感知双边降噪），精准压暗墙角/屋檐下/塔基/树根/单位脚下的细缝阴影，强度克制自然（`~0.38–0.46`），受战争迷雾遮罩保护（迷雾外不产生脏边！）；
  - **电影级色彩分级（Filmic Split-Tone & Micro-Contrast）**：在 `OutputPass` 之前或合并为单次全屏后处理 Pass：
    - 柔和高光暖金倾向 + 暗部微冷蓝紫阴影分离（Split-Toning）；
    - 轻微柔和 S-Curve 对比度与自然饱和度提纯（告别灰蒙蒙廉价感，同时绝不死黑或过曝）；
    - 极细腻柔和的屏幕边缘压暗暗角（Vignette ~10%–14%），让画面中心战场自带电影聚焦质感！
  - **性能红线**：`qa:visual` 1280×800 平均 FPS 保持 `≥ 100 FPS`，零 WebGL 报错/警告！

### 3. 油画质感丰润地形升级 (`terrain-builder.ts`)
- 告别发白发粉的廉价草地：深化 `PALETTE` 为饱和度克制、质感沉稳的写实中世纪油画色阶（苍翠橄榄草 `0x7d8c47`、暖金草甸 `0x8f984e`、温润褐土路 `0x9c7b50`、冷灰岩崖 `0x7d7669`、暖金沙 `0xc7ad7c`、冷白霜雪 `0xdbe4ea`），同步调优 `turf` 乘数避免过曝；
- 增加**地形坡度/山谷宏观 AO 与脊线向阳暖提亮**，以及更具氛围感的**柔和飘动云影（`0.80..1.05`）**，让整张地图有呼吸感和大片级层次！

### 4. 根治全场景贴图闪烁 / Z-Fighting (`camera-rig.ts`, `atmosphere-fx.ts`, `selection-rings.ts`, `building-lifecycle-fx.ts`)
- **正交相机深度精度收紧 (`camera-rig.ts`)**：将 `OrthographicCamera` 的 `near/far` 从 `0.5, 220` 收紧为 `4, 155`（核查所有缩放级别 `minZoom..maxZoom` 与最大地图边界绝不裁切近/远景！）；
- **严格分层 `renderOrder` + `polygonOffset` + 垂向防共面阶梯**：
  - `terrainMesh`: `renderOrder = 0`
  - `AtmosphereFx` 融地土裙 decal: `renderOrder = 1`, `polygonOffsetFactor = -1, polygonOffsetUnits = -1`, 贴地高度 `+0.015`
  - `SelectionRings` contact shadow: `renderOrder = 2`, `polygonOffset: true, polygonOffsetFactor = -2, polygonOffsetUnits = -2`, `lift = 0.025`
  - `FieldRings` 影响圈/神圣遗址圣环: `renderOrder = 3`, `polygonOffsetFactor = -3, polygonOffsetUnits = -3`, 贴地高度 `+0.040`
  - `SelectionRings` selection/hover ring: `renderOrder = 4`, `polygonOffsetFactor = -4, polygonOffsetUnits = -4`, `lift = 0.050` / `0.055`（移除冗余重复的 `ring.position.y` 叠加！）
  - `BuildingLifecycleFx` `groundHalo`: `renderOrder = 5`, `polygonOffset: true, polygonOffsetFactor = -5`, `y = 0.068`
- **根治建筑台基与工地共面闪烁 (`building-lifecycle-fx.ts`)**：
  - 斜坡石砌台基盖板 `cap` 顶面下沉 `-0.010m`（`cap.position.y = -capHeight / 2 - 0.010`），`wall` 同步下沉，绝不与建筑 GLB 底面 `y = 0` 重合共面！
  - `constructionSite` 土板 `slab` 高度改为 `0.036`、`position.y = 0.016`，绝不与建筑底板打架；
  - `contactPaint` 着色器中第 180 行的硬 `discard`（在相机微移时导致边缘亚像素闪烁）改为平滑混合过渡，彻底消除建筑边缘颗粒闪动！

## Non-Goals
- 不修改 `world-renderer.ts` 或游戏玩法/AI/UI/Blender 模型。
- 保持单文件 `≤ 780` 行，`squad:status` 大文件告警为 `0`。

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm squad:status --fast
```
