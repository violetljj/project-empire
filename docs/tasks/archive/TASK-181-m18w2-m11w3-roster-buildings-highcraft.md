# TASK-181: M18-W2 八文明第 2 专属建筑与 M11-W3 扩编三建筑高精几何重塑（11 栋）

- **负责线程**：Codex 4 (`01a21836-d8e4-7862-89d9-058b36187cf1`)
- **阶段**：M18-W2（全库最后 58 件旧资产 100% 高模精雕齐平）
- **状态**：进行中

---

## 1. 背景与目标

`gen_m11w3_roster.py` 中的 4 艘文明旗舰已于 M18 完成高精重制，但其中的 **8 大文明第 2 专属特色建筑 + 3 栋扩编通用主力建筑（前线军帐/帝国国库/重型棱堡，共 11 栋）** 目前仍停留在 `3.5k–9.4k` 面。本工单将这 11 栋建筑全部按放宽后的 M15/M18 预算精雕翻新至 22k–38k 面高模标准。

## 2. 资产清单与面数/技术合同

| 模型 ID | 所属生成器 | 档位与目标面数 | 占地 / 规范 |
| :--- | :--- | :--- | :--- |
| `war_camp` | `gen_m11w3_roster.py` | `building_standard` · **20,000–30,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `treasury_vault` | `gen_m11w3_roster.py` | `building_standard` · **26,000–38,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `stone_bastion` | `gen_m11w3_roster.py` | `building_standard` · **28,000–40,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `jousting_arena` | `gen_m11w3_roster.py` | `building_standard` · **26,000–38,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `khan_ger_fort` | `gen_m11w3_roster.py` | `building_standard` · **26,000–38,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `pagoda_beacon` | `gen_m11w3_roster.py` | `building_standard` · **24,000–36,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `madrasa_dome` | `gen_m11w3_roster.py` | `building_standard` · **26,000–38,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `runestone_circle` | `gen_m11w3_roster.py` | `building_standard` · **20,000–32,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `theodosian_bastion` | `gen_m11w3_roster.py` | `building_standard` · **28,000–40,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `obsidian_forge` | `gen_m11w3_roster.py` | `building_standard` · **22,000–34,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `iron_rail_depot` | `gen_m11w3_roster.py` | `building_standard` · **26,000–38,000** 面 | `3×3` · `MAT_TEAM_COLOR` |

## 3. 创作与管线要求

1. **2D 概念三视图先行**：使用内置文生图产出干净纯色底的三视图/等轴 3/4 设计稿，存至 `packages/assets-gen/concepts/m18_w2_roster_buildings/`。**大胆释放特色建筑表现力**：如中世纪骑士比武场（看台篷布+双道护栏+纹章彩旗）、可汗金帐堡垒、玄曜八角多檐烽火宝塔、沙漠青金瓷砖穹顶经学院、北欧古树巨石符文祭环、狄奥多西红白条石三重城堡、太阳神黑曜石神火工坊、赤铁蒸汽轨道枢纽与装甲库等。
2. **100% 真 PBR + WebP**：全面接入 `pbr_craft.py` 22 套 1024px 真实写实 PBR 材质与 WebP 内嵌纹理导出，保留醒目阵营色 `MAT_TEAM_COLOR` 部件。
3. **严格文件边界与反屎山红线**：
   - **仅可写入**：`gen_m11w3_roster.py`（**只改上述 11 栋建筑，绝不动已翻新的 `viking_longboat`/`treasure_junk`/`mamluk_dhow`/`dromon_fire_ship` 4 艘旗舰，也绝不动自渲染透明图标逻辑！**）、`m11w3_civ_buildings.py`，以及新建辅助模块 `packages/assets-gen/blender/m18_w2_roster_buildings_*.py`（**每个文件严格 `≤ 450` 行**）与 `packages/assets-gen/concepts/m18_w2_roster_buildings/`。
   - 请趁机将 `gen_m11w3_roster.py` 主脚本瘦身至 `≤ 450` 行（把建筑实现移入新模块），避免触碰任何 `gen_m10_*` / `gen_m11_naval.py` 等他线文件。
   - **禁止修改** `asset-catalogue.ts` 或其他工单的脚本与资产。

## 4. 验收命令与自检

```powershell
pnpm assets:build --only war_camp,treasury_vault,stone_bastion,jousting_arena,khan_ger_fort,pagoda_beacon,madrasa_dome,runestone_circle,theodosian_bastion,obsidian_forge,iron_rail_depot --skip-previews
pnpm assets:inspect --id pagoda_beacon
pnpm assets:inspect --id jousting_arena
pnpm assets:inspect --id iron_rail_depot
pnpm assets:inspect --id theodosian_bastion
pnpm assets:validate
pnpm squad:status --fast
```

要求：11 个模型全部通过 `assets:validate`（含 WebP 与预算检查）、透明图标清晰无裁切、审片卡与概念稿双图核验满意、0 大文件告警。完成后简洁回报各模型实际面数与验收结果。
