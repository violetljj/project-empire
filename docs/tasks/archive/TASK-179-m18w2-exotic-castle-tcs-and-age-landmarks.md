# TASK-179: M18-W2 六大异域城堡时代主城与六座时代晋升地标高精几何重塑（12 栋）

- **负责线程**：Codex 2 (`01a217ea-a142-78b1-853c-c0870f0b5b4c`)
- **阶段**：M18-W2（全库最后 58 件旧资产 100% 高模精雕齐平）
- **状态**：进行中

---

## 1. 背景与目标

6 座异域文明城堡时代主城目前处于 14.5k–16k 面，6 座玩家每次升代二选一必建的实体时代地标仅 5.4k–10.5k 面，与刚升级完的 32k–45k 西欧帝王主力建筑同框时明显偏轻。本工单按放宽后的 M15/M18 多边形预算，将这 **12 栋核心地标与异域城堡主城** 全面重塑为博物馆级精雕高模。

## 2. 资产清单与面数/技术合同

| 模型 ID | 所属生成器 | 档位与目标面数 | 占地 / 规范 |
| :--- | :--- | :--- | :--- |
| `town_center_steppe_nomad_castle` | `gen_m10_eastern_courts.py` | `building_landmark` · **38,000–54,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `town_center_east_asia_castle` | `gen_m10_eastern_courts.py` | `building_landmark` · **40,000–56,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `town_center_desert_oasis_castle` | `gen_m10_domed_courts.py` | `building_landmark` · **38,000–54,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `town_center_byzantine_med_castle` | `gen_m10_domed_courts.py` | `building_landmark` · **40,000–56,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `town_center_nordic_viking_castle` | `gen_m10_nordic_hall.py` | `building_landmark` · **38,000–54,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `town_center_meso_sun_castle` | `gen_m10_sun_court.py` | `building_landmark` · **38,000–54,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `landmark_feudal_eco` | `gen_m10a_age_landmarks.py` | `building_landmark` · **32,000–46,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `landmark_feudal_mil` | `gen_m10a_age_landmarks.py` | `building_landmark` · **32,000–46,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `landmark_castle_eco` | `gen_m10a_age_landmarks.py` | `building_landmark` · **38,000–52,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `landmark_castle_mil` | `gen_m10a_age_landmarks.py` | `building_landmark` · **38,000–52,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `landmark_imperial_eco` | `gen_m10a_age_landmarks.py` | `building_monument` · **54,000–76,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `landmark_imperial_mil` | `gen_m10a_age_landmarks.py` | `building_monument` · **54,000–76,000** 面 | `4×4` · `MAT_TEAM_COLOR` |

## 3. 创作与管线要求

1. **2D 概念三视图先行**：使用内置文生图产出干净纯色底的建筑三视图/等轴 3/4 制作稿，存至 `packages/assets-gen/concepts/m18_w2_courts_landmarks/`。**尽情发挥宏伟礼制建筑想象力**：异域城堡主城要比黑暗期有阶跃式华丽跃升（金顶/琉璃重檐/双层穹顶/羽蛇祭台/维京大木厅雕梁/草原金帐汗庭）；6 座时代地标按封建/城堡/帝王 × 经济/军事呈现鲜明递进史诗轮廓，帝王地标具备纪念碑级气魄。
2. **100% 真 PBR + WebP**：全面接入 `pbr_craft.py` 22 套 1024px 真实写实 PBR 材质与 WebP 内嵌贴图导出，保留清晰辨识的 `MAT_TEAM_COLOR` 旗帜/琉璃带/仪仗布饰。
3. **严格文件边界与反屎山红线**：
   - **仅可写入**：`gen_m10_eastern_courts.py`, `gen_m10_domed_courts.py`, `gen_m10_nordic_hall.py`, `gen_m10_sun_court.py`, `gen_m10a_age_landmarks.py`，新建辅助模块 `packages/assets-gen/blender/m18_w2_courts_landmarks_*.py`（**每个文件严格 `≤ 450` 行**），以及 `packages/assets-gen/concepts/m18_w2_courts_landmarks/`。
   - **严禁删除或破坏既有导出符号**（奇观与其他脚本依赖导入）：`guardian`, `PAINT`, `arch`, `drape`, `zellij`, `batter`, `disk`, `face_block`, `frieze`, `leaf`, `serpent`。请保留原导出并将高模构建器拆至新辅助模块。
   - **禁止修改** `asset-catalogue.ts` 或其他工单的脚本与资产。

## 4. 验收命令与自检

```powershell
pnpm assets:build --only town_center_steppe_nomad_castle,town_center_east_asia_castle,town_center_desert_oasis_castle,town_center_byzantine_med_castle,town_center_nordic_viking_castle,town_center_meso_sun_castle,landmark_feudal_eco,landmark_feudal_mil,landmark_castle_eco,landmark_castle_mil,landmark_imperial_eco,landmark_imperial_mil --skip-previews
pnpm assets:inspect --id town_center_east_asia_castle
pnpm assets:inspect --id town_center_byzantine_med_castle
pnpm assets:inspect --id landmark_imperial_mil
pnpm assets:validate
pnpm squad:status --fast
```

要求：12 个模型全部通过 `assets:validate`（含 WebP 与预算检查）、审片卡与概念稿双图核验满意、0 大文件告警。完成后简洁回报各模型实际面数与验收结果。
