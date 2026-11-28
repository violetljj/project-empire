# TASK-205 — M23 路线 C（Codex 3）：8 人局 AI 反算力爆炸优化 + 100% 数据驱动全建筑科技自适应研发

- **负责人**：Codex 3
- **所属阶段**：M23 全架构性能优化与功能建筑科技深化
- **双重核心目标**：
  1. **8 人大后期 AI 反算力爆炸**：消除 `packages/sim/src/ai/**` 在 8 玩家、400–800 单位、200+ 建筑、224×224 大图下的 $O(N^2)$ 扫描、每帧大数组重建、同帧齐射决策峰值与重复视野/距离场绘制；
  2. **100% 数据驱动全建筑科技自适应研发**：升级 `research-planner.ts`、`strategic-director.ts`、`naval-ai.ts`，使 AI 能**自动通过 `registry.techs` / `frame.techs` 与 `production.researchableIds` 发现并合理优先研发全游戏所有功能型建筑科技**（包括 `TASK-204` 并行新增的塔楼、哨站、房屋、前线军帐、国库、码头、攻城厂、修道院、地标、奇观与文明专属建筑科技），**严禁出现任何硬编码科技 ID**，实现与 Codex 2 零编译期耦合！

---

## 0. 严格文件写入边界（零重叠 & 确定性红线）

### 仅允许修改 / 新增以下文件
- `packages/sim/src/ai/**`（允许优化既有 AI 模块，及新增职责单一的辅助模块如 `ai-spatial.ts` 等，**所有新增或重点拆分文件必须 ≤ 450 行**）
- `packages/sim/tests/m23-ai-perf-and-techs.test.ts`（新建，**≤ 450 行**，覆盖 8 人大后期 AI 帧耗稳定性/内存不爆炸、通用数据驱动研究优先级、海军码头/功能建筑/钩子科技自适应研发）

### 严禁修改（Hard Forbidden）
- `packages/sim/src/systems/**`、`packages/sim/src/engine/**`、`packages/sim/src/nav/**`（由 Codex 1 `TASK-203` 独占）
- `packages/data/**`（由 Codex 2 `TASK-204` 独占）
- `packages/client/**`、`tools/**`
- **确定性红线**：`packages/sim/src/ai/**` 内严禁调用 `Math.random()`、`Date.now()`、`performance.now()` 或依赖非确定性遍历顺序；距离判断使用 `MILLI_TILE = 1000` 整型计算；`pnpm sim:arena --matches 2 --ticks 600` 必须 100% 保持哈希确定性。
- **严禁执行 `git commit`**。

---

## 1. Track A — 8 人局 AI 反算力爆炸精确热点与修复方案

根据全仓静态与结构审计，以下热点在 8 人大后期会造成严重单帧卡顿与 GC 抖动，必须在 `packages/sim/src/ai/**` 中逐一消除：

1. **构建每帧共享 `AISpatialIndex`（建议新增 `packages/sim/src/ai/ai-spatial.ts`，≤ 450 行）**：
   - 在 `HierarchicalAIController.decide()` 创建 `AIFrame` 时，仅构建一次轻量均匀网格空间索引（按 e.g. `8 * MILLI_TILE` 分桶存储 `own`、`visibleEnemies`、`visibleResources`、敌方防御建筑等，附着在 `AIFrame` 上供下游各子模块复用），替代多模块各自的全局二重循环。
2. **消除同帧 8 AI 齐射与 Seat 定义频繁全量重建（`hierarchical-ai.ts:85-97, 116-153`）**：
   - `tick === 0` 及 `treatyWake` / `countdownWake` 目前会让全部 8 个 AI 在完全相同的 Tick 同时进入重计算；改为引入确定性 `playerId` 错峰偏移（同时不丢失紧急撤防响应）；
   - 将跨 Seat 共享的静态规则视图缓存或仅在 `age` / `researched` 真实变更时增量刷新受影响的 `defs` / `techs`。
3. **重型基建寻址与视野网格去分配（`base-planner.ts:215-261, 521-615`）**：
   - `observedMap` 每次分配 `Uint8Array(w * h)`（224×224 图单次 50KB × 8 席），且对每个己方实体涂色后交叉扫描 `drops × visibleResources`（$O(D \cdot R)$）；
   - `selectSite` 对多个 `foci` 各检测多达 625 个格子并线性对照 `unsafeBuildZones` / `foodDrops` / `workers`；
   - **修复**：跨帧复用 scratch `Uint8Array` 缓冲，使用空间桶/粗网格查询 `visibleResources` 与禁建区，收敛 `selectSite` 螺旋搜索半径与早退条件。
