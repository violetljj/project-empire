# 《代号：帝国 (Project Empire)》美术与 Blender 5.3.0 资产管线合同

## 1. 整体美术基调
* **风格定位**：**风格化暖调中世纪绘本 PBR**（Stylized Warm Medieval PBR）。
* **核心特征**：
  * 轮廓硬朗、结构比例针对等距高俯角做可读性强化（屋顶坡度更鲜明、梁柱与城垛更厚实、士兵武器与盾牌放大约 15%~20%）；
  * 色彩温暖饱和适中，阴影带轻微冷蓝环境光（Hemisphere Light 暖天光 + 冷地反光），拒绝廉价高反光塑料感；
  * 阵营辨识度极强：旗帜、屋顶饰带、盾面、披风、城门横幅均绑定阵营色材质。

---

## 2. 3D 资产刚性技术合同（Blender 5.3.0 → glTF 2.0 `.glb`）

| 规范项 | 强制标准 | 校验方式 |
| :--- | :--- | :--- |
| **世界尺度** | `1.0 Blender Meter = 1.0 逻辑瓦片` | `asset-validator` 包围盒校验 |
| **坐标系** | 导出 glTF 标准右手系 **`+Y` 向上、`+Z` 朝前**（`export_yup=True`） | `asset-validator` 检查 |
| **原点 Pivot** | 严格位于模型**底面中心 `(0, 0, 0)`**，最小 `Y` 容差 `[-0.08, +0.05]` | `asset-validator` 检查 |
| **建筑占位内收** | 占 `W×H` 瓦片的建筑，主体外框内收 `0.06 ~ 0.12 m`，防止相邻无缝摆放穿模 | `asset-validator` 包围盒校验 |
| **阵营色材质槽** | 所有阵营染色面统一指定材质名为 **`MAT_TEAM_COLOR`** | `asset-validator` 材质名扫描 |
| **挂点 Empty（可选）** | `SOCKET_MUZZLE`（射箭/发射口）、`SOCKET_RALLY`（旗帜）、`SOCKET_FIRE_01..03`（着火点） | 节点名规范检查 |
| **动画剪辑名** | 单位：`idle`, `walk`, `attack`, `death`；村民加 `gather`, `build`；投石机加 `pack`, `unpack`, `fire` | `asset-validator` 动画轨检查 |

### 分级面数金字塔与差异化占地规范（Smart Poly-Budget Pyramid，与 `@empire/contracts` `ASSET_TRI_BUDGETS` 同步）

**核心原则**：把 GPU 预算精准花在“低频奇观、高阶时代建筑与英雄精锐单位”上；高频大面积重复的自然物与农田保持精炼低面，靠**多变体剪影（`_v2` / `_v3`）+ 程序化尺度/倾角/色相扰动**打破复制粘贴感！

| 资产分级（`AssetBudgetCategory`） | 典型资产范围 | 目标面数（Tris） | 上限硬红线 | 差异化占地建议（`tilesX × tilesY`） |
| :--- | :--- | :---: | :---: | :--- |
| `resource`（高频重复自然与农田） | 树林/矿脉/富矿/浆果/羊/鹿/农田/城墙/小道具 | 1,400 | 2,400 | `1×1`（树/矿/墙）、`3×3`（农田保持 `≤ 2,000` 面） |
| `infantry`（量产步战与经济单位） | 村民 / 民兵 / 长枪兵 / 弓箭手 / 投矛手 / 僧侣 | 2,200 | 3,600 | 150+ 单位同屏稳保 180+ FPS |
| `cavalry_siege`（通用骑兵与中阶器械） | 斥候 / 骑士 / 骑射 / 骆驼 / 冲车 / 投石车 / 弩炮 / 商车 | 4,200 | 6,800 | 突出战马肌肉弧面与机械结构 |
| `hero_elite`（文明精锐 / 英雄 / 旗舰重械） | **8 文明特色兵、国王、巨型投石机、重型加农炮** | **6,500** | **10,000** | 放宽约束：精雕板甲纹饰、羽冠披风、战马马衣与火炮铜箍 |
| `building_standard`（常规生产与市政建筑） | 民居 / 营地 / 磨坊 / 兵营 / 靶场 / 马厩 / 铁匠铺 / 市场 / 行会 / 大学 | 5,500 | 9,500 | 支持差异化矩形占地：`2×2`（民居/营地）、`3×3` 或 **`4×3` / `3×4`**（马厩/大市集/大学） |
| `building_landmark`（文明专属建筑与高阶地标） | 封建/城堡城镇中心、城堡、8 文明特色建筑、封建/城堡升代地标、驿站 | 11,000 | 18,000 | `3×3` / **`4×3`** / `4×4`（允许精雕拱廊、庭院、钟楼与多层次屋顶） |
| `building_monument`（帝王终极奇观与首都中枢） | **帝王时代城镇中心、帝王升代地标、帝国奇观** | **16,000** | **26,000** | **`4×4` 至 `5×5`** 史诗级占地（全图仅 1–4 座，极低 GPU 占用换极致首都震撼感！） |

