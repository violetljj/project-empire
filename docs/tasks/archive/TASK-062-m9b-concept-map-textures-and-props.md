# TASK-062: M9B-3 地图地貌贴图（6 张 1024px）与场景生态道具（9 件）概念大升级

## 目标
响应玩家「地图资产也需要优化升级」的重点需求，严格执行「2D 概念风格板先行 → 高精手绘 PBR 生成 → 审片自检」闭环，全面跃升大地图最底层、覆盖全屏 80% 视觉面积的 **6 张 1024×1024 无缝地貌贴图** 与 **9 件地图生态/活体道具**！

## 覆盖资产

### A. 6 张 1024×1024 无缝手绘风格化 PBR 地貌贴图 (`packages/client/public/assets/textures/`)
先用 Codex 内置文生图生成统一画风（*帝国时代 IV × 纪元 1800* 暖调明快手绘写实，高微纹理层次、严禁平铺重复斑点感）的 **6 大地貌材质风格参考板** 存至 `packages/assets-gen/concepts/biome_textures_concept.png`，再升级 `packages/assets-gen/blender/gen_terrain.py` 并重新导出全部 6 张无缝 1024×1024 PNG：
1. `grass.png`：丰富笔触的翠绿/暖嫩绿草甸，自然草簇明暗层次，彻底消除生硬网格/大块脏斑；
2. `meadow_flowers.png`：自然错落的三叶草、细碎雏菊、蒲公英与野花草甸；
3. `dirt_path.png`：温润压实黄土官道，细腻镶嵌碎砾石、车辙压痕与柔和土缘；
4. `cliff_rock.png`：锋利分明的地质层理峭壁岩面，裂隙含青苔微缀；
5. `shallow_sand.png`：自然风吹细波纹暖金沙漠与河滩细沙；
6. `snow.png`：轻柔风蚀雪脊、冷蓝背光微阴影与细腻晶粒雪原。

### B. 9 件地图生态与活体场景道具 (`packages/client/public/assets/models/props/`，均 ≤ 2,400 tris)
先用 Codex 内置文生图生成统一概念参考图（如 `prop_bridge_wood_concept.png`、`prop_ecology_props_concept.png`、`prop_living_carry_concept.png` 存至 `packages/assets-gen/concepts/`），再用 Blender 5.3.0 + `pbr_craft.py` 精雕并导出至 `packages/client/public/assets/models/props/`（全部 `minY ≈ 0`、底面中心 `(0,0,0)`、`export_yup=True`）：
1. `prop_bridge_wood.glb`（2×2 浅滩拱桥）：拱形厚重木梁石墩古桥、雕木栏杆、桥头石柱与暖光小灯笼（微 `emissive`）；
2. `prop_rock_cluster.glb`（1.4×1.4）：层叠风化苔藓巨岩群，棱角自然有机；
3. `prop_flowers_grass.glb`（1×1）：舒展野花、蕨叶与草簇装饰，用于打破纯平草地；
4. `prop_tree_stump.glb`（1×1）：细腻年轮切面、盘根与零星木屑/林间小蘑菇；
5. `prop_scaffold_frame.glb`（2×2）：精工中世纪建造脚手架、绑绳木梯与吊索滑轮；
6. `prop_carry_wood.glb` / `prop_carry_gold.glb` / `prop_carry_stone.glb` / `prop_carry_food.glb`（4 件村民携物，0.6×0.6）：绑麻绳原木捆、闪亮金矿块皮袋、凿方石料捆、满载金麦与浆果的编织篮。

## 文件边界（严格零重叠 — 与 Codex 1/3/4/5 零冲突！）
- **允许写**：
  - `packages/assets-gen/concepts/{biome_textures,prop_bridge_wood,prop_ecology_props,prop_living_carry}_concept.*`
  - `packages/assets-gen/blender/gen_terrain.py`
  - `packages/assets-gen/blender/gen_m9b_map_props.py`（新建，`< 750` 行）
  - 覆盖导出 6 张贴图 `packages/client/public/assets/textures/{grass,meadow_flowers,dirt_path,cliff_rock,shallow_sand,snow}.png`
  - 覆盖导出 9 个道具 `packages/client/public/assets/models/props/{prop_bridge_wood,prop_rock_cluster,prop_flowers_grass,prop_tree_stump,prop_scaffold_frame,prop_carry_wood,prop_carry_gold,prop_carry_stone,prop_carry_food}.glb`
- **严禁写**：`nature/**`、`units/**`、`buildings/**`、`asset-catalogue.ts`、`build-assets.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 验收命令
```powershell
pnpm assets:inspect --id prop_bridge_wood
pnpm assets:inspect --id prop_rock_cluster
pnpm assets:inspect --id prop_scaffold_frame
pnpm assets:validate
```
- 务必亲眼打开检查 6 张 1024px 贴图无接缝、无刺眼重复斑块，以及 `prop_bridge_wood` 等道具审片卡质感达标！
