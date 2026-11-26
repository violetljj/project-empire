# TASK-009：前端 HUD 美术级重设计 + Three.js 场景光影/迷雾/视觉质感全面升级

- **指派方向**：Codex 4（UI/UX 美术总监 & Three.js 技术美术 — 线程 `01a21836-d8e4-7862-89d9-058b36187cf1`）
- **文件写权限边界（严格执行，零冲突）**：
  - **仅允许修改**：`packages/client/index.html`、`packages/client/src/**`（可按需新增辅助模块，如 `packages/client/src/render/**`、`packages/client/src/ui/**`）。
  - **严禁修改**：`packages/sim/**`、`packages/contracts/**`、`packages/data/**`、`packages/assets-gen/**`、`packages/client/public/assets/**`、`tools/**`（另 3 条 Codex 线程正在同步开发仿真核心、3D 资产与 AI）。

---

## 0. 当前画面诊断（用户反馈：“UI 和视觉效果还是怪怪的”）

在开始动手前，请务必先查看这两张项目内现有的高精度 3D 资产审片图作为**审美北极星**：
- `packages/assets-gen/previews/civilizations.png`
- `packages/assets-gen/previews/western_landmarks.png`
- `packages/assets-gen/previews/ecology.png`

你会立刻发现：我们的 3D 模型本身已经是**温润、精致、高辨识度的复古手绘战略画风（深墨青绿 + 古金细线 + 暖日光建筑）**，但当前客户端渲染与前端 UI 严重拖了后腿，存在以下 **6 大核心违和点**，必须彻底根治：

### A. 3D 场景视觉违和点（`packages/client/src/render/**`）
1. **地图边缘穿帮（严重）**：
   - `terrain-builder.ts` 里 `waterMesh` 是整图尺寸平面，在 `y = 0.36` 处直接从地图西南边界露出来一条生硬的青绿色薄塑料边，浮在死黑背景里，极其廉价。
   - **要求**：为地图地形四周构建厚重的**地台侧壁/岩土裙边（Terrain Skirt / Diorama Edge）**，并把水体严格限制在合法水洼/河道区域内（或仅生成有水瓦片/周边裁剪后的水面网格），彻底杜绝地图外漏水板穿帮；背景采用和谐的深色暗角/环境渐层而非生硬死黑。
2. **未探索战争迷雾穿透穿帮（严重）**：
   - `world-renderer.ts` 中 `scatterSceneProps` 摆放的 `prop_flowers_grass` / `prop_rock_cluster` / `prop_bridge_wood` **完全没有接入战争迷雾可见性**；而 `fogOverlayMesh` 只是贴地 `+0.04` 的平面，导致未探索纯黑区域里凭空浮出一堆孤零零的亮黄色小花簇和石块！
   - **要求**：
     - 所有静态场景装饰（花草、石块、木桥）必须按所在瓦片的 `fogGrid` 状态动态显隐/压暗（`FogState.UNEXPLORED (0)` 时隐藏，`EXPLORED (1)` 时压暗灰度，`VISIBLE (2)` 时全彩显示）。
     - 升级战争迷雾渲染层次与观感：不要只是一张死板灰黑塑料贴片，让迷雾边缘柔顺自然，探索过但无视野的区域呈现高级的**暗冷羊皮纸/黄昏薄雾感**，未探索区域呈现深邃柔滑的墨影/暗云质感（同时注意不让树冠/高建筑在迷雾边穿帮）。
3. **光照灰暗生硬、浪费 3D 模型质感**：
   - 当前 Three.js 光照偏冷偏暗，建筑背光面发黑发死，地表草地/泥土混合显脏显泥泞，与 `previews/civilizations.png` 里明快通透、阴影柔和、暖阳照拂的精品画风割裂。
   - **要求**：
     - 重新调校三点布光（暖色晨午日光主光 + 柔和天空冷色半球补光 + 微妙的背向暖色反光补光，合理调节 `toneMappingExposure`、阴影柔和度 `PCFSoftShadowMap` 与 `shadow.bias`/`normalBias`，彻底消除背光死黑与锯齿暗斑）。
     - 优化 `terrain-builder.ts` 地表 shader 的混合比例、多尺度 UV 破除重复平铺感（Dual-scale / macro noise tinting），让草地、花甸、土路、岩崖、浅滩、雪地过渡自然且明度与 3D 建筑完美融合。
     - 优化水体着色器（微弱波纹高光 + 岸边浅滩柔边透明渐变，不再是一块纯色平板）。
     - 优化单位脚下选择圈（柔和双环/渐变微光）、悬停高亮圈、悬停名牌和世界空间血条的精致度与可读性。

