# TASK-156 — M15-W2 核心民居、兵营与石城防线高精重制（7 座高频建筑）

## 1. 目标与视觉方向
使用已落地的 **22 种 1024px 实拍级无缝 PBR 材质库（`pbr_craft.py`）+ WebP GLB 压缩（`common_utils.py`）**，重制对局中铺设密度最高、最影响基地整体真实感的 **7 座西欧核心建筑与城防组件**：
- **`house_west_europe_feudal`**（2×2）：粗石基座 + 半木结构白灰墙、斜撑梁柱、厚重瓦顶、烟囱、木柴棚与窗台生活细节；
- **`house_west_europe_castle`**（2×2）：双层陡坡石板瓦联排石木市民宅、石拱门廊、老虎窗、铁艺挂灯与挂旗；
- **`barracks_west_europe_feudal`**（3×3）：石木围墙军营、兵器架/靶桩/演武庭院、铁锻屋脊与醒目军旗；
- **`barracks_west_europe_castle`**（3×3）：重石砌防卫兵营堡院、箭垛角塔、锻造铁栅拱门、长枪盾架与战旗；
- **`stone_wall`**（1×1）：厚实模块化砌石城墙段——真实斜坡墙脚、顶层马道与深切垛口、箭孔、石雕排水嘴，**两端接口严丝合缝便于连续拼接**；
- **`stone_gate`**（1×1）：双塔挟持式石砌城门楼——真实铁条吊闸（Portcullis）、石拱门洞、门顶垛口与两侧阵营垂旗；
- **`watch_tower_feudal`**（1×1）：石砌高耸瞭望箭塔——底座收分石台、悬挑木石堞楼（Machicolation）、窄箭窗、陡坡尖顶与哨旗。

> 充分释放你的建筑比例与细节创造力，让 7 座建筑形成高度统一的中世纪真实材质语言（粗石、灰泥、橡木、石板瓦、锻铁），同时保持每座建筑在俯视 RTS 镜头下一眼可辨的轮廓差异。

## 2. 强制工作流（2D 标准三视图 → 3D 建模 → 双图验收）
1. **先用内置文生图产出制作级建筑设计稿**（存入 `packages/assets-gen/concepts/m15_w2_core_buildings/`）：纯色干净底、无强透视畸变的标准立面 + 等轴 3/4 鸟瞰参考图。
2. **严格对照设计稿在 Blender 5.3.0 建模与烘焙**：
   - 新建独占生成器 `packages/assets-gen/blender/gen_m15_core_buildings.py`（支持 `--only` 增量导出）。
   - 必须使用 `pbr_craft.py` 与 `common_utils.py`（WebP 压缩）。
   - 保留清晰合理的 **`MAT_TEAM_COLOR`** 阵营色部件（门旗、盾徽、檐布等），严禁整片屋顶纯色块塑料化。
3. **面数与尺度合同（`building_standard`，硬上限 45,000）**：
   - `house_west_europe_feudal / castle`（2×2）：目标 **`16,000 – 28,000` tris**，X/Z 紧贴 `1.75 – 1.95m`；
   - `barracks_west_europe_feudal / castle`（3×3）：目标 **`26,000 – 40,000` tris**，X/Z 紧贴 `2.70 – 2.95m`；
   - `stone_wall`（1×1）：目标 **`8,000 – 15,000` tris**（大量城墙实例化需要保持轻快流畅），X/Z 紧贴 `1.00m` 对齐拼接；
   - `stone_gate` / `watch_tower_feudal`（1×1）：目标 **`16,000 – 28,000` tris**，X/Z 紧贴 `0.95 – 1.00m`；
   - 底面中心 `(0, 0, 0)`，+Y 朝上，无浮空。

## 3. 独占文件写入边界（严禁越界）
- **仅允许创建/修改**：
  - `packages/assets-gen/concepts/m15_w2_core_buildings/*`
  - `packages/assets-gen/blender/gen_m15_core_buildings.py`
  - 对应 7 个 `.glb`、图标与 `inspect_*.png`（通过 `pnpm assets:build --only ... --skip-previews` 生成）
- **严禁修改**：`pbr_craft.py`、`common_utils.py`、`asset-catalogue.ts`（已由主控提前接好路由）及其他线程脚本。

## 4. 验收命令
```powershell
pnpm assets:build --only house_west_europe_feudal,house_west_europe_castle,barracks_west_europe_feudal,barracks_west_europe_castle,stone_wall,stone_gate,watch_tower_feudal --skip-previews
pnpm assets:inspect --id house_west_europe_castle
pnpm assets:inspect --id barracks_west_europe_castle
pnpm assets:inspect --id stone_gate
pnpm assets:inspect --id watch_tower_feudal
pnpm assets:validate
```
完成后简洁回报：7 座建筑三角面数、GLB 体积、`assets:validate` 结果与双图对比结论。
