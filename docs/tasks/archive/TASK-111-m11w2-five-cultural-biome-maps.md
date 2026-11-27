# TASK-111: M11-W2 五大文明特色文化地貌地图 + 树种与 AI 兼容认证

- **负责人**：Codex 5（地图生成 RMS & AI 兼容）
- **前置契约（已落地并编译通过）**：
  - `packages/contracts/src/content.ts`: `MapTemplateDefSchema.biome` 已扩展 `'east_asia_jiangnan' | 'japanese_sakura' | 'european_valley' | 'desert_oasis' | 'nordic_fjord'`
  - `packages/data/src/packs/base/entities/nature.ts`: 已新增 `bamboo_grove`（翠竹林，115W）与 `sakura_tree`（绯樱树，110W），均带 `tags: ['resource', 'tree', 'wood']`
- **严格文件写入边界（零重叠）**：
  - 仅允许修改/新增：
    - `packages/data/src/packs/base/maps.ts`（新增 5 张文明特色地图，总数 11 → 16 张）
    - `packages/sim/src/mapgen/cultural-maps.ts`（新建，`≤ 450` 行，清晰模块化实现 5 张文化地貌的地形、水系、特色森林、资源与生态刷怪）
    - `packages/sim/src/mapgen/{generator.ts,landscape.ts,resources.ts,ecology.ts,strategic-sites.ts,roads.ts,starts.ts}`（仅做极薄路由接入，严禁单文件超过 700 行）
    - `packages/sim/src/ai/**`（仅在发现新树种/峡湾海陆混战存在边界问题时做最小适配）
    - `packages/sim/tests/m11-cultural-maps.test.ts`（新建）
  - **严禁触碰**：`packages/sim/src/engine/**`、`packages/sim/src/systems/**`、`packages/data/src/packs/base/entities/**`、`packages/contracts/**`、`packages/client/**`、`packages/assets-gen/**`。

---

## 核心交付要求：5 张极具辨识度的文明特色地图

在 `packages/data/src/packs/base/maps.ts` 与 `packages/sim/src/mapgen/cultural-maps.ts` 中实现以下 5 张地图（全面支持 2–8 人及 64–224 尺寸，100% 确定性且首局出图快速稳定）：

1. **`jiangnan_mist` — 《烟雨江南》**（`biome: 'east_asia_jiangnan'`，默认 `128`，`waterCoveragePercent: 28`，`forestDensityPercent: 30`，`elevationBands: 3`，`centerResourceCluster: true`）
   - **地貌建筑感**：江南水乡纵横运河与曲折浅滩渡口把大地切成层叠半岛与水心翠岛；各玩家出生在平整水岸圩田台地上，环绕成片 **`bamboo_grove`（翠竹林）**；河道布满 `shore_fish` 鱼群，外围竹林与丘坡潜伏 `wild_boar` 与鹿群；中央水心岛设玉台高坡、神圣遗址与富金矿，古驿道经石桥/竹桥串起全境。
2. **`sakura_shrine` — 《樱林古社》**（`biome: 'japanese_sakura'`，默认 `128`，`waterCoveragePercent: 14`，`forestDensityPercent: 34`，`elevationBands: 4`，`centerResourceCluster: true`）
   - **地貌建筑感**：中央三阶圣山神社高台，四面/八面笔直参道（`dirt` 道路）沿阶攀升直达神社圣地与圣物；漫山遍野成团绽放 **`sakura_tree`（绯樱树）**，山脚环绕清浅护社溪流（`shallow_water`）；鹿群漫步林间，外环山脊有灰狼守护隐藏金石矿。
3. **`rhine_castles` — 《莱茵城堡谷》**（`biome: 'european_valley'`，默认 `128`，`waterCoveragePercent: 20`，`forestDensityPercent: 28`，`elevationBands: 5`，`centerResourceCluster: false`）
   - **地貌建筑感**：宽阔雄浑的莱茵深水峡谷河道斜贯全图（含可通航 `deep_water` 与 3 处宽敞浅滩/桥头战略渡口）；河谷两侧耸立阶梯状石灰岩高地平台（海拔 3–4 阶，且预留平整可建 `5×5` 城堡俯瞰河道的台面！）；浓郁 `oak_tree` 欧洲橡木林覆盖丘陵，崖壁富产石矿与金矿，河湾有 `shore_fish` 渔场，林间出没野猪与灰狼。
