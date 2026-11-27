# TASK-115: M11-W3 Blender 5.3.0 兵种建筑大扩编总厂（20 件高模 + 20 图标 → 180/180 GLB PASS）

- **负责人**：Codex 2（Blender 5.3.0 美术管线，`F:\SteamLibrary\steamapps\common\Blender\blender.exe`）
- **严格文件写入边界（零重叠）**：
  - 仅允许修改/新增：
    - `packages/assets-gen/blender/gen_m11w3_roster.py` + 拆分模块 `m11w3_generic.py`, `m11w3_civ_buildings.py`, `m11w3_civ_units.py`（每文件 `≤ 450` 行，复用现有 `pbr_craft.py`、`m11_ships.py`、1:6 角色骨架与动画工具）
    - `packages/assets-gen/src/{asset-catalogue.ts,build-assets.ts}`
    - `packages/client/public/assets/{models/**,icons/**,manifest.json}`
    - `packages/assets-gen/previews/**`
  - **严禁触碰**：`packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`packages/client/src/**`。

---

## 核心交付：20 件高辨识度 Blender 5.3.0 PBR 模型 + 128×128 透明图标（全库 160 → 180 GLB）

> 全部严格遵守 Blender 5.3.0 规范（Principled BSDF 5.x 端口名、Apply Transform 底面中心 `(0,0,0)`、`export_yup=True`、醒目 `MAT_TEAM_COLOR` 阵营色面片确保 0.5 秒分清蓝红、单位含标准动画轨 `Idle/Walk/Attack/Death` 或战船 `Idle/Move/Attack/Death`）。

### A. 3 座新通用建筑（`models/buildings/`，分类 `building_standard`）
1. **`war_camp`**（前线军帐，`2×2` ≈ `1.95×1.90×1.95m`）：木栅营地 + 主帅大帐 + 醒目 `MAT_TEAM_COLOR` 军旗与武器架。
2. **`treasury_vault`**（帝国国库，`3×3` ≈ `2.85×2.55×2.85m`）：厚重切石金库主殿 + 铁包拱门 + 鎏金穹顶饰带 + 阵营旗帜。
3. **`stone_bastion`**（重型棱堡，`3×3` ≈ `2.90×3.85×2.90m`）：八角星形石砌重型炮堡 + 悬挑垛口 + 双层炮窗与阵营主旗。

### B. 3 种新通用兵种（`models/units/`）
4. **`shield_swordsman`**（重盾剑士，`infantry`）：宽大鸢形金属包边阵营色重盾（极大 `MAT_TEAM_COLOR` 面积！）+ 板鳞甲 + 长剑。
5. **`halberdier`**（重戟禁卫，`infantry`）：高耸寒铁长戟（勾斧+长枪刃极易辨认）+ 阔檐钢盔 + 阵营披风肩甲。
6. **`hussar_raider`**（轻翼骠骑，`cavalry_siege`）：骏马轻骑 + 极具辨识度的双翼羽饰背甲 + 阵营色马衣 + 弯刀。

### C. 6 种新文明特色兵种 & 4 大海上旗舰（`models/units/`）
7. **`royal_longbowman`**（圣盾王国 · 皇家重长弓，`infantry`）：高于人身的紫杉巨长弓 + 圣盾罩袍披风（`MAT_TEAM_COLOR`）+ 钢盔箭筒。
8. **`organ_gun`**（赤铁工坊邦 · 风琴连发火炮，`cavalry_siege`）：重木炮车双轮 + 5 根并列黄铜/铁铸连发炮管扇面排布 + 炮盾阵营徽记。
9. **`viking_longboat`**（霜狼公国 · 维京龙头长船，`cavalry_siege`，`~1.25×1.85×3.10m`）：修长双尖维京长船 + 昂扬雕刻龙头船首 + 船舷一排彩绘圆盾 + 大张条纹 `MAT_TEAM_COLOR` 方帆！
10. **`treasure_junk`**（玄曜皇朝 · 郑和巨型宝船，`hero_elite`，`~1.85×2.85×3.85m`）：宏伟东方多桅福船巨舰 + 高翘楼船艉楼 + 三张折扇肋骨 `MAT_TEAM_COLOR` 硬帆 + 船舷火炮！
11. **`mamluk_dhow`**（新月商邦 · 新月商战帆船，`cavalry_siege`，`~1.20×2.30×2.95m`）：优雅流线型阿拉伯三角帆船 + 巨大斜桁大三角 `MAT_TEAM_COLOR` 风帆 + 鎏金弯月船首饰。
12. **`dromon_fire_ship`**（紫宸拜占庭 · 拜占庭喷火德罗蒙，`hero_elite`，`~1.35×2.15×3.25m`）：紫金双帆桨战舰 + 船首标志性鎏金铜狮/龙口希腊火喷射管 + 紫金阵营纹饰大帆！

### D. 8 座新文明第 2 特色建筑（`models/buildings/`，分类 `building_standard`）
13. **`jousting_arena`**（圣盾 · 皇家比武场，`3×3`）：带阵营帷幔的木石观礼台 + 决斗长枪围栏沙场 + 双骑士旗杆。
14. **`khan_ger_fort`**（苍穹 · 金帐行营，`3×3`）：华丽大型金顶大汗穹庐主帐 + 环绕毛毡副帐 + 狼尾纛旗与 `MAT_TEAM_COLOR` 帐帷。
15. **`pagoda_beacon`**（玄曜 · 烽火宝塔，`2×2` ≈ `1.95×3.95×1.95m`）：三层八角飞檐青瓦中国古塔 + 塔顶铜刹与朱红阵营幡旗。
16. **`madrasa_dome`**（新月 · 智慧学宫，`3×3`）：蓝金马赛克洋葱主穹顶 + 双尖宣礼小塔 + 马蹄形石拱庭院与阵营锦旗。
17. **`runestone_circle`**（霜狼 · 英灵符阵，`2×2`）：环列巨型雕刻北欧符文巨石阵 + 中央熊熊圣火祭坛 + 阵营狼首战旗。
18. **`theodosian_bastion`**（拜占庭 · 狄奥多西重堡，`3×3` ≈ `2.90×3.95×2.90m`）：标志性红砖白石条纹三层拜占庭棱堡 + 拱券穹顶 + 紫金 `MAT_TEAM_COLOR` 旗帜。
19. **`obsidian_forge`**（曦阳 · 黑曜石神坛，`2×2`）：阶梯黑石羽蛇神台 + 炽热熔金黑曜石火盆 + 阵营羽饰战旗。
20. **`iron_rail_depot`**（赤铁 · 蒸汽铁道矿站，`3×3`）：铆钉红砖机车矿仓 + 高耸铁烟囱与蒸汽铜管 + 轨道矿车与阵营厂旗。

---

## 验收标准与必跑命令
1. 增量导出全部 20 件新资产并安全合并 `manifest.json`（保留原 160 件完好无损）：
   ```bash
   pnpm assets:build --only war_camp,treasury_vault,stone_bastion,shield_swordsman,halberdier,hussar_raider,royal_longbowman,organ_gun,viking_longboat,treasure_junk,mamluk_dhow,dromon_fire_ship,jousting_arena,khan_ger_fort,pagoda_beacon,madrasa_dome,runestone_circle,theodosian_bastion,obsidian_forge,iron_rail_depot --skip-previews
   pnpm assets:validate
   ```
   - 确认 `assets:validate` 全库 **180/180 GLB PASS**！
2. 渲染 6 张代表性审片卡（含实机镜头蓝红阵营对照）：
   ```bash
   pnpm assets:inspect --id treasure_junk
   pnpm assets:inspect --id viking_longboat
   pnpm assets:inspect --id dromon_fire_ship
   pnpm assets:inspect --id organ_gun
   pnpm assets:inspect --id pagoda_beacon
   pnpm assets:inspect --id stone_bastion
   ```
3. 严守 `AGENTS.md` 红线：不触碰其他模块代码、新增脚本每文件 `≤ 450` 行、无临时文件残留。
