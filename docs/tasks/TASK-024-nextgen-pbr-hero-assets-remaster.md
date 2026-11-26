# TASK-024: 次世代 Blender 5.3 PBR 质感管线 + 8 大王牌资产精雕重制（Visual Benchmark）

- **负责线程**：Codex 2（Blender 5.3.0 首席 3D 技术美术）
- **前置解锁**：Antigravity 已将 `ASSET_TRI_BUDGETS` 全面解放 **2.5×~3×**：
  - `resource`: target `1,400` / hard `2,400`
  - `infantry`: target `1,800` / hard `3,000`
  - `cavalry_siege`: target `3,600` / hard `5,800`
  - `building_standard`: target `5,000` / hard `8,000`
  - `building_landmark`: target `9,500` / hard `15,000`
- **严格文件边界（零重叠）**：
  - 允许修改/新增：`packages/assets-gen/**`, `packages/client/public/assets/**`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/**`, `packages/client/src/**`

---

## 1. 核心目标：发挥你的全部 Blender 5.3 实力，打造“一眼惊艳”的次世代微缩帝国标杆！

玩家实机体验后反馈当前模型还偏“低模纸雕”，未能发挥出你的全部艺术功力。本轮**绝不铺量**，只精雕 **8 个屏幕最核心的王牌资产**，同时建立一套可复用的**真 PBR 风格化材质管线**（同步匹配 Codex 4 正在接入的 Three.js PMREM 天空金属反射 IBL 与暖光 Bloom 后处理）！

目标视觉标杆：**《帝国时代 IV》写实微缩建筑材质 ×《庄园领主》自然树林与光影体积 × 雕塑级微缩战棋精致感**。

## 2. 技术升级核心（新建 `packages/assets-gen/blender/pbr_craft.py`，`≤ 350` 行）

1. **真 PBR 三通道手绘贴图（嵌入 GLB）**：
   - 从高精细度程序化高度场同时生成：
     - **Albedo（512×512+）**：细腻砖缝、木纹年轮、瓦片苔藓、锤纹钢甲、织物纹理；
     - **Normal Map（切线空间法线贴图）**：让砖石接缝、瓦片叠压、树皮沟壑、盔甲铆钉在定向阳光下呈现强烈立体浮雕感；
     - **Roughness + Metallic Map（glTF ORM 规范或独立 Roughness/Metallic 节点连接 Principled BSDF）**：钢铁铠甲/长矛刃/金矿晶簇/铜钟真正高金属度低粗糙度（`Metallic 0.85~0.95, Roughness 0.18~0.32`），在 IBL 下耀眼反光；石头/茅草/布袍保持柔和哑光（`Roughness 0.78~0.94`）。
2. **告别一刀切 `flatShading`——光滑与锐边倒角混合着色**：
   - 战马躯干、人物披风/甲片、树干树冠采用 **Smooth Shading + Bevel / Edge Split 锐边控制**，彻底告别折纸多面体塑料感！
   - 配合**角落与贴地顶点 AO 烘焙（Vertex Color Cavity/Ground AO）**，让屋檐下、城墙脚、马鞍缝隙、树冠深处拥有深沉温暖的雕塑暗部。
3. **暖光灯窗自发光（对接 Codex 4 Bloom）**：
   - 城镇中心与城堡的拱窗/门廊灯笼使用温暖琥珀色自发光材质（`Emission Color = (1.0, 0.72, 0.32, 1.0)`, `Emission Strength = 1.65`），一进游戏就有活生生的炉火灯影！

## 3. 首批 8 大王牌资产精雕重制（全部用 `--only ... --skip-previews` 增量构建）

| # | 资产 ID | 精雕升级重点（充分利用解放后的 3× 面数预算！） |
| :-: | :--- | :--- |
| 1 | `oak_tree` | 告别球形团块！雕出扭曲苍劲树干、盘结带苔树根、分叉主枝 + **多层次不规则蓬松错落手绘叶簇**（带外亮内暗 AO 体积感，约 1,400–2,000 面） |
| 2 | `pine_tree` | 告别几何圆锥！真实略弯松干 + **4–5 层自然下垂参差枝叶扇片**，剪影如画、层次分明（约 1,300–1,900 面） |
| 3 | `gold_mine` | 层理分明的深灰花岗岩脉 + **数十枚尖锐折面纯金晶簇**（真金属材质 `Metallic 0.94, Roughness 0.18` + 细碎散落矿石与木撑矿渣，约 1,100–1,700 面） |
| 4 | `town_center_west_europe_dark` | 旗舰开局焦点！加厚立体原木梁架、真实倾斜叠压茅草/木瓦层次、石砌台阶与水井细节、暖黄自发光炉火窗、雕刻木栅栏与飘动纹章旗（保留 `MAT_TEAM_COLOR`，约 7,000–11,000 面） |
| 5 | `castle_west_europe_castle` | 史诗地标！深凹箭垛与马西科利突堞、带法线浮雕的大石砌主堡、四角精致塔楼尖顶与金饰顶球、吊闸铁栅门、暖光高窗与飘扬巨幅战旗（保留 `MAT_TEAM_COLOR`，约 8,500–12,500 面） |
| 6 | `villager` | 彻底重塑非火柴人比例！立体头身肩腰廓形、带帽檐宽布帽/头巾、亚麻工装褶皱与皮带袋、金属斧/工具头光泽（**严格保留** `idle/walk/attack/death/gather/build` 全部 6 轨骨骼动画与 `MAT_TEAM_COLOR`，约 1,500–2,200 面） |
| 7 | `knight` | 史诗重骑标杆！解剖弧度优美的雕塑级战马 + 阵营色马衣披挂 + 镀银抛光板甲骑士（带头盔面甲、肩甲、披风、纹章鸢盾与闪亮长剑/骑枪，**严格保留** `idle/walk/attack/death` 与 `MAT_TEAM_COLOR`，约 3,400–4,800 面） |
| 8 | `archer` | 精致立体游侠弓手！连帽皮甲披风、斜挎满载羽箭的雕花箭囊、反曲木弓与拉弦姿态（**严格保留** `idle/walk/attack/death` 与 `MAT_TEAM_COLOR`，约 1,600–2,300 面） |

> 同步为重制后的 8 个资产刷新其 128×128 图标（仅增量渲染这 8 个），并保持 `minY ≈ 0.000`、`footprintTiles` 不越界。

## 4. Non-Goals（严格禁止过度工程）

- **严禁**重导未列出的其他 66 个旧模型！只增量重导上述 8 个 ID。
- **严禁**新建任何临时压测目录或复制仓库做基准测试。
- **严禁**破坏现有动画轨道名或 `MAT_TEAM_COLOR` 材质槽名。

## 5. 最小验收命令（跑通即交付）

```bash
pnpm assets:build --only oak_tree,pine_tree,gold_mine,town_center_west_europe_dark,castle_west_europe_castle,villager,knight,archer --skip-previews
pnpm assets:inspect --id oak_tree
pnpm assets:inspect --id gold_mine
pnpm assets:inspect --id knight
pnpm assets:inspect --id town_center_west_europe_dark
pnpm assets:inspect --id castle_west_europe_castle
pnpm assets:validate
pnpm data:lint --strict
```
