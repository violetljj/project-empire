# TASK-004：Blender 5.3.0 黑暗与封建时代建筑/兵种资产包 + 风格化 2D 美术

- **指派方向**：Codex（3D 建模与美术总监）
- **目标环境**：本机 **Blender 5.3.0**（`F:\SteamLibrary\steamapps\common\Blender\blender.exe`）
- **目标包**：`packages/assets-gen`（脚本）→ `packages/client/public/assets/`（产物）
- **前置阅读**：`AGENTS.md`, `docs/ASSET_PIPELINE.md`, `packages/assets-gen/blender/common_utils.py`, `packages/assets-gen/blender/gen_town_center.py`

## 1. 任务目标
基于 M0 已验证通过的 Blender 5.3.0 无头脚手架与 `common_utils.py`，扩展生成首批可支撑 M1/M2 的**高质量风格化中世纪 3D 模型（`.glb`）与统一风格 2D UI 图标/无缝地形贴图**，全部通过 `pnpm assets:validate` 自动体检。

## 2. 首批 3D `.glb` 清单（优先 `west_europe` 圣盾王国 + 通用自然资源）
### A. 建筑类（每栋需含 `MAT_TEAM_COLOR` 阵营饰件，严格贴合占位网格）
1. `house_west_europe_dark` / `house_west_europe_feudal`（`2×2` 瓦片：茅草木屋 → 瓦顶木石屋）
2. `lumber_camp_dark`（`2×2` 瓦片：原木堆、锯木架、遮雨棚）
3. `mining_camp_dark`（`2×2` 瓦片：矿车轨道、木支架、矿石堆）
4. `mill_dark`（`2×2` 瓦片：风车/水车磨坊，带旋转扇叶动画轨 `idle`）
5. `barracks_west_europe_dark` / `barracks_west_europe_feudal`（`3×3` 瓦片：木栅演武场与兵器架 → 石基兵营与旗帜）
6. `archery_range_west_europe_feudal`（`3×3` 瓦片：箭靶、顶棚与旗帜）
7. `stable_west_europe_feudal`（`3×3` 瓦片：马厩棚、栅栏与草料堆）
8. `palisade_wall` / `stone_wall` / `watch_tower_feudal`（`1×1` 瓦片）

### B. 单位类（带基础骨架或分级刚体关键帧动画：`idle`, `walk`, `attack`, `death`）
1. `villager`（附加 `gather`, `build` 动作；背篓、斧/镐轮廓清晰，披肩使用 `MAT_TEAM_COLOR`）
2. `militia` / `spearman`（盾牌与头盔轮廓鲜明，长矛高可读性）
3. `archer`（弓弦与箭筒轮廓清晰）
4. `scout_cavalry`（战马四蹄奔跑循环，马衣与旗枪绑定 `MAT_TEAM_COLOR`）

### C. 自然资源补充
1. `berry_bush`（浆果灌木丛，饱满红果辨识度高）
2. `stone_mine`（灰白层状花岗石矿脉，区别于金矿的暖金晶簇）
3. `sheep`（圆润风格化绵羊，带轻微 `idle` 与 `walk` 动作）

## 3. 首批 2D 风格化资产（`packages/client/public/assets/textures/` & `icons/`）
1. 无缝平铺地形纹理（`512×512`）：草地、泥土小径、岩石崖壁、浅沙岸；
2. 统一风格单位与建筑 UI 图标（`128×128` 暖金边框中世纪手绘风）：对应上述建筑与单位。

## 4. 验收标准
1. 所有脚本仅使用 Blender 5.3.0 兼容 API，运行 `pnpm assets:build` 0 报错；
2. 运行 `pnpm assets:validate` 100% 通过（尺寸包络、底面原点、面数预算、`MAT_TEAM_COLOR`、动作轨名全绿）；
3. 输出的等距预览图（`packages/assets-gen/previews/`）中各建筑与兵种比例和谐、轮廓清晰、阵营色辨识度高。
