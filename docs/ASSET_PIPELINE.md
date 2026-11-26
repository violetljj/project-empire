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

### 三角面数预算（Performance Budget，与 `@empire/contracts` `ASSET_TRI_BUDGETS` 同步）
| 资产类别 | 目标面数（Tris） | 上限硬红线 |
| :--- | :---: | :---: |
| 自然资源 / 野生动物（树 / 矿 / 浆果 / 绵羊 / 鹿） | 1,400 | 2,400 |
| 步兵 / 村民 / 弓手 / 僧侣 / 步战专属兵种 | 1,800 | 3,000 |
| 骑兵 / 攻城器械 / 商车 | 3,600 | 5,800 |
| 普通建筑（房屋 / 粮仓 / 工匠行会 / 兵营 / 箭堡等） | 5,000 | 8,000 |
| 核心地标建筑（城镇中心 / 城堡 / 奇观 / 文明专属地标） | 9,500 | 15,000 |

---

## 3. Codex 全自主「2D 概念先行 → Blender 5.3.0 精雕 → 双图自检」工业化闭环（强制）

以后所有 **新 3D 资产制作与旧模型重制（尤其是人物、动物、骑兵、文明专属地标与英雄兵种）**，**100% 由 Codex 端到端全权完成**，严禁“无概念图盲写坐标拼接”，必须严格执行以下 4 步闭环：

1. **Step 1 · 2D 概念三视图先行（Codex 内置文生图）**：
   * 动手写任何 Blender 建模脚本前，先调用 Codex 内置文生图能力生成统一画风的 **16:9 四视角概念三视图**（`FRONT / SIDE / BACK / 3/4 ISOMETRIC`），统一保存至 `packages/assets-gen/concepts/<asset_id>_concept.png`（或 `.jpg`）；
   * 风格锚点（参考已存档样张 `villager_turnaround.jpg` / `sheep_turnaround.jpg`）：*帝国时代 IV × 纪元 1800 × 北境之地* 风格化手绘写实；人形统一 **1:5.5–1:6 英雄写实头身比**（禁止大头方块脸或积木大脚）；自然生物遵循真实解剖轮廓；统一清晰的**底暗顶亮（Bottom-to-Top Value Gradient）**与高对比 `MAT_TEAM_COLOR` 阵营色锚点。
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
