# TASK-072: M9D-2 最后 8 座文明专属特色地标建筑「2D 概念三视图先行 → Blender 5.3.0 精雕重制」（达成 101/101 全库概念大一统！）

## 目标
补全全仓库最后尚未经过「2D 概念三视图先行 → Blender 5.3.0 精雕 → 双图自检」闭环的 **8 座文明专属特色地标建筑**，实现全游戏 **101/101 主模型 + 11 轻量变体 = 100.0% 概念先行精雕大一统**！

## 覆盖资产（8 座，均导出至 `packages/client/public/assets/models/buildings/`，全部 `building_landmark` 预算 ≤ 12,000 tris、建议控在 5,000–8,500 tris 兼顾流畅帧率！）
先用 Codex 内置文生图，按统一 *帝国时代 IV × 纪元 1800* 风格化手绘写实 PBR 基调，为以下 8 座文明招牌建筑各生成 16:9 四视角概念三视图存至 `packages/assets-gen/concepts/<id>_concept.png`，再照图精雕并覆盖导出 `.glb`（底面中心 `(0,0,0)`、`export_yup=True`、`minY=0`、内收 `0.08m` 贴地石缘、醒目 `MAT_TEAM_COLOR`）：
1. `chapter_house`（圣盾王国 · 骑士修会堂 · 3×3）：哥特尖拱礼拜石殿、彩色暖光玫瑰窗（微 `emissive`）、十字盾徽、侧翼马棚拱廊与蓝板岩尖顶；
2. `ovoo_pasture`（苍穹汗国 · 大汗牧栏敖包 · 2×2）：神圣堆石敖包坛插满飘扬五彩/阵营色风马旗与狼尾纛、圆木牧栏与游牧毡篷；
3. `imperial_academy`（玄曜皇朝 · 司天观星台 · 3×3）：朱漆重檐八角阁 + 高台观星台、顶台精雕**青铜浑天仪**（多环金铜星轨）、琉璃瓦翘角与红灯笼（微 `emissive`）；
4. `caravanserai_palace`（新月商邦 · 绿洲大巴扎 · 3×3）：伊斯兰马蹄拱回院、中央鎏金洋葱穹顶与绿松石马赛克、彩色绸缎商棚与香料陶罐；
5. `mead_hall`（霜狼公国 · 英灵长厅 · 3×3）：维京高耸木瓦船形人字大屋脊、两端威武**木雕龙头饰**、外廊彩色圆盾墙与门前暖光火盆（微 `emissive`）；
6. `aqueduct_cistern`（紫宸拜占庭 · 帝国蓄水池 · 2×2）：双层砖石罗马/拜占庭输水拱券、顶部清澈镜面碧蓝蓄水池与紫金柱头；
7. `sun_pyramid`（曦阳神国 · 太阳神金字塔 · 3×3）：三层中美洲阶梯石金字塔、正面宽阔祭祀阶梯、羽蛇栏杆、顶庙**鎏金太阳圆盘**与双座圣火盆（微 `emissive`）；
8. `steam_foundry`（赤铁工坊邦 · 蒸汽鼓风高炉 · 3×3）：厚重红砖铆钉铸铁高炉塔、裸露黄铜咬合齿轮与蒸汽管道、炽热熔炉红光窗（微 `emissive`）与高耸铁烟囱。

## 文件边界（严格零重叠 — 与 Codex 1/3/4/5 零冲突！）
- **允许写**：
  - `packages/assets-gen/concepts/{chapter_house,ovoo_pasture,imperial_academy,caravanserai_palace,mead_hall,aqueduct_cistern,sun_pyramid,steam_foundry}_concept.*`
  - `packages/assets-gen/blender/gen_m8b_civ_landmarks.py`（直接迭代升级为概念驱动精雕版，`< 750` 行；如需可新建 `m9d_landmark_helpers.py`）
  - 覆盖导出上述 8 个 `.glb` 至 `packages/client/public/assets/models/buildings/`
- **严禁写**：其他建筑/单位/自然 `.glb`、`asset-catalogue.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、`packages/client/src/**`、`packages/sim/**`、`tools/**`。
- **严禁自行 `git commit`**。

## 验收命令
```powershell
pnpm assets:inspect --id imperial_academy
pnpm assets:inspect --id sun_pyramid
pnpm assets:inspect --id mead_hall
pnpm assets:inspect --id steam_foundry
pnpm assets:validate
```