4. **`golden_oasis` — 《黄金沙海绿洲》**（`biome: 'desert_oasis'`，默认 `128`，`waterCoveragePercent: 12`，`forestDensityPercent: 16`，`elevationBands: 3`，`centerResourceCluster: true`）
   - **地貌建筑感**：连绵金黄沙丘与红岩峡谷环抱 2–3 处月牙形翡翠绿洲湖（湖岸环绕 `palm_tree` 棕榈、`berry_bush` 与 `shore_fish`）；中央沙海盆地汇聚巨量金矿与商驿丝路枢纽，由成群 **`desert_lion`（荒漠雄狮）** 巡游镇守，外围玩家在各自绿洲补给点起步向沙漠腹地争夺黄金与商路。
5. **`valhalla_fjord` — 《英灵雪湾》**（`biome: 'nordic_fjord'`，默认 `144`，`waterCoveragePercent: 38`，`forestDensityPercent: 28`，`elevationBands: 4`，`centerResourceCluster: true`）
   - **地貌建筑感**：险峻深邃的北欧冰川峡湾（可通航 `deep_water` 深入大陆）分割出覆盖 `snow` 与 `pine_tree` 冷杉林的半岛；每位玩家同时享有**可建 3×3 码头的临海湾岸**（富集 `shore_fish` + 远海 `deep_fish`）与**陆路雪岭通道**（实现真正的海陆两栖混战！）；雪峰腹地与峡湾中央宝岛藏有高产金矿与圣物，由 `gray_wolf` 与 `brown_bear` 守卫。

### 关键公平与质量硬约束
- 所有 5 张地图必须满足：
  - 出生点资源公平（距 TC 合理半径内稳定提供树、金、石、食与可捕猎物/鱼）；
  - 全部玩家出生点之间保证可达连通（陆地连通，且 `valhalla_fjord` / `jiangnan_mist` / `rhine_castles` 保障真实水域与近岸鱼群）；
  - `jiangnan_mist` 主要森林必须是 `bamboo_grove`，`sakura_shrine` 主要森林必须是 `sakura_tree`；
  - 所有放置实体零重叠、零压出生点、100% 确定性字节级一致，且 224×224 8 人模式可无异常出图。
- 验证 AI 面对 `bamboo_grove` / `sakura_tree` 可正常砍伐建营，面对 `valhalla_fjord` 可同时陆海发育。

---

## 验收标准与必跑命令
1. 新增 `packages/sim/tests/m11-cultural-maps.test.ts`，验证：
   - 全部 5 张文化地图在 2 人 / 4 人 / 8 人（含 192–224 尺寸）下零报错生成、字节级确定性重放、无实体重叠、连通性达标；
   - 专属树种验证：`jiangnan_mist` 含大面积 `bamboo_grove`，`sakura_shrine` 含大面积 `sakura_tree`，`golden_oasis` 含 `palm_tree` + `desert_lion`，`valhalla_fjord` 含 `pine_tree` + 沿海可建码头水岸 + `deep_fish` + `brown_bear`/`gray_wolf`，`rhine_castles` 含双岸高地与 `oak_tree`；
   - AI 实机在 `jiangnan_mist` / `sakura_shrine` 上前 600 ticks 正常采集竹林/樱花林木材并交付。
2. 必须通过：
   ```bash
   pnpm typecheck
   npx vitest run packages/sim/tests/m11-cultural-maps.test.ts packages/sim/tests/m11-extreme-maps.test.ts packages/sim/tests/rms.test.ts packages/sim/tests/epic-8p-maps.test.ts
   ```
3. 严守 `AGENTS.md` 红线：零 `Math.random()`、单文件 `< 800` 行、无临时目录残留。
