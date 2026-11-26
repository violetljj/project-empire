# TASK-048: M8A 核心高频 10 大 3D 资产旗舰级重制 + 动物真骨骼动画

## 目标
针对实机画面反馈“部分建模仍较粗糙、生物单位较僵硬、资源受损表现待增强”，用 Blender 5.3.0 + `pbr_craft.py` 旗舰级手绘 PBR 工艺，重制开局第 0 秒起全程高频同屏的 **10 件核心基础模型**，并为绵羊/野鹿注入自然流畅的骨骼动画、为矿脉/浆果/树木注入清晰分层子网格以支撑阶段式受损采集表现。

## 文件边界（严格零重叠）
- **允许写**：
  - `packages/assets-gen/blender/gen_wave7_core_remaster.py`（新建）
  - 直接通过本机 Blender 5.3.0 (`F:\SteamLibrary\steamapps\common\Blender\blender.exe`) 覆盖导出以下 **10 个 `.glb`**：
    1. `packages/client/public/assets/models/units/villager.glb`
    2. `packages/client/public/assets/models/units/archer.glb`
    3. `packages/client/public/assets/models/units/knight.glb`
    4. `packages/client/public/assets/models/nature/oak_tree.glb`
    5. `packages/client/public/assets/models/nature/pine_tree.glb`
    6. `packages/client/public/assets/models/nature/berry_bush.glb`
    7. `packages/client/public/assets/models/nature/gold_mine.glb`
    8. `packages/client/public/assets/models/nature/stone_mine.glb`
    9. `packages/client/public/assets/models/nature/sheep.glb`
    10. `packages/client/public/assets/models/nature/deer.glb`
- **严禁写**：`asset-catalogue.ts`、`build-assets.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、`packages/client/src/**`、`packages/sim/**`（由 Antigravity 统一接管清单接线与图标刷新）。
- **严禁自行 `git commit`**。

## 建模与动画工艺硬指标

### A. 三大核心高频单位旗舰重制（含完整 `MAT_TEAM_COLOR` 与自然骨骼动画）
1. **`villager`（≤ 2,800 tris，动画 `idle, walk, attack, death, gather, build`）**：
   - 彻底摆脱早期粗糙块状玩具感：精致比例躯干、束腰亚麻长衫褶皱、皮革围裙与腰包、宽檐草帽/头巾、细腻手臂与靴子、木柄手工具，阵营色头巾/衣带清晰可读；
   - `idle` 带自然呼吸与微顾盼、`walk` 步幅自然摆臂、`gather`/`build` 有力挥斧/敲锤跟随动作。
2. **`archer`（≤ 2,800 tris，动画 `idle, walk, attack, death`）**：
   - 连帽游侠斗篷、箭囊（带羽箭）、复合反曲长弓、护臂与束腰皮甲、清晰拉弓放箭 `attack` 姿态。
3. **`knight`（≤ 5,400 tris，动画 `idle, walk, attack, death`）**：
   - 雕塑级战马肌肉轮廓（鬃毛/马尾/鞍具/绣边马衣 `MAT_TEAM_COLOR`/铁蹄）、重甲骑士带羽饰头盔、肩甲、骑枪/长剑与鸢盾、富有张力的驰骋 `walk` 与冲锋劈砍 `attack`。

### B. 活体野生动物（流畅真骨骼动画，拒绝僵硬滑行）
4. **`sheep`（≤ 2,200 tris，动画 `idle, walk`）**：
   - 蓬松多层卷毛云团剪影（柔和暖白×浅米阴影梯度，非死白圆球）、精致小羊头/垂耳/粉鼻/细弯蹄；
   - **`idle`**：呼吸起伏 + 周期性低头啃草再抬头轻晃耳朵；
   - **`walk`**：四肢交替小跑碎步 + 身体轻盈起伏！
5. **`deer`（≤ 2,400 tris，动画 `idle, walk`）**：
   - 优雅修长颈背曲线、分叉鹿角、暖栗棕背脊配梅花浅斑与乳白腹毛、精致四蹄；
   - **`idle`**：警觉抬头左右轻望 + 低头轻嗅；
   - **`walk`**：优雅四足轻跃步态！

### C. 高频自然资源（有机形态 + 分层子网格供客户端做渐进开采/采摘特效）
6. **`oak_tree`（≤ 2,800 tris）**：
   - 盘曲根系抓地 + 粗糙沟壑树干分叉枝干 + **多层次油画感错落叶冠团簇**（暖阳金绿顶冠 + 翡翠中层 + 暗橄榄底荫，绝不做生硬多面体大绿球！），树冠命名含 `Canopy`，树干分段可命名 `Trunk_Base` / `Trunk_Upper`。
7. **`pine_tree`（≤ 2,800 tris）**：
   - 挺拔红褐松干抓地根 + 5 层不规则下垂松针枝裙（层层错落露枝干、深青松绿×暖光针尖）。
8. **`berry_bush`（≤ 2,400 tris）**：
   - 饱满错落阔叶灌木丛 + **4 组独立命名的浆果簇网格**（`Berry_Cluster_1`..`Berry_Cluster_4`，红宝石浆果+小花点缀），方便客户端随采摘进度逐簇摘空！
9. **`gold_mine`（≤ 2,800 tris）**：
   - 粗犷层状深灰岩脉 + **3 层独立命名的矿脉/矿岩子网格**（`Ore_Tier_1` 顶层巨块、`Ore_Tier_2` 中层矿岩、`Ore_Tier_3` 底层矿基与采矿木支架），璀璨金属质感黄金石英晶簇（材质名含 `gold`/`ore` 以便触发 SelectiveBloom 微芒！），底缘自然碎石过渡！
10. **`stone_mine`（≤ 2,800 tris）**：
    - 切面分明的石灰岩采石露头 + **3 层独立命名的石块层**（`Rock_Tier_1`..`Rock_Tier_3`）+ 木楔/采石支架与碎石基座。

## 强制校验
- 所有 10 个模型均使用 Blender 5.3.0 标准 Principled BSDF 端口、底面几何中心 `(0, 0, 0)`、`export_yup=True`、`pbr_craft.py` 顶点色+烘焙贴图质感；
- 运行 `pnpm assets:validate` 确保全库 **83/83 PASS**！
