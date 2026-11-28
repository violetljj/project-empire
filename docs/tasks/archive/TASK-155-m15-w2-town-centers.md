# TASK-155 — M15-W2 圣盾王国四时代城镇中心高精重制（Dark / Feudal / Castle / Imperial）

## 1. 目标与视觉方向
使用已落地的 **22 种 1024px 实拍级无缝 PBR 材质库（`pbr_craft.py`）+ WebP GLB 压缩（`common_utils.py`）**，将对局中出镜率最高的 4 座演进式西欧城镇中心彻底重制为博物馆级高精写实建筑，呈现出清晰的时代阶跃感：
- **`town_center_west_europe_dark`**：木骨泥墙与粗石台基、厚实茅草/木瓦屋顶、外廊柴堆与铁匠小炉、领主旌旗；
- **`town_center_west_europe_feudal`**：石砌一层底座 + 二层挑出半木结构议事厅、石板瓦坡顶、木石门楼与防御垛口、双侧阵营挂旗；
- **`town_center_west_europe_castle`**：哥特式石砌领主府堡、角楼箭塔与钟楼尖顶、拱窗石饰窗棂、宽敞石砌前庭与吊闸门洞；
- **`town_center_west_europe_imperial`**：帝王时代大教堂级市政圣殿堡垒——飞扶壁、镀金穹顶/高耸尖塔、汉白玉与斑岩廊柱、青铜时钟/皇徽浮雕与宏伟前阶。

> 充分释放你的建筑美学与结构想象力：以上仅为时代演进脉络启发，屋面层次、庭院动线、塔楼比例、浮雕细节由你自由设计发挥。

## 2. 强制工作流（2D 标准三视图 → 3D 建模 → 双图验收）
1. **先用内置文生图产出制作级建筑设计稿**（存入 `packages/assets-gen/concepts/m15_w2_tc/`）：每座建筑产出「纯色干净底、无强透视畸变」的制作级正立面 + 侧立面 + 等轴 3/4 鸟瞰参考图。
2. **严格对照设计稿在 Blender 5.3.0 建模与烘焙**：
   - 新建独占生成器 `packages/assets-gen/blender/gen_m15_town_centers.py`（支持 CLI `--only` 增量构建，输出至传入目录）。
   - 必须使用 `pbr_craft.py`（已内置 22 种无缝真材质库 + 多尺度法线 + 深缝 AO + 粗糙度/金属度分层）与 `common_utils.py`（WebP 压缩导出）。
   - 贴图分辨率：`dark/feudal/castle` 推荐 `1024px` 或 `2048px`，`imperial` 推荐 `2048px`。
   - 强制保留至少一处醒目且合乎历史的 **`MAT_TEAM_COLOR`** 阵营色材质槽（垂旗、盾徽、仪仗檐布等），严禁大面积纯色塑料涂满屋顶。
3. **面数与尺度合同（严格对齐 `packages/contracts/src/assets.ts`）**：
   - `town_center_west_europe_dark` / `feudal` / `castle`（`building_landmark`，4×4 格）：目标 **`30,000 – 55,000` tris**（硬上限 80,000），X/Z 包络紧贴 `3.6 – 4.0m`，底面中心 `(0, 0, 0)`，+Y 朝上。
   - `town_center_west_europe_imperial`（`building_monument`，4×4 格）：目标 **`55,000 – 90,000` tris**（硬上限 130,000），X/Z 包络 `3.7 – 4.0m`，高度更有帝王威严感。
   - 建筑实体墙脚尽量贴合 `4×4` 逻辑占格边界（内缩控制在 `0.10 – 0.20m` 以内），避免近战贴墙攻击时产生过多视觉空隙。

## 3. 独占文件写入边界（严禁越界）
- **仅允许创建/修改**：
  - `packages/assets-gen/concepts/m15_w2_tc/*`
  - `packages/assets-gen/blender/gen_m15_town_centers.py`
  - 对应 4 个 `.glb`、图标与 `inspect_*.png`（通过 `pnpm assets:build --only ... --skip-previews` 自动生成发布）
- **严禁修改**：`pbr_craft.py`、`common_utils.py`、`asset-catalogue.ts`（已由主控提前接好路由，直接跑 `--only` 即可）以及其他线程的 `gen_m15_*.py`。

## 4. 验收命令
```powershell
pnpm assets:build --only town_center_west_europe_dark,town_center_west_europe_feudal,town_center_west_europe_castle,town_center_west_europe_imperial --skip-previews
pnpm assets:inspect --id town_center_west_europe_dark
pnpm assets:inspect --id town_center_west_europe_feudal
pnpm assets:inspect --id town_center_west_europe_castle
pnpm assets:inspect --id town_center_west_europe_imperial
pnpm assets:validate
```
完成后简洁回报：4 座城镇中心的三角面数、GLB 体积（验证 WebP 压缩）、`assets:validate` 结果与双图自查结论。
