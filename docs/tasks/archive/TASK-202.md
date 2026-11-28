# TASK-202 — M22 路线 A（5 线）：战场史诗烟火氛围与桥梁/城镇融地视觉精修（零 Draw Call 爆炸）

## 背景与美学目标

目前《代号：帝国》的 218 件单体 3D PBR 资产已相当精良，但实机鸟瞰截图仍有一层“模型很精、环境偏素”的最后一公里差距。本工单专注提升**真实战场沉浸感、桥梁落地质感与建筑战火层次**，同时严守 **零新增 Draw Call 爆炸、零帧率回退、零超过 800 行大文件** 三条红线！

## 核心视觉升级项（充分释放美术与着色器表现力）

1. **桥梁与河岸实景融地精修（`map-scenery.ts` / `scenery-grounding.ts` / `river-reflections.ts`）**：
   - **保留已热修的木桥 `underlay` 防穿模修复**：切勿回退 `map-scenery.ts` 中对木桥 `underlay` 按双边弦高取 `min(chordY, localY) - 0.026` 及缩宽缩端处理（此前全宽底板会顶穿木桥板显示大片深棕死板）；如发现石桥/东亚桥或其他坡岸桥仍有底板穿模/边缘毛刺，一并彻底消除。
   - 为 `MapDocument.bridges` 的两端桥头增加与桥型匹配的**石砌/木枕桥台踏步与夯土碎石引道贴合**（顺着河岸坡度自然过渡，消除桥端硬切草地或悬边感）；
   - 在桥墩入水处叠加柔和的**动态水纹泡沫/迎水波痕**（统一合批实例化或轻量 shader，绝不为每根桥墩新建独立材质/Draw Call），让桥梁真正“长”在奔流的河水中。
2. **城墙边缘与拐角高耸角墩（AoE 经典堡墩视觉 · 实机用户明确点名！）**：
   - 在 `building-lifecycle-fx.ts` 体系下新增独立模块化组件 `wall-bastions.ts`（采用**单批 `InstancedMesh` 合批**，全图仅 1–2 个 Draw Call！）：
   - 自动扫描己方/各方已建成的 `stone_wall`（及 `wood_wall`）四邻接拓扑：凡属于**城墙端点（≤1 邻）、L 型拐角（两垂直邻）、T 型/十字交汇（≥3 邻）**的城墙格，自动在其上叠加一座**高出直线墙体约 0.28–0.38m 的精雕石砌垛口角墩（木墙则配高出一截的削尖圆木堡柱）**；
   - **材质红线**：角墩必须复用真实石材/木作 PBR 贴图（如 `assets.getTexture('cliff_rock')` / 匹配 `stone_wall` 灰青石色调与法线质感），带阶梯基座、檐口与四面女墙垛口，**严禁使用无贴图纯色米白/棕色方块**；当城墙延伸导致旧端点变为直墙中段时，角墩自动平滑撤下并迁移到新端点/拐角！
3. **城镇地面生活痕迹与柔和融地（`scenery-grounding.ts` / `building-lifecycle-fx.ts`）**：
   - 在城镇中心、市场、兵营、城堡等主要建筑四周，以极低开销的复用实例化贴花/微石板/夯土边缘强化聚落生活气息，告别“建筑孤零零插在绿草坪上”的塑料贴图感；
   - 兼顾自然色调（暖砂岩/橄榄苔/湿土色域），避免生硬几何方块。
3. **史诗激战烟火与箭雨层次（`vfx-system.ts` / `building-lifecycle-fx.ts` / `atmosphere-fx.ts`）**：
   - **远程交火可读性**：提升密集箭雨/弩矢的亮金流光尾迹与火铳/加农炮口瞬时硝烟火光层次（复用现有 InstancedMesh/粒子池上限，严禁无界增长）；
   - **建筑战损与焚城氛围**：强化中度/重度受损建筑的飘摇余烬火星、深浅层次黑烟与焦黑地面灼痕，让攻城决战一眼极具史诗史诗大片张力；
   - **顺手拆薄两个临界大文件**：当前 `vfx-system.ts`（792 行）与 `building-lifecycle-fx.ts`（771 行）已贴近 800 行红线——本次新增功能**必须拆出独立职责清晰的新子模块**（例如 `bridge-atmosphere.ts`、`battle-smoke-fx.ts` 等），确保 `vfx-system.ts` 与 `building-lifecycle-fx.ts` 完工后均严格控制在 **≤ 720 行**！
4. **严格接口与性能红线**：
   - **严禁改动**上述文件暴露给 `world-renderer.ts` 的既有类构造函数与公共方法签名（4 线正并行修改 `world-renderer.ts`）；
   - 所有新增粒子、水花、桥头引道、焦痕与贴花均必须采用 `InstancedMesh` / 固定容量池化 + 响应画质档位缩放，**严禁在渲染循环中 `new THREE.Vector3/Matrix4/Color` 或导致 Draw Call 暴涨**。
5. **新增专项单测**：
   - 新增 `packages/client/tests/m22-battlefield-atmosphere.test.ts`：覆盖桥头引道/桥墩水纹生成（含空桥/多桥/不同桥型）、建筑战火/烟尘池化上限边界与资源正确 `dispose` 释放。

## 严格文件写入边界（零重叠）

**仅允许修改 / 新增以下文件**：
- `packages/client/src/render/map-scenery.ts`
- `packages/client/src/render/scenery-grounding.ts`
- `packages/client/src/render/river-reflections.ts`
- `packages/client/src/render/vfx-system.ts`（及新拆出的同目录子模块）
- `packages/client/src/render/building-lifecycle-fx.ts`（及新拆出的同目录子模块）
- `packages/client/src/render/atmosphere-fx.ts`
- `packages/client/tests/m22-battlefield-atmosphere.test.ts`

**严禁修改**：`packages/client/src/render/{world-renderer,entity-frame,perf-governor,render-budget}.ts`、`packages/client/src/assets/**`、`packages/client/src/app/**`、`packages/sim/**`、`packages/data/**`、`tools/**`。

## 验收命令

1. `pnpm verify:fast`
2. `pnpm vitest run packages/client/tests/m22-battlefield-atmosphere.test.ts packages/client/tests/bridge-deck.test.ts packages/client/tests/scenery-grounding.test.ts packages/client/tests/m21-building-cache.test.ts`
3. `pnpm squad:status`（确认 `vfx-system.ts` 与 `building-lifecycle-fx.ts` 均 ≤ 720 行）
4. `pnpm qa:visual --extra-scenarios siege_battle,slope_march`（0 报错，0 WebGL 警告，Draw Call 与 FPS 无明显回退）

完成后请简洁回报：视觉与氛围升级项、新增 Draw Call 增量（或持平）、拆薄后的文件行数及 `qa:visual` 实测结果。
