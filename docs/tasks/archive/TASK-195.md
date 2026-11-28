# TASK-195 — M21 真实桥梁拓扑系统 + 寻路过桥权重 + 2D 三视图→Blender 5.3 高精模块化真桥

- **负责线程**：Codex 3
- **目标**：彻底解决“桥只是假装饰、单位根本不走桥、桥外观粗糙且单位过桥穿模水底”的问题，实现从地图生成 → 模拟核路权与寻路权重 → 渲染桥面拱高 → Blender 5.3 高精模块化真桥的全链路闭环。

---

## 一、核心设计要求

1. **契约层权威桥梁数据（`packages/contracts/src/map.ts`）**：
   - 在 `MapDocumentSchema` 中新增向后兼容的可选字段 `bridges: z.array(MapBridgeSchema).optional()`，每座桥描述：
     - `id: string`
     - `style: 'stone' | 'wood' | 'east_asia'`（或复用现有文化风格）
     - `startTileX`, `startTileY`, `endTileX`, `endTileY`（桥轴线两端陆地桥台落脚瓦片）
     - `widthTiles`（建议 `2` 或 `3` 格宽，确保大军与贸易车队双向顺畅过桥不堵死！）
     - `deckHeightOffset`（桥拱中心抬升高度，供渲染端计算真实桥面拱线 Y 坐标）
   - 保持旧存档/旧地图（无 `bridges` 字段）100% 兼容。

2. **地图生成真实河流 + 跨河宽桥（`packages/sim/src/mapgen/**`）**：
   - 在含河流/海峡/溪谷的随机地图模板中（如 `open_plains` 河道、`european_valley`、`east_asia_jiangnan`、`japanese_sakura`、以及各带水系模板）：
     - 将主河道主体设为不可陆地涉水的 `deep_water`（仅保留少量宽浅滩或直接由宽桥跨越），使桥梁成为真正具有战术咽喉意义的跨河要道！
     - 在道路/干道跨河处生成权威 `bridges`（宽 2–3 格，连接两岸坚实陆地与干道 `dirt`，确保所有玩家与中立点连通性 100% 通过 `connectivity` 校验）。

3. **导航网格与 HPA* 寻路主动走桥（`packages/sim/src/nav/**` + `tactics-m10b.ts`）**：
   - `NavGrid` 构造时自动将 `map.bridges` 覆盖的所有瓦片 `stampBridge(...)`，赋予 `PassabilityDomain.LAND` 陆地通行权（同时保持船只如适用可在高拱石桥下通行或按规则处理，确保陆军/攻城器/商队 100% 流畅过桥）；提供 `isBridgeTile(tile)` 查询。
   - **修复涉水减速**：在 `packages/sim/src/systems/tactics-m10b.ts` 的 `wading()` 判断中，**位于桥面瓦片上的单位不算涉水**（零 `-20%` 减速，甚至可保留正常陆地/道路高速）。
   - **寻路过桥优先权（关键！）**：在 `HpaPathfinder`（或局部路径权重）中给 `shallow_water` 涉水施加合理高于陆地/桥面的移动代价（例如涉水代价 1.8×–2.2×，桥面与干道为 1.0×），让单位在“走桥 vs 旁边涉水”的竞争中**天然优先汇流走桥**，彻底告别“绕过桥从旁边水里蹚过去”的蠢现象！同时严禁破坏 HPA* 确定性与性能。

4. **渲染层真实桥面拱高 + 权威桥梁装配（`packages/client/src/render/map-scenery.ts` & `terrain-builder.ts`）**：
   - `map-scenery.ts` 优先根据 `map.bridges` 精准生成真实桥梁结构（桥台完美咬合两岸陆地地形、中跨按实际跨度等比排布带桥墩与护栏、绝不拉伸变形、绝不在桥梁之外胡乱贴假桥）；对于不含 `map.bridges` 的旧地图保留温和降级。
   - **`terrain-builder.ts` 的 `getHeightAtWorld(wx, wz)`**：在 `map.bridges` 覆盖的桥面矩形区域内，平滑返回**真实桥面拱线高度**（从两岸桥台平滑拱起至桥心 `deckHeightOffset`），从而让所有走上桥的步兵、骑兵、攻城器、商队与选中圈**自动踩在桥面上行走，彻底告别脚陷水底/穿模桥板**！

5. **2D 制作级三视图 → Blender 5.3.0 高精真实 PBR 桥梁资产重制（`packages/assets-gen/`）**：
   - 严格遵守双 AI 资产工作流：
     1. 先用内置文生图产出 **制作级标准三视图/四视图（正立面+侧立面+等轴 3/4 鸟瞰，纯色干净底）** 存至 `packages/assets-gen/concepts/`，覆盖 3 套标志性桥梁风格：
        - `prop_stone_arch_bridge`（欧陆/帝国多拱石桥：厚重石砌桥墩、拱券石块、雕花石栏、石板车辙桥面与宽大桥台）
        - `prop_bridge_wood`（战地/乡野重木桁架桥：原木排桩桥墩、交叉木桁架护栏、厚实木板桥面、铁箍铆钉）
        - `prop_bamboo_bridge`（东方风韵石木曲拱桥：青石基座、朱漆/古木栏杆、望柱、优雅低缓拱桥面）
     2. 严格对照三视图在 Blender 5.3.0 中重制高精模型（真实 PBR 贴图 + WebP + Draco 压缩、合理桥宽能容大军并行、干净底面与桥面高度标准），在 `packages/assets-gen/src/map-landmark-props.ts` 中适度放宽 `prop_stone_arch_bridge` 面数预算以匹配高精规格，但不触碰 `asset-catalogue.ts` 以外的目录冲突文件。
     3. 用 `pnpm assets:build --only prop_bridge_wood,prop_stone_arch_bridge,prop_bamboo_bridge --skip-previews` + `pnpm assets:inspect --id <id>` 渲染审片卡并与 2D 三视图肉眼双图对照验收。

---

## 二、独占写入边界（严禁越界）

- **允许写入**：
  - `packages/contracts/src/map.ts`
  - `packages/sim/src/mapgen/**`
  - `packages/sim/src/nav/**`
  - `packages/sim/src/systems/tactics-m10b.ts`（仅 `wading` 桥面豁免）
  - `packages/client/src/render/map-scenery.ts`
  - `packages/client/src/render/terrain-builder.ts`
  - `packages/assets-gen/concepts/`（仅桥梁概念图）
  - `packages/assets-gen/src/map-landmark-props.ts`
  - `packages/assets-gen/blender/gen_m10_map_landmarks.py`、`gen_m9b_map_props.py`、`gen_m11_cultural.py`（仅 3 座桥梁模型函数）
  - 对应桥梁 GLB 导出与单测（如 `packages/sim/src/__tests__/bridge-crossing.test.ts`）
- **禁止触碰**：`packages/sim/src/ai/`、`packages/sim/src/systems/economy.ts`、`packages/sim/src/systems/civ-hooks.ts`、`packages/data/`、`packages/assets-gen/src/asset-catalogue.ts`、`packages/client/src/render/world-renderer.ts`、`packages/client/src/worker/`。

---

## 三、验收命令

```bash
pnpm --filter @empire/contracts typecheck
pnpm --filter @empire/sim typecheck && pnpm --filter @empire/sim test
pnpm --filter @empire/client typecheck
pnpm assets:validate
pnpm qa:visual --extra-scenarios slope_march
```
必须包含确定性单测证明：地图生成含权威桥梁、跨河寻路优先走桥而非旁边浅滩、过桥单位免涉水减速且不卡顿。完成后简洁回报改动、审片自检与测试结果。
