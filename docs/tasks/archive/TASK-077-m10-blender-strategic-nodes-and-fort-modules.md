# TASK-077: M10 中场战略要地（3 件）与立体城防模组（4 件）「2D 概念先行 → Blender 5.3.0 精雕」

## 目标
为 M10A「中场战略资源争夺」与 M10B「立体城防炮塔专精 & 战地拒马桩」预先产出全套 **7 件全新 3D 资产**，严格执行「2D 概念参考图先行 → Blender 5.3.0 + `pbr_craft.py` 精雕 → 自检」闭环！

## 覆盖新增资产（7 件全新 `.glb`，严禁覆盖既有主模型！）
先用 Codex 内置文生图生成统一写实中世纪风格概念板存至 `packages/assets-gen/concepts/`（如 `m10_strategic_nodes_concept.png` 与 `m10_fort_modules_concept.png`），再照图精雕并导出：

### A. 中场战略要地（3 件，均保持自然写实历史风，严禁铁轨/科幻水晶/野生吊车！）
1. **`rich_gold_mine.glb`**（导出至 `models/nature/`，1.4×1.4，高 `0.78–0.92m`，≤ 2,200 tris，`expectsTeamColor: false`）：
   - 比普通金矿更宏大宽阔的**天然王者富金岩脊群**，宽厚耀眼的原生金矿脉与成片大型自然金块嵌于深色花岗岩断层间（材质名含 `gold`/`ore` 触发日光金芒！），周围散落灿烂金砾；
   - **必须保留分层采集子网格**：`Ore_Tier_1`、`Ore_Tier_2`、`Ore_Tier_3`！
2. **`rich_stone_mine.glb`**（导出至 `models/nature/`，1.4×1.4，高 `0.78–0.95m`，≤ 2,200 tris，`expectsTeamColor: false`）：
   - 宏大洁白的**天然皇家大理石/花岗岩采石岩丘**，阶梯状自然洁净石层与锐利节理断面；
   - **必须保留分层采集子网格**：`Rock_Tier_1`、`Rock_Tier_2`、`Rock_Tier_3`！
3. **`trade_waystation.glb`**（导出至 `models/buildings/`，2×2，≤ 6,500 tris，**带 `MAT_TEAM_COLOR`**，占领后旗帜随控制者阵营变色！）：
   - 坐落于战略要道的**中世纪古商道驿站**：石砌里程碑拱门、供商队歇脚的遮阳木棚与饮马水槽、挂满商货麻袋与一根高挑醒目的占领阵营旗杆！

### B. M10B 立体城防与战地工兵模组（4 件，均带 `MAT_TEAM_COLOR`）
4. **`field_stakes.glb`**（导出至 `models/buildings/`，1×1，≤ 1,200 tris）：战地工兵修筑的反骑兵斜插削尖硬木拒马桩阵（绑粗麻绳与铁箍，剪影锋利一眼可辨！）；
5. **`turret_boiling_oil.glb`**（导出至 `models/props/`，0.9×0.9，≤ 1,400 tris）：要塞箭堡顶部悬挑的铁铸滚油大锅与炽热炭火支架（微 `emissive` 火光）；
6. **`turret_springald.glb`**（导出至 `models/props/`，0.9×0.9，≤ 1,500 tris）：架设在箭堡顶台的精工旋转重型扭力弩炮塔座；
7. **`turret_cannon.glb`**（导出至 `models/props/`，0.9×0.9，≤ 1,500 tris）：架设在箭堡顶台的帝王青铜重型要塞火炮台座与炮弹堆。

## 文件边界（严格零重叠 — 与 Codex 1/3/4/5 零冲突！）
- **允许写**：
  - `packages/assets-gen/concepts/m10_*_concept.*`
  - `packages/assets-gen/blender/gen_m10_strategic_and_forts.py`（新建，`< 700` 行）
  - 导出上述 7 个全新 `.glb` 至对应目录（不覆盖任何既有 `.glb`！）
- **严禁写**：`asset-catalogue.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、任何既有 `.glb`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 验收要求
- 自检脚本确认 7 个新 `.glb` 全部非空、`minY ≈ 0`、底面中心 `(0,0,0)`、`export_yup=True`、面数严守上限，富矿脉分层子网格（`Ore_Tier_1..3` / `Rock_Tier_1..3`）与 `MAT_TEAM_COLOR` 100% 合规！