4. **经济调度与采集流场去二次方化（`economy-manager.ts:265-269, 479-503`、`harvest-routes.ts:122, 168, 243-245`）**：
   - `infrastructure()` 对 `sources` 呈 $O(S^2)$、`gather()` 呈 $O(W \cdot S \cdot |\text{occupied}|)$；
   - `LaneField` 为每个仓库分配双份 `Int32Array(w * h)`（224×224 下约 400KB/仓库）且任一数量变化即全清重算；
   - **修复**：利用空间索引分桶 `sources` 并预统计单点已占用采集人数；为 `LaneField` 限制有界 BFS 半径、池化复用缓冲区并按脏区增量失效。
5. **战术微操 / 兵种协同 / 市政 / 庇护 / 野生动物 / 侦察记忆全面降维**：
   - `tactical-micro.ts:200-238, 357, 459-463, 582`：`activateAbilities` 呈 $O(A \cdot U \cdot E)$ 且内层每次分配 `[u]`；`scout` 呈 $O(E^2)$；
   - `combined-arms.ts:84-224`：`regroup` / `localPower` 最坏 $O(U^2 \cdot E)$；
   - `civic-micro.ts:92-204`、`worker-shelter.ts:71-85`、`wildlife-ai.ts:137-219`：均为 $O(W \cdot E)$ 全量扫描；
   - `scout-memory.ts:147-160` + `resource-memory.ts`：重复绘制 `SightGrid`，且 1024 扇区 `frontier` 循环高频调用 `safeLeg`；
   - **修复**：上述模块全部改用 `AIFrame` 共享 `AISpatialIndex` 做邻域查询，合并重复视野涂抹，缓存 `safeLeg` 区域可达性，消除热路径临时数组分配。

---

## 2. Track B — 100% 数据驱动全建筑科技自适应研发升级

在保持**零硬编码科技 ID**（不写死任何 M23 科技名称）的前提下，全面修复当前 `research-planner.ts`、`strategic-director.ts` 与 `naval-ai.ts` 的 5 处盲区，让 AI 在真实对局中智能、平衡地采用各类功能建筑科技：

1. **完整宿主识别与上下文感知评分（`packages/sim/src/ai/research-planner.ts`）**：
   - **`validHost` 统一（`236-238` 行）**：同时识别 `tech.researchedAtIds.includes(building.id) || !!building.production?.researchableIds.includes(tech.id)`（并保留城堡兜底唯一科技逻辑）。
   - **防止辅助属性“喧宾夺主”（`175-183` 行）**：
     - `populationProvided`：若当前人口余量 `view.populationCap - view.population >= 15` 或已达上限 `200`，大幅压低评分权重（如 `Math.trunc(weight / 10)`），仅在人口吃紧（余量 `< 8`）时给高权重——避免 AI 有 4 栋房屋时狂抢房屋加人口科技而拖慢双刃斧/锻造；
     - 建筑 `visionRadiusTiles` 与 `garrison.capacity`：和平期降权（如 `Math.trunc(weight / 6)` / `Math.trunc(weight / 8)`），在 `townUnderFire` 时按防线需要上浮（运输船 `garrison.capacity` 仍随海上运兵需求计分）；
     - 建筑 `cost.*`：改按“后续预期新建数量”而非“场上已建成建筑数量”计权（如已建成的唯一地标/奇观 `cost.*` 不重复计分，后续仍会扩建的房屋/塔楼/农田给适量前瞻权重）。
   - **数据驱动 `EffectHook` 估值（替换 `282` 行的粗暴 `+100`）**：
     - 根据 `hook.event` 与 `hook.params` 动态估算收益：
       - `onMatchStart`：`tradeBonusGoldPctAdd`/`tradeBonusFoodAdd`/`marketFeePercent` 随市场与商车数量加权；`chargeBonusPctAdd` 随骑兵权重加权；`influenceMultiplierAdd` 随已有/规划影响建筑数量加权；
       - `onAgeUp`：`<ageId>` 研发折扣按后续剩余未研科技总造价折算收益；`ageUpGoldBonus`/`ageUpWoodBonus` 仅在 `AGE_ORDER.indexOf(frame.view.age) < 3` 时计分；
       - `onBuildingComplete`：按匹配 `tagFilter` 的在建/预期建造建筑估算返还/治疗价值；
       - `onUnitSpawn`：按匹配 `tagFilter`（若声明 `withinAuraOf` 则校验该光环建筑是否已建成）的部队规模与招募权重估算资源返还价值；
       - `onKill`：按 `frame.army.length` 与 `everyNKills` 折算战利品/战地治疗/全局攻击鼓舞收益；
       - `periodicAura`：按匹配 `targetKind`/`tagFilter` 的在场受惠实体数量折算续航价值。
   - **海军权重保留 & `upgradeBuilding` 补全**：
     - 确保 `beneficiaries()` 保留海军单位（`fishing_boat`、战舰等）在场权重，并在拥有码头或敌方水上目标时给予合理预期权重，使船坞科技与海防炮台科技获得准确评分；
     - `upgradeBuilding()`（`248` 行 `militaryOnly` 过滤）补充评估 `trainTicks`、`cost.*`、`locomotion.*` 与 `hooks`，避免忽视加速训练/降费类的科技建筑价值。

