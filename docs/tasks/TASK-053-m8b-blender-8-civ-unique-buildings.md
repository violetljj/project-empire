# TASK-053: M8B Blender 5.3.0 工厂 B（8 大文明专属特色建筑 = 8 件标志性地标 PBR `.glb`）

## 目标
用本机 Blender 5.3.0 (`F:\SteamLibrary\steamapps\common\Blender\blender.exe`) + `pbr_craft.py` 旗舰手绘 PBR 工艺，打造 **8 大文明各自最具文化辨识度的专属特色建筑**（共 **8 件** `.glb`），让每个文明从黑暗/封建时代起在战场上一眼就能认出完全不同的建筑文化奇观！

## 文件边界（严格零重叠）
- **允许写**：
  - `packages/assets-gen/blender/gen_m8b_civ_landmarks.py`（新建）
  - 直接覆盖导出以下 **8 个 `.glb`** 至 `packages/client/public/assets/models/buildings/`：
    1. `chapter_house.glb`（圣盾王国 · 3×3，≤ 8,500 tris）
    2. `ovoo_pasture.glb`（苍穹汗国 · 2×2，≤ 6,500 tris）
    3. `imperial_academy.glb`（玄曜皇朝 · 3×3，≤ 8,500 tris）
    4. `caravanserai_palace.glb`（新月商邦 · 3×3，≤ 8,500 tris）
    5. `mead_hall.glb`（霜狼公国 · 3×3，≤ 8,500 tris）
    6. `aqueduct_cistern.glb`（紫宸拜占庭 · 2×2，≤ 6,500 tris）
    7. `sun_pyramid.glb`（曦阳神国 · 3×3，≤ 8,500 tris）
    8. `steam_foundry.glb`（赤铁工坊邦 · 3×3，≤ 8,500 tris）
- **严禁写**：`asset-catalogue.ts`、`build-assets.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、`packages/sim/**`、`packages/client/src/**`、以及 Codex 2 的 10 个 `.glb`。
- **严禁自行 `git commit`**。

## 8 大地标美术设计规格（全配 `MAT_TEAM_COLOR` 与自然石缘贴地底基）
1. **`chapter_house`（圣盾 · 骑士修会堂 · 3×3）**：哥特式尖拱石殿、彩色玫瑰花窗（暖光微 `emissive`）、门口十字盾徽与长枪架、侧翼骑兵马棚拱廊、深蓝板岩尖顶配金色十字尖塔。
2. **`ovoo_pasture`（苍穹 · 大汗牧栏敖包 · 2×2）**：中央神圣堆石敖包坛插满飘扬五彩/阵营色风马旗与狼尾纛、半圆形原木羊圈栅栏与草垛水槽、游牧毡篷。
3. **`imperial_academy`（玄曜 · 司天观星台 · 3×3）**：朱漆重檐八角楼阁 + 高台观星平台，顶台矗立一座精雕**青铜浑天仪**（多环金铜星轨！），台阶配石狮/琉璃瓦翘角与红灯笼。
4. **`caravanserai_palace`（新月 · 绿洲大巴扎 · 3×3）**：中亚伊斯兰拱廊回院、中央鎏金洋葱穹顶与绿松石釉面马赛克、院角彩色绸缎商棚、香料陶罐与椰枣树荫。
5. **`mead_hall`（霜狼 · 英灵长厅 · 3×3）**：维京高耸木瓦船形人字屋顶、屋脊两端威武**木雕龙头饰**、外廊整齐悬挂一排彩色圆盾墙、门前熊熊温暖火盆（微 `emissive`）与图腾柱。
6. **`aqueduct_cistern`（紫宸 · 帝国蓄水池 · 2×2）**：宏伟罗马/拜占庭双层砖石输水拱券、顶部碧蓝清澈蓄水池面（镜面高光水体！）与石雕出水口、拜占庭紫金纹饰柱头。
7. **`sun_pyramid`（曦阳 · 太阳神金字塔 · 3×3）**：三层玛雅/阿兹特克阶梯石金字塔、正面宽阔祭祀石阶与羽蛇神柱栏、顶端神庙与灼热**鎏金太阳圆盘**+双座圣火盆（微 `emissive`）。
8. **`steam_foundry`（赤铁 · 蒸汽鼓风高炉 · 3×3）**：厚重红砖与铆钉铸铁高炉塔、裸露巨型黄铜咬合齿轮与管道、炽热熔炉红光窗口（微 `emissive`）、高耸铁烟囱与矿车铁轨！

## 强制校验
- 所有 8 座建筑底面中心 `(0, 0, 0)`、`export_yup=True`、`MAT_TEAM_COLOR` 清晰可读、尺度与 2×2 / 3×3 占地精准匹配；
- 自检全部 8 个 `.glb` 生成成功、面数与包围盒 100% 达标！
