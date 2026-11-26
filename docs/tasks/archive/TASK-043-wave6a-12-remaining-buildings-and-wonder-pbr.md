# TASK-043: 3D 资产 Wave 6A（全库大一统）— 剩余 12 栋建筑与世界奇观次世代 PBR 精雕

- **负责线程**：Codex 1（本轮作为 3 路并行 Blender 5.3.0 精雕工厂的 **建筑与奇观组**！）
- **目标**：全仓库 83 件 3D 模型中已有 50 件（Wave 1–5）升级到 `pbr_craft.py` 次世代 PBR 水准；本工单负责将**剩余全部 12 栋旧版建筑**一次性升维到与 Wave 1–5 齐平的电影级品质（参考 `gen_royal.py`、`gen_wave3_houses.py`、`gen_wave4_civic.py`、`gen_wave5_eastern.py` 及 `pbr_craft.py` 风格——Albedo + Normal + Roughness/Metallic + AO + Smooth/Bevel + 暖光自发光窗 + 清晰 `MAT_TEAM_COLOR`）！
- **严格文件边界（零重叠，3 路并行绝不互相踩踏）**：
  - 允许新增：`packages/assets-gen/blender/gen_wave6_royal_ages.py`, `packages/assets-gen/blender/gen_wave6_barracks_palisade.py`, `packages/assets-gen/blender/gen_wave6_civ_houses.py`
  - 允许覆写输出：仅限下面清单中这 **12 个** `.glb` 文件（`packages/client/public/assets/models/buildings/<id>.glb`）
  - **严禁修改**：`packages/assets-gen/src/**`, `packages/assets-gen/blender/pbr_craft.py`, `packages/assets-gen/blender/gen_portraits.py`, `packages/assets-gen/.gitignore`, `packages/client/public/assets/manifest.json`, `packages/client/public/assets/icons/**`, `packages/client/public/assets/textures/**`, 其余任何模型/源码（`asset-catalogue.ts` 与图标刷新由 Antigravity 在 3 路完工后统一收口！）

---

## 1. Wave 6A 全部 12 栋建筑精雕清单

### 脚本 1：`gen_wave6_royal_ages.py`（4 座西欧高时代主城 & 帝国奇观，均 `[4,4]`，`building_landmark`，上限 15,000 面）
1. `town_center_west_europe_feudal`（约 8,500–11,000 面）：半木结构石基封建主城，蓝灰石板瓦屋顶、挑檐钟楼、暖光窗与中庭喷泉/旗帜；
2. `town_center_west_europe_castle`（约 9,500–12,000 面）：厚石城垛双角塔城堡主城，拱券正门、蓝瓦高脊与暖金壁灯；
3. `town_center_west_europe_imperial`（约 10,500–13,500 面）：宏伟鎏金穹顶帝王宫殿，四隅尖塔、宏大石阶柱廊与高飘帝国战旗；
4. `wonder_west_europe_imperial`（约 11,000–14,200 面）：**全游戏视觉巅峰世界奇观！** 哥特圣殿大教堂，三座飞扶壁高耸尖塔、巨型暖金自发光玫瑰彩窗、宏大阶梯与金色穹顶尖顶！

### 脚本 2：`gen_wave6_barracks_palisade.py`（2 座补齐断层，`building_standard`，上限 8,000 面）
5. `barracks_west_europe_feudal`（`[3,3]`，约 5,000–6,800 面）：与 Wave 3 黑暗兵营自然演进的石基木构封建兵营，演武木桩、兵器盾牌架、石砌角楼与阵营旗；
6. `palisade_wall`（`[1,1]`，约 1,600–2,400 面）：与 Wave 2 精雕 `palisade_gate` 质感完全统一的削尖原木排栅 + 横绑麻绳横梁 + 背后斜撑木柱 + 底部土石稳固桩 + `MAT_TEAM_COLOR` 小布条。

### 脚本 3：`gen_wave6_civ_houses.py`（6 大非西欧文明民居，均 `[2,2]`，`building_standard`，约 3,000–4,500 面）
7. `house_steppe_nomad_dark`：精致草原毡包民居，彩绘毛毡顶、木栅小院、皮囊水袋与暖光门灯；
8. `house_east_asia_dark`：青瓦翘角东方民居，朱木门廊、白墙灰砖、红灯笼暖光与庭院小缸；
9. `house_desert_oasis_dark`：暖砂石拱门平顶绿洲民居，条纹织布凉篷、陶罐楼梯与暖金壁龛灯；
10. `house_nordic_viking_dark`：人字陡坡木瓦北欧民居，雕木屋脊、堆柴石基、圆盾挂饰与暖光窗；
11. `house_byzantine_med_dark`：红砖白石拱窗地中海陶瓦民居，小拱廊与铁艺阳台；
12. `house_meso_sun_dark`：阶梯雕石台基太阳民居，彩绘檐带、陶盆草棚与暖光火盆。

---

## 2. 技术规范与直接导出命令

- **自然接地底座规范（回应玩家反馈）**：底座台基边缘必须做**阶梯收边/斜面倒角石缘/自然碎石角饰**，杜绝生硬的平板绿色方块地毯突兀浮在草地上！
- 每个脚本严格使用 `generator_cli.py` 的 `generator_args()` 与 `selected_assets(...)`（支持 `--only`），复用 `pbr_craft.py` 与 `common_utils.py`，严守 Blender 5.3.0 API 规范（无 `use_auto_smooth`、`minY ≈ 0.000`、`export_yup=True`、`MAT_TEAM_COLOR` 独立槽、严格落在 `footprintTiles + 0.35` 与面数预算内）。
- **直接运行 Blender 5.3.0 导出**（不要跑 `pnpm assets:build`，避免与 Codex 2/3 并发争抢 manifest 锁！）：

```powershell
& "F:\SteamLibrary\steamapps\common\Blender\blender.exe" --background --python packages/assets-gen/blender/gen_wave6_royal_ages.py -- packages/client/public/assets/models/buildings
& "F:\SteamLibrary\steamapps\common\Blender\blender.exe" --background --python packages/assets-gen/blender/gen_wave6_barracks_palisade.py -- packages/client/public/assets/models/buildings
& "F:\SteamLibrary\steamapps\common\Blender\blender.exe" --background --python packages/assets-gen/blender/gen_wave6_civ_houses.py -- packages/client/public/assets/models/buildings
pnpm assets:validate
```

## 3. Non-Goals

- 严禁修改 `asset-catalogue.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore` 或非本清单的 `.glb` 文件；严禁自行 `git commit`。
- 跑通以上导出与 `pnpm assets:validate`（83/83 PASS）后汇报 12 件面数与尺寸即可！
