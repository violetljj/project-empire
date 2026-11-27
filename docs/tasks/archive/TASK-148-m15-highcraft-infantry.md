# TASK-148: M15 次世代高模步兵与英雄重制（面数 4× + 1024px 精绘 PBR 贴图 + 柔和蒙皮 + 动作升级）

## 目标
正面解决“现有步兵面数过低、像粗棱柱积木、贴图单薄、关节硬折”的痛点！利用 M15 放宽后的 **`infantry`（目标 `9,000` / 上限 `15,000` 三角面）**与 **`hero_elite`（目标 `22,000` / 上限 `36,000` 三角面）**，从**面数、材质、1024px 精绘贴图、柔和骨骼蒙皮与动作**四个维度彻底重塑 7 个最高频/王牌步兵单位，向 2D 概念稿质感看齐！

## 独占文件边界（严禁修改范围外文件）
- 仅新增/编辑：
  - `packages/assets-gen/concepts/m15_{villager,villager_female,militia,spearman,archer,frost_berserker,repeater_crossbowman}_concept.png`（**必须先由 Codex 用内置文生图出 2D 四视角概念三视图**，已存在且满意的既有 `concepts/` 稿可复用或升级重绘）
  - `packages/assets-gen/blender/gen_m15_highcraft_infantry.py`
  - `packages/assets-gen/blender/m15_humanoid_craft.py`（高精度人体/甲胄/服饰雕刻与 1024px PBR 精绘纹理工具）
  - `packages/assets-gen/blender/m15_humanoid_motion.py`（柔和蒙皮权重混合 + 24fps 精修动作 + 披风/衣摆/羽饰二次随动）
- 注意输出路径：`build-assets.ts` 会把 `models` 根目录传给 `gen_m15_highcraft_infantry.py`，因此：
  - `villager_female` 输出到 `<outdir>/villager_female.glb`
  - 其余 6 个单位输出到 `<outdir>/units/<id>.glb`
- **切勿修改 `asset-catalogue.ts`、`pbr_craft.py` 或客户端源码**。

## 强制闭环流程（Codex 全权负责 2D 设计稿 + 3D 实现）
- **第一步（2D 概念三视图先行）**：由 Codex 自己使用内置文生图为本批次单位产出高质量 2D 四视角设定稿（含精绘铠甲纹样、布料刺绣、五官胡须与配色层次），存至 `packages/assets-gen/concepts/m15_<id>_concept.png`；
- **第二步（四维精雕实现）**：严格对照自己的 2D 设计稿完成 4× 面数高精度建模 + 1024px 精绘 PBR 贴图 + 柔和关节蒙皮 + 二次随动骨骼动作；
- **第三步（双图对比验收）**：跑完 `pnpm assets:inspect` 后亲眼将 3D 审片卡与自己的 2D 概念稿并排核对，直到高度贴合 2D 质感！

## 7 个重制单位清单
1. **`villager`**（男村民，`9,000–13,500` tris，动作：`idle/walk/attack/death/gather/build`）：精雕自然面部与草帽/布帽、立领亚麻衫褶皱、皮革工具腰带与钱袋、卷袖手臂与手指、精雕木柄伐木斧/镐、平滑裙摆/膝肘蒙皮。
2. **`villager_female`**（女村民，`9,000–13,500` tris，动作：`idle/walk/attack/death/gather/build`）：柔美面部与编发/头巾、收腰系带束胸衫与多层垂坠长裙+围裙、自然摆动裙摆蒙皮、贴手劳作姿态。
3. **`militia`**（民兵剑士，`9,000–13,800` tris，动作：`idle/walk/attack/death`）：棉甲绗缝（`quilt`）+ 钢制锅盔/护肩 + 皮带扣具 + 带金属包边与铆钉的木盾（`MAT_TEAM_COLOR`）+ 立体血槽宽剑。
4. **`spearman`**（长矛手，`9,000–13,800` tris，动作：`idle/walk/attack/death`）：半身锁子甲（`mail`）+ 倒角护肩/钢盔 + 阵营色罩袍（`MAT_TEAM_COLOR`）+ 精雕长杆钢矛与盾牌，前刺蓄力与格挡姿态有力。
5. **`archer`**（弓箭手，`9,000–13,800` tris，动作：`idle/walk/attack/death`）：带立体折边兜帽与披肩、皮革护臂与满插羽箭的背囊、双层反曲弓与**真正拉弦贴手 IK 动画**（`UpperString`/`LowerString`）。
6. **`frost_berserker`**（霜狼狂战士 · `hero_elite`，`18,000–30,000` tris，动作：`idle/walk/attack/death`）：严格对标参考图——精雕维京眼罩铁盔（无夸张牛角）+ 编辫浓须 + 层叠雕塑灰白狼皮大氅（带独立披风随动骨）+ 北欧绳结纹样战袍 + 狼首青铜战带 + 双持精雕维京阔刃战斧！
7. **`repeater_crossbowman`**（玄曜诸葛连弩卫 · `hero_elite`，`18,000–30,000` tris，动作：`idle/walk/attack/death`）：严格对标唐宋重甲将官质感——高缨凤翅兜鍪 + 多层立体明光/札甲片（`lamellar`）+ 鎏金兽首腰带 + 朱红丝绸护领与战裙（`MAT_TEAM_COLOR`）+ 精密木铜机械诸葛连弩与箭匣！

## 四维工艺硬性要求
1. **高精度几何（告别低模积木）**：躯干/四肢/头盔采用 `16–24` 边流畅曲线截面、立体铠甲叠层/卷边/铆钉、自然衣褶与五官雕刻，绝不允许 6 边柱体或尖角块面。
2. **1024px 精绘 PBR 贴图**：使用 **1024×1024 PBR 贴图（Albedo + Tangent Normal + glTF ORM）**——可基于 `pbr_craft.finish_pbr(..., texture_size=1024)` 扩展高精专属纹样（金属边缘磨损高光、缝隙深色 AO、锁甲/札甲/布料刺绣/盾徽/面部眉眼立体光影），让贴图细节本身就能拉满高级感！同时确保 `MAT_TEAM_COLOR` 具备 UV 与烘焙 AO。
3. **柔和关节蒙皮**：肩、肘、腕、腰、胯、膝、颈与裙摆/披风均做平滑双骨权重过渡，禁止全硬切分段导致动作裂口。
4. **动作精修**：24fps 流畅关键帧，步态脚底落地误差 `<1mm`，攻击具蓄力-爆发-收势层次，加入披风/盔缨/箭囊微动，零穿模零脱手。

## 验收命令（务必全部跑通，不要 git commit）
```powershell
pnpm assets:build --only villager,villager_female,militia,spearman,archer,frost_berserker,repeater_crossbowman --skip-previews
pnpm assets:inspect --id villager
pnpm assets:inspect --id villager_female
pnpm assets:inspect --id spearman
pnpm assets:inspect --id frost_berserker
pnpm assets:inspect --id repeater_crossbowman
pnpm assets:validate
```
完成后肉眼审阅审片卡确认明显脱胎换骨（无破面/无悬浮/红蓝阵营色清晰），简洁回报 7 个单位面数、骨骼/贴图亮点与验收结果。
