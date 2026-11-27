# TASK-106: M11-Wave 1 大胆差异化地图 — 《碧海群岛》《幽邃黑林》《万矿天坑》+ 鱼群与猛兽生态生成

- **负责线程**：Codex 2
- **独占文件边界（严禁越界）**：
  - `packages/data/src/packs/base/maps.ts`
  - `packages/sim/src/mapgen/**`
  - 新增单测：`packages/sim/tests/m11-extreme-maps.test.ts`
- **禁止修改**：`packages/contracts/**`、`packages/data/src/packs/base/entities/**`、`packages/sim/src/engine/**`、`packages/sim/src/systems/**`、`packages/sim/src/ai/**`、`packages/client/**`、`packages/assets-gen/**`。

---

## 一、背景与设计目标

玩家明确提出「目前地图还不够大胆和差异化，想要茂密的森林地图、真正的海战地图、充满矿产的地图，并结合攻击性野猪/狼群等生态」。`@empire/contracts` 已扩展 `MapTemplateDef.biome` 支持 `'archipelago'` 与 `'mineral_crater'`，`waterCoveragePercent` 上限 75%，`forestDensityPercent` 上限 80%。

---

## 二、具体实现要求

### 1. 新增 3 张高度差异化玩法地图（`packages/data/src/packs/base/maps.ts` + `packages/sim/src/mapgen/`）
1. **`archipelago_seas`（《碧海群岛》）**：
   - `biome: 'archipelago'`，`defaultSizeTiles: 128`，`waterCoveragePercent: 60`，`forestDensityPercent: 20`，`elevationBands: 3`，`centerResourceCluster: true`。
   - **地形架构**：2–8 名玩家各自出生在独立且资源公平的沿海主岛上（带平缓沙滩海岸线适合直接建造 `3×3` 贴岸码头），主岛之间完全由 **`deep_water` 深海** 隔开（**零陆桥**！迫使玩家发展渔船、舰队与运输船抢滩登陆）；中央为高价值「海心宝岛」（含富金矿、富石矿与圣物/神圣遗址）；各主岛近岸环绕 `shore_fish`，外海航道散布成群 `deep_fish`！
   - **连通性认证（`connectivity.ts`）**：当模板为 `archipelago_seas`（或 `biome === 'archipelago'`）时，**不强行凿穿陆路桥梁**，而是认证：（a）每个玩家出生岛内部平滑可建主城/农田/海岸码头（每名玩家主岛周围至少有 8 格合法沿海深水点）；（b）所有玩家主岛的外海海岸线在 `deep_water` 域内 100% 互相水路连通！
2. **`black_forest_maze`（《幽邃黑林》）**：
   - `biome: 'forest'`，`defaultSizeTiles: 128`，`waterCoveragePercent: 4`，`forestDensityPercent: 68`，`elevationBands: 2`，`centerResourceCluster: false`。
   - **地形架构**：整张地图被厚重连片的古松与橡树密林（65–72% 覆盖）切割成迷宫般的林间谷地；主干道为 3–4 格窄驿道（极易围墙卡口），同时在密林深处藏有 4–8 处**高产隐藏林中空地**（满布富金矿、圣物与成群 `brown_bear` / `gray_wolf` 守护），玩家既可死守窄口，也可指挥村民伐木开道偷袭敌后！
3. **`mineral_eldorado`（《万矿天坑》）**：
   - `biome: 'mineral_crater'`，`defaultSizeTiles: 112`，`waterCoveragePercent: 6`，`forestDensityPercent: 14`，`elevationBands: 5`，`centerResourceCluster: true`。
   - **地形架构**：火山岩陨石坑盆地地形，外围高脊环抱中央阶梯下沉矿坑；全图遍布**超密集金矿与石矿脉**（普通图 2.8× 矿量，含外环副矿与中央巨型富金/富石群），而森林相对紧缺（稀树林带需精打细算）；中央矿坑盘踞狼群/棕熊守护，把整局节奏推向重骑/攻城/城堡对轰狂潮！

### 2. 全图鱼群与凶猛生态刷怪升级（`packages/sim/src/mapgen/resources.ts`）
- **海上渔业生态**：对**所有含水域地图**（`archipelago_seas`, `highland_fjords`, `twin_rivers`, `imperial_crown`, `silk_road_oasis` 等），自动沿浅滩生成 `shore_fish`，在成片 `deep_water` 中按确定性间距生成 `deep_fish`（保证 `archipelago_seas` 每名玩家主岛旁至少 3 处 `shore_fish` + 4 处 `deep_fish`）。
- **狂暴野猪与掠食猛兽生态**：
  - 每名玩家主城半径 `11–18` 格内公平刷出 **2 头 `wild_boar`**（替代原部分鹿群，提供经典拉野猪收益，距主城 ≥ 10 格确保开局不会直接咬农民！）；
  - 在中立富矿、圣物、林中空地与地图中心附近（距所有玩家出生点 `≥ 20` 格的安全距离），按地貌确定性刷出领地掠食者：
    - `temperate / forest / riverlands / archipelago`：`gray_wolf`（2–3 只小群）与少量 `brown_bear`；
    - `alpine / mineral_crater / golden_highland`：`brown_bear` 与 `gray_wolf`；
    - `desert`：`desert_lion`（守护绿洲与沙海金矿）。
- 严格保持 100% 确定性（仅使用 `SeededRng`）与高性能（128² 生成 `< 150ms`，224² 8 人生成 `< 200ms`），且**不破坏既有 8 张图及 `rms.test.ts` / `epic-8p-maps.test.ts` 的全部断言**。

---

## 三、验证标准
1. 新增 `packages/sim/tests/m11-extreme-maps.test.ts`：
   - 对 3 张新图在 2 人 / 4 人 / 8 人规模下进行种子生成与逐字节重放一致性验证；
   - 验证 `archipelago_seas` 玩家主岛之间无陆路直通、但所有主岛海岸线在深水域 100% 水路连通，且每座主岛周边都有 `shore_fish` / `deep_fish` 与合法海岸线；
   - 验证 `black_forest_maze` 森林高密度且主干道连通、存在野猪与猛兽；
   - 验证 `mineral_eldorado` 金石资源总量显著高于 `open_plains`（≥ 2×）且各玩家出生点安全无贴脸猛兽；
2. 跑通 `npx vitest run packages/sim/tests/m11-extreme-maps.test.ts packages/sim/tests/rms.test.ts packages/sim/tests/epic-8p-maps.test.ts` 全绿！
