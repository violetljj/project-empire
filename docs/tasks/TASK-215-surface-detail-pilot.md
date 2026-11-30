# TASK-215 · 建筑表面细节试点（去塑料感）

状态：三件试点完成，待主代理与用户审片。负责人：Codex（资产管线）。

> **2026-12 补充**：项目改画风（TASK-222）。倒角、环境光遮蔽与曲率烘焙、法线和粗糙度贴图这些技术，换了画风照样有用。脏污和做旧的程度要以新的风格圣经为准。三件试点做完就停，不要向其他建筑推广。

## 背景

建筑看起来有"塑料感"和"贴图感"，根因在资产本身，渲染器不是主因（已有 ACES、PCF 软阴影、PMREM 天空环境）：
- 全部建筑共用一张 512px 笔刷贴图集，16 格、每格 128px（`architectural_paint.py`），纹样处处重复，贴图精度低。
- 材质只有颜色，没有法线贴图，粗糙度是常数，整面墙对光的反应完全一样。
- 模型由脚本拼装，边缘是完美直角，没有烘焙环境光遮蔽、曲率和磨损，也没有墙根污渍和雨痕。

对标《帝国时代 4》的手绘写实：每座建筑都有独立的磨损、倒角高光和法线、粗糙度变化。不追求照片级写实。

## 目标（只做三件试点）

`house_west_europe_feudal`、`barracks_west_europe_feudal`、`castle_west_europe_castle`。先用 `pnpm assets:build --list` 查出它们各自的生成器。

新建 `packages/assets-gen/blender/surface_detail.py`，提供 `apply_surface_detail(objects, asset_id)`，按顺序做：
1. **倒角**：主体块面和屋脊加 0.02–0.04 格的倒角修改器并应用，让边缘能接住高光。每件三角面增量不超过 +30%。
2. **烘焙**：给每件资产烘焙一张独立的 1024px 贴图，内容是环境光遮蔽乘曲率。凸起边缘提亮 6–10%，表现磨损；凹处和接缝压暗 15–25%，表现积灰。
3. **按高度做旧**：离地 0–0.6 格逐渐变暗、变暖，是泥水渍；北面和背阴的檐下加极淡的苔绿；檐口下方加竖向雨痕。整体要克制，三米外看要像"用旧了"，不能像"脏了"。
4. **法线与粗糙度**：按材质类（石、木、灰泥、瓦、茅草）生成可平铺的 1024px 法线贴图，和随纹理变化的粗糙度。石缝更粗糙，磨亮的木把手更光滑。金属度一律保持 0 或接近 0。

接入方式：只在 `common_utils.py` 的 `export_glb` 里加一个白名单钩子，资产 id 在试点名单内才调用 `apply_surface_detail`。**不改任何生成器文件。**

## 核心约定

- 风格是手绘写实，色调沿用现有调色板，不能变灰、变脏、变写实照片。
- 每件资产的材质槽数和绘制调用不能增加。`MAT_TEAM_COLOR` 保持独立槽，不做旧。
- 单个 GLB 体积增量不超过 1.5 MB。贴图走 WebP；如果管线暂不支持，先用 PNG，并在交付说明里标注。
- 加载端不改代码：标准 glTF 的法线贴图和金属度/粗糙度贴图由 GLTFLoader 原生读取。如果发现客户端替换掉了材质导致贴图丢失，**停下来报告**，不要自行修改 `packages/client`。

## 文件边界

- Allowed：新建的 `blender/surface_detail.py`；`blender/common_utils.py`（只加白名单钩子）；三件试点的 GLB 与预览图；`manifest.json` 里这三件对应的条目；本工单。
- Forbidden：`gen_m15_core_buildings.py`、`gen_m9_*`、`m9_nature_helpers.py`、`asset-catalogue.ts`、`map-landmark-props.ts`、`botanical_sprays.py`（这些有其他线程未提交的改动）；`packages/client/**`；其余所有 GLB；TASK-213 的文件。

## 验收（做完三件就停）

- 执行 `pnpm assets:build --only <三件 id> --skip-previews` 和 `pnpm assets:validate`，再对每件跑 `pnpm assets:inspect --id <id>`。
- 用 `pnpm qa:visual --only golden_town` 拍改动前、改动后两张，同机位并排对比，随交付附上。
- 用 `node tools/qa-visual/golden-audit.mjs --rounds 3` 测 golden_town，平均帧率下降不超过 5%。
- 交付说明里列出每件资产的三角面数、GLB 体积和贴图尺寸前后对比。

## 三件试点结果

| 建筑 | 三角面数前后 | GLB 前后（字节） | 材质槽和图元数 |
|---|---:|---:|---:|
| 西欧封建民居 | 21,176 → 23,268（+9.88%） | 1,023,980 → 1,362,344（+338,364） | 3 |
| 西欧封建兵营 | 27,162 → 29,994（+10.43%） | 1,039,108 → 1,617,492（+578,384） | 2 |
| 西欧城堡时代城堡 | 35,616 → 37,344（+4.85%） | 1,148,912 → 1,577,108（+428,196） | 2 |

三件原本各有 1024×1024 的底色、法线和 ORM。试点保留 1024×1024 底色，独立烘焙一张 1024×1024 的环境光遮蔽与曲率贴图；法线和粗糙度各用一张 2048×2048 图集，每个材质块为 1024×1024。贴图全部为 WebP。浏览器实机确认三件的法线、粗糙度和环境光遮蔽均已绑定，且各有一个独立的 `MAT_TEAM_COLOR` 槽。

当前三件 GLB 的 SHA-256 与三轮 `golden_town` 配对记录一致。每对复用了同一客户端源码、核心构建、机位、种子和起始状态哈希。三轮平均 157.65 → 173.81 FPS，平均绘制调用 121.77 → 121.70，六次采样均无运行错误，达到帧率下降不超过 5% 的门槛。三件均通过资产合同检查，并留存单体巡检图。原始记录见 `tools/qa-visual/out/task215_clean_pilot/profiling.json`。

### 审片图

![黄金城镇同机位总览，左为改前，右为改后](../../packages/assets-gen/previews/task215/golden_town_before_after.png)

![同机位的城堡、兵营和民居，左为改前，右为改后](../../packages/assets-gen/previews/task215/golden_town_pilots_before_after.png)