2. **跨建筑全局最优研发调度（`packages/sim/src/ai/strategic-director.ts`）**：
   - **消除实体 ID 顺序先到先占（`559-589` 行）**：目前 `available` 按实体 ID 顺序循环，第一个有可用科技的空闲建筑会直接占满 `techQueues` 槽位（导致哨站/房屋抢占唯一研发名额，卡死双刃斧/锻造/手推车）。
   - **改造方案**：在 `produce()` 中对全部符合 `canResearch` 条件的空闲非海军可研发建筑（同时包含拥有 `researchableIds` 的哨站、塔楼、房屋、前线军帐、国库、修道院、攻城厂、地标、奇观及文明专属建筑）统一评估最佳候选科技得分，**按全局最高分优先下达研发指令**（仍严格遵守 `earlyResearch`、`underArms`、`techQueues` 与 `savingForAge` 留存约束，且不挤占急需训练村民的 `town_center`）。
   - **拓宽 `demand` 科技预算侦测（`350-353` 行）**：将 `lab` 从仅看 `tags.includes('tech')` 扩展至任意“已建成且空闲、存在合法可研高分科技”的己方建筑，使高价值经济/攻城/地标/专属建筑科技同样纳入资源调配目标。

3. **海军自主研发接入（`packages/sim/src/ai/naval-ai.ts`）**：
   - 在 `NavalAI.run()` / `produce()` 中允许空闲已建成的 `dock`（及 `harbor_fort`）在拥有渔船/舰队或面对水上威胁时调用 `researchOptions()` 发起科技研发（例如渔网/船体/炮台升级，由数据驱动自动发现），同时在港口急需补船抗压时优先保证造船不被阻塞。

---

## 3. 新增专项单测（`packages/sim/tests/m23-ai-perf-and-techs.test.ts`）

1. **8 人大后期 AI 压测与零异常校验**：构造 8 玩家、高人口/多建筑（含 200+ 实体或等效压测场景）跑多轮 `HierarchicalAIController.decide()`，验证输出合法、无超时卡顿、确定性一致（同输入两次 `decide()` 输出完全相同 `SimCommand[]`）。
2. **通用数据驱动科技采纳测试（使用临时构造或现有多类型测试 `TechDef`，不硬编码 M23 科技 ID）**：
   - 验证 AI 在同时拥有高收益经济科技（如伐木/铁匠铺）与低紧迫度辅助科技（如人口未满时的房屋加人口、和平期哨站加视野）时，优先研发高 ROI 的核心经济/战斗科技，不会抢占 `techQueues`；
   - 验证 AI 在人口接近上限、拥有空闲码头+渔船、拥有地标/非 `tech` 标签研究建筑时，均能通过 `registry.techs` 自动发现并发起对应科技研发；
   - 验证含 `onMatchStart` / `onUnitSpawn` / `onKill` / `periodicAura` 等 `EffectHook` 的纯钩子科技能获得合理非硬编码估值。

---

## 4. 验收命令（交付前全部跑通）

```powershell
pnpm typecheck; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm vitest run packages/sim/tests/m22-ai-m21-adoption.test.ts packages/sim/tests/m23-ai-perf-and-techs.test.ts tools/balance-lab/tests/tools.test.ts; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pnpm sim:arena --matches 2 --ticks 600
```

完成后请简洁回报：AI 反算力爆炸各模块优化摘要、8 人压测耗时对比数据、数据驱动研发调度改进点，以及全部验收命令实测输出。
