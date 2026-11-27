# TASK-091 — 文明时代建筑跃迁 3D 资产包：6 大异域文明城堡/帝王城镇中心 + 城堡期房屋/兵营

- **负责人**：Codex 1
- **所属阶段**：M10 建筑随文明时代演进专项（与 Codex 4 `TASK-090` 实时模型热替换完美联动！）
- **痛点与目标**：目前只有西欧文明拥有 4 时代城镇中心（`dark/feudal/castle/imperial`），其他 6 大异域建筑风格（草原、东亚、沙漠、北欧、拜占庭、太阳神国）都只有 1 座黑暗时代城镇中心，升入城堡/帝王时代建筑剪影不会脱胎换骨！现在我们已经放宽了高阶建筑预算（`building_landmark` 高达 **`18,000` 面**），请打造一批**一眼震撼、跨时代轮廓跃迁**的城堡期核心 3D 建筑！

---

## 0. 严禁越界声明（零冲突多线协作）

- **仅允许修改 `packages/assets-gen/**` 与 `packages/client/public/assets/**`**（`asset-catalogue.ts`、`gen_portraits.py`、新建独立 Blender 脚本如 `gen_m10_age_buildings.py`）。
- **绝对禁止修改 `packages/contracts/**`、`packages/data/**`、`packages/sim/**`、`packages/client/src/**`、`tools/**`**。
- **必须遵守 `docs/ASSET_PIPELINE.md` 第 3 节铁律**：2D 概念图先行（可拼合概念图高效出图，不必浪费冗余次数！）→ Blender 5.3.0 精雕（善用 `building_landmark` 11,000–16,000 面充裕预算）→ `pnpm assets:inspect` 双图自检 → `pnpm assets:sync` & `pnpm assets:validate`！
- **严禁执行 `git commit`**。

---

## 1. 交付 8 座跨时代标志建筑 `.glb`（接入 `asset-catalogue.ts` 自动随时代切换！）

只要在 `asset-catalogue.ts` 中按规范 `id`、`logicalKey`、`archStyle`、`age: 'castle'` 注册，`AssetManager` 会在玩家进入**城堡与帝王时代**时自动把黑暗时代旧建筑热替换为这批宏伟新模型！

### 1.1 六大异域文明 · 城堡/帝王恢弘城镇中心（`4×4`，`logicalKey: 'town_center'`，`age: 'castle'`，`building_landmark` 预算 `≤ 18,000` 面，带鲜明 `MAT_TEAM_COLOR`！）
1. **`town_center_steppe_nomad_castle`**（苍穹汗国 · 黄金大汗牙帐）：巨型鎏金穹顶金帐 + 环绕雕木回廊与狼头金杆旗帜 + 石砌八角台基 + 两侧护卫小毡帐；
2. **`town_center_east_asia_castle`**（玄曜皇朝 · 重檐琉璃宫殿）：双层歇山飞檐大殿 + 汉白玉须弥座三层石阶 + 朱漆巨柱与琉璃瓦脊吻 + 前庭宫灯与 `MAT_TEAM_COLOR` 龙旗；
3. **`town_center_desert_oasis_castle`**（新月商邦 · 绿洲拱穹苏丹宫）：大葱头彩釉穹顶 + 镂空马蹄形石拱廊 + 双座高耸宣礼塔 + 中庭喷泉碧池与锦缎垂帷；
4. **`town_center_nordic_viking_castle`**（霜狼公国 · 霜石龙头王厅）：巨石堡基 + 宏伟双层交错龙头尖顶大长厅 + 两侧木石哨楼 + 盾墙饰带与熊熊火盆；
5. **`town_center_byzantine_med_castle`**（紫宸拜占庭 · 紫金圣穹宫廷）：标志性巨型帆拱主穹顶 + 四座半穹顶簇拥 + 红白条纹砖石砌筑与拱窗 + 紫金皇旗；
6. **`town_center_meso_sun_castle`**（曦阳神国 · 羽蛇太阳神庙宫）：四层阶梯石金字塔基座 + 巨型羽蛇石雕扶手双阶梯 + 顶层黄金太阳神殿与祭火盆 + 彩羽旗帜！

### 1.2 两座核心通用城堡期建筑（`age: 'castle'`，`building_standard` 预算 `≤ 9,500` 面，带 `MAT_TEAM_COLOR`！）
7. **`house_west_europe_castle`**（`2×2`，`logicalKey: 'house'`）：石基三层半木结构石板瓦贵族联排民居 + 凸窗与烟囱，与黑暗茅屋/封建瓦房拉开代差；
8. **`barracks_west_europe_castle`**（`3×3`，`logicalKey: 'barracks'`）：石砌城垛演武堡垒 + 拱形铁栅大门 + 校场武器架与双面长旗，明显高于封建兵营威严感！

---

## 2. 验证与交付标准

1. 批量审片自检确认每座建筑轮廓威严、细节丰富、底面居中 `(0,0,0)`、`MAT_TEAM_COLOR` 鲜明：
   ```bash
   pnpm assets:inspect --id town_center_steppe_nomad_castle,town_center_east_asia_castle,town_center_desert_oasis_castle,town_center_nordic_viking_castle,town_center_byzantine_med_castle,town_center_meso_sun_castle,house_west_europe_castle,barracks_west_europe_castle
   ```
2. 同步注册到 `asset-catalogue.ts` 与 `gen_portraits.py` 后，跑完清单同步与全量验证：
   ```bash
   pnpm assets:sync
   pnpm assets:validate
   ```
3. 回复时列出 8 座新建筑的面数、尺寸与视觉亮点，严禁 `git commit`。
