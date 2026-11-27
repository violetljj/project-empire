# TASK-146: M15 四大文明专属 7×7 史诗奇观（玄曜 / 苍穹 / 新月 / 曦阳）

## 目标
彻底告别“八文明共用西欧大教堂奇观”的历史遗留！利用 M15 再次放宽后的 **`building_monument`（目标 `80,000` / 硬上限 `130,000` 三角面）**与 **2048×2048 PBR 贴图图集**，为东亚、草原、绿洲、丛林四大文明铸造 4 座剪影极其大胆、雕饰繁复、辨识度拉满的 7×7 纪念碑级奇观。

## 独占文件边界（严禁修改范围外文件）
- 仅新增/编辑：
  - `packages/assets-gen/concepts/m15_wonder_{east_asia,steppe_nomad,desert_oasis,meso_sun}_concept.png`（**必须先由 Codex 用内置文生图出 2D 多视角概念设计稿**）
  - `packages/assets-gen/blender/gen_m15_wonders_east.py`
  - `packages/assets-gen/blender/m15_wonder_east_parts.py`（如需拆分模块，单文件请控制在 `≤ 450` 行）
- `packages/assets-gen/src/asset-catalogue.ts` 已由主控预先注册路由，**切勿修改 `asset-catalogue.ts`、`contracts` 或客户端源码**。

## 强制闭环流程（2D 概念先行 → 3D 精雕 → 双图自检）
- **第一步（2D 概念先行）**：每座奇观动工建模前，**必须先由 Codex 使用内置文生图生成统一写实历史风格的多视角 2D 概念设计稿**存至 `packages/assets-gen/concepts/m15_<id>_concept.png`，确定宏观剪影、色彩层次、檐角/穹顶/阶梯比例与纹样细节；
- **第二步（高精 3D 建模 + 2048px 贴图）**：严格对照自己生成的 2D 设计稿进行高面数建模与 2048px PBR 贴图实现；
- **第三步（双图对比自检）**：跑完 `pnpm assets:inspect` 后亲眼将 3D 审片卡与 2D 概念稿并排核对，确保高度还原、轮廓震撼无穿模无悬浮！

## 4 座奇观美术设计合同（`7×7` 占地，推荐 `55,000–115,000` 三角面，硬上限 `130,000`）
1. **`wonder_east_asia_imperial`**（玄曜皇朝 · **皇极天坛祈年殿**）：
   - 三层圆形汉白玉须弥座坛台（雕花望柱、石栏板、四向丹陛石阶与龙首螭首排水口）；
   - 朱漆金纹大殿立柱与精美斗拱层；
   - 三重攒尖飞檐宝顶（翠蓝/黛青琉璃瓦 `glazed_tile` + 鎏金宝顶与屋脊兽），周边立仪仗战旗（`MAT_TEAM_COLOR`）与青铜香炉（琥珀发光 `amber` 暖窗/炉火）。
2. **`wonder_steppe_nomad_imperial`**（苍穹汗国 · **大汗金顶斡耳朵万帐圣宫**）：
   - 八角巨石雕花台基与宽阔坡道；
   - 中央宏伟穹顶金帐圣殿（精雕拱肋木架、鎏金刺绣毡幕、金顶弯月/狼首塔尖、织锦门帷 `MAT_TEAM_COLOR`）；
   - 四隅环列精致卫帐、九纛白旄苏鲁锭圣旗阵、青铜奔马雕像与圣火铜盆。
3. **`wonder_desert_oasis_imperial`**（新月商邦 · **智慧宫黄金碧穹圣殿**）：
   - 华丽沙漠大理石与赭石方庭基座，带中央蓝水镜面喷泉池与棕榈/花园点缀；
   - 马蹄形伊万（Iwan）精雕拱廊与几何花窗；
   - 中央巨型碧蓝×鎏金瓜棱洋葱大穹顶 + 四座高耸纤细的宣礼塔（带鎏金阳台与星月尖顶），廊旗与穹带使用 `MAT_TEAM_COLOR`。
4. **`wonder_meso_sun_imperial`**（曦阳神国 · **太阳羽蛇神九阶金字塔**）：
   - 震撼的九层巨石阶梯金字塔（粗砺石灰岩 `masonry`/`stone` + 绿松石/朱红浮雕装饰带 + 黑曜石 `obsidian` 镶边）；
   - 四面陡峭仪式长阶配巨型羽蛇首浮雕扶手；
   - 顶层太阳神双殿、巨大鎏金太阳圆盘神徽、四座燃烧炽金圣火盆（`amber` 自发光）与彩色羽旗（`MAT_TEAM_COLOR`）。

## 工艺与技术红线
- Blender 5.3.0 兼容（遵循 `AGENTS.md` 第 3 节；`1m = 1 tile`，底面中心 `(0,0,0)`，`minY` 贴地 `[-0.15, 0.12]`，`sizeX/Z ≤ 7.35`）。
- 使用升级后的 `pbr_craft.finish_pbr(..., texture_size=2048)`（已内置 `glazed_tile`/`silk`/`gilt_bronze`/`obsidian`/`porphyry`/`marble`/`masonry` 等高质量 PBR 法线+ORM 材质及曲率/高度渐变烘焙 AO），同时给 `MAT_TEAM_COLOR` 保留 UV 与烘焙 AO。
- 支持 `--only <id1,id2>` 增量参数，输出到 `<outdir>/<id>.glb`（参见 `generator_cli.py`）。

## 验收命令（务必全部跑通，不要 git commit）
```powershell
pnpm assets:build --only wonder_east_asia_imperial,wonder_steppe_nomad_imperial,wonder_desert_oasis_imperial,wonder_meso_sun_imperial --skip-previews
pnpm assets:inspect --id wonder_east_asia_imperial
pnpm assets:inspect --id wonder_steppe_nomad_imperial
pnpm assets:inspect --id wonder_desert_oasis_imperial
pnpm assets:inspect --id wonder_meso_sun_imperial
pnpm assets:validate
```
完成后用肉眼查看审片卡确认轮廓震撼无穿模无悬浮，并简洁回报 4 座奇观面数、尺度与验收结果。
