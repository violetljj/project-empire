# TASK-237 · 共享实拍材质库

状态：待派发，可立即开工。负责人：Codex（资产管线）。审片：主代理（艺术总设计师）。依据：[ART_DIRECTION](../ART_DIRECTION.md) 第 6、11 节。

## 目标

为新画风建立全部资产共用的材质库，取代旧的 512px 笔刷图集。质量的上限主要由这一步决定。

1. **精选约 30 种 CC0 实拍 PBR 材质**，来源只用 Poly Haven、ambientCG 这类明确 CC0 的站点；每种在 `materials/LICENSES.md` 记录来源 URL、作者和许可。覆盖：
   - 石料 4 种：粗石、方整石、河卵石、石灰岩；
   - 灰泥与夯土 3 种；
   - 木材 4 种：原木、刨光木、旧木板、木瓦；
   - 茅草 2 种；
   - 瓦 3 种：红陶瓦、青灰瓦、石板瓦；
   - 金属 2 种：铁、铜；
   - 布料与毡 3 种；
   - 地表 6 种：草地、泥土路、碎石、沙、雪、悬崖岩面；
   - 苔藓与脏污叠加层各 1 种。
2. **统一处理**：
   - 色调统一到风格圣经的写实程度（以北极星图为准），去掉过饱和与偏色；
   - 统一真实尺度：每种材质写明一个平铺对应多少瓦片；
   - 贴图规格：底色、法线、ORM（环境光遮蔽、粗糙度、金属度），2048²，导出 PNG；KTX2 版本等主代理确定格式后再加。
3. **装饰带贴图（trim sheet）**：8 种建筑风格各做一张 2048² 的装饰带贴图，内容是檐口、门窗框、梁、雕饰条带，对应 `west_europe`、`steppe_nomad`、`east_asia`、`desert_oasis`、`nordic_viking`、`byzantine_med`、`meso_sun`、`ironforge_guild`。先做 `west_europe` 和 `steppe_nomad`，审过之后再做其余 6 种。
4. **材质球预览**：每种材质渲染一张球体加平面的预览图，统一用黄金时刻光照，拼成一张总览图交审。
5. **Blender 接入**：在 `packages/assets-gen` 里提供材质库加载函数，生成器按名称引用材质，例如 `material("stone_rough")`；同时支持顶点色磨损遮罩和环境光遮蔽与曲率叠加。

## 文件边界

- Allowed：`packages/assets-gen/materials/**`（新建）、`packages/assets-gen/blender/material_library.py`（新建）、本工单。
- Forbidden：现有生成器与已发布的 GLB（旧资产只当占位，不改）、`crates/**`。

## 验收

材质总览图、两张装饰带贴图和许可记录交主代理审片。通过后按工单格式提交并推送。
