# TASK-109: M11-Wave 1 智能 AI 升级 — 海军制海与跨海登陆 · 躲避猛兽与安全猎猪 · 5×5 城堡选址

- **负责线程**：Codex 5
- **独占文件边界（严禁越界）**：
  - `packages/sim/src/ai/**`（新增 `naval-ai.ts`、`wildlife-ai.ts`，轻量接入 `hierarchical-ai.ts`、`economy-manager.ts`、`strategic-director.ts`、`military-commander.ts`、`tactical-micro.ts`）
  - 新增单测：`packages/sim/tests/ai-naval-and-wildlife.test.ts`
- **禁止修改**：`packages/contracts/**`、`packages/data/**`、`packages/sim/src/engine/**`、`packages/sim/src/systems/**`、`packages/sim/src/mapgen/**`、`packages/client/**`、`packages/assets-gen/**`。

---

## 一、设计原则（严守 AGENTS.md 迷雾诚实 + 零硬编码红线）

- 仅读取经战争迷雾过滤的 `PlayerView`，输出标准 `SimCommand`（`build`, `train`, `gather`, `attack_move`, `garrison`, `ungarrison`）；
- 所有单位/建筑/资源识别一律通过 `EntityDef` 的 `tags`（`'dock'`, `'ship'`, `'fishing_boat'`, `'transport'`, `'fish'`, `'predator'`, `'boar'`, `'fire_ship'`, `'demolisher'`）与 `placementRule` / `wildlifeBehavior` 声明式查询，禁止硬编码 `civId`。

---

## 二、具体实现要求

### 1. 海军与两栖作战大脑（新建 `packages/sim/src/ai/naval-ai.ts`，`≤ 350` 行）
- **水域局势探测**：扫描 `PlayerView` 已探索区域，判断当前地图是否存在成片 `deep_water`（含鱼群或与敌方无法纯陆路连通的群岛格局）。
- **黑暗/封建期海上经济起步**：
  - 有水域且有鱼群（或处于群岛图）时，沿己方海岸线搜寻合法 `coastal` 格建造 1–2 座 `dock`；
  - 优先训练 **3–6 艘 `fishing_boat`** 自动派遣采集已探索的 `shore_fish` / `deep_fish`（大幅提升水图早期食物产能！）。
- **海战克制舰队编制**：
  - 封建起训练 `war_galley` 巡逻护渔与侦察敌岸；
  - 城堡起按敌方已侦察舰队反制：见敌大量 `war_galley` 补 `fire_ship`，见敌成群 `fire_ship` 补 `demolition_raft`，帝王期补 `cannon_galleon` 远程轰击敌方沿海码头与堡垒！
  - 在重要海岸与码头旁适时修筑 `harbor_fort`。
- **跨海两栖登陆（群岛图决胜关键！）**：
  - 当侦察到敌方建筑/部队位于隔海岛屿（或陆路不可达目标）且己方陆军集结 ≥ 4 人时：
    1. 训练 `transport_ship`；
    2. 对集结陆军下达 `garrison` 登船指令；
    3. 当 `transport_ship.garrisonCount >= 4` 时，向敌方已侦察海岸附近陆地坐标下达 `ungarrison { buildingId: ship.id, target: landingPoint }`，登陆后立刻接管陆军进攻敌方经济与主城！

### 2. 猛兽警戒与安全猎猪策略（新建 `packages/sim/src/ai/wildlife-ai.ts`，`≤ 220` 行）
- **掠食者威胁感知**：扫描 `PlayerView` 中 `wildlifeBehavior.temperament === 'aggressive'`（狼/熊/雄狮）：
  - 避免派单个未织布机村民穿越掠食者警戒区采远矿；
  - 当掠食者靠近己方主城、矿脉或圣物且已方有斥候/军事单位时，优先派兵清理猛兽顺便赚取赏金！
- **安全猎野猪**：对主城附近 `retaliatory` 野猪（`wild_boar`），不在 1 民脆皮时送死，而是组织 `≥ 3` 名村民或研究织布机后再协同猎杀并立刻采肉。

### 3. 5×5 城堡与 7×7 奇观选址适配（`economy-manager.ts` / 建筑选址辅助）
- 建筑选址逻辑动态读取 `def.footprint.tilesX / tilesY` 并按 `placementRule` 区分陆地/海岸/近岸搜索，确保 `5×5` 城堡与 `7×7` 奇观在广阔平地上可靠落成，不因旧硬编码 4×4 假定卡死。

---

## 三、验证标准
1. 新增 `packages/sim/tests/ai-naval-and-wildlife.test.ts`：
   - 在含深海与鱼群的群岛场景中，验证 AI 自动选址建 `dock`、造 `fishing_boat` 采鱼、造战舰、并用 `transport_ship` 装兵跨海执行 `ungarrison { target }` 成功登陆敌岛！
   - 验证面对矿点旁的 `gray_wolf` / `brown_bear`，AI 能派兵清剿而非送单民白给；
   - 验证全程 100% 确定性且严守 `PlayerView` 迷雾诚实性（不直读引擎内部敌方未见实体）；
2. 跑通 `npx vitest run packages/sim/tests/ai-naval-and-wildlife.test.ts packages/sim/tests/ai-grandmaster-macro.test.ts packages/sim/tests/ai-countdown-crisis.test.ts` 全绿！
