# TASK-174：M18 核心高频旧建筑精雕翻新 — 13 栋经济/军事/科技常规建筑真 PBR + WebP 重制

> **负责线**：Codex 2（接续 `TASK-169` 之后执行）  
> **所属里程碑**：M18（繁荣帝国数值重塑 · 跨时代建筑演化 · 全库真 PBR/WebP 翻新）  
> **核心目标**：目前黑暗民居、伐木场、采矿营地、磨坊、农田、黑暗兵营、封建靶场/马厩、铁匠铺、攻城厂、市场、修道院、大学这 **13 栋玩家每局必造的高频主力建筑**仍是旧版程序化塑料感 PNG 模型。通过「2D 三视图设计 → Blender 5.3 精雕 + 22 套 1024px 真写实 PBR 材质球 + WebP 压缩」原地全面翻新，让玩家从第 1 分钟到城堡时代满屏都是电影级质感！

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改以下**专属旧生成器脚本**与概念目录，**严禁触碰 `asset-catalogue.ts`、`TASK-173/175/176` 脚本或前端/模拟代码**（单文件严格控制在 `≤ 780` 行）：

- **概念设计目录**：`packages/assets-gen/concepts/m18_core_eco_tech/`
- **专属生成器脚本（原地升级，零改 `asset-catalogue.ts`！）**：
  - `packages/assets-gen/blender/gen_wave3_houses.py`（`house_west_europe_dark`）
  - `packages/assets-gen/blender/gen_wave3_camps.py`（`lumber_camp_dark`、`mining_camp_dark`）
  - `packages/assets-gen/blender/gen_wave3_mill.py`（`mill_dark`）
  - `packages/assets-gen/blender/gen_wave4_farm.py`（`farm`）
  - `packages/assets-gen/blender/gen_wave3_yards.py`（`barracks_west_europe_dark`、`archery_range_west_europe_feudal`）
  - `packages/assets-gen/blender/gen_wave3_stable.py`（`stable_west_europe_feudal`）
  - `packages/assets-gen/blender/gen_wave4_workshops.py`（`blacksmith_west_europe_feudal`、`siege_workshop_west_europe_castle`）
  - `packages/assets-gen/blender/gen_wave4_civic.py`（`market_west_europe_feudal`、`monastery_west_europe_castle`）
  - `packages/assets-gen/blender/gen_wave5_college.py`（`university_west_europe_castle`）

---

## 2. 翻新标准与设计要求

1. **三视图先行 → 精雕建模 → 双图验收**：
   - 先用内置文生图产出清晰的建筑正/侧/等轴 3/4 制作视图存至 `concepts/m18_core_eco_tech/`；
   - 在上述 Blender 5.3.0 脚本中大幅提升建筑结构真实感（木桁架/茅草层叠/石砌底座/风车翼板/熔炉烟囱/箭靶马栏/哥特修道院彩窗与钟楼/大学拱廊穹顶/农田垄沟麦浪与篱笆道具），彻底摆脱早期方块拼凑感！
2. **严格按 M15 放宽面数标准精雕重做（旧模型仅 4k–6k 严重不达标，必须全部重做！）**：
   - 这 13 栋均属 `building_standard`（预算 `targetMax: 26,000 / hardLimit: 45,000`），除平铺农田 `farm`（可精雕垄沟麦束栅栏水渠至 `6k–12k`）外，其余 12 栋建筑全部精雕至 **`16,000 – 34,000` 三角面**，彻底告别早期 4k–6k 低模方块感！
   - 全面切换至 `packages/assets-gen/textures/materials/` 下 22 套 1024px 真写实 PBR 材质球与 `pbr_craft.finish_pbr`（含法线/粗糙度微反差/腔体 AO），GLB 内嵌贴图全部导出为 **WebP**（清零这 13 栋的旧 PNG 贴图！）；
   - 保持各自原有的占地包络（`2×2` / `3×3`）、底面 `(0,0,0)` 归零与 `MAT_TEAM_COLOR` 阵营槽，单栋体积争取 `≤ 5–6 MB`。
3. **重点时代连贯性**：
   - 黑暗民居/黑暗兵营走质朴粗木茅草风，与 M15-W2 封建/城堡版本形成明显递进；
   - 封建靶场/马厩/铁匠铺/市场走半木结构夯土石基风，为 `TASK-173` 的城堡/帝王版本做好阶梯衔接。

---

## 3. 验收命令与汇报要求

```powershell
pnpm assets:build --only house_west_europe_dark,lumber_camp_dark,mining_camp_dark,mill_dark,farm,barracks_west_europe_dark,archery_range_west_europe_feudal,stable_west_europe_feudal,blacksmith_west_europe_feudal,siege_workshop_west_europe_castle,market_west_europe_feudal,monastery_west_europe_castle,university_west_europe_castle --skip-previews --jobs 3
pnpm assets:inspect --id house_west_europe_dark,mill_dark,blacksmith_west_europe_feudal,market_west_europe_feudal,monastery_west_europe_castle,university_west_europe_castle
pnpm assets:validate --quiet
pnpm squad:status
```
完成后汇报 13 栋建筑的面数、体积、WebP 切换确认与双图自检结论。
