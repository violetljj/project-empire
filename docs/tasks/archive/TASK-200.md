# TASK-200 — M22 路线 A（3 线）：全 16 图桥梁几何精修 + 400 单位帝王大混战压测沙盒 (`epic_late_war`)

## 背景与实测发现

我们对全部 16 张地图模板做了自动化桥梁与水体巡检（128×128，4 人），发现两类真实地图生成问题，同时项目急需一个真实大后期极限压测沙盒：

1. **桥梁超长与“旱桥压陆”缺陷**：
   - `rhine_castles`（莱茵城堡谷）：3 座石桥横跨 45° 斜河道，桥长竟达到 **28–29 格**（`startX:25 → endX:52`），视觉上极其漫长突兀！应在该图河道预设桥梁区段局部收束河宽或平滑取直（目标单桥长度控制在 **7–14 格** 合理黄金跨度），同时保留深河阻断与公平性。
   - `valhalla_fjord`（英灵雪湾）：2 号桥（`51,57 → 76,57`）长达 **26 格**，且其中有 **6 格竟然压在陆地岛礁上**（旱桥穿陆）！应加强 `bridges.ts` 的跨度上限与纯水占比校验（例如桥体水格占比 ≥ 70%、两端各最多 1–2 格引桥落岸、中间严禁跨越连续陆地岛礁），并在峡湾窄口寻找真正优雅短跨桥位。
   - `sakura_shrine`（樱林古社）：东西两桥长 17–19 格，也可收束至更紧凑挺拔的 **9–14 格** 跨度。
   - 全 16 张图×3 种子（48 张图）统一巡检：
     - 所有生成桥梁的 `MapBridge` 必须满足：两桥中心无重叠、两端引桥落稳平坦岸地（非陡崖/深水）、桥长合理（建议 5–16 格，绝无 25+ 格畸形超长桥或中间夹陆地岛礁的旱桥）、所有玩家出生点可通过陆路/桥梁互通（纯海岛图 `archipelago_seas` 除外）。
     - 若 `silk_road_oasis` / `golden_oasis` 存在将玩家隔开的狭长深水道，合理补短桥或保证环湖大道宽敞通达无卡点。
2. **新增极限大后期实机压测与体验沙盒 `epic_late_war`（`packages/sim/src/sandbox.ts`）**：
   - 在 `SANDBOX_SCENARIOS` 与 `createSandboxScenario` 中新增 **`epic_late_war`**（标题如「帝王史诗大桥决战 · 极限压测」）：
     - 地图采用带深河与跨河石桥的高低地形战场（例如 96×96 或 112×112，中央双石桥 + 两岸要塞城堡 + 城镇与农田建筑群，合计 **50–70 座建筑**）；
     - 双方合计部署 **360–400 名帝王时代全兵种主力**（覆盖步兵/长枪/重弩/骑士/投石车/冲车/加农炮 + **全部 4 个 M21 新兵种：`pavise_warden`、`field_pioneer`、`hospitaller_standard`、`carbine_dragoon`**），开局即在桥头与中线展开宏大立体激战！
     - 100% 确定性（同种子重放 `stateHash` 一致），方便玩家按 `F9` 一键体验 400 人大桥史诗会战，也供 `qa:visual --extra-scenarios epic_late_war` 压测真实极限 1% Low FPS！

## 严格文件写入边界（零重叠）

**仅允许修改 / 新增以下文件**：
- `packages/sim/src/mapgen/**`
- `packages/sim/src/sandbox.ts`
- `packages/sim/tests/m22-all-maps-bridges.test.ts`（覆盖全 16 图×3 种子桥梁跨度/水体占比/零重叠/连通性校验，以及 `epic_late_war` 360+ 单位生成、跨桥交战与确定性校验）

**严禁修改**：`packages/sim/src/ai/**`、`packages/sim/src/systems/**`、`packages/sim/src/nav/**`、`packages/sim/src/engine/**`、`packages/data/**`、`packages/client/**`、`tools/**`。单文件不超过 800 行。

## 验收命令

1. `pnpm vitest run packages/sim/tests/bridge-mapgen.test.ts packages/sim/tests/m147-rms-ecology.test.ts packages/sim/tests/m11-extreme-maps.test.ts packages/sim/tests/m22-all-maps-bridges.test.ts`
2. `pnpm verify:fast`

完成后请简洁回报：全 16 图修正前后的桥梁跨度与旱桥消零情况，以及 `epic_late_war` 沙盒的单位/建筑规模与验证结果。
