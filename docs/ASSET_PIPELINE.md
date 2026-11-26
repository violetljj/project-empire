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

### 三角面数预算（Performance Budget）
| 资产类别 | 目标面数（Tris） | 上限硬红线 |
| :--- | :---: | :---: |
| 自然资源（单棵树 / 金矿 / 石矿 / 浆果） | 150 ~ 450 | 800 |
| 步兵 / 村民 / 弓手 / 僧侣 | 350 ~ 700 | 1,200 |
| 骑兵 / 攻城器械 | 700 ~ 1,500 | 2,400 |
| 普通建筑（房屋 / 伐木场 / 磨坊 / 兵营 / 靶场 / 马厩） | 1,000 ~ 2,400 | 3,500 |
| 核心地标建筑（城镇中心 / 城堡 / 奇观） | 2,200 ~ 4,800 | 7,000 |

---

## 3. Blender 5.3.0 自动化构建规范（Concept-to-3D 精品闭环）
* **推荐精品工作流（尤其是地标建筑、四文明建筑风格、场景生态与精锐兵种）**：
  1. **先出概念参考图**（保存至 `packages/assets-gen/concepts/`）：按统一「风格化暖调中世纪绘本微缩沙盘」基调、38° 等距 3/4 视角生成风格板/三视图，锁定剪影比例、屋顶弧度、文化纹样与配色；
  2. **照图精雕建模**：在 Blender 5.3.0 Python 脚本中对照概念图还原建筑层次、倒角、檐口、拱廊、道具与顶点色 AO 明暗过渡；
  3. **等距预览对比自审**：渲染 `packages/assets-gen/previews/` 等距预览图与概念图对比，修正剪影或色彩偏差后再输出最终 `.glb`。
* 统一调用封装：`packages/assets-gen/blender/common_utils.py`
* 统一构建命令：`pnpm assets:build`（自动探测 `F:\SteamLibrary\steamapps\common\Blender\blender.exe`，批量运行无头 Python 脚本生成 `.glb`，并编译 `packages/client/public/assets/manifest.json`）。
* 所有输出 `.glb` 放置在 `packages/client/public/assets/models/<category>/<asset_id>.glb`，由 `manifest.json` 映射至逻辑 `defId + archSet + age`。

---

## 4. 2D 贴图与 UI 美术规范（AI 生图高光区）
* **无缝 PBR 材质贴图**（`512×512` 或 `1024×1024` 可无缝平铺 PNG/WebP）：草地、泥土小径、荒漠沙地、雪原、岩石崖壁、石砖墙、木板、茅草顶、红陶瓦顶、东亚灰瓦顶。
* **UI 2D 精品图标**（`128×128` 统一深棕描边与暖金高光风格）：单位头像、建筑建造图标、科技树图标、资源图标、4 大文明纹章盾徽。
* **主界面与加载图**（`1920×1080`）：史诗中世纪城堡与四文明军团对峙风格化插画。
