# TASK-006：攻城器械 + 中后期兵种 + 八文明专属精锐 + 三新文明建筑 + 奇观/大学 3D 资产包

- **指派方向**：Codex（3D 建模与美术总监 — 线程 `01a217ea-a142-78b1-853c-c0870f0b5b4c`）
- **目标环境**：本机 **Blender 5.3.0**（`F:\SteamLibrary\steamapps\common\Blender\blender.exe`）
- **文件写权限边界**：仅允许修改 `packages/assets-gen/**` 与 `packages/client/public/assets/**`；禁止修改 `packages/sim/**`、`packages/client/src/**`、`packages/contracts/**` 或 `packages/data/**`。

## 0. 美术最高标准与 Concept-to-3D 流水线（必须严格执行）
1. 延续 `TASK-005` 的**概念参考图先行（Concept-to-3D）**：先在 `packages/assets-gen/concepts/` 生成高质感概念参考图（如 `new_civs.png`、`siege_monks.png`、`unique_units.png`），审图确认剪影/材质/色彩协调后再使用 Blender 5.3.0 雕刻建模。
2. 所有新增/重制建筑与兵种均须导出 Blender 预览合辑图并自行读图审片打磨：
   - `packages/assets-gen/previews/new_civs.png`
   - `packages/assets-gen/previews/siege_monks.png`
   - `packages/assets-gen/previews/unique_units.png`
3. 几何与材质契约：
   - Blender 5.3 API 规范（无 `use_auto_smooth`，Principled BSDF 4.x/5.x 端口，底面中心原点 `minY = 0.000 ± 0.05`）。
   - 所有我方单位与文明建筑必须包含独立 **`MAT_TEAM_COLOR`** 材质槽。
   - 符合 `@empire/contracts` 中 `ASSET_TRI_BUDGETS`（`building_landmark ≤ 5000`、`building_standard ≤ 3500`、`cavalry_siege ≤ 2000`、`infantry ≤ 1000`、`resource ≤ 1200`；请确保大学/奇观也严格控制在硬上限以内，以免 `assets:validate` 失败）。
   - 同步更新 `packages/assets-gen/src/build-assets.ts`（别忘了扩展 `archStyles` 支持 `nordic_viking`, `byzantine_med`, `meso_sun`）与 `manifest.json` 及其 `128×128` 图标。

## 1. 交付清单

### A. M0 遗留生态重制（补齐整体质感短板）
在 `ecology.png` 审片中，`stone_mine` 与 `berry_bush` 仍为低精度纯色占位，请用与 `gold_mine`、`oak_tree`、`prop_rock_cluster` 同一档次的手绘风格化纹理与体块重制：
1. `stone_mine`（层叠风化花岗岩矿脉 + 凿石裂隙 + 苔痕边缘 + 新图标）
2. `berry_bush`（立体交错灌木枝叶簇 + 饱满浆果群与高光点缀 + 新图标）

### B. 新增 3 大文明建筑风格（共 6 栋 + 图标，补全 8 大文明视觉差异）
1. **北欧霜狼公国 (`nordic_viking`)**：
   - `town_center_nordic_viking_dark`（`4×4`，挪威木板教堂风陡坡木瓦顶 + 龙头脊饰 + 篝火长屋廊柱）
   - `house_nordic_viking_dark`（`2×2`，草皮斜顶木屋 + 原木墙与圆盾装饰）
2. **紫宸拜占庭 (`byzantine_med`)**：
   - `town_center_byzantine_med_dark`（`4×4`，赤陶红瓦 + 鼓座穹顶 + 双层连拱门廊 + 紫金马赛克徽记）
   - `house_byzantine_med_dark`（`2×2`，地中海米白石墙 + 红瓦坡顶外廊）
3. **曦阳神国 (`meso_sun`)**：
   - `town_center_meso_sun_dark`（`4×4`，阶梯石灰岩金字塔台基 + 黑曜石太阳祭坛神庙 + 羽蛇雕纹旗帜）
   - `house_meso_sun_dark`（`2×2`，夯土石基 + 金黄茅草斜顶与图腾门柱）

### C. 帝国中后期地标建筑（`west_europe` + 图标）
1. `university_west_europe_castle`（`3×3`，石砌拱窗学院 + 天文浑仪塔楼与藏书翼楼，归类 `building_standard` ≤ 3,500 tris）
2. `wonder_west_europe_imperial`（`4×4`，宏伟金顶大教堂奇观 + 飞扶壁 + 双钟楼玫瑰窗，归类 `building_landmark` ≤ 5,000 tris）

### D. 攻城、宗教与支持兵种（5 个，均带 `idle/walk/attack/death` 动画 + `MAT_TEAM_COLOR` + 图标）
1. `battering_ram`（包铁橡木攻城冲车 + 遮箭斜顶 + 滑轮滚木，`walk` 推车前冲、`attack` 撞木轰击动画）
2. `mangonel`（轮式配重投石车，`attack` 含完整拉弦蓄力与抛臂甩射动画）
3. `monk`（带金边兜帽圣袍僧侣 + 宝石权杖/圣书，`attack` 用作举杖祈祷/治疗挥杖动作）
4. `skirmisher`（圆盾标枪手，`attack` 为投掷标枪动作）
5. `cavalry_archer`（复合反曲弓轻骑射手，人马一体分层）

### E. 八大文明城堡专属精锐兵种（8 个，均带 `idle/walk/attack/death` + `MAT_TEAM_COLOR` + 图标）
1. `templar_paladin`（圣盾王国：白底十字披风战马 + 翼盔与骑枪）
2. `steppe_mangudai`（苍穹汗国：貂皮尖帽 + 斑纹蒙古战马 + 金漆复合弓）
3. `repeater_crossbowman`（玄曜皇朝：玄铁重甲 + 标志性诸葛连弩匣）
4. `imperial_camel`（新月商邦：披覆锦缎金甲的战驼 + 弯刀骑手）
5. `frost_berserker`（霜狼公国：狼皮披肩 + 双刃战斧维京狂战士）
6. `cataphract`（紫宸拜占庭：紫金鳞甲重战马 + 长矛冲锋甲胄圣骑）
7. `jaguar_warrior`（曦阳神国：美洲豹头盔战袍 + 黑曜石锯剑与羽饰圆盾）
8. `hand_cannoneer_guard`（赤铁工坊邦：板甲胸铠 + 青铜火铳与火绳背包）

## 2. 验收标准
执行以下全量校验必须 **0 报错通过**：
```powershell
pnpm assets:build; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm assets:validate; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm --filter @empire/assets-gen typecheck
```
并在 `previews/new_civs.png`、`previews/siege_monks.png`、`previews/unique_units.png` 与 `previews/ecology.png` 中确认无穿模、底面悬空或材质丢失。