### B. 前端 HUD 与弹窗视觉违和点（`packages/client/index.html`, `styles.css`, `main.ts`, `ui/**`）
当前 UI 最大的问题是：**看着像“黑金配色的网页后台管理系统（Web Dashboard）”，而不是真正的精品历史 RTS 游戏！**
1. **底部满屏三连大黑箱 & 严重空洞**：
   - 目前底部强行铺满三个 `204px` 高的直角黑盒子，占掉屏幕底部近 1/4 面积，但选中单个单位时里面 60% 都是空的！
   - **要求**：彻底重新思考 RTS HUD 信息架构与视觉比例（可参考 *Age of Empires IV* / *Manor Lords* / *Company of Heroes 3* 及 `previews/civilizations.png` 的深墨青绿 × 哑光古金美学）：
     - 采用**轻量化、低视觉遮挡、贴角悬浮或经典紧凑三段式布局**，把 3D 战场呼吸感还给玩家！
     - 绝不允许出现大片空白黑洞，也不允许出现白色系统原生滚动条。
2. **顶部条过宽（1024px 会溢出）且“胶囊堆砌感”太重**：
   - 目前顶部栏一排十几个圆角小框框，像浏览器工具栏；在 `1024px` 宽度下右侧直接被裁切。
   - **要求**：重新设计极度利落、充满历史战略韵味的顶部/左上资源与帝国状态呈现，**在 `1024×768`、`1280×800`、`1920×1080` 下均 100% 不换行、不溢出、不裁切**。
3. **文案与细节粗糙**：
   - 村民被标成“我方精锐”（荒谬！应按单位类型准确标识，如“平民工匠”、“步兵单位”、“骑兵单位”、“城防建筑”、“自然资源”等）。
   - 小地图上挂着开发调试用的 `SYNC 0x...`（普通玩家不需要在主界面盯着哈希，可隐藏到小地图角落悬停 tooltip 中），小地图比例应更方正协调并有高质感地图框与视角梯形框。
   - 战术指令区应做成真正像 AoE2:DE / AoE4 那样**直观紧凑、图标为主、一眼可读的方格/半方格指令盘**（图标放大清晰、热键角标优雅、造价精炼，经济/军事建造页签顺手切换）。
4. **遭遇战大厅（`skirmish-lobby.ts`）与 8 文明科技树（`tech-tree-modal.ts`）**：
   - 保持 8 文明差异化展示、敌方/难度/地图/种子选择与矩阵科技树全部功能完整，视觉风格与新 HUD 100% 统一成一套真正有“游戏仪式感”的精品战略界面。

### C. 单位移动僵硬、滑步与高低差地形严重穿模 BUG（用户最新明确反馈，必修！）
我们刚逐行排查了 `terrain-builder.ts`、`camera-rig.ts` 与 `world-renderer.ts`，定位到了 **5 个精确根因**，请务必在本次重构中彻底根治：

1. **【严重 BUG】`terrain-builder.ts` 的 `getHeightAtWorld(wx, wz)` 使用离散 `Math.floor` 导致斜坡埋地/垂直瞬移浮空**：
   - `landscape.ts` 生成 `0..5` 级高程（最高 `3.75m`），网格顶点按四周 4 格平均构成平滑斜坡三角形 `(a, c, b)` 和 `(b, c, d)`；但 `getHeightAtWorld` 却直接取 `map.elevation[Math.floor(wz) * w + Math.floor(wx)] * 0.75`！
   - 导致单位上坡前半格直接**半身埋进地底**，跨过整数格线的瞬间**垂直瞬移 `+0.75m` 浮到半空**！
   - **必须修复**：直接对渲染网格 `positions` 顶点的对应三角形做**精确重心插值（Barycentric Interpolation）**算出连续表面高度 `getHeightAtWorld(wx, wz)`，并新增 `getNormalAtWorld(wx, wz): THREE.Vector3` 返回精确地表法线！
2. **【严重 BUG】`camera-rig.ts` 的 `screenToWorld` 只与固定平面 `y = 0.75` 求交，高低地点击严重偏移**：
   - 在高地（`y = 2.25~3.75m`）或低谷（`y = 0.0m`）右键下令或放置建筑时，视差导致点击点偏移 `1~3` 格，单位根本不走到鼠标点的地方！
   - **必须修复**：给 `IsometricCameraRig` 传入/绑定真实 `terrainMesh`，在 `screenToWorld` 中优先执行 `raycaster.intersectObject(terrainMesh, false)` 获取精确三维落点（仅当射线落在地图外时回退到平面求交）。
