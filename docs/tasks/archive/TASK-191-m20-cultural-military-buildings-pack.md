# TASK-191: M20 非西欧三大文化圈常规军事建筑外观分化（9 座高模真 PBR + WebP + Draco）

- **负责线程**：Codex 4 (`01a21836-d8e4-7862-89d9-058b36187cf1`)
- **阶段**：M20（性能终极大优化 + Draco 瘦身 + 新经济 AI 平衡 + 微操/引导 + 3 文化军事建筑 + 桌面封装）
- **状态**：进行中

---

## 1. 背景与目标

目前全 8 文明已拥有独立主城、民居、城堡、奇观与双专属建筑，但玄曜（东亚）、新月（沙漠绿洲）、霜狼（北欧）与苍穹（草原）建造常规兵营、靶场、马厩时仍复用西欧木石建筑，同框时城邦风貌仍有割裂。

`AssetManager.resolveFamily()` 已原生按 `archStyle` 自动解析模型（零模拟核硬编码！）。本工单新建 **9 座高辨识度非西欧文化圈常规军事建筑**（全库 `205 → 214` GLB），让多文明城池从军营到马厩都充满纯粹异域历史建筑美感！

## 2. 资产清单与技术合同（共 9 栋，全部 `3×3`、`building_standard`）

| 模型 ID | `logicalKey` | `archStyle` | `age` | 目标面数（真 PBR + WebP + Draco） |
| :--- | :--- | :--- | :--- | :--- |
| `barracks_east_asia_feudal` | `barracks` | `east_asia` | `feudal` | **24,000–36,000** 面 · `MAT_TEAM_COLOR` |
| `archery_range_east_asia_feudal` | `archery_range` | `east_asia` | `feudal` | **22,000–34,000** 面 · `MAT_TEAM_COLOR` |
| `stable_east_asia_feudal` | `stable` | `east_asia` | `feudal` | **24,000–36,000** 面 · `MAT_TEAM_COLOR` |
| `barracks_desert_oasis_feudal` | `barracks` | `desert_oasis` | `feudal` | **24,000–36,000** 面 · `MAT_TEAM_COLOR` |
| `archery_range_desert_oasis_feudal` | `archery_range` | `desert_oasis` | `feudal` | **22,000–34,000** 面 · `MAT_TEAM_COLOR` |
| `stable_desert_oasis_feudal` | `stable` | `desert_oasis` | `feudal` | **24,000–36,000** 面 · `MAT_TEAM_COLOR` |
| `barracks_nordic_viking_feudal` | `barracks` | `nordic_viking` | `feudal` | **24,000–36,000** 面 · `MAT_TEAM_COLOR` |
| `archery_range_steppe_nomad_feudal` | `archery_range` | `steppe_nomad` | `feudal` | **22,000–34,000** 面 · `MAT_TEAM_COLOR` |
| `stable_steppe_nomad_feudal` | `stable` | `steppe_nomad` | `feudal` | **24,000–36,000** 面 · `MAT_TEAM_COLOR` |

## 3. 创作与管线要求

1. **2D 概念三视图先行**：使用内置文生图产出干净纯色底的建筑三视图/等轴 3/4 制作稿，存至 `packages/assets-gen/concepts/m20_cultural_mil/`。**尽情发挥三大文化圈军事建筑想象力**：
   - **东亚（玄曜）**：飞檐青瓦点将台兵营（兵器架+红漆柱+演武石坪）、廊亭箭靶演射场、歇山顶御马厩与木栏饮马槽；
   - **沙漠绿洲（新月）**：夯土拱门带青金花砖与遮阳彩篷的军事营院、高垛沙石靶场、棕榈拱廊阿拉伯战马厩；
   - **北欧与草原（霜狼/苍穹）**：维京雕龙木盾长屋兵营（篝火+圆盾壁挂+武器架）、草原毡棚骑射靶场与彩绳围栏大汗战马厩！
2. **100% 真 PBR + WebP + 直接开启 Draco 导出**：
   - 全面接入 `pbr_craft.py` 22 套 1024px 写实 PBR 材质；
   - 在 `gen_m20_cultural_military.py` 调用 `export_glb(...)` 时**显式传入** `export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6`，不依赖其他线程修改 `common_utils.py`；
   - 确保 `MAT_TEAM_COLOR` 战旗/彩篷在蓝红阵营下 0.5 秒一眼辨识。
3. **注册目录与单文件规范**：
   - 在 `packages/assets-gen/src/asset-catalogue.ts` 末尾追加这 9 项（绑定到 `gen_m20_cultural_military.py`）。
   - 几何辅助模块按文化拆分为 `m20_cultural_mil_east.py`、`m20_cultural_mil_desert.py`、`m20_cultural_mil_north_steppe.py`，**每个 `.py` 文件严格 `≤ 450` 行**！

## 4. 严格文件边界

- **仅可写入**：
  - `packages/assets-gen/blender/gen_m20_cultural_military.py`（新建，`≤ 350` 行）
  - `packages/assets-gen/blender/m20_cultural_mil_*.py`（新建，每文件 `≤ 450` 行）
  - `packages/assets-gen/concepts/m20_cultural_mil/`
  - `packages/assets-gen/src/asset-catalogue.ts`（仅追加 9 项）
  - 仅构建并发布这 9 个新模型与图标（通过 `pnpm assets:build --only ... --skip-previews` 安全合入 `manifest.json`）
- **禁止修改**：`common_utils.py`、`check-output.ts` 或任何既有 205 个模型！

## 5. 验收命令

```powershell
pnpm assets:build --only barracks_east_asia_feudal,archery_range_east_asia_feudal,stable_east_asia_feudal,barracks_desert_oasis_feudal,archery_range_desert_oasis_feudal,stable_desert_oasis_feudal,barracks_nordic_viking_feudal,archery_range_steppe_nomad_feudal,stable_steppe_nomad_feudal --skip-previews
pnpm assets:inspect --id barracks_east_asia_feudal
pnpm assets:inspect --id stable_desert_oasis_feudal
pnpm assets:inspect --id barracks_nordic_viking_feudal
pnpm assets:inspect --id stable_steppe_nomad_feudal
pnpm assets:validate
pnpm squad:status --fast
```

要求 9 个新模型全部通过 `assets:validate`（含 WebP 与预算）、审片卡与 2D 概念图双图核验满意、0 大文件告警，完成后简洁回报 9 模型实际面数与体积。
