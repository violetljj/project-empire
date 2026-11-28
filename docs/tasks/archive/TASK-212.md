# TASK-212 — M24（5 线）：11 座非西欧文明建筑（2D 三视图先行 → Blender 5.3 高精建模）· 火药进化套件 · 巨石迷雾与 WebGL 生命周期修复

## 背景与目标

基于 M24 全仓只读深度审计（`#33`、`#35`）及本仓库长期美术偏好（**制作级 2D 正交三视图概念设计稿先行 → Blender 5.3.0 高精 PBR 建模 → 审片卡双图对照自检**）：
1. **非西欧文明 3D 架构覆盖严重不足**：当前全库共 **218** 个 `.glb` 模型，其中 `ironforge_guild`（铁砧行会）仅有 **3** 个专属模型，甚至连 `town_center` 与 `house` 均回落共用西欧外观，且 `iron_rail_depot`、`steam_foundry`、`organ_gun` 在 `asset-catalogue.ts` 中 `archStyle` 错标为 `west_europe` / `generic`；同时 `byzantine_med`（拜占庭）与 `meso_sun`（太阳神帝国）缺少封建时代专属军事生产建筑（`barracks`、`archery_range`、`stable`）。
2. **火药兵种进化装备错配**：`packages/client/src/render/evolution-kits.ts:10-22` 缺少独立 `gunpowder` 分支，导致火铳手（`hand_cannoneer`、`hand_cannoneer_guard`）升阶后背上错挂木弓和箭囊，火铳龙骑（`carbine_dragoon`）错插骑兵长矛旗帜。
3. **战场视觉与 WebGL 资源生命周期缺陷**：
   - `packages/client/src/render/projectile-visuals.ts:81-83` 遗漏 `this.boulder`，导致投石巨石穿越战争迷雾边缘时缺少视锥裁剪遮罩；
   - `packages/client/src/render/building-lifecycle-fx.ts:189-206, 389-395` 的 `groundHalo()` 为平坦水平圆环，在斜坡地形上的城镇中心警钟与城门处发生一侧浮空、一侧穿模；
   - `packages/client/src/render/render-budget.ts:214-299` 的 `DeferredVisuals` 缺少 `dispose()`/`clear()`，且 `packages/client/src/render/world-renderer.ts:320-351, 690-706` 中正在播放死亡退场动画的节点在 `323` 行提前从 `entityNodes` 移除并交由 `deaths` 管理，若对局中途销毁渲染器，残留的 `DeferredVisuals` `linking`/`waiting`/`offscreen`/`snapshot` 引用存在资源泄露风险。

---

## 第一部分：11 座非西欧文明 3D 建筑建模与资产目录修标（218 → 229 GLB）

### 强制全自主闭环流程（严格遵守 `docs/ASSET_PIPELINE.md` 第 4 节）
所有 11 座新增建筑**必须**严格执行以下四步闭环，严禁跳过 2D 三视图或审片卡自检：
1. **Step 1 · 2D 制作级正交三视图设计稿先行（内置文生图）**：
   - 存放于 `packages/assets-gen/concepts/m24_cultural_arch/<asset_id>_concept.png`（或同目录规范命名）；
   - 要求：**纯色干净背景、无透视畸变、无厚涂插画笔触**的正交参考图（正立面 + 侧立面 + 等轴 3/4 鸟瞰），体现各文明结构语法与材质比例。
2. **Step 2 · Blender 5.3.0 高精 PBR 建模与导出**：
   - 遵循 `AGENTS.md` 第 3 节与 `docs/ASSET_PIPELINE.md`：
     - 复用 `packages/assets-gen/textures/materials/` 22 种实拍级 PBR 纹理与 `pbr_craft.py`；
     - Blender 5.3.0 Principled BSDF 规范端口、禁止 `use_auto_smooth`、Apply Transform 后 **底面几何中心严格位于 `(0, 0, 0)`**、`1.0m = 1.0 logical tile`、`export_yup=True`；
     - 阵营旗帜/屋顶饰带/门徽统一绑定独立材质槽 **`MAT_TEAM_COLOR`**；
     - 启用 **1024px WebP 贴图压缩 + Draco 网格压缩（`KHR_draco_mesh_compression`）**，并同步输出 HUD 头像 PNG；
     - 单文件 Blender 生成脚本控制 **`≤ 450` 行**（按文明/功能拆分子模块，参考 `gen_m20_cultural_military.py` + `m20_cultural_mil_*.py` 架构）。
3. **Step 3 · 审片卡双图对照自检**：
   - 使用 `pnpm assets:build --only <id1,id2,...> --skip-previews` 增量构建并安全合并 `manifest.json`；
   - 使用 `pnpm assets:inspect --id <id>` 输出三视图 + 轮廓 + 蓝红阵营色审片卡，肉眼双图对照 2D 设计稿迭代至剪影、占地边界与阵营色达标。
