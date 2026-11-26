# TASK-044: 3D 资产 Wave 6B（全库大一统）— 8 大文明专属精锐 + 巨型投石机 + 掷矛/骑射 11 件次世代 PBR 精雕

- **负责线程**：Codex 2（Blender 5.3.0 首席角色与精锐兵种 3D 美术）
- **目标**：把全库**最后 11 个旧版兵种模型**（8 大文明王牌专属精锐 + 帝王级巨型投石机 + 掷矛兵 + 骑射手）全部重塑为 `pbr_craft.py` 次世代 PBR 雕塑水准（对齐 Wave 1 `knight`/`archer` 与 Wave 3 `scout_cavalry`/`militia` 的精致人体比例、盔甲倒角分层、手绘纹理细节与流畅 4 轨动画），彻底消灭任何低模旧兵种！
- **严格文件边界（零重叠，3 路并行绝不互相踩踏）**：
  - 允许新增：`packages/assets-gen/blender/gen_wave6_trebuchet.py`, `packages/assets-gen/blender/gen_wave6_mounted_elites.py`, `packages/assets-gen/blender/gen_wave6_foot_elites.py`
  - 允许覆写输出：仅限下面清单中这 **11 个** `.glb` 文件（`packages/client/public/assets/models/units/<id>.glb`）
  - **严禁修改**：`packages/assets-gen/src/**`, `packages/assets-gen/blender/pbr_craft.py`, `packages/assets-gen/blender/gen_portraits.py`, `packages/assets-gen/.gitignore`, `packages/client/public/assets/manifest.json`, `packages/client/public/assets/icons/**`, 其余任何模型/源码（`asset-catalogue.ts`、图标与审片卡由 Antigravity 统一收口！）

---

## 1. Wave 6B 全部 11 个兵种精雕清单

### 脚本 1：`gen_wave6_trebuchet.py`（1 件帝王巨械，`cavalry_siege`，`footprintTiles: [1.5, 1.5]`，必须含 7 轨动画 `idle/walk/attack/death/pack/unpack/fire`，上限 5,800 面）
1. `trebuchet`（约 4,400–5,500 面）：恢弘中世纪配重投石机！重木梯形桁架 + 铁箍巨石配重箱 + 双轮绞盘、长抛臂吊索、底盘稳定脚撑与醒目 `MAT_TEAM_COLOR` 旗幔，完整保留 7 轨动画！

### 脚本 2：`gen_wave6_mounted_elites.py`（5 名精锐骑兵，均 `cavalry_siege`，`idle/walk/attack/death`，`MAT_TEAM_COLOR`，约 4,200–5,300 面）
2. `cavalry_archer`：轻甲游骑射手，弧形反曲复合弓、腰挂箭壶与矫健轻驹；
3. `templar_paladin`（圣盾王国王牌）：高大覆甲战马披挂阵营色马衣，骑士戴**羽翼桶盔**、肩甲披风、举长骑枪与十字盾！
4. `steppe_mangudai`（苍穹汗国王牌）：鎏金尖顶蒙盔、札甲战袍、背负双壶长箭与张弓草原骏马；
5. `imperial_camel`（新月商邦王牌）：修长优雅的**雕塑感沙漠战驼**（清晰驼峰、流苏华鞍织毯、铃饰），骑手头缠绣金头巾挥大弯刀；
6. `cataphract`（紫宸拜占庭王牌）：人马俱披**鳞甲具装重铠**、红金翎羽头盔、长马槊与高贵紫金阵营披风！

### 脚本 3：`gen_wave6_foot_elites.py`（5 名步战精锐，均 `infantry`，`idle/walk/attack/death`，`MAT_TEAM_COLOR`，约 2,100–2,850 面）
7. `skirmisher`：轻皮甲掷矛兵，手持长标枪、背挎备用矛束与宽阔木铁藤盾；
8. `repeater_crossbowman`（玄曜皇朝王牌）：明光甲片护胸、红缨笠盔，双手稳端带**上方箭匣的精雕诸葛连弩**！
9. `frost_berserker`（霜狼公国王牌）：粗犷肩披**灰白狼首毛皮披风**、双持寒铁维京战斧、角饰铁盔与战纹胸甲；
10. `jaguar_warrior`（曦阳神国王牌）：极具辨识度的**立体豹首羽冠头盔**、镶黑曜石刃木战棍、绚丽羽饰圆盾与豹纹战裙；
11. `hand_cannoneer_guard`（赤铁工坊邦王牌）：亮钢板甲胸铠、插羽毛宽边莫里翁钢盔、肩扛雕纹**黄铜手铳**与腰挂火药囊！

---

## 2. 技术规范与直接导出命令

- 每个脚本严格使用 `generator_cli.py` 的 `generator_args()` 与 `selected_assets(...)`（支持 `--only`），复用 `pbr_craft.py`、`unit_mesh.py` / `hero_figures*.py` 等共享工具，严守 Blender 5.3.0 API 规范（`minY ≈ 0.000`、`export_yup=True`、`MAT_TEAM_COLOR`、全部动画轨名严格匹配、不超硬上限 `3,000 / 5,800`）。
- **直接运行 Blender 5.3.0 导出**（不要跑 `pnpm assets:build`，避免与 Codex 1/3 并发锁冲突！）：

```powershell
& "F:\SteamLibrary\steamapps\common\Blender\blender.exe" --background --python packages/assets-gen/blender/gen_wave6_trebuchet.py -- packages/client/public/assets/models/units
& "F:\SteamLibrary\steamapps\common\Blender\blender.exe" --background --python packages/assets-gen/blender/gen_wave6_mounted_elites.py -- packages/client/public/assets/models/units
& "F:\SteamLibrary\steamapps\common\Blender\blender.exe" --background --python packages/assets-gen/blender/gen_wave6_foot_elites.py -- packages/client/public/assets/models/units
pnpm assets:validate
```

## 3. Non-Goals

- 严禁修改 `asset-catalogue.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore` 或非本清单的 `.glb` 文件；严禁自行 `git commit`。
- 跑通以上导出与 `pnpm assets:validate`（83/83 PASS）后汇报 11 件面数、尺寸与动画轨即可！
