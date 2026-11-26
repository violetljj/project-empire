# TASK-022: 活体世界 3D 演出升级与 `world-renderer.ts` 瘦身（M3.8）

- **负责线程**：Codex 4（Three.js 技术美术 & 前端 HUD）
- **前置契约**：
  - `@empire/contracts` 已新增：`VillagerRole` 与 `EntityRenderState.{villagerRole, resourceInitial, resourceFelled, interactTargetId}`。
  - Codex 2 同步制作的 6 个轻量道具 ID：`prop_tree_stump`, `prop_scaffold_frame`, `prop_carry_wood`, `prop_carry_gold`, `prop_carry_stone`, `prop_carry_food`。请统一通过 `this.assets.createPropVisual(id)` 加载，若当前尚未生成则优雅降级为极简低模程序几何（3–6 行代码即可），这样可完全并行开发并无缝自动切换至 Blender 精品道具！
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/client/src/render/world-renderer.ts`, `packages/client/src/render/vfx-system.ts`, `packages/client/src/app/entity-presentation.ts`（以及 `hud-controller.ts` 仅用于展示村民职业名）
  - 允许新增：`packages/client/src/render/resource-visuals.ts`, `packages/client/src/render/building-lifecycle-fx.ts`, `packages/client/src/render/villager-role-visuals.ts`, `packages/client/src/render/entity-death-fx.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/**`, `packages/assets-gen/**`, `packages/client/public/assets/**`

---

## 1. 核心目标

把整个 RTS 战场从“静态棋盘”进化为**一眼有生命的活体微缩帝国世界**，同时借机把目前全仓唯一超 800 行的 `world-renderer.ts`（946 行）拆出 4 个职责单一的小模块，压到 **`< 700` 行**，实现全仓库大文件告警清零！

## 2. 必须落地的活体表现细节（模块化拆分，每新文件 `≤ 320` 行）

### 模块 A：`packages/client/src/render/resource-visuals.ts`（自然资源渐进变化与动态反馈）
1. **树木（`pine_tree` / `oak_tree` / `palm_tree`）**：
   - 未砍伐时带极轻微的自然微风摇曳（按 `id` 错开相位）。
   - 被砍伐瞬间或 `resourceFelled === true`（或 `resourceRemaining < resourceInitial`）：
     - 触发 **0.65 秒倾倒动画**（平滑倒向约 `82°` 横卧地面 + 落地瞬间爆一小撮绿叶与木屑粒子）；
     - 原地浮现树桩（优先 `assets.createPropVisual('prop_tree_stump')`，降级用暖棕圆台）；
     - 随着剩余木材比例 `ratio = resourceRemaining / resourceInitial` 下降，倒下的树干沿长度/体积渐进缩减，直至耗尽消失（树桩可淡出约 4 秒后清理，避免地图堆满垃圾）。
2. **矿脉（`gold_mine` / `stone_mine`）**：
   - 随 `ratio` 阶梯/平滑塌缩与下沉（满矿 `1.0` → 75% → 50% → 25%），高度压低且微收体积，视觉一眼分辨“富矿/快挖空”，配合敲击火星/碎石屑！
3. **浆果丛（`berry_bush`）与农田（`farm`）**：
   - 浆果丛随 `ratio` 收缩并让色调从鲜艳微褪至枯淡；
   - 农田随 `ratio` 从丰茂金黄逐渐变稀疏压低，耗竭前一目了然。
4. **动物（`sheep` / `deer`）**：
   - 活体漫步时：依据位移动画播放 `walk` / `idle` 并平滑转向；
   - 一旦 `resourceFelled === true`（或 `resourceRemaining < resourceInitial`）：停止 `walk` 动画，平滑侧卧倒地（`rotation.z ≈ Math.PI * 0.46`，微沉贴地），并随剩余食物比例轻微缩减。
5. **受击微震**：当村民挥动工作循环触发 `workFxTimer` 时，若有 `interactTargetId`，给目标资源节点施加 `0.14s` 轻快微震（砍树抖枝/挖矿震石）。

### 模块 B：`packages/client/src/render/villager-role-visuals.ts`（村民职业外观与携物）
- 仅挂在 `defId === 'villager'` 的节点上，复用共享轻量几何/道具，严禁每帧新建材质/几何体：
  1. **职业识别配件**（根据 `entity.villagerRole` 自动切换显隐）：
     - `lumberjack`（伐木工）：暖棕皮围裙/小斧头挂件
     - `gold_miner` / `stone_miner`（矿工）：深灰/铜色矿帽饰 + 十字镐轮廓件
     - `farmer`（农夫）：亮麦草斗笠宽檐帽（极高辨识度！）
     - `forager`（采集者）：编织挎篮挂件
     - `hunter` / `shepherd`（猎人/牧羊人）：斜背箭囊/牧杖标识
     - `builder`（建筑工匠）：工匠头巾/木锤饰件
  2. **回城背负物**（当 `carryAmount > 0 && carryType` 时显示，卸货归零隐藏）：
     - 优先使用 `assets.createPropVisual('prop_carry_' + carryType)` 挂于村民背/肩侧；若未就绪则优雅降级为小型木捆/金袋/石块/粮筐低模。
  3. **HUD 中文职业名**（`packages/client/src/app/entity-presentation.ts`）：
     - 选中或悬停村民时，`roleName()` 根据 `entity.villagerRole` 显示 `伐木工` / `金矿工` / `采石工` / `农夫` / `猎人` / `牧羊人` / `采集者` / `建筑工匠`（空闲显示 `平民工匠`）。

### 模块 C：`packages/client/src/render/building-lifecycle-fx.ts`（真脚手架建造 + 4 阶战损燃烧 + 城镇烟火）
1. **告别橡皮泥拉伸——真实建造演化**：
   - `constructionProgress < 1` 时，不再对建筑主模型做丑陋的 `scale.y = 0.25..1` 压扁拉伸！
   - 改为**真实垂直裁剪/由地基升起**（对建筑子网格材质或位置做地基底板 + 随 `progress` 从地面升出 + 围绕建筑四边放置 `prop_scaffold_frame` 脚手架并随 `footprintTiles` 缩放，建造完成瞬间撤去脚手架并爆发金色完工光尘）。
   - 注意：确保使用克隆/独立受控材质，绝不污染 `AssetManager` 的共享原型材质！
2. **4 阶建筑战损视觉**：
   - `100%–75%`：完好；
   - `75%–50%`：轻微焦暗染色 + 偶发白灰烟缕；
   - `50%–25%`：明显焦黑战损感 + 持续浓黑烟 + 跳跃明火粒子；
   - `< 25%`：剧烈燃烧火光 + 急促浓烟 + 建筑微微倾斜 `2–3°` 摇摇欲坠；
   - 建筑被摧毁时：触发 **1.2 秒下沉坍塌 + 大团烟尘木石飞溅** 退场动画，而不是瞬间凭空消失！
3. **城镇烟火气息（轻量极低开销）**：
   - 完工且健康的 `town_center`、`house`、`blacksmith` 在可见迷雾内偶尔飘出一缕舒缓淡白炊烟/炉烟（极低频率，不抢视觉也不拖帧率）。

### 模块 D：`packages/client/src/render/entity-death-fx.ts`（受击白闪 + 完整死亡倒地退场）
1. **受击瞬间白闪**：检测到存活单位/建筑 `hp` 下降时，触发 `0.10s` 暖白受击闪光（克隆或通过轻量化 emissive 闪烁，注意安全还原且不影响同阵营其他共享 `MAT_TEAM_COLOR` 实例！可采用轻量受击覆盖/仅对独立材质生效，或者单位克隆 teamMat 轻量缓存）。
2. **单位阵亡不秒删**：当单位从快照消失且触发 `entity_died` 事件时，将其视觉节点移交 `EntityDeathFx` 播放完 `death` 动画（约 `1.2s`，若无 `death` 轨则平滑倒地）+ `0.8s` 缓缓沉地淡出后释放，彻底告别“血归零瞬间蒸发”。

### 结构治理硬指标
- 完成上述功能后，`packages/client/src/render/world-renderer.ts` 必须精简至 **`< 700` 行**（消除 `pnpm squad:status` 最后一个大文件告警！）。

## 3. Non-Goals（严格禁止过度工程）

- **严禁**新建复杂 GPU 粒子引擎或重写 `TerrainRig`/`BattleLighting`/`SceneryFog`。
- **严禁**改动任何 `packages/sim/**` 或 `packages/assets-gen/**` 代码。
- 保持高帧率（`qa:visual` 平均 FPS 不低于 `120 FPS`，报错 `0`，溢出 `0px`）。
- 仅跑下面最小验收命令，不写多余的模拟基准测试。

## 4. 最小验收命令（跑通即交付）

```bash
pnpm verify:fast
pnpm squad:status
pnpm qa:visual --extra-scenarios eco_stress,siege_battle
```
