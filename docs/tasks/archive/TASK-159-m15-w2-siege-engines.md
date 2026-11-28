# TASK-159 — M15-W2 六大重型攻城器械全线博物馆级高精重制

## 1. 目标与视觉方向
结合刚刚建成的 **22 种 1024px 实拍级无缝 PBR 材质库（`wood`、`cast_iron`、`gilt_bronze`、`steel`、`rope`、`leather`、`shingle`、`cloth`）+ WebP GLB 压缩**，将全游戏中 **全部 6 台攻城战车与重炮** 从旧低模木框升级为细节炸裂的机械史诗级攻城武器（重橡木榫卯框架、锻铁铆接包箍、多辐包铁车轮、粗麻扭力绳束、青铜炮管铭文与弹药备件）：
1. **`battering_ram`**（`cavalry_siege`）：攻城冲车——铁皮加固斜顶护棚、铁链悬吊的青铜/铸铁羊首撞木、重型包铁辐条轮、车侧阵营盾牌与战旗；
2. **`mangonel`**（`cavalry_siege`）：投石车——粗壮榫卯橡木底架、双侧绞紧粗麻扭力绳束（Torsion Skein）、铁箍长抛臂与石弹勺、绞盘齿轮、备用石弹框；
3. **`trebuchet`**（`hero_elite`）：巨型配重投石机——宏伟 A 字斜撑木塔架、铰接悬吊式铅铁重配重箱、修长抛射主梁与皮质投石索、双侧巨型人力踏轮（Treadwheel）与牵引绳；
4. **`springald`**（`cavalry_siege`）：重型扭力弩炮——双立式铁箍扭力绳筒、厚重滑轨弩床、青铜棘轮绞盘、蓄势待发的铁尖重箭矢与前护盾板；
5. **`bombard_cannon`**（`hero_elite`）：重型加农炮——经典中世纪箍铁锻造/铸铜巨型炮管（带炮口凸环与炮耳）、重型双轮螺栓橡木炮架、俯仰垫木楔、火药桶与堆叠铁炮弹；
6. **`organ_gun`**（`cavalry_siege`，圣盾王国特色）：风琴连发火炮——文艺复兴达芬奇式扇形并列多管青铜连发炮（7–9 根精细炮管+点火导槽）、倾斜防箭木铁护盾（Mantlet）、螺旋仰角调节杆与战旗。

> 充分释放你的古代机械工程与历史军械美学想象力！每一台器械都应展现出真实的木工榫卯、铁箍螺栓、绳索缠绕与火炮金属氧化质感。

## 2. 强制工作流（2D 标准三视图 → 3D 建模 → 双图验收）
1. **先用内置文生图产出制作级器械标准三视图**（存入 `packages/assets-gen/concepts/m15_w2_siege/`）：纯色干净底、无强透视畸变的正/侧/3/4 视图。
2. **严格对照设计稿在 Blender 5.3.0 建模与动画实现**：
   - 新建独占生成器 `packages/assets-gen/blender/gen_m15_siege_engines.py`（支持 `--only`）。
   - 必须使用 `pbr_craft.py` + `common_utils.py`（WebP 压缩），严禁修改公共模块或 `asset-catalogue.ts`（已由主控提前接好路由）。
3. **面数、尺度与动画轨合同（必须严格匹配 `manifest.json` 校验）**：
   - `battering_ram`（`cavalry_siege`，`1.4×1.4`）：`18,000 – 26,000` tris（上限 28k），动作轨 **`idle`, `walk`, `attack`, `death`**（撞木前冲回摆、车轮滚动、散架坍塌）；
   - `mangonel`（`cavalry_siege`，`1.4×1.4`）：`18,000 – 26,000` tris（上限 28k），动作轨 **`idle`, `walk`, `attack`, `death`, `pack`, `unpack`, `fire`**（抛臂蓄力弹射）；
   - `trebuchet`（`hero_elite`，`1.5×1.5`）：`24,000 – 34,500` tris（上限 36k），动作轨 **`idle`, `walk`, `attack`, `death`, `pack`, `unpack`, `fire`**（配重箱下坠与长臂抛射、打包/展开机构）；
   - `springald`（`cavalry_siege`，`0.84×0.84`）：`16,000 – 25,000` tris（上限 28k），动作轨 **`idle`, `walk`, `attack`, `death`**；
   - `bombard_cannon`（`hero_elite`，`0.96×0.96`）：`22,000 – 33,000` tris（上限 36k），动作轨 **`idle`, `walk`, `attack`, `death`**（后坐力回弹）；
   - `organ_gun`（`cavalry_siege`，`1.38×1.62`）：`18,000 – 26,000` tris（上限 28k），动作轨 **`idle`, `walk`, `attack`, `death`**；
   - 全员保留规范 **`MAT_TEAM_COLOR`** 阵营色材质槽（车旗、盾牌、炮衣饰带等），底面中心 `(0, 0, 0)`，+Y 朝上，+Z 朝前。

## 3. 验收命令
```powershell
pnpm assets:build --only battering_ram,mangonel,trebuchet,springald,bombard_cannon,organ_gun --skip-previews
pnpm assets:inspect --id battering_ram
pnpm assets:inspect --id trebuchet
pnpm assets:inspect --id bombard_cannon
pnpm assets:inspect --id organ_gun
pnpm assets:validate
```
完成后简洁回报：6 台攻城器械三角面数、GLB 体积、动画轨完整性、`assets:validate` 结果与双图自查结论。
