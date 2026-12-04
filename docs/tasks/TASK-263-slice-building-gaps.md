# TASK-263 · 竖切片缺失建筑补模

状态：2026-12-04 派发，与 [TASK-262](./archive/TASK-262-orca-speed.md) 并行，交给做资产的 Codex 线程。负责人：Codex（资产管线），主代理审片。依据 [ART_DIRECTION](../ART_DIRECTION.md)、[CIVS](../CIVS.md) 圣盾与苍穹两节、[TASK-239](./TASK-239-vertical-slice-assets.md) 规格与 [ASSET_PIPELINE「桌面建筑单网格」](../ASSET_PIPELINE.md)。

## 为什么

桌面客户端找不到 `models/v2/v2_{key}_{style}.glb` 时，会把建筑画成素色方盒占位（`empire-render` 的 `Look::Placeholder`）。按数据包核对，圣盾能造的建筑缺 20 种，苍穹缺 18 种。对局进入城堡时代后，城里一半是方盒。authoring 目录和各分支上都没有这些模型的源文件。

## 清单（`_west_europe` / `_steppe_nomad` 各一件，除非注明）

第一批（城堡时代，几乎每局都会出现）：
- `castle`、`monastery`、`siege_workshop`、`university`、`guild_hall`、`treasury_vault`
- `landmark_castle_eco`、`landmark_castle_mil`（沿用现有 `landmark_feudal_*` 的同一建筑语言，再高一级）
- `field_stakes`、`trade_waystation`（小件，体量接近道具）
- 只做圣盾：`keep_tower`、`chapter_house`（封建时代独有建筑）、`jousting_arena`
- 只做苍穹：`khan_ger_fort`

第二批（帝王时代与水上）：
- `wonder`、`arsenal`、`stone_bastion`、`landmark_imperial_eco`、`landmark_imperial_mil`、`dock`、`harbor_fort`

## 核心约定

- 按桌面建筑单网格规则出图集版：一个 primitive、一个 `MAT_BUILDING_ATLAS`，阵营色区域写在 `COLOR_0.r`，放 `blender/v2/authoring/building-atlases/`，再由 `tools/desktop-assets` 转到客户端。
- 足迹与数据包格子数一致，底面中心在原点。面数：普通建筑 ≤ 8k，城堡、地标、奇观 ≤ 25k。
- 苍穹的固定建筑也用毡、木、皮绳的可拆装结构，参照 CIVS 苍穹视觉一栏；收拢成牛车的形态归 TASK-241，这单不做。
- 同一国的建筑放在一起要像一座城：屋顶材料、墙体色和阵营色位置与已入库的民居、兵营保持一致。
- 每批先各交 3 件给主代理审片（城堡、修道院、一座地标），审过再做完整批。

## 文件边界

- Allowed：`packages/assets-gen/blender/v2/**`、`packages/assets-gen/src/v2/**`、`tools/desktop-assets/**`、`tmp/task-263/**`。
- Forbidden：`crates/**`、`packages/data/**`（数据包不动，缺什么建筑以数据为准）、`docs/`（审片结论由主代理写）。

## 与 TASK-262 并行

- 在 `E:\rtx` 的 `main` 上做，不切分支、不进 `E:\rtx-art`（那里是 262 的分支）。只暂存本单文件，小步提交后推送。
- 每次 Blender 构建和桌面转换都套 `node tools/job-lock/cli.mjs run --name task-263 -- ...`，包括只跑一两个 id 的时候。262 的 A/B 持独占锁时，这些任务会自动排队等待。
- 不跑 cargo，也不开游戏窗口；实机审片由主代理来做。

## 验收

- 定向 `pnpm assets:validate` 通过，每件附 `pnpm assets:inspect` 审片卡；两国各一张 24 px 轮廓对照图。
- 桌面转换只跑本单的 id（`--models-only --only <ids>`），不重烘全库。
- 主代理在桌面客户端实机审片：两国城堡时代城镇没有方盒占位。
- 本机资源：Blender 并行不超过一半核心。
