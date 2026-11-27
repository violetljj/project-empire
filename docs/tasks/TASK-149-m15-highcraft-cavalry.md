# TASK-149: M15 次世代高模重骑与王牌骑兵重制（面数 3.8× + 战马解剖雕刻 + 1024px PBR 贴图 + 柔和蒙皮与冲锋动作）

## 目标
彻底突破旧骑兵 `6,800` 面的极限束缚！利用 M15 放宽后的 **`cavalry_siege`（目标 `16,000` / 上限 `26,000` 三角面）**与 **`hero_elite`（目标 `22,000` / 上限 `36,000` 三角面）**，打造解剖级雕塑战马 + 华贵立体铠甲骑手 + **1024×1024 精绘 PBR 贴图** + 柔和蒙皮与史诗驰骋冲锋动画的 5 大核心/王牌骑兵。

## 独占文件边界（严禁修改范围外文件）
- 仅新增/编辑：
  - `packages/assets-gen/blender/gen_m15_highcraft_cavalry.py`
  - `packages/assets-gen/blender/m15_equine_craft.py`（解剖级战马雕刻、披甲马衣、骑手铠甲与 1024px PBR 精绘贴图）
  - `packages/assets-gen/blender/m15_cavalry_motion.py`（马匹与骑手柔和蒙皮 + 四蹄驰骋/冲锋/开弓/人仰马翻 24fps 动作）
- 输出到 `<outdir>/<id>.glb`（`build-assets.ts` 会传入 `.../models/units`）。
- **切勿修改 `asset-catalogue.ts`、`pbr_craft.py` 或客户端源码**。

## 2D 视觉质感参考（可读图对照！）
- `C:\Users\26442\.gemini\antigravity\brain\8280a116-39c2-4f34-b860-a9bbaeab4d6c\hunyuan3d_test_pack\04_heavy_knight_mounted.jpg`（帝国重装板甲骑兵：全覆板甲+羽饰闭面盔+加粗稳固骑枪+鸢盾+钢制马面甲/颈甲+皇家蓝金褶皱马衣）
- `C:\Users\26442\.gemini\antigravity\brain\8280a116-39c2-4f34-b860-a9bbaeab4d6c\hunyuan3d_test_pack\02_aegis_templar_apose.jpg`（圣殿骑士：金冠大桶盔、精雕肩甲、十字罩袍与盾面）

## 5 个重制骑兵清单（全部具备 `idle/walk/attack/death` 4 套动画）
1. **`scout_cavalry`**（斥候轻骑，`15,000–23,000` tris）：矫健高大侦察骏马（流畅头颈胸肌、分簇雕塑鬃毛与飞扬马尾、皮革鞍囊与马镫）+ 锅盔皮甲轻骑兵（披风 `MAT_TEAM_COLOR`、腰悬弯剑与号角）。
2. **`knight`**（帝国重骑兵，`17,000–25,000` tris）：对照 `04_heavy_knight_mounted.jpg`——全套哥特曲面钢板甲、羽饰闭面盔、金属鸢盾（`MAT_TEAM_COLOR` 盾底+金十字框）、厚重防断骑士骑枪；披挂战马配钢制马面甲（chanfron）、颈甲（crinet）与自然垂褶镶金马衣。
3. **`templar_paladin`**（圣盾圣殿重骑 · `hero_elite`，`22,000–34,000` tris）：顶级英雄视觉标杆——戴鎏金王冠的精雕圣殿大桶盔 + 扇形象牙羽饰（独立随动骨）+ 层叠肩甲与飘逸长披风 + 精雕鎏金十字纹章战马披挂 + 重型破甲骑枪。
4. **`cataphract`**（拜占庭铁甲圣骑 · `hero_elite`，`22,000–34,000` tris）：全身精雕拜占庭鳞甲/札甲（`lamellar`）与帝国紫金披挂战马，羽饰尖顶盔 + 精致护面锁甲 + 巨型冲锋长矛与圆盾。
5. **`steppe_mangudai`**（苍穹蒙古突骑 · `hero_elite`，`21,000–32,000` tris）：雄健草原战马（毛皮光泽+编结鬃尾+民族鞍毯 `MAT_TEAM_COLOR`）+ 貂皮镶边札甲尖顶盔骑手 + 精致复合反曲弓（带拉弦贴手与满羽箭壶）+ 侧身驰射动作！

## 四维工艺硬性要求
1. **战马与骑手精雕**：彻底告别僵硬木马！马头有眼眶/鼻梁/吻部/立耳，躯干有肩隆/胸肌/腰腹/臀肌过渡，四腿有膝盖/球节/蹄铁，且四蹄姿态自然分离；护甲带立体翻边、铆钉与自然褶皱。
2. **1024px 精绘 PBR 贴图**：使用 **1024×1024 PBR 纹理（Albedo + Tangent Normal + ORM）**，呈现骏马毛皮肌理与深浅毛色渐变、压花皮革马具、拉丝金属板甲/鳞甲/锁甲反光、布料刺绣金边与 AO 缝隙阴影；`MAT_TEAM_COLOR` 带 UV 与烘焙 AO。
3. **柔和蒙皮**：马颈、肩胛、前膝、后飞节与骑手腰肩肘膝全平滑权重过渡，零撕裂零穿模。
4. **流畅动作**：24fps 四蹄踏步/疾驰接地精准，加入马尾/披风/头羽二次随动，冲锋平端骑枪刺击 / 侧身开弓 / 完整倒地翻滚动作自然有重量感。

## 验收命令（务必全部跑通，不要 git commit）
```powershell
pnpm assets:build --only scout_cavalry,knight,templar_paladin,cataphract,steppe_mangudai --skip-previews
pnpm assets:inspect --id scout_cavalry
pnpm assets:inspect --id knight
pnpm assets:inspect --id templar_paladin
pnpm assets:inspect --id cataphract
pnpm assets:inspect --id steppe_mangudai
pnpm assets:validate
```
完成后肉眼检查 5 张审片卡确认马匹体态、铠甲材质与红蓝阵营色均达到旗舰级水准，简洁回报面数、动画与验收结果。
