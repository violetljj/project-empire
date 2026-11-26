# TASK-026: Three.js 电影级次世代渲染升维（IBL 金属反射 · 暖光 Bloom · 云影 · 3D 草浪 · 融地贴花）

- **负责线程**：Codex 4（Three.js 首席渲染技术美术）
- **前置协同**：Codex 2 正在同步将 8 大核心资产升级为 **真 PBR（Albedo + Normal + Roughness/Metallic）+ 暖光自发光窗**；你的渲染管线升级将立刻让**全场 74 个模型 + 即将落地的次世代高模**共同呈现出 *Age of Empires IV* × *Manor Lords* 级别的电影级光影质感！
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/client/src/render/battle-lighting.ts`, `packages/client/src/render/terrain-builder.ts`, `packages/client/src/render/world-renderer.ts`
  - 允许新增：`packages/client/src/render/post-fx.ts`, `packages/client/src/render/atmosphere-fx.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/**`, `packages/assets-gen/**`, `packages/client/public/assets/**`, `packages/client/src/ui/**`, `packages/client/src/app/**`（保护 Opus `2cb122e` 刚完成的朱漆鎏金 UI！）

---

## 1. 核心目标

彻底打通 WebGL2 PBR 渲染的“电影级质感闭环”——让金属铠甲与金矿真正闪耀天光反射、暖光灯窗与战火泛起柔美微辉光、大地随着柔和云影与 3D 摇曳草浪呼吸起伏、建筑通过自然融地贴花扎实“长”在大地上，同时严格保持 **`world-renderer.ts` `< 700` 行** 与 **实机流畅高帧率（`qa:visual` 平均 `≥ 90 FPS`，0 报错）**！

## 2. 四大核心视觉升维（高度模块化，每新文件 `≤ 280` 行）

### 升维 1：PMREM 程序化金色暖日×青空环境贴图（`battle-lighting.ts`）
- 在 `BattleLighting` 中使用 Three.js 内置 `THREE.PMREMGenerator` 从一个轻量定制程序化天空穹顶场景（暖金太阳高光斑 + 清透湛蓝天顶 + 柔润暖绿大地反弹色）一次性烘焙 `envMap` 赋给 `scene.environment`（并将 `scene.environmentIntensity = 0.85`）。
- 瞬间点亮所有 PBR 金属（骑士银甲、长矛刃、金矿晶簇、铜钟、建筑金饰）与水面的自然环境反射，彻底消除“死灰塑料感”！
- 同时将主太阳的方向光色彩与冷暖天光半球光调校得更有立体纵深（暖金主光 + 冷青天光补暗部，让阴影带微妙冷蓝调，高光带暖琥珀调！）。

### 升维 2：轻量克制的电影后处理管线（新建 `packages/client/src/render/post-fx.ts`）
- 使用 `three` 自带的 `EffectComposer` + `RenderPass` + `UnrealBloomPass` + `OutputPass`（零新增 npm 依赖！）：
  - **极度克制的 Selective Bloom**：`threshold = 0.90`、`strength = 0.24`、`radius = 0.42`——**只让高亮度暖光灯窗、熊熊火光、圣物金辉、闪耀金矿高光泛起高级丝绒辉光，绝不过曝冲白草地与建筑！**
  - 正确处理 `resize(widthPx, heightPx)` 与 `pixelRatio`，并在 `dispose()` 中释放 RenderTarget，确保 WebGL 零警告零泄漏。
  - 若在极少数不支持浮点缓冲的环境自动优雅降级为直出 `renderer.render(scene, camera)`。

### 升维 3：飘移云影 + 增强地形凹凸层次（`terrain-builder.ts`）
- 在地表着色器中增加 `uTime` uniform（由 `updateWater` 或新建 `updateAtmosphere(elapsedSec)` 更新）：
  - 叠加**大尺度缓慢漂移的柔和云影**（利用已有 `fieldNoise` 采样低频噪声，让阳光与云影缓缓滑过田野和城池，明暗调制温和在 `0.86 ~ 1.04` 之间，不影响战争迷雾清晰度！）；
  - 略微增强高坡岩石陡坎与泥路边缘的微法线/明暗对比，让高低坡台地更有雕塑立体感。

### 升维 4：3D 摇曳草浪 + 建筑融地贴花 + 暖阳空气微尘（新建 `packages/client/src/render/atmosphere-fx.ts`）
1. **GPU `InstancedMesh` 3D 微风草叶群（单次 DrawCall！）**：
   - 在地图的 `grass` / `meadow`（避开建筑、水体、陡崖）上散布约 `3,000–4,500` 簇极简交叉双片草叶（每簇仅 4–6 三角面，GPU 压力极低！）；
   - 通过轻量自定义顶点摇摆（与地表颜色融合、随 `uTime` 柔和波浪摆动，并接入 `SceneryFog` 或直接在 Shader 中采样 `uFogTex`，**严禁穿透黑雾显示！**）。
2. **建筑脚下自动融地泥石贴花（Building Ground Decal）**：
   - 建筑创建时在其 `groundMarks` 下附着一片柔和径向渐隐的暖土/碎石压实地面贴花（比占地略大 `+0.55` 格，完美贴合地面法线），彻底告别建筑像矩形硬纸盒插在绿草坪上的割裂感！
3. **树冠与旗帜自然微风** + **极轻微暖阳飘浮微尘**（~60 粒缓慢漂浮的暖金小光点，给等距视角加上迷人的景深空气感，不遮挡操作视线）。

## 3. Non-Goals（严格禁止过度工程）

- **严禁**引入任何新的第三方 npm 依赖。
- **严禁**触碰 `packages/client/src/ui/**` 或 `packages/client/src/app/**`（保护 Opus 刚交付的 UI）。
- **严禁**让 `world-renderer.ts` 反弹超过 `720` 行（保持全仓大文件告警 `0`！）。
- **严禁**过度曝光 Bloom 或破坏黑雾完全遮蔽（花草/云影/草浪在未探索黑雾内必须 100% 隐匿！）。

## 4. 最小验收命令（跑通即交付）

```bash
pnpm verify:fast
pnpm squad:status
pnpm qa:visual --extra-scenarios eco_stress,siege_battle,slope_march
```
