# TASK-076: M10A 6 座实体时代地标建筑「2D 概念三视图先行 → Blender 5.3.0 旗舰精雕」（《帝国时代 IV》式地标升时代）

## 目标
为 M10A 核心新机制——**「实体地标建筑升时代（Landmark Age-Up）」**制作 6 座视觉震撼、一眼辨识「经济路线 vs 军事路线」且随时代层层递进宏伟度的中世纪实体地标建筑 `.glb`！严格执行 `docs/ASSET_PIPELINE.md` 第 3 节新规（Codex 内置文生图先出 2D 概念三视图 → Blender 5.3.0 + `pbr_craft.py` 精雕 → 双图对照自检）。

## 覆盖资产（6 座，均导出至 `packages/client/public/assets/models/buildings/`，均带醒目 `MAT_TEAM_COLOR`、底面中心 `(0,0,0)`、`export_yup=True`、`minY=0`、内收 `0.08m` 贴地石基）
先用 Codex 内置文生图生成统一暖调手绘写实风格 16:9 概念参考/三视图存至 `packages/assets-gen/concepts/<id>_concept.png`（6 张或按时代成对 3 张清晰对照板），再照图精雕并导出：
1. **`landmark_feudal_eco.glb`（封建经济地标 · 皇家商会金库 · 3×3，≤ 8,000 tris）**：厚重拱券石砌商会宝库、鎏金穹顶角塔、敞开金砖货柜门廊、暖光玻璃窗（微 `emissive`）与高挂天平商旗；
2. **`landmark_feudal_mil.glb`（封建军事地标 · 铁砧演武要塞 · 3×3，≤ 8,000 tris）**：硬朗棱角石砌前线要塞厅、屋顶双火盆（微 `emissive`）、大盾徽牌楼、兵器架与飘扬战旗；
3. **`landmark_castle_eco.glb`（城堡经济地标 · 帝国圣辉大修院 · 3×3，≤ 8,500 tris）**：雄伟哥特双钟楼大修院、宏伟彩绘玫瑰花窗（暖光微 `emissive`）、洁白雕花石拱廊与金十字尖顶；
4. **`landmark_castle_mil.glb`（城堡军事地标 · 雄狮皇家军学院 · 3×3，≤ 8,500 tris）**：雄踞高台的石砌骑士团堡垒军校、中央高耸哨塔与双翼阅兵拱门、蓝岩陡坡顶配金色狮徽战旗；
5. **`landmark_imperial_eco.glb`（帝王经济地标 · 万国大交易所 · 4×4，≤ 11,000 tris）**：堪比世界奇观的文艺复兴/帝国风格大穹顶商贸殿堂、宏伟柱廊广场、金箔穹顶与暖光拱窗（微 `emissive`）；
6. **`landmark_imperial_mil.glb`（帝王军事地标 · 皇家火药统帅部 · 4×4，≤ 11,000 tris）**：厚重星堡石垣基座 + 宏伟红砖石构统帅主楼、四隅青铜炮位炮口、高耸战旗塔与炽热铁艺暖光窗（微 `emissive`）。

## 文件边界（严格零重叠 — 与 Codex 2/3/4/5 零冲突！）
- **允许写**：
  - `packages/assets-gen/concepts/landmark_*_concept.*`
  - `packages/assets-gen/blender/gen_m10a_age_landmarks.py`（新建，`< 750` 行；如需可拆 `m10a_landmark_helpers.py`）
  - 导出上述 6 个全新 `.glb` 至 `packages/client/public/assets/models/buildings/`
- **严禁写**：`asset-catalogue.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、任何既有 `.glb`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 验收要求
- 自检确认全部 6 个新 `.glb` 非空、`minY ≈ 0`、底面中心 `(0,0,0)`、`export_yup=True`、带 `MAT_TEAM_COLOR`、严格在面数预算内（兼顾流畅帧率！），且三视图视觉气质达到地标级宏伟辨识度！