4. **Step 4 · 全库合同门禁**：
   - 运行 `pnpm assets:validate`，必须达成 **`229/229 GLB PASS`（100% WebP + 100% Draco）**。

### 11 座新增建筑明细与 `asset-catalogue.ts` 修标
1. **`ironforge_guild`（铁砧行会 — 新增 6 座）**：
   - `town_center_ironforge_guild_dark`（`logicalKey: 'town_center'`, `4×4`, `dark`, `building_landmark`）：厚重粗石砌基座、黑铁铆接木梁、蒸汽烟囱与冶炼炉院落；
   - `town_center_ironforge_guild_castle`（`logicalKey: 'town_center'`, `4×4`, `castle`, `building_landmark`）：多连拱高炉议事厅、黄铜齿轮钟楼、高耸锻铁烟囱与工业行会庭院；
   - `house_ironforge_guild_dark`（`logicalKey: 'house'`, `2×2`, `dark`, `building_standard`）：石基半木工匠石屋、铜皮烟囱与工具棚廊；
   - `barracks_ironforge_guild_feudal`（`logicalKey: 'barracks'`, `3×3`, `feudal`, `building_standard`）：铁匠营房与武器试炼坪；
   - `archery_range_ironforge_guild_feudal`（`logicalKey: 'archery_range'`, `3×3`, `feudal`, `building_standard`）：弩炮/火绳枪校准靶廊与盾靶墙；
   - `stable_ironforge_guild_feudal`（`logicalKey: 'stable'`, `3×3`, `feudal`, `building_standard`）：铸铁蹄铁工棚与披甲战马厩舍。
2. **`byzantine_med`（拜占庭帝国 — 新增 3 座封建军事建筑）**：
   - `barracks_byzantine_med_feudal`（`logicalKey: 'barracks'`, `3×3`, `feudal`, `building_standard`）：红砖石带交替墙体、拱券柱廊与穹顶侧翼；
   - `archery_range_byzantine_med_feudal`（`logicalKey: 'archery_range'`, `3×3`, `feudal`, `building_standard`）：大理石连拱靶廊与地中海陶瓦顶；
   - `stable_byzantine_med_feudal`（`logicalKey: 'stable'`, `3×3`, `feudal`, `building_standard`）：带赛马场式拱门与石柱饮马槽的贵族马厩。
3. **`meso_sun`（太阳神帝国 — 新增 2 座封建军事建筑）**：
   - `barracks_meso_sun_feudal`（`logicalKey: 'barracks'`, `3×3`, `feudal`, `building_standard`）：阶梯石灰岩台基、浮雕门楣与羽饰战团营坛；
   - `archery_range_meso_sun_feudal`（`logicalKey: 'archery_range'`, `3×3`, `feudal`, `building_standard`）：阶梯石台投矛/标枪训练场与图腾靶柱（太阳神无骑兵不建马厩）。
4. **`packages/assets-gen/src/asset-catalogue.ts` 标签修正**：
   - `asset-catalogue.ts:226`：`organ_gun` 的 `archStyle` 由 `'west_europe'` 修正为 `'ironforge_guild'`；
   - `asset-catalogue.ts:258`：`steam_foundry` 的 `archStyle` 由默认 `'generic'` 修正为 `'ironforge_guild'`（使用 `civCastleBuilding` 或显式设置 `archStyle: 'ironforge_guild'`）；
   - `asset-catalogue.ts:321`：`iron_rail_depot` 的 `archStyle` 由 `'west_europe'` 修正为 `'ironforge_guild'`；
   - 将新增 11 座建筑注册到 `catalogue` 并同步更新 `packages/client/public/assets/manifest.json`（总数 218 → **229**）。

---

## 第二部分：客户端视觉修复与 WebGL 生命周期清理

1. **新增独立火药进化套件（`packages/client/src/render/evolution-kits.ts`）**：
   - 在 `UnitFamily`（`3` 行）新增 `'gunpowder'` 分支；
   - 在 `unitFamily(def)`（`10-22` 行）中，优先识别 `tags.includes('gunpowder')`（但排除 `'siege'` / `'ship'`，使 `organ_gun` 等攻城器仍走 `siege` 套件）：
     - `hand_cannoneer` 与 `hand_cannoneer_guard` 不再落入 `ranged` 分支挂木弓与皮箭囊；
     - `carbine_dragoon`（带 `cavalry` + `gunpowder`）不再落入 `cavalry` 分支插骑兵长矛旗帜（可保留护肩/马鞍挂饰或专属火药龙骑套件）；
   - 实现 `gunpowder(put, tier)` 套件：配备火药壶/斜挎弹药带（`leather`/`brass`/`gold`）、钢盔/礼帽饰羽及阵营色肩披/饰带，严禁出现弓、箭囊或长矛。
