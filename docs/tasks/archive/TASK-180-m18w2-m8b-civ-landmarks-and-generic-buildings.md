# TASK-180: M18-W2 八文明第 1 专属地标与 M8B 四通用建筑高精几何重塑（12 栋）

- **负责线程**：Codex 3 (`01a21814-10d9-7ca3-9106-00db19fa29c4`)
- **阶段**：M18-W2（全库最后 58 件旧资产 100% 高模精雕齐平）
- **状态**：进行中

---

## 1. 背景与目标

8 大文明的第一专属特色建筑（圣殿修会堂/敖包牧场/皇家太学/商队行宫/蜜酒长厅/渡槽蓄水池/太阳神金字塔/蒸汽熔炉）以及 M8B 四栋通用光环/军事建筑（大粮仓/行会大厅/军械局/大型箭塔堡）目前仅 `6.3k–8.5k` 面，远低于 M15/M18 放宽后的高精标准。本工单将这 **12 栋极具文明辨识度的地标与主力建筑** 全面精雕重塑。

## 2. 资产清单与面数/技术合同

| 模型 ID | 所属生成器 | 档位与目标面数 | 占地 / 规范 |
| :--- | :--- | :--- | :--- |
| `chapter_house` | `gen_m8b_civ_landmarks.py` | `building_landmark` · **32,000–48,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `ovoo_pasture` | `gen_m8b_civ_landmarks.py` | `building_landmark` · **28,000–44,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `imperial_academy` | `gen_m8b_civ_landmarks.py` | `building_landmark` · **34,000–50,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `caravanserai_palace` | `gen_m8b_civ_landmarks.py` | `building_landmark` · **34,000–50,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `mead_hall` | `gen_m8b_civ_landmarks.py` | `building_landmark` · **32,000–48,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `aqueduct_cistern` | `gen_m8b_civ_landmarks.py` | `building_landmark` · **30,000–45,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `sun_pyramid` | `gen_m8b_civ_landmarks.py` | `building_landmark` · **34,000–50,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `steam_foundry` | `gen_m8b_civ_landmarks.py` | `building_landmark` · **34,000–50,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `granary` | `gen_m8b_generic_pack.py` | `building_standard` · **22,000–32,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `guild_hall` | `gen_m8b_generic_pack.py` | `building_standard` · **26,000–36,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `arsenal` | `gen_m8b_generic_pack.py` | `building_standard` · **26,000–36,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `keep_tower` | `gen_m8b_generic_pack.py` | `building_standard` · **26,000–36,000** 面 | `2×2` · `MAT_TEAM_COLOR` |

## 3. 创作与管线要求

1. **2D 概念三视图先行**：使用内置文生图产出干净纯色底的三视图/等轴 3/4 制作稿，存至 `packages/assets-gen/concepts/m18_w2_civ_landmarks/`。**尽情施展 8 文明文化标志性奇观级审美**：如太学的重檐棂星门与碑亭庭院、太阳金字塔的阶梯神庙羽蛇栏板、蒸汽熔炉的黄铜齿轮烟囱高炉、罗马拜占庭双层拱券渡槽水池、北欧龙首巨梁蜜酒宴厅、草原敖包经幡祭石与栅栏牧群等。
2. **100% 真 PBR + WebP**：全面接通 `pbr_craft.py` 22 套 1024px 真实写实 PBR 材质与 WebP 内嵌纹理导出，保留鲜明阵营色 `MAT_TEAM_COLOR` 部件。
3. **严格文件边界与反屎山红线**：
   - **仅可写入**：`gen_m8b_civ_landmarks.py`、`gen_m8b_generic_pack.py`（**只改 `granary`/`guild_hall`/`arsenal`/`keep_tower` 4 栋建筑，绝不动已翻新的 `petard`/`eagle_scout`！**），新建辅助模块 `packages/assets-gen/blender/m18_w2_civ_landmarks_*.py`（**每个文件严格 `≤ 450` 行**），以及 `packages/assets-gen/concepts/m18_w2_civ_landmarks/`。
   - 趁本次重构顺手将 `gen_m8b_civ_landmarks.py` 与 `gen_m8b_generic_pack.py` 主文件瘦身至 `≤ 450` 行（彻底移出大文件观察区），不要依赖或修改其他线程拥有的 `gen_wave*` 脚本。
   - **禁止修改** `asset-catalogue.ts` 或其他工单的脚本与资产。

## 4. 验收命令与自检

```powershell
pnpm assets:build --only chapter_house,ovoo_pasture,imperial_academy,caravanserai_palace,mead_hall,aqueduct_cistern,sun_pyramid,steam_foundry,granary,guild_hall,arsenal,keep_tower --skip-previews
pnpm assets:inspect --id imperial_academy
pnpm assets:inspect --id sun_pyramid
pnpm assets:inspect --id steam_foundry
pnpm assets:inspect --id keep_tower
pnpm assets:validate
pnpm squad:status --fast
```

要求：12 个模型全部通过 `assets:validate`（含 WebP 与预算检查）、审片卡与概念稿双图核验满意、0 大文件告警。完成后简洁回报各模型实际面数与验收结果。
