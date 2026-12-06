# TASK-264 · 竖切片缺失单位补模

状态：**2026-12-06 验收归档**：十二艘船和陆上六件全部通过（`ba92ca57`、`265d5c45`），水图实机看过；航迹和随水起伏由渲染端补上（`04592e7c`）。此前：2026-12-04 派发，给做完 TASK-263 的资产线程。首审（同日）：渔船通过，战舰与重炮盖伦返修，全部船只按长度阶梯缩小，见 [REVIEW](../../art/civs/REVIEW.md#task-264-首审第一批三艘船艺术总设计师2026-12-04)。复审（2026-12-05）：三艘全部通过，其余 9 艘照样展开，见 [REVIEW](../../art/civs/REVIEW.md#task-264-复审三艘样船通过艺术总设计师2026-12-05)。整批审片（同日）：十二艘可进游戏，`bd6b1cb0` 准予推送；阵营色、爆破引信、圣盾喷口铜材三处小修，见 [REVIEW](../../art/civs/REVIEW.md#task-264-整批审片十二艘船艺术总设计师2026-12-05)。小修复审（同日）：三处全部通过，`ba92ca57` 准予推送，资产部分收口；水图实机复核（浮高、航迹、码头编队）由主代理做，见 [REVIEW](../../art/civs/REVIEW.md#task-264-小修复审通过艺术总设计师2026-12-05)。**2026-12-06 进展**：`naval_review` 场景已到（`37e5f2ac`），水图实机看过，资产不再返修；航迹和随水起伏归渲染端。第二批三件样片里，牛车和工兵通过，医官因为没用人物底模而返工，见 [REVIEW](../../art/civs/REVIEW.md#task-264-第二批陆上样片首审与水图实机艺术总设计师2026-12-06)。医官改完后展开另外三件，人形单位一律走人物底模。此前**还差两块（2026-12-06 核对）**：第二批三种陆上单位（两国共 6 件）尚未开工；船的水图实机复核没做，因为没有带水面和码头的审片场景，已向模拟线程要一个 `naval_review` 场景。负责人：Codex（资产管线），主代理审片。依据 [ART_DIRECTION](../../ART_DIRECTION.md)、[CIVS](../../CIVS.md) 圣盾与苍穹两节、[TASK-239](../TASK-239-vertical-slice-assets.md) 的单位规格。

## 为什么

桌面客户端找不到 `vat/v2_{key}_{style}/vat.json` 时，会借同职能步兵的模型来显示单位（`empire-render` 的 `unit_model`）。按数据包核对，圣盾和苍穹各有 9 个单位没有自己的模型。其中 6 种船会显示成在水面上漂的士兵。

## 清单（`_west_europe` / `_steppe_nomad` 各一件）

第一批（船，水上对局一出场就看得到）：
- `fishing_boat`（黑暗时代）、`transport_ship`、`war_galley`（封建时代）、`fire_ship`、`demolition_raft`（城堡时代）、`cannon_galleon`（帝王时代）

第二批（陆上）：
- `trade_cart`：在 TASK-250 的 `v2_cart`（圣盾）和毡篷牛车（苍穹）基础上做，挽畜要有行走动作，车轮要转。
- `field_pioneer`（战垒工兵）：扛锹镐、背木桩的步兵，和普通步兵在 24 px 下能分开。
- `hospitaller_standard`（医护掌旗手）：掌旗加药囊，旗面是 `MAT_TEAM_COLOR`；没有武器，一眼看出是辅助单位。

## 核心约定

- 走现有单位的 VAT 流程：单位 ≤ 6k 三角面、2 套 UV、六条动作名照旧（idle、walk、gather、build、attack、death）。船没有的动作用相近动作代替，例如船的 walk 就是航行时的起伏和桨帆摆动，映射写在审片卡上。
- 船以吃水线为原点平面，水线以下只留浅浅一截船底。
- 苍穹没有成熟海军传统：船用皮筏、毡篷和绑扎木料的语言，和圣盾的板船、帆船一眼能分开；文化上取意，不照搬。
- 阵营色：船帆或船旗、车篷饰带、罩袍走 `MAT_TEAM_COLOR`。
- 每批先各交 3 件审片：第一批是渔船、战舰、重炮盖伦，第二批是三种陆上单位各一件；审过再做完整批。
- 船浮在水面的高度、航迹和水花归主代理的渲染，不在本单。

## 文件边界

- Allowed：`packages/assets-gen/blender/v2/**`、`packages/assets-gen/src/v2/**`、`tools/desktop-assets/**`、`tmp/task-264/**`；`packages/assets-gen/src/desktop-models.ts` 只许接入首审时审过的船只登记补丁。
- Forbidden：`crates/**`、`packages/data/**`、`docs/`（审片结论由主代理写）。
- 在 `E:\rtx` 的 `main` 上做，只暂存本单文件。所有 Blender、VAT 烘焙和桌面转换都套 `node tools/job-lock/cli.mjs run --name task-264 -- ...`。

## 验收

- 定向 `pnpm assets:validate` 通过，每件附审片卡（含阵营色对照和动作抽帧），两国各一张 24 px 轮廓对照图。
- 桌面转换只跑本单的 id，产物进 `crates/empire-client/assets/vat/`；收尾时清理 `tmp/task-264/`。
- 主代理在桌面客户端实机审片：两国单位不再借模型，船在码头边有合适的尺度。
- 本机资源：Blender 和烘焙并行不超过一半核心。
