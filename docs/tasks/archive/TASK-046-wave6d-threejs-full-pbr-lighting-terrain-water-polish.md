# TASK-046: Three.js 全量 83 件次世代 PBR 资产 & 1024px 地表/水面终极光影质感升级（Wave 6D）

- **负责线程**：Codex 4（Three.js 渲染管线与 PBR 光影首席技术美术）
- **前置协同**：
  - Codex 1 / 2 / 3 正在同步把全库剩余全部 27 件模型与 6 张地表贴图（升至 1024×1024）升级为 100% 统一的次世代 PBR 资产；
  - 你的任务是在 Three.js 渲染层为这 **83 / 83 全量次世代 PBR 资产 + 1024px 地表** 释放电影级材质、光照、地表浮雕与水面反射表现，同时严守高帧率（`≥ 150 FPS`）与代码整洁！
- **玩家点名反馈**：玩家反馈**「建筑和地面融合的还不是很好，有些生硬」**（建筑底板呈现生硬的直角方框贴图感，与周边草地/雪原/沙地缺乏自然过渡与贴地接触阴影）。你的首要任务是**全局根治全部 83 件资产（含已有 Wave 1–5 与新 Wave 6 全部建筑）的接地融合感**，同时把 1024px 地表、水面光学与 PBR 光影质感拉满，且严守高帧率（`≥ 150 FPS`）！
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/client/src/render/{atmosphere-fx,terrain-builder,river-water,river-reflections,battle-lighting,post-fx,scene-palette,world-renderer,building-lifecycle-fx}.ts`
  - **严禁修改**：`packages/assets-gen/**`, `packages/client/public/assets/**`, `packages/contracts/**`, `packages/data/**`, `packages/sim/**`, `packages/client/src/{app/**,ui/**,audio/**}`

---

## 1. 五大渲染与接地融合终极精修

1. **建筑与地面电影级自然融合（玩家重点反馈！`atmosphere-fx.ts` + `building-lifecycle-fx.ts` + `world-renderer.ts`）**：
   - **升级建筑融地围裙（`atmosphere-fx.ts` `decal` 着色器）**：
     - 扩大围裙范围至建筑占地外扩 **`+1.35` 格**（此前仅 `+0.55` 格几乎被底座挡光！），并将粗糙像素块 `floor(vGround*10)` 替换为**平滑双频有机 FBM 噪声**，形成柔和不规则羽化的踩踏土道/石砾外缘（彻底打破 90° 硬直方框边界！）；
     - **贴地接触阴影（Contact AO）**：紧贴建筑占地边缘绘制柔和深色环境光遮蔽暗带（`smoothstep` 从墙根向内外自然衰减），让每栋建筑稳稳“长”在地面里、告别飘浮贴纸感！
     - **生物群系自适应调色**：读取地图地表类型或 `scene-palette`（温带草地→暖褐踩实土+浅碎石、沙漠绿洲→风积暖沙痕、雪原高地→柔蓝积雪压痕+裸岩边），绝不在雪地/沙漠铺出一块突兀黑褐方块！
   - **底座生硬边软化 + 坡地挡土台基接地融合（`building-lifecycle-fx.ts` + `world-renderer.ts`）**：
     - 对所有非农田、非城墙建筑的贴地薄底板（材质在 `onBeforeCompile` 中对世界坐标贴近地表 `y - terrainY < 0.09` 的最外缘做柔和的**地表色/接触 AO 垂直渐变**，或为建筑底座边缘生成贴地柔和微坡土石过渡边），让 Wave 1–6 **全部建筑**底边自然融入地形，零直角硬切缝！
     - 保留草丛在建筑内部自动清除，同时让建筑最外缘 `+0.25~+0.6` 格的 3D 草叶自然压低伏贴，过渡更逼真！
2. **1024px 高清地表 PBR 材质与微浮雕升级（`terrain-builder.ts`）**：
   - 将所有地表纹理各向异性过滤 `anisotropy` 提升至 GPU 支持的 `Math.min(16, maxAnisotropy)`，确保斜视角远景草地/道路/雪原/砂岩锐利不糊；
   - 在地表着色器中增强基于多生物群系贴图微对比度的**程序化法线微浮雕**与斜坡石岩暴露质感（让高地悬崖 `cliff_rock`、土路 `dirt_path` 与雪原 `snow` 在定向日光下产生更立体的起伏光影），同时保持水岸湿润变暗过渡柔和自然。
3. **水面光学与河岸质感升级（`river-water.ts` + `river-reflections.ts`）**：
   - 增强清澈浅滩水体与深水的色阶层次，加入克制优雅的动态阳光波光闪烁（Specular Sun Glint）与细微流动波纹法线，让《双河渡口》与《丝路绿洲》绿洲湖波光粼粼、倒影灵动且零闪烁噪点。
4. **全量 PBR 资产统一光影与金属/自发光平衡（`battle-lighting.ts` + `post-fx.ts` + `world-renderer.ts`）**：
   - 针对已 100% 覆盖的 PBR 法线/粗糙度/金属度模型，精细平衡太阳主光强度、冷暖天空半球光（HemisphereLight）、PMREM 环境贴图 `envMapIntensity`（金属盔甲/青铜加农炮/琉璃屋瓦呈现清晰不死黑的柔和金属高光）、`ACESFilmicToneMapping` 曝光与 Selective Bloom 阈值（让圣火祭坛、铁匠炉火、修道院彩窗、东方红灯笼、圣物箱散发出温润克制的暖金光晕，绝不过曝发白！）；
   - 优化阴影贴图 `bias` / `normalBias` 与阴影覆盖范围，消除高耸尖塔/城墙与新 6 大文明主城屋檐的自阴影条纹（shadow acne）。
5. **性能与架构红线**：
   - **严禁**让 `world-renderer.ts` 超过 **`780` 行**（保持全仓大文件告警 `0`！）；
   - 保持 `qa:visual` **8/8 PASS · 0 报错 · 0px 溢出 · 平均 FPS ≥ 150**！

## 2. Non-Goals（严格禁止过度工程）

- 不改任何 UI、逻辑或资产文件；不引入沉重全屏 SSAO/SSR 拖垮帧率。
- 达标即交付，跑通以下验证命令即可汇报前后视觉与 FPS 指标！

## 3. 最小验收命令（跑通即交付）

```bash
pnpm verify:fast
pnpm squad:status
pnpm qa:visual --extra-scenarios siege_battle,eco_stress,slope_march
```
