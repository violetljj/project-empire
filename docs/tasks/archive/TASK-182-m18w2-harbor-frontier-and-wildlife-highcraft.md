# TASK-182: M18-W2 港口海防、前线木防/商驿与四大野生猛兽高精几何重塑（11 件）

- **负责线程**：Codex 5 (`01a219ea-fd3d-7792-89ab-7e6b380adf0b`)
- **阶段**：M18-W2（全库最后 58 件旧资产 100% 高模精雕齐平）
- **状态**：进行中

---

## 1. 背景与目标

本工单包圆全库最后 7 栋低模功能/城防/海港建筑（码头/海防炮台/木墙/木门/前哨站/中立商驿/古道贸易驿站 + 野战拒马桩）以及 4 种中立生态猛兽（野猪/灰狼/棕熊/荒漠雄狮，目前仅 `2.4k–3.2k` 面），实现 **205/205 全库零低模死角**！

## 2. 资产清单与面数/技术合同

| 模型 ID | 所属生成器 | 档位与目标面数 | 占地 / 规范 |
| :--- | :--- | :--- | :--- |
| `dock` | `gen_m11_naval.py` | `building_landmark` · **32,000–46,000** 面 | `3×3` · `MAT_TEAM_COLOR` |
| `harbor_fort` | `gen_m11_naval.py` | `building_standard` · **26,000–38,000** 面 | `2×2` · `MAT_TEAM_COLOR` |
| `neutral_market` | `gen_caravanserai.py` | `building_landmark` · **28,000–42,000** 面 | `2×2` · 无强制阵营色 |
| `trade_waystation` | `gen_m10_strategic_and_forts.py` | `building_landmark` · **28,000–42,000** 面 | `2×2` · 无强制阵营色 |
| `palisade_wall` | `gen_wave6_barracks_palisade.py` | `building_standard` · **14,000–22,000** 面 | `1×1` · `MAT_TEAM_COLOR` |
| `palisade_gate` | `gen_wave2_timber.py` | `building_standard` · **16,000–24,000** 面 | `1×1` · `MAT_TEAM_COLOR` |
| `outpost` | `gen_wave2_timber.py` | `building_standard` · **16,000–24,000** 面 | `1×1` · `MAT_TEAM_COLOR` |
| `field_stakes` | `gen_m10_strategic_and_forts.py` | `building_standard` · **4,500–8,000** 面 | `1×1` · 无强制阵营色 |
| `wild_boar` | `gen_m11_wildlife_fish.py` (`m11_predators.py`) | `infantry` (`9k/15k`) · **7,000–10,500** 面 | 保留完整骨骼与 `idle`/`walk`/`attack`/`death` 4 套动画 |
| `gray_wolf` | `gen_m11_wildlife_fish.py` (`m11_predators.py`) | `infantry` (`9k/15k`) · **7,000–10,500** 面 | 保留完整骨骼与 `idle`/`walk`/`attack`/`death` 4 套动画 |
| `brown_bear` | `gen_m11_wildlife_fish.py` (`m11_predators.py`) | `infantry` (`9k/15k`) · **7,500–11,000** 面 | 保留完整骨骼与 `idle`/`walk`/`attack`/`death` 4 套动画 |
| `desert_lion` | `gen_m11_wildlife_fish.py` (`m11_predators.py`) | `infantry` (`9k/15k`) · **7,500–11,000** 面 | 保留完整骨骼与 `idle`/`walk`/`attack`/`death` 4 套动画 |

*(合计 12 件资产：8 建筑/城防 + 4 猛兽)*

## 3. 创作与管线要求

1. **2D 概念三视图先行**：使用内置文生图产出干净纯色底的三视图/等轴设计稿，存至 `packages/assets-gen/concepts/m18_w2_frontier_wildlife/`。**充分释放写实历史造型张力**：
   - `dock` 与 `harbor_fort`：打造富有港湾层次的石砌防波堤、木栈桥吊臂、货箱渔网船坞棚、海岸八角炮台与铜炮射击孔；
   - `neutral_market` & `trade_waystation`：充满丝路商旅烟火气的彩篷集市、饮马槽、马车货垛、驿灯与界碑；
   - `palisade_wall`/`palisade_gate`/`outpost`/`field_stakes`：厚重原木削尖、斜撑绑绳、观察瞭望火盆与带铁箍横木的野战反骑拒马；
   - **4 大野生猛兽**：解剖级真实肌肉轮廓（公猪厚肩脊鬃毛弯獠牙、荒原灰狼流线躯干蓬松尾毛、棕熊浑厚肩峰巨掌、雄狮浓密鬃毛健硕后肢），采用光滑柔和的写实面块与自然眼窝阴影（严禁怪异鼓球状假眼！），**必须完整保留骨骼柔和蒙皮与 `idle`/`walk`/`attack`/`death` 4 套流畅动作**。
2. **100% 真 PBR + WebP**：全面接通 `pbr_craft.py` 22 套 1024px 真实写实 PBR 材质与 WebP 内嵌贴图导出。
3. **严格文件边界与跨文件保护红线**：
   - **仅可写入**：
     - `gen_m11_naval.py`（**只改 `dock`/`harbor_fort`，绝不动已翻新的 6 艘战舰！**）
     - `gen_wave2_timber.py`, `gen_wave6_barracks_palisade.py`, `gen_caravanserai.py`
     - `gen_m10_strategic_and_forts.py`（**只改 `trade_waystation`/`field_stakes`，不动富矿与 3 炮塔！**）
     - `m11_predators.py`（**绝不动 `m11_fish_school.py`！**）
     - 新建辅助模块 `packages/assets-gen/blender/m18_w2_frontier_wildlife_*.py`（**每个文件严格 `≤ 450` 行**）与 `packages/assets-gen/concepts/m18_w2_frontier_wildlife/`。
   - **严禁删除或破坏既有导出符号**（其他脚本依赖导入）：`standing_rigging`, `carvel_hull`, `lantern`, `PIGMENTS`, `PAINT`, `beacon`, `breeze`, `gate_leaf`, `hewn_log`, `earthwork`, `fieldstone`。请把新几何构建代码放到新辅助模块并保持旧辅助导出完好！
   - 趁机将 `gen_m11_naval.py` 与 `gen_m10_strategic_and_forts.py` 控在 `≤ 600` 行以内。
   - **禁止修改** `asset-catalogue.ts` 或其他工单的脚本与资产。

## 4. 验收命令与自检

```powershell
pnpm assets:build --only dock,harbor_fort,neutral_market,trade_waystation,palisade_wall,palisade_gate,outpost,field_stakes,wild_boar,gray_wolf,brown_bear,desert_lion --skip-previews
pnpm assets:inspect --id dock
pnpm assets:inspect --id harbor_fort
pnpm assets:inspect --id trade_waystation
pnpm assets:inspect --id desert_lion
pnpm assets:inspect --id gray_wolf
pnpm assets:validate
pnpm squad:status --fast
```

要求：12 个模型全部通过 `assets:validate`（含 WebP、预算与 4 猛兽 4 套骨骼动画轨检查）、审片卡与概念稿双图核验满意、0 大文件告警。完成后简洁回报各模型实际面数与验收结果。
