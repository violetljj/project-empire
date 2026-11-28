# TASK-178: M18-W2 六大异域文明黑暗主城与黑暗民居高精几何重塑（12 栋）

- **负责线程**：Codex 1 (`01a217e0-0d74-7543-925c-6d2e389b1f05`)
- **阶段**：M18-W2（全库最后 58 件旧资产 100% 高模精雕齐平）
- **状态**：进行中

---

## 1. 背景与目标

本轮 M18 已将全库贴图统一为 100% 真 PBR + WebP，并完成了西欧四时代主城、10 座跨时代建筑、13 栋核心高频建筑以及全军 47 件单位/战舰的高精重塑。现按放宽后的 M15/M18 多边形预算标准，彻底翻新 **6 大异域文明的黑暗时代城镇中心 + 6 栋异域黑暗民居（共 12 栋）**，消除此前 3k–13k 面早期几何体的单薄感，让 8 文明开局 0 秒即拥有电影级体量、辨识度与民族建筑韵味。

## 2. 资产清单与面数/技术合同

| 模型 ID | 所属生成器 | 档位与目标面数 | 占地 / 规范 |
| :--- | :--- | :--- | :--- |
| `town_center_steppe_nomad_dark` | `gen_wave5_eastern.py` | `building_landmark` · **32,000–48,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `town_center_east_asia_dark` | `gen_wave5_eastern.py` | `building_landmark` · **34,000–50,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `town_center_desert_oasis_dark` | `gen_wave5_southern.py` | `building_landmark` · **32,000–48,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `town_center_byzantine_med_dark` | `gen_wave5_southern.py` | `building_landmark` · **34,000–50,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `town_center_nordic_viking_dark` | `gen_wave5_highlands.py` | `building_landmark` · **32,000–48,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `town_center_meso_sun_dark` | `gen_wave5_highlands.py` | `building_landmark` · **32,000–48,000** 面 | `4×4` · `MAT_TEAM_COLOR` |
| `house_steppe_nomad_dark` | `gen_wave6_civ_houses.py` | `building_standard` · **18,000–28,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `house_east_asia_dark` | `gen_wave6_civ_houses.py` | `building_standard` · **20,000–30,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `house_desert_oasis_dark` | `gen_wave6_civ_houses.py` | `building_standard` · **18,000–28,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `house_nordic_viking_dark` | `gen_wave6_civ_houses.py` | `building_standard` · **18,000–28,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `house_byzantine_med_dark` | `gen_wave6_civ_houses.py` | `building_standard` · **20,000–30,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `house_meso_sun_dark` | `gen_wave6_civ_houses.py` | `building_standard` · **18,000–28,000** 面 | `2×2` · `MAT_TEAM_COLOR` |

## 3. 创作与管线要求

1. **2D 概念三视图先行**：使用内置文生图产出干净纯色底的建筑三视图/等轴 3/4 设计稿（含正立面 + 侧立面 + 等轴 3/4 鸟瞰，无强透视畸变），存至 `packages/assets-gen/concepts/m18_w2_exotic_dark/`。**充分发挥对草原毡帐/夯土夯木、玄曜飞檐台基、沙漠泥砖拱廊、北欧维京长屋龙首木雕、拜占庭红砖石拱、太阳神阶梯石筑的造型想象力**，同时注意保持「黑暗时代朴实厚重、与城堡时代主城形成鲜明时代递进」的层次感。
2. **100% 真 PBR + WebP**：全面接通 `pbr_craft.py` 22 套 1024px 真实 PBR 材质与 `export_glb` 默认 WebP 压缩（严禁退回 PNG 或塑料单色材质）；每栋建筑必须有清晰的 `MAT_TEAM_COLOR` 阵营色挂旗/篷布/纹饰，在俯视角 0.5 秒可区分蓝红阵营。
3. **严格文件边界与反屎山红线**：
   - **仅可写入**：`gen_wave5_eastern.py`, `gen_wave5_southern.py`, `gen_wave5_highlands.py`, `gen_wave6_civ_houses.py`，新建辅助模块 `packages/assets-gen/blender/m18_w2_exotic_dark_*.py`（**每个文件严格 `≤ 450` 行**），以及 `packages/assets-gen/concepts/m18_w2_exotic_dark/`。
   - **严禁删除或破坏既有导出符号**（其他脚本依赖导入）：`feather_grass`, `ceremonial_screen`, `horn`, `PALACE_DYES`, `PROFILES`, `STEPPE_DYES`, `MosaicPanels`, `arched_light`, `lantern`, `tessera_ring`, `PAINT`, `fire`, `fret`, `northern_roof`, `shield`, `DYES`。请把新几何代码放在 `m18_w2_exotic_dark_*.py`，原有 `gen_wave*.py` 保持既有辅助导出并薄壳分发。
   - **禁止修改** `asset-catalogue.ts` 或其他工单的脚本与资产。

## 4. 验收命令与自检

```powershell
pnpm assets:build --only town_center_steppe_nomad_dark,town_center_east_asia_dark,town_center_desert_oasis_dark,town_center_byzantine_med_dark,town_center_nordic_viking_dark,town_center_meso_sun_dark,house_steppe_nomad_dark,house_east_asia_dark,house_desert_oasis_dark,house_nordic_viking_dark,house_byzantine_med_dark,house_meso_sun_dark --skip-previews
pnpm assets:inspect --id town_center_east_asia_dark
pnpm assets:inspect --id town_center_nordic_viking_dark
pnpm assets:inspect --id house_steppe_nomad_dark
pnpm assets:validate
pnpm squad:status --fast
```

要求：12 个模型全部通过 `assets:validate`（含 WebP 内嵌确认与面数预算）、审片卡与 2D 概念稿肉眼双图验收一致、0 大文件告警。完成后简洁回报各模型实际面数与验收结果。
