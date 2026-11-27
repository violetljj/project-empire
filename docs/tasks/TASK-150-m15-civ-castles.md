# TASK-150: M15 八大文明专属 5×5 宏伟城堡群（彻底告别一模通用！）

## 目标
彻底打破“八文明共建西欧石堡”的建筑同质化！利用 M15 再次放宽后的 **`building_landmark`（目标 `48,000` / 硬上限 `80,000` 三角面）**与 **1024×1024 高精 PBR 贴图**，为全部 8 大文明铸造 8 座风格截然不同、雕饰考究、一眼能认出文明归属的 5×5 宏伟城堡要塞！

## 独占文件边界（严禁修改范围外文件）
- 仅新增/编辑：
  - `packages/assets-gen/concepts/m15_castle_*_concept.png`（**必须先由 Codex 用内置文生图出 8 座城堡的 2D 多视角概念设计稿**）
  - `packages/assets-gen/blender/gen_m15_civ_castles.py`
  - `packages/assets-gen/blender/m15_castle_parts_a.py`（前 4 座城堡部件）
  - `packages/assets-gen/blender/m15_castle_parts_b.py`（后 4 座城堡部件）
  - 每个 Python 文件请保持职责清晰且 `≤ 450` 行。
- `packages/assets-gen/src/asset-catalogue.ts` 已由主控预先注册全部 8 座城堡，**切勿修改 `asset-catalogue.ts`、`contracts` 或客户端源码**。

## 强制闭环流程（2D 概念先行 → 3D 精雕 → 双图自检）
- **第一步（2D 概念先行）**：动工建模前，**必须先由 Codex 使用内置文生图为 8 大文明城堡产出大胆迥异的 2D 多视角概念设计稿**存至 `packages/assets-gen/concepts/m15_<id>_concept.png`，确保 8 座城堡剪影、屋顶、砌墙与城防符号一眼区分文明；
- **第二步（高精 3D 建模 + 1024px PBR 贴图）**：严格对照自己的 2D 概念稿进行 `26k/44k` 面高精建模与 1024px 精绘 PBR 贴图实现；
- **第三步（双图对比验收）**：跑完 `pnpm assets:inspect` 后亲眼将 3D 审片卡与 2D 概念稿并排核对，确保高度还原！

## 8 座文明专属 5×5 城堡设计合同（推荐 `35,000–70,000` 三角面，硬上限 `80,000`）
1. **`castle_west_europe_castle`**（圣盾王国 · **西欧诺曼-哥特主楼石堡**）：四座圆形角塔配陡峭板岩尖顶、中央高耸主城楼（Keep）、吊闸铁栅城门、护城垛口与长幅阵营垂旗（`MAT_TEAM_COLOR`）。
2. **`castle_east_asia_castle`**（玄曜皇朝 · **明宋重檐敌楼瓮城堡**）：高大收分青砖包城台与半月形瓮城门洞、城台之上宏伟的朱柱重檐歇山顶主城楼与四角角楼（琉璃瓦 `glazed_tile` 飞檐 + 鎏金脊兽 + 门匾战旗 `MAT_TEAM_COLOR`）。
3. **`castle_steppe_nomad_castle`**（苍穹汗国 · **汗廷石台大牙帐要塞**）：粗犷石木夯土八角环墙与木栅角望楼、中央抬升石台上的巨型鎏金战帐指挥大营、环列狼头铜纛旗杆与战鼓火坛（`MAT_TEAM_COLOR`）。
4. **`castle_desert_oasis_castle`**（新月商邦 · **阿尔卡萨绿洲堡垒**）：暖赭石厚重斜坡堡墙与锯齿阶梯雉堞、双马蹄形拱门主门楼、碧蓝×鎏金釉面穹顶中枢塔与四角方碉楼（`MAT_TEAM_COLOR` 挂毯与旗幡）。
5. **`castle_nordic_viking_castle`**（霜狼公国 · **霜岩维京木石巨堡**）：厚重寒岩巨石基墙、其上挺拔的焦黑原木陡坡箭楼与中央大领主长厅、龙首木雕屋脊、整排挂盾女墙（`MAT_TEAM_COLOR` 圆盾与旗帜）与燃火铁盆（`amber`）。
6. **`castle_byzantine_med_castle`**（紫宸拜占庭 · **狄奥多西红白砖层巨堡**）：标志性拜占庭红砖+浅石交替条纹砌墙、厚重八角形主碉堡配拱券长窗、红瓦小穹顶城防礼拜塔与紫金旗帜（`MAT_TEAM_COLOR`）。
7. **`castle_meso_sun_castle`**（曦阳神国 · **黑曜石太阳神要塞**）：雄伟阶梯石筑要塞平台、巨石羽蛇浮雕门廊、四座带锯齿石冠的角哨台、顶层黑曜石神武殿与燃烧金焰火盆（`amber`）及彩色羽旗（`MAT_TEAM_COLOR`）。
8. **`castle_ironforge_guild_castle`**（赤铁工坊邦 · **铸铁星形棱堡与黄铜蒸汽炮垒**）：棱角锐利的低矮厚重星形石铁棱堡基座、铆接黑铸铁（`cast_iron`）装甲壁垒、顶部旋转黄铜（`gilt_bronze`）穹顶重炮塔、蒸汽烟囱与工业熔炉透光口（`amber`）及工坊旗帜（`MAT_TEAM_COLOR`）。

## 工艺与技术红线
- Blender 5.3.0 兼容（`1m = 1 tile`，底面中心 `(0,0,0)`，`minY ∈ [-0.15, 0.12]`，`sizeX/Z ≤ 5.35`）。
- 全面应用升级后的 `pbr_craft.finish_pbr(..., texture_size=1024)`，善用 `masonry`/`glazed_tile`/`porphyry`/`obsidian`/`cast_iron`/`gilt_bronze`/`shingle`/`wood` 等不同材质对比，杜绝单调灰块，给 `MAT_TEAM_COLOR` 保留 UV 与烘焙 AO。
- 支持 `--only <id1,id2>` 增量参数，输出到 `<outdir>/<id>.glb`。

## 验收命令（务必全部跑通，不要 git commit）
```powershell
pnpm assets:build --only castle_west_europe_castle,castle_east_asia_castle,castle_steppe_nomad_castle,castle_desert_oasis_castle,castle_nordic_viking_castle,castle_byzantine_med_castle,castle_meso_sun_castle,castle_ironforge_guild_castle --skip-previews
pnpm assets:inspect --id castle_east_asia_castle
pnpm assets:inspect --id castle_desert_oasis_castle
pnpm assets:inspect --id castle_nordic_viking_castle
pnpm assets:inspect --id castle_ironforge_guild_castle
pnpm assets:validate
```
完成后肉眼检查审片卡确认 8 座城堡风格鲜明迥异、无穿模无悬浮，简洁回报 8 座城堡面数、尺度与验收结果。
