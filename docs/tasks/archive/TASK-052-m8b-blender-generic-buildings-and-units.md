# TASK-052: M8B Blender 5.3.0 工厂 A（4 通用新建筑 + 6 新兵种 = 10 件旗舰 PBR `.glb`）

## 目标
用本机 Blender 5.3.0 (`F:\SteamLibrary\steamapps\common\Blender\blender.exe`) + `pbr_craft.py` 旗舰手绘 PBR 工艺，制作 M8B 新增的 **4 座通用功能建筑 + 6 类新兵种**（共 **10 件** `.glb`），高辨识度剪影、带 `MAT_TEAM_COLOR` 与完整单位动画轨。

## 文件边界（严格零重叠）
- **允许写**：
  - `packages/assets-gen/blender/gen_m8b_generic_pack.py`（新建）
  - 直接覆盖导出以下 **10 个 `.glb`**：
    - 建筑（`packages/client/public/assets/models/buildings/`）：
      1. `granary.glb`（2×2，≤ 6,500 tris）
      2. `guild_hall.glb`（3×3，≤ 8,000 tris）
      3. `arsenal.glb`（3×3，≤ 8,000 tris）
      4. `keep_tower.glb`（2×2，≤ 7,500 tris）
    - 单位（`packages/client/public/assets/models/units/`，均含 `idle, walk, attack, death` 动画 + `MAT_TEAM_COLOR`）：
      5. `heavy_crossbowman.glb`（步兵，≤ 2,800 tris）
      6. `camel_rider.glb`（骑乘，≤ 5,400 tris）
      7. `hand_cannoneer.glb`（步兵，≤ 2,800 tris）
      8. `petard.glb`（步兵，≤ 2,800 tris）
      9. `eagle_scout.glb`（步兵，≤ 2,800 tris）
      10. `nomad_horse_archer.glb`（骑乘，≤ 5,400 tris）
- **严禁写**：`asset-catalogue.ts`、`build-assets.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、`packages/sim/**`、`packages/client/src/**`、以及 Codex 3 的 8 座文明专属建筑 `.glb`。
- **严禁自行 `git commit`**。

## 建模工艺与辨识度规格
1. **`granary`（皇家粮仓 · 2×2）**：架空防潮石墩底座、厚重木构储粮筒仓、金黄麦捆与敞开谷袋货棚、阵营色檐幡，底面自然贴地石缘。
2. **`guild_hall`（工匠行会 · 3×3）**：精致半木结构中世纪商会大厅、拱券门廊、鎏金齿轮/天平招牌、陈列商货木箱与工匠长桌、暖光铅框窗（微 `emissive`）。
3. **`arsenal`（皇家兵工厂 · 3×3）**：厚石砖火药工坊、铁烟囱与铸炮支架、门口陈列青铜炮管与黑火药木桶、红色警示旗与铁艺炉窗。
4. **`keep_tower`（要塞箭堡 · 2×2）**：厚重方形石砌重型堡楼、四隅突角堞口、双重箭孔与悬挑投石口、蓝色陡坡石板顶与高挑阵营战旗（远比 1×1 哨塔宏伟、精悍于 4×4 城堡！）。
5. **`heavy_crossbowman`（重甲劲弩手）**：钢盔 + 胸板半甲 + 背后的木质大型拒箭盾（Pavise）+ 双手重型钢臂十字弩。
6. **`camel_rider`（轻装骆驼骑兵）**：灵动单峰沙漠骆驼 + 轻便头巾护甲骑士、绣纹鞍毯（`MAT_TEAM_COLOR`）与弯刀圆盾。
7. **`hand_cannoneer`（火绳枪手）**：宽檐铁盔（Morion/铁帽）+ 皮胸甲 + 交叉火药弹带 + 长筒青铜火绳枪（带点火绳微芒）。
8. **`petard`（攻城爆破手）**：戴防爆皮帽的健硕工兵、双手抱举绑满铁箍并冒着火花引信（微 `emissive`）的巨型黑火药桶，奔跑剪影一眼可辨！
9. **`eagle_scout`（鹰羽斥候 · 曦阳神国）**：华丽翠绿×赤金雄鹰羽冠头饰、背后张开的鹰翼羽饰、黑曜石战棍与彩羽轻盾、灵动前倾奔跑姿态！
10. **`nomad_horse_archer`（游牧轻弓骑 · 苍穹汗国）**：轻快草原骏马 + 尖顶皮毛游牧帽、轻革马甲、马背反曲短弓与腰间箭袋。

## 强制校验
- 遵循 Blender 5.3.0 标准 Principled BSDF 端口、底面几何中心 `(0, 0, 0)`、`export_yup=True`、`MAT_TEAM_COLOR` 阵营色槽与 `pbr_craft.py` 材质烘焙；
- 运行快速脚本或自检确认 10 个 `.glb` 均非空、面数/包围盒/minY=0/动画轨 100% 达标！