2. **`ProjectileVisuals.boulder` 战争迷雾裁剪（`packages/client/src/render/projectile-visuals.ts`）**：
   - `projectile-visuals.ts:81-83`：将 `this.boulder` 加入 `maskByVision(part.material)` 遍历数组（`[this.arrow, this.spear, this.boulder, this.bolt, this.cannonball]`），确保投石车/巨型投石机巨石在迷雾边缘按战争迷雾着色器正确裁剪。
3. **斜坡建筑贴地光环 `groundHalo`（`packages/client/src/render/building-lifecycle-fx.ts`）**：
   - 当前 `groundHalo()`（`189-206` 行）生成平面 `RingGeometry` 并直接挂在 `this.root`（`389-395` 行），而斜坡城镇中心/城门 `root.quaternion` 保持水平（`building-footprint.ts:42-43`），导致一侧悬空、一侧埋入山体；
   - 改造方案：让城镇中心警钟光环与城门开启提示光环在生成或更新时采样地形高度（通过 `TerrainRig` / `heightAt(wx, wz)` 偏移环顶点 `y` 坐标贴合斜坡，参考 `SelectionRings` / `FieldRings` 的地形贴合思路，且不改动 `building-footprint.ts` 之外的其他未授权文件；若需高度函数参数，可仅在 `world-renderer.ts` 传入至 `BuildingLifecycleFx` 或 `EntityVisualNode` 构建流程中，注意保持向后兼容的可选参数，避免破坏现有单测构造）。
4. **`DeferredVisuals` 与 `WorldRenderer.dispose()` 彻底零泄露（`packages/client/src/render/render-budget.ts`、`packages/client/src/render/world-renderer.ts`）**：
   - 在 `packages/client/src/render/render-budget.ts:214-299` 的 `DeferredVisuals` 类新增 `dispose()` / `clear()` 方法：对 `this.linking` 中所有尚未激活的 `LinkedActor` 逐一调用 `staged.cancel()` 后清空 `linking`、`waiting`、`offscreen`、`snapshot`、`selected`、`replacement`；
   - 在 `packages/client/src/render/world-renderer.ts:690-706` 的 `WorldRenderer.dispose()` 中：
     - 先执行 `this.deaths.dispose()`（确保 `323` 行提前从 `entityNodes` 移出、正在播放死亡动画的节点触发其 `cleanup()` 即 `releaseNode(node)`，释放骨骼、表面材质与挂载的 `linking`）；
     - 再调用 `this.deferred.dispose()`，彻底清空任何残留的 `linking`/`waiting`/`offscreen`/`snapshot` 引用。
   - **大文件红线**：`world-renderer.ts` 当前为 707 行，改动后**严格保持 `≤ 720` 行**！

---

## 严格文件写入边界（零重叠）

**仅允许修改 / 新增以下文件**：
- `packages/assets-gen/**`（所有新 Blender 脚本与辅助模块单文件 `≤ 450` 行）
- `packages/client/public/assets/**`
- `packages/client/src/render/{evolution-kits,projectile-visuals,building-lifecycle-fx,world-renderer,render-budget}.ts`
- `packages/client/tests/m24-visual-lifecycle.test.ts`（新增单测：覆盖 `unitFamily` 火药套件不含弓/箭囊/长矛、`ProjectileVisuals.boulder` 注入 `maskByVision`、斜坡 `groundHalo` 地形贴合顶点高度、`DeferredVisuals.dispose()` 及 `WorldRenderer.dispose()` 死亡中节点与待流式替换节点零残留）

**严禁修改**：
- `packages/sim/**`
- `packages/data/**`
- `packages/contracts/**`
- `packages/client/src/{app,ui,audio,worker,net,storage,assets}/**`
- `tools/**`

---

## 验收命令

1. `pnpm assets:validate`（确认 **`229/229` GLB PASS**、100% WebP + 100% Draco、0 孤儿资产与 0 体积超标）
2. `pnpm typecheck`
3. `pnpm vitest run packages/client/tests/m24-visual-lifecycle.test.ts`
4. `pnpm qa:visual --extra-scenarios civ_parade`（0 控制台/Page/WebGL 报错、0px 溢出、验证 `ironforge_guild`/`byzantine_med`/`meso_sun` 新建筑与 `gunpowder` 兵种实机表现）
5. `pnpm squad:status`（确认 `world-renderer.ts ≤ 720` 行、新脚本 `≤ 450` 行、0 临时目录告警）

完成后请向 `@coordinator` 简洁回报：
- 11 座建筑 2D 设计稿与 `pnpm assets:inspect` 双图自检结果、`manifest.json` 总数与 `asset-catalogue.ts` 修正项；
- 火药套件、巨石迷雾、斜坡光环与 `DeferredVisuals` 释放改动说明（含 `world-renderer.ts` 行数）；
- 上述 5 条验收命令的真实通过结果。
