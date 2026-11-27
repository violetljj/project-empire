# TASK-061: M9B-2 剩余 13 件攻城器械与兵种概念先行精雕重制（强制 1:6 英雄骨架 · 禁用旧版 1:3 骨架）

## 目标
严格执行 `docs/ASSET_PIPELINE.md` 第 3 节最新铁律——**「Codex 内置文生图 2D 概念三视图先行 → Blender 5.3.0 精雕重制 → `pnpm assets:inspect` 双图自检」**，且**绝对禁止导入任何旧版 1:3 矮胖积木骨架**（严禁引用 `hero_figures.human`、`gen_wave6_foot_elites`、`gen_wave6_mounted_elites`、`gen_starter_units`、`gen_wave2_figures`、`gen_wave3_starters`），所有人形/骑乘统一基于新版 **1:6 英雄写实比例**（参考你刚做好的 `gen_m9_organic_core.py` 与 `m9_cavalry_helpers.py`！）重制剩余全部 **13 件单位与攻城器械**！

## 覆盖资产（13 件，均导出至 `packages/client/public/assets/models/units/`）
先用 Codex 内置文生图生成统一风格 16:9 概念三视图存至 `packages/assets-gen/concepts/<id>_concept.png`，再照图精雕导出 `.glb`（全带 `MAT_TEAM_COLOR`）：
### A. 皇家与商贸（2 件）
1. `king`（国王 · 步兵 ≤ 3,000 tris，动画 `idle, walk, attack, death`）：鎏金王冠、绯红/阵营色镶毛披风、精雕圣剑与 1:6 威严修长仪态；
2. `trade_cart`（商队马车 · 骑乘 ≤ 5,800 tris，动画 `idle, walk, attack, death`）：写实解剖拉车挽马 + 精致木轮篷车、丝绸香料货箱与阵营色商旗；
### B. 5 大攻城重械（≤ 5,800 tris，完整保留所有动画轨！）
3. `battering_ram`（包铁冲车 · `idle, walk, attack, death`）：铁箍硬木车棚、铁铸羊首撞锤与链条悬吊；
4. `mangonel`（配重投石车 · `idle, walk, attack, death, pack, unpack, fire`）：精工木构支架、绞盘石袋与青铜铁件；
5. `trebuchet`（巨型配重投石机 · `idle, walk, attack, death, pack, unpack, fire`）：雄伟高耸桁架、巨型吊石配重箱与投索抛臂；
6. `springald`（重型扭力弩炮 · `idle, walk, attack, death`）：轮式炮架、双绞扭力绳匣与长钢弩箭；
7. `bombard_cannon`（重型加农炮 · `idle, walk, attack, death`）：精铸青铜箍纹巨炮管、厚重轮架与旁附铁弹木桶；
### C. M8B 新增 6 大兵种（统一换装 1:6 英雄写实骨架，告别旧版矮胖骨架！）
8. `heavy_crossbowman`（重甲劲弩手 · 步兵 ≤ 3,000 tris，`idle, walk, attack, death`）：1:6 英雄比例板胸甲 + 背负大拒箭盾 + 重钢十字弩；
9. `camel_rider`（轻装骆驼骑兵 · 骑乘 ≤ 5,800 tris，`idle, walk, attack, death`）：自然解剖单峰沙漠骆驼 + 1:6 修长头巾弯刀骑手；
10. `hand_cannoneer`（火绳枪手 · 步兵 ≤ 3,000 tris，`idle, walk, attack, death`）：1:6 宽檐铁帽、斜挎弹药带与青铜火绳枪；
11. `petard`（攻城爆破手 · 步兵 ≤ 3,000 tris，`idle, walk, attack, death`）：1:6 健硕工兵双手抱举燃火引信大黑火药桶（引信微 `emissive`）；
12. `eagle_scout`（曦阳 · 鹰羽斥候 · 步兵 ≤ 3,000 tris，`idle, walk, attack, death`）：1:6 矫健灵动体态、翠绿赤金雄鹰羽冠与翼饰、黑曜石战棍与羽盾；
13. `nomad_horse_archer`（苍穹 · 游牧轻弓骑 · 骑乘 ≤ 5,800 tris，`idle, walk, attack, death`）：修长解剖草原骏马 + 1:6 轻革皮帽反曲弓骑手。

## 文件边界（严格零重叠 — 与 Codex 2/3/4/5 零冲突！）
- **允许写**：
  - `packages/assets-gen/concepts/{king,trade_cart,battering_ram,mangonel,trebuchet,springald,bombard_cannon,heavy_crossbowman,camel_rider,hand_cannoneer,petard,eagle_scout,nomad_horse_archer}_concept.*`
  - `packages/assets-gen/blender/gen_m9b_siege_and_units.py`（新建；如需拆分可建 `m9b_siege_helpers.py`，单文件 `< 750` 行）
  - 覆盖导出上述 13 个 `.glb` 至 `packages/client/public/assets/models/units/`
- **严禁写**：`asset-catalogue.ts`、`build-assets.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、Codex 3 的 8 文明英雄 `.glb`、Codex 2/5 的地图资产、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 验收命令
```powershell
pnpm assets:inspect --id trebuchet
pnpm assets:inspect --id eagle_scout
pnpm assets:inspect --id petard
pnpm assets:inspect --id king
pnpm assets:validate
```
