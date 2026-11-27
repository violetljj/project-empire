# TASK-147: M15 四大文明专属 7×7 史诗奇观（圣盾 / 霜狼 / 拜占庭 / 赤铁）

## 目标
为西欧、北欧、拜占庭、赤铁工坊邦四大文明铸造 4 座史诗级 7×7 纪念碑奇观，彻底拉开四大文明后期奇观的建筑美学与视觉张力！使用 M15 再次放宽后的 **`building_monument`（目标 `80,000` / 硬上限 `130,000` 三角面）**与 **2048×2048 PBR 贴图图集**。

## 独占文件边界（严禁修改范围外文件）
- 仅新增/编辑：
  - `packages/assets-gen/concepts/m15_wonder_{west_europe,nordic_viking,byzantine_med,ironforge_guild}_concept.png`（**必须先由 Codex 用内置文生图出 2D 多视角概念设计稿**）
  - `packages/assets-gen/blender/gen_m15_wonders_west.py`
  - `packages/assets-gen/blender/m15_wonder_west_parts.py`（单文件请控制在 `≤ 450` 行）
- `packages/assets-gen/src/asset-catalogue.ts` 已由主控预先注册路由，**切勿修改 `asset-catalogue.ts`、`contracts` 或客户端源码**。

## 强制闭环流程（2D 概念先行 → 3D 精雕 → 双图自检）
- **第一步（2D 概念先行）**：每座奇观动工建模前，**必须先由 Codex 使用内置文生图生成统一写实历史风格的多视角 2D 概念设计稿**存至 `packages/assets-gen/concepts/m15_<id>_concept.png`，敲定宏伟剪影、材质配色、尖塔/木构/穹顶/机械钟楼细节；
- **第二步（高精 3D 建模 + 2048px 贴图）**：严格对照自己的 2D 设计稿进行高面数建模与 2048px PBR 贴图实现；
- **第三步（双图对比自检）**：跑完 `pnpm assets:inspect` 后亲眼将 3D 审片卡与 2D 概念稿并排核对，确保还原度与材质对比达标！

## 4 座奇观美术设计合同（`7×7` 占地，推荐 `55,000–115,000` 三角面，硬上限 `130,000`）
1. **`wonder_west_europe_imperial`**（圣盾王国 · **帝国哥特大圣堂重制版**）：
   - 十字翼殿高耸哥特式大教堂，双层精雕飞扶壁、尖拱肋架、正面精致玫瑰花窗（`amber` 暖金圣光透窗）；
   - 双座对称高耸哥特钟楼 + 中央鎏金镂空尖塔、圣徒壁龛与皇家垂幔旗帜（`MAT_TEAM_COLOR`）。
2. **`wonder_nordic_viking_imperial`**（霜狼公国 · **瓦尔哈拉英灵巨殿**）：
   - 挪威博尔贡木板教堂（Stave Church）融合英灵长厅的震撼多层陡峭焦黑木瓦屋脊（`shingle`/`bark`/`wood`）；
   - 屋脊两端巨大的精雕盘龙船首木雕、主殿外环列维京圆盾长廊（`MAT_TEAM_COLOR` 盾面与旗帜）；
   - 殿前石砌霜岩阶梯、四座巨型发光符文石碑与燃火长明狼首火盆（`amber`）。
3. **`wonder_byzantine_med_imperial`**（紫宸拜占庭 · **圣索菲亚紫穹大圣堂**）：
   - 宏伟方形红白砖石交替主殿 + 巨型帆拱悬浮鎏金大穹顶（底圈一圈高窗 `amber` 暖光）+ 两侧阶梯式半穹顶与小穹群；
   - 帝王斑岩紫石（`porphyry`）巨柱前廊、大理石拱券与双头鹰鎏金顶饰、皇家挂幔（`MAT_TEAM_COLOR`）。
4. **`wonder_ironforge_guild_imperial`**（赤铁工坊邦 · **帝国星盘大钟楼与蒸汽穹顶圣炉**）：
   - 工业时代早期机械奇迹：铆接黑铸铁（`cast_iron`）与青铜（`gilt_bronze`）骨架支撑的巨型拱肋穹顶大厅；
   - 正面高耸的帝国天文钟楼，镶嵌巨大鎏金机械齿轮表盘与外露传动齿环；
   - 两侧对称工业高炉烟囱与炽热熔炉透光格栅（`amber` 熔火辉光）、蒸汽压力铜管与工坊纹章锦旗（`MAT_TEAM_COLOR`）。

## 工艺与技术红线
- Blender 5.3.0 兼容（`1m = 1 tile`，底面中心 `(0,0,0)`，`minY ∈ [-0.15, 0.12]`，`sizeX/Z ≤ 7.35`）。
- 使用升级后的 `pbr_craft.finish_pbr(..., texture_size=2048)`（已内置 `porphyry`/`cast_iron`/`gilt_bronze`/`glazed_tile`/`marble`/`masonry` 等高质量 PBR 材质及曲率/高度渐变 AO）。
- 支持 `--only <id1,id2>` 增量参数，输出到 `<outdir>/<id>.glb`。

## 验收命令（务必全部跑通，不要 git commit）
```powershell
pnpm assets:build --only wonder_west_europe_imperial,wonder_nordic_viking_imperial,wonder_byzantine_med_imperial,wonder_ironforge_guild_imperial --skip-previews
pnpm assets:inspect --id wonder_west_europe_imperial
pnpm assets:inspect --id wonder_nordic_viking_imperial
pnpm assets:inspect --id wonder_byzantine_med_imperial
pnpm assets:inspect --id wonder_ironforge_guild_imperial
pnpm assets:validate
```
完成后肉眼检查 4 张审片卡确认轮廓、材质对比与阵营色无缺陷，并简洁回报面数、尺度与验收结果。