3. **转向瞬移抽搐（零角度插值）**：
   - 当前 `world-renderer.ts` 直接硬赋值 `node.model.rotation.y = Math.PI / 2 - rad`，ORCA 避障微调方向时单位瞬间旋转抽搐，显得极度僵硬机械。
   - **必须修复**：在 `EntityVisualNode` 中维护 `currentYaw` / `targetYaw`，每帧做**最短弧角度指数阻尼插值**（`turnRate ≈ 12~14 rad/s`），彻底丝滑自然！
4. **“溜冰滑步”与暂停踏步 + 帧间贴地**：
   - 当前 `walk` 动画固定 `timeScale = 1.0`（在 `2×`/`4×` 倍速或减速时步频与移速完全脱节；在 `0×` 暂停时单位居然还在原地踏步！）；且 `renderFrame` 插值 `prevPos -> targetPos` 时用旧的离散 Y 线性插值，而不是每帧贴地重采样。
   - **必须修复**：
     - 每帧插值 `(x, z)`（适配实际快照间隔与倍速）后，**实时用连续 `terrain.getHeightAtWorld(x, z)` 贴地更新 `root.position.y`**；
     - 根据单位实际水平移动速率动态缩放 `walk` 动作的 `timeScale`（例如 `clamp(actualSpeed / nominalStride, 0.45, 2.8)`，注意步兵与骑兵各自合理步幅，避免慢悠悠滑步）；当游戏暂停（`speed === 0`）时冻结 `mixer.update(0)`；
     - 给 `walk ↔ idle` 切换加约 `120ms` 滞回防抖，防止拥挤微移时动画抽搐闪烁。
5. **与地图的视觉接地感与斜坡协调**：
   - 所有单位/资源脚下的选择圈、悬停圈与新建的**柔和贴地接触阴影圆斑（Contact Shadow）**必须按 `terrain.getNormalAtWorld(x, z)` 旋转贴合坡面（法线方向微抬 `0.03~0.04m` 防 Z-fighting），彻底消除“半个圆环插进山坡、半个悬空”的穿帮！
   - 骑兵与攻城器械在上下坡时沿移动方向叠加柔和的坡面俯仰倾角（平滑阻尼），步兵双脚贴地保持自然直立；单位行进时周期性在脚下产生极轻柔的**草尘微粒（陆地）或浅水涟漪/水花（`shallow_water`）**，强化与地图的物理交互感！

---

## 1. 必须完整保留的功能与交互契约（不可破坏）
重构过程中，请完整保留以下所有游戏交互逻辑与 `sim.worker.ts` 通信协议：
- 左键点选、框选、Shift 加选、双击同类全选、Alt 框选村民、中键拖拽平移、滚轮缩放、边缘滚屏；
- 右键智能交互（移动、采集资源、协助未完工建筑建造、回城交资源、攻击敌人、设置建筑集结点）；
- 建造放置绿色/红色地形预览虚影、Shift 连续建造、攻击移动模式（`A`）、停止（`S`）、阵型切换（方阵/散阵/分翼阵）；
- 编队栏（`Ctrl+1~9` 编队、`1~9` 选中、双击居中）；
- 热键：`H` 回城、`.` 定位闲民、`T` 科技树、`B` 村民建造页切换、`Q/W/E/R/F/G/Z/X/C` 指令热键、`Space` 居中选中、`Esc` 取消/关闭弹窗；
- 顶部或菜单功能：静音开关、暂停/`1×`/`2×`/`4×` 倍速、开局大厅、科技树、悬浮指令详情 Tooltip、资源入库漂浮数字 `+10 木材`、建造/采集音效与粒子反馈。

---

## 2. 验收标准（必须编译通过 + 实机视觉自检）
1. **构建与类型检查通过**：
   ```powershell
   pnpm --filter @empire/client exec vite build
   pnpm typecheck
   ```
   （注意：若有极短暂并行编译提示来自 `packages/sim`，稍候确认 `packages/client` 自身 0 TS 报错。）
2. **实机渲染与多分辨率自检**：
   - 本地开发服务器已在 `http://127.0.0.1:5173/` 运行（或在测试时临时检查），请务必在真实浏览器/无头浏览器中打开页面检查：
     - **0 个客户端 Console 报错 / WebGL Shader 编译错误 / 404**；
     - 在 **`1280×800`** 和 **`1024×768`** 两个分辨率下验证：顶部栏零溢出、底部 HUD 紧凑无空洞无丑陋滚动条、开局大厅和科技树弹窗美观完整；
     - 在 3D 画面中验证：地图边缘无青色水板穿帮、未探索黑色战争迷雾里无野花草簇露头、光影温暖通透与 3D 建筑质感高度融洽！
3. 如果需要，可将审片截图保存于临时检查目录（勿污染 `packages/client/public/assets/`）并在回复中总结视觉升级要点与实测结果。
