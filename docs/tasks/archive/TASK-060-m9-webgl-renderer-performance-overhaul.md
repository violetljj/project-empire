# TASK-060: M9 WebGL2 渲染与帧率极致性能优化（零画质缩水 · 攻城/高分屏 2×–3× 提速）

## 背景与实测定位
最新 M9A 实机巡检与高分屏实测发现性能出现明显下滑（`siege_battle` 跌至 `81 FPS`、`lobby` `71 FPS`，在 1.5×–2× DPR 笔记本高分屏上会进一步放大为 30–50 FPS 掉帧），根因已精准定位：
1. **`battle-lighting.ts` 阴影节流失效 Bug**：代码写了 `this.sun.shadow.autoUpdate = false` 与 `this.sun.shadow.needsUpdate = true`，但 Three.js 真正控制阴影按需刷新的 API 是 **`renderer.shadowMap.autoUpdate = false` + `renderer.shadowMap.needsUpdate = true`**！导致 **4096×4096（1677 万纹素）** 阴影图仍在每帧 144–240Hz 空转重绘；
2. **高分屏 DPR + 4× MSAA `RGBA16F` 显存带宽爆炸**：`setPixelRatio(Math.min(dpr, 2))` 叠加 `post-fx.ts` 离屏 `RGBA16F` 4× MSAA + `DepthTexture`，在 2K/高分屏笔记本上消耗高达 **8×–16×** 像素带宽；
3. **屏幕外 / 迷雾内实体 CPU 与 Draw Call 浪费**：大量不在相机视锥内或未探索的树木/建筑/单位仍在逐帧跑骨骼动画、活体微动、矩阵与阴影遍历；
4. **打开大厅/科技树弹窗时**：CSS `backdrop-filter: blur()` 叠在全速狂飙的 WebGL 画布上导致合成器帧率腰斩。

## 目标
**保持 M9A 电影级通透光影质感 100% 不缩水**（保留清澈阳光、冷蓝阴影、接触 AO、水面波光、日光微粒与零闪烁/零鼓包），通过精准 GPU/CPU 渲染优化将攻城战与高分屏流畅度拉升 **2×–3×**！

## 文件边界（严格零重叠 — 与 Codex 1/2/3/5 零冲突！）
- **允许写**：
  - `packages/client/src/render/{battle-lighting,post-fx,ssao-grade-pass,world-renderer,scenery-fog,atmosphere-fx,sunlight-atmosphere,terrain-builder}.ts`
  - `packages/client/src/assets/asset-manager.ts`（如需静态模型几何合并或材质复用优化）
  - 可选新建 ≤ 200 行薄辅助模块 `packages/client/src/render/render-budget.ts`（严守 `world-renderer.ts < 790` 行，全仓大文件告警 `0`！）
- **严禁写**：`packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`packages/assets-gen/**`、`packages/client/src/ui/**`。
- **严禁自行 `git commit`**。

## 核心优化清单（按 ROI 排序）

### 1. 真阴影节流 + 黄金 2048 紧包围阴影图 (`battle-lighting.ts`, `world-renderer.ts`)
- 修复 Three.js 阴影按需更新机制：在 `BattleLighting` 持有 `renderer` 引用，真正设置 `renderer.shadowMap.autoUpdate = false`，仅在以下时机置位 `renderer.shadowMap.needsUpdate = true`：
  - 相机位置/缩放发生变化；
  - 收到新模拟快照（20 Hz）或有实体增删/倒树/建造成形；
  - 最低节流间隔（如静止/平滑动画期间最多 30 Hz，不再 240 Hz 空转！）；
- 将默认阴影分辨率由 `4096` 调优为紧贴视锥的 **`2048×2048`**（由于 `frame()` 已紧密贴合可见等距矩形，2048 下每纹素 `< 2.5cm`，边缘柔和锐利度肉眼几乎零差别，但阴影渲染像素开销立降 **75%**！同时微调 `shadow.radius = 1.75` 保持丝滑柔边）。

### 2. 高分屏 DPR 与 MSAA 显存带宽减半 (`world-renderer.ts`, `post-fx.ts`)
- 将渲染器 `pixelRatio` 上限收口至 **`Math.min(window.devicePixelRatio || 1, 1.5)`**（在 2K/Retina 屏依然锐利清晰，同时直接砍掉 2× DPR 下 44% 的无效超采样像素！）；
- `PostFx` 的离屏 `RGBA16F` 缓冲采用 **`samples = Math.min(2, maxSamples)`**（2× MSAA，显存带宽减半、高分屏下屋檐/草尖抗锯齿依然极平滑！）；
- 若检测连续帧耗时偏高（或 `ssao-grade-pass.ts` 优化），将 `contactShader` 螺旋采样从 `8` 步精简为更高效均匀分布的 **`6` 步**（减少 25% 半分辨率纹理采样，接触阴影视觉深度完全不变！）。

### 3. 视锥 + 迷雾裁剪（跳过屏外动画/阴影/微动更新）(`world-renderer.ts`, `asset-manager.ts`)
- 每帧维护精确的相机等距世界包围盒（含 4 瓦片安全边距，确保投射阴影的边界高建筑/大树不被误裁）：
  - 对明显在视锥外或完全处于未探索迷雾中的实体：跳过 `LivingMotion`、`AnimationMixer`、`VillagerRoleVisuals`、`groundMarks` 法线采样等每帧 CPU/矩阵计算；
  - 未探索实体确保 `root.visible = false`（彻底零 Draw Call、零阴影投射）；
- 审视 `asset-manager.ts` / `world-renderer.ts` 克隆模型时的材质与几何体共享：确保静态资源/建筑尽量复用同套纹理与无状态材质，避免每次 `clone()` 触发冗余 WebGL Shader Program 编译或显存翻倍！

### 4. 模态弹窗打开时智能降频 (`world-renderer.ts`)
- 当 `#lobby-modal` 或 `#tech-tree-modal` 处于可见打开状态时，将 3D 后处理渲染节流至 ~15–20 Hz（或跳过昂贵 SSAO/阴影刷新），彻底消除大厅/科技树界面打开时 CSS 模糊叠加 WebGL 导致的 70 FPS 卡顿与风扇狂转！

## 验收标准与命令
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm qa:visual --extra-scenarios siege_battle,eco_stress,slope_march
```
- **硬性量化指标**：
  - `siege_battle` FPS 由 `81` 提升至 **`≥ 140 FPS`**；
  - `main` **`≥ 180 FPS`**、`eco_stress` **`≥ 130 FPS`**、`lobby` **`≥ 120 FPS`**；
  - 亲眼检查 `01_main_1280x800.png` 与 `06_siege_battle.png`：**电影级通透光影零退化、阴影锐利柔滑、0 报错、0px 溢出、0 鼓包/闪烁**、`world-renderer.ts < 790` 行、大文件告警 `0`！
