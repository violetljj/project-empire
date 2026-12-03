# TASK-258 · 首发地图的地貌道具

状态：2026-12-03 资产部分审定合入（`1cf25e89`：6 类 18 件，灌木、金矿脉、岩壁顶面返工一轮后通过），剩主代理在地图里摆放与风摆着色。2026-12-03 派发，排在资产线程手上的苍穹重骑小腿修复与 `wild_horse` 之后。负责人：Codex（资产管线：建模、贴图、导出、校验）；主代理审片，并负责在地图里摆放、风摆着色与雪地地表。依据 [ART_DIRECTION](../ART_DIRECTION.md)、[MAPS §5](../MAPS.md#5-首发四张图) 与 TASK-255 的美术补项。

## 目标

按风格圣经（电影感微缩写实）做下面 6 类道具，每类 3 个变体。生成脚本放 `packages/assets-gen/blender/v2/`（沿用 `props.py`、`foliage.py`、`nature_ore.py` 的写法），输出 `models/v2/v2_<id>.glb`。

| 地图 | ID | 内容 | 三角面上限（单个变体） |
| --- | --- | --- | ---: |
| 双河渡口 | `reed_clump` | 河岸芦苇丛，带几根倒伏和枯黄的杆 | 1,200 |
| 双河渡口 | `pebble_shore` | 卵石滩贴地片，约 2×1 格，边缘羽化到透明 | 600 |
| 金盆高地 | `gold_vein_outcrop` | 露出地面的岩块，带金色矿脉，纯装饰，不是资源点 | 2,000 |
| 金盆高地 | `layered_cliff` | 层状岩壁模块：直段、外转角、端头三种，每格 1 米宽，可首尾拼接 | 3,000 |
| 草海 | `tall_grass_clump` | 齐腰长草簇，草穗略重 | 900 |
| 草海 | `island_edge_shrub` | 林岛边缘的矮灌木，衔接草地与林墙 | 1,500 |

## 规格

- 原点在底面中心，`1 Blender 米 = 1 格`，`export_yup=True`，Apply Transform（AGENTS.md §3）。
- 每个文件一个 primitive、一张图集材质，走现有单网格打包（与建筑图集同一流程），不要队伍色。
- 草、芦苇、灌木写风摆权重：放在 `TEXCOORD_1` 的 u 分量，根部 0、梢部 1。不要用顶点色，顶点色的 r 通道在图集材质上是队伍色遮罩。
- 岩壁模块的拼接边要在同一高度剖面上，两块并排不露缝。
- 配色从 `docs/art/civs/` 和 ART_DIRECTION 的地表色板取，饱和度压低，不做卡通描边。

## 验收

- `pnpm assets:validate` 全绿（GLB 合同、桌面转换、图集）。
- 每类一张审片卡：3 个变体并排，侧面加 3/4 俯视（游戏机位），旁边放一个长枪兵作比例参照。存放于 `tmp/task-258/review/`。
- 岩壁另交一张拼接图：直段 ×3 + 外转角 + 端头连成一段，从游戏机位看。
- 只提交生成脚本、作者源文件和清单，提交在资产线程当前分支之后，只留本地，交主代理审片后由主代理合入。

## 写法红线

- 每类一个普通生成函数，单文件不超过 450 行，复用现有的 `mesh.py`、`finish.py` 辅助，不新建框架。
- 改 1~3 个模型时用 `pnpm assets:build --only <id> --skip-previews` 增量出图，不全量重烘。

## 文件边界

- Allowed：`packages/assets-gen/**`、`tools/desktop-assets/**`（只限登记新 ID）、`tmp/task-258/**`。
- Forbidden：`crates/**`、`packages/data/**`、`packages/client/**`、`docs/`。摆放与着色归主代理。