---

## 3. Codex 全自主「2D 概念先行 → Blender 5.3.0 精雕 → 双图自检」工业化闭环（强制）

以后所有 **新 3D 资产制作与旧模型重制（尤其是人物、动物、骑兵、文明专属地标与英雄兵种）**，**100% 由 Codex 端到端全权完成**，严禁“无概念图盲写坐标拼接”，必须严格执行以下 4 步闭环：

1. **Step 1 · 2D 概念三视图先行（Codex 内置文生图）**：
   * 动手写任何 Blender 建模脚本前，先调用 Codex 内置文生图能力生成统一画风的 **16:9 四视角概念三视图**（`FRONT / SIDE / BACK / 3/4 ISOMETRIC`），统一保存至 `packages/assets-gen/concepts/<asset_id>_concept.png`（或 `.jpg`）；
   * 风格锚点（参考已存档样张 `villager_turnaround.jpg` / `sheep_turnaround.jpg`）：*帝国时代 IV × 纪元 1800 × 北境之地* 风格化手绘写实；人形统一 **1:5.5–1:6 英雄写实头身比**（禁止大头方块脸或积木大脚）；自然生物遵循真实解剖轮廓；统一清晰的**底暗顶亮（Bottom-to-Top Value Gradient）**与高对比 `MAT_TEAM_COLOR` 阵营色锚点。
   * **绝对禁令（禁用旧版 1:3 积木骨架）**：所有 M9 及后续人形/骑乘单位脚本**严禁导入或复用旧版 1:3 矮胖大头骨架**（禁止调用 `hero_figures.human`、`gen_starter_units`、`gen_wave2_figures`、`gen_wave3_starters`、`gen_wave6_foot_elites`、`gen_wave6_mounted_elites`、`hero_figures_mount` 的旧矮胖比例网格）；必须统一使用 M9 新版 **1:6 英雄写实比例骨架**（参照 `gen_m9_organic_core.py` 步兵比例与 `m9_cavalry_helpers.py` 骑乘/战马比例）！
2. **Step 2 · 照图精雕建模（Blender 5.3.0 + Smooth/SubSurf/PBR）**：
   * 对照 `packages/assets-gen/concepts/<asset_id>_concept.*` 精准校准头身比、躯干弧度、四肢关节、装备层级与剪影特征；
   * 生物与人物有机部位（头部、肩臂、披风、羊毛绒团、马匹躯干）必须使用**细分曲面（Subdivision/平滑法线 `use_smooth=True` + 锐边/倒角控形）**与 `pbr_craft.py` 手绘质感材质，彻底告别生硬低多边形棱角与零件堆砌感。
3. **Step 3 · 审片卡双图对照自检（Visual Diff Loop）**：
   * 导出 `.glb` 后立即执行 `pnpm assets:inspect --id <asset_id>` 生成三视图+轮廓+蓝红阵营色审片卡；
   * Codex 必须**亲眼读取对比** `concepts/<asset_id>_concept.*` 与 `previews/inspect_<asset_id>.png`：若比例失调、轮廓发木、面片僵硬或质感偏离概念图，立刻迭代修复并重导，直到神形兼备！
4. **Step 4 · 合同门禁**：
   * 运行 `pnpm assets:validate` 确认 GLB 头、原点 `(0,0,0)`、`export_yup=True`、面数预算、`MAT_TEAM_COLOR` 与全部动画轨 100% 达标。

* 统一调用封装：`packages/assets-gen/blender/common_utils.py`、`pbr_craft.py`
* 统一构建命令：`pnpm assets:build --only <id1,id2> --skip-previews`（增量） / `pnpm assets:build`（全量）
* 所有输出 `.glb` 放置在 `packages/client/public/assets/models/<category>/<asset_id>.glb`，由 `manifest.json` 映射至逻辑 `defId + archSet + age`。

---

## 4. 2D 贴图与 UI 美术规范（AI 生图高光区）
* **无缝 PBR 材质贴图**（`512×512` 或 `1024×1024` 可无缝平铺 PNG/WebP）：草地、泥土小径、荒漠沙地、雪原、岩石崖壁、石砖墙、木板、茅草顶、红陶瓦顶、东亚灰瓦顶。
* **UI 2D 精品图标**（`128×128` 统一深棕描边与暖金高光风格）：单位头像、建筑建造图标、科技树图标、资源图标、4 大文明纹章盾徽。
* **主界面与加载图**（`1920×1080`）：史诗中世纪城堡与四文明军团对峙风格化插画。
