# TASK-196 — M21 村民负重交付闭环 + 负重科技链 + 全建筑建造时长科学重标定

- **负责线程**：Codex 4
- **用户核心要求**：
  1. 村民采集资源必须真实往返交付（伐木场→木、采矿场→金/石、磨坊/粮仓→食、码头→鱼、城镇中心→全资源万能交付），有明确的**单次负重上限**，并且**可以通过科技点升级提高负重上限**；
  2. 不同建筑的建造时间必须科学重标定：**比经典帝国时代略快、爽快不拖沓，但绝不能快到离谱（告别现在 1.2 秒民居、3.1 秒拍满血城堡、以及 580 秒十年磨一剑地标的畸形断层）**。

---

## 一、需求拆解与工程指标

### A. 声明式负重与建造力修饰符（`packages/data/src/registry.ts`）
- 在 `applyStatModifierToClone` 中新增对以下声明式属性的完整支持：
  - `gatherer.carryCapacity`（支持 `add` / `mul` / `set`，最小值为 `1`）
  - `gatherer.buildPowerPerTick`（支持 `add` / `mul` / `set`，最小值为 `1`）
  - （可选拓展）如需要区分单类资源负重，也可保持 `gatherer.carryCapacity` 为统一核心上限并通过清晰科技链叠加。

### B. 村民真实负重上限、科技扩容与丝滑交付闭环
1. **基础负重与采集手感觉校准（`packages/data/src/packs/base/entities/units.ts`）**：
   - 将 `villager.gatherer.carryCapacity` 调整为经典直观的 **`10`**（原为 15），`buildPowerPerTick` 标定为 **`10`**（便于清晰计算：`10 × 20 TPS = 200 工程量/秒`）。
2. **完整的负重升级科技链（`packages/data/src/packs/base/techs.ts` + 对应营地 `researchableIds`）**：
   - 强化现有城镇中心科技：
     - `wheelbarrow`（独轮手推车，封建）：村民移速 `+10%`、**全资源负重上限 `+5`（10 → 15）**、全四项资源采速 `+10%`；
     - `hand_cart`（双轮重车，城堡）：村民移速再 `+10%`、**全资源负重上限再 `+10`（15 → 25）**、全四项资源采速 `+15%`；
   - 在各经济营地/大学补充极具策略感的新科技（并挂入对应建筑 `production.researchableIds`）：
     - `lumber_camp` 新增 **《重木拖橇 (timber_sledges)》**（城堡）：伐木效率 `+10%`、村民负重上限 `+3`；
     - `mining_camp` 新增 **《矿道推车 (mine_carts)》**（城堡）：采金/采石效率 `+10%`、村民负重上限 `+3`；
     - `mill` 新增 **《宽口粮篓 (harvest_baskets)》**（封建）：采食效率 `+8%`、村民负重上限 `+2`；
     - `university` / `guild_hall` 新增 **《轮滑脚手架 (pulley_scaffolding)》**（城堡）：村民建造速度 `gatherer.buildPowerPerTick` `+25%`（`mul 1.25`），体现工程科技对筑城/扩建的战略价值！
   - 满科技后村民负重可达 **`33`**，往返效率提升一目了然！
3. **交付逻辑与手感修补（`packages/sim/src/systems/economy.ts`）**：
   - **严格往返交付**：确认所有采集（含农田、浆果、猎物、羊群、树林、金矿、石矿、浅滩鱼）均在达到 `def.gatherer.carryCapacity` 或节点采尽后进入 `returning`，真实行走到最近合法交付建筑（严格校验 `dropOffResources` 匹配：TC 万能、伐木场收木、采矿场收金石、磨坊/粮仓收食、码头收鱼、特色经济建筑按其声明收取）完成入库。
   - **建完经济营地瞬间自动入库（经典 AoE 细节）**：当村民完工一座带有 `dropOffResources` 的建筑（如在树林边刚拍完伐木场、金矿边拍完采矿场、或拍完新 TC）时，凡参与建造且身上携带着该建筑可接收资源的村民，**立刻自动将身上资源交付入库**并弹出入库回调，然后自动就近开采！
   - **禁止无故蒸发携带资源**：当玩家/AI 将携带资源（`carryAmount > 0`）的村民改派去采另一种资源时，不再直接静默清空 `carryAmount = 0`；改为保留直到真正采到新资源前——若附近有合法交付点，优先支持右键营地手动交货，且仅在真正开始采集不同类型新资源、且此前未交货时才清槽（并确保已有“右键交付建筑手动提前入库后继续干活”的流畅路径）。
   - **无交付建筑兜底**：若玩家当前没有任何可接收该资源的已完工建筑，村民采满后保持满载待命，绝不凭空入库资源。

### C. 多人共建边际递减 + 全建筑建造时长科学重标定
1. **多人共建边际递减曲线（`packages/sim/src/systems/economy.ts`）**：
   - 同一 tick 内对同一 `site.id` 施工的 `N` 名建造者，不再线性叠加 `N×`，改用经典确定性整数公式：总等效建造力 = `首人建造力 + 其余建造者建造力 × 1/3`（即 `N` 名同等村民总速率为 `(N + 2) / 3` 倍：`1村=1.00×`、`2村=1.33×`、`3村=1.67×`、`4村=2.00×`、`7村=3.00×`，使用精确整数定点数计算，严禁浮点漂移！）。
2. **全建筑 `buildTicks` 科学重标定（以 `buildPowerPerTick = 10`、`200 work/s` 为基准，比经典帝国快约 35–40%，爽快又有博弈感）**：
   - **轻型工事 / 农田**：
     - `palisade_wall`：`800`（1村 **4.0s** / 3村 2.4s）
     - `field_stakes`：`1000`（1村 **5.0s**）
     - `stone_wall`：`1400`（1村 **7.0s**）
     - `farm` / `outpost`：`1600`（1村 **8.0s**）
     - `palisade_gate`：`1800`（1村 **9.0s**）
   - **基础民生与采集营地**：
     - `house`：`2800`（1村 **14.0s** / 3村 8.4s）
     - `lumber_camp` / `mining_camp` / `mill`：`3600`（1村 **18.0s** / 3村 10.8s）
     - `granary` / `stone_gate`：`4000`（1村 **20.0s** / 3村 12.0s）
   - **常规军事与功能建筑**：
     - `war_camp`：`4400`（1村 **22.0s**）
     - `barracks` / `archery_range` / `stable` / `blacksmith` / `dock`：`5600`（1村 **28.0s** / 3村 16.8s）
     - `market` / `monastery` / `siege_workshop` / `university` / `guild_hall` / `treasury_vault` / `arsenal`：`6400–7200`（1村 **32–36s** / 3村 19–22s）
   - **文明特色建筑**：
     - 黑暗/封建特色建筑（`aqueduct_cistern` / `ovoo_pasture` / `mead_hall` / `chapter_house` / `imperial_academy` / `caravanserai_palace` / `steam_foundry` / `sun_pyramid`）：`5600–7600`（1村 **28–38s**）
     - 城堡特色建筑（`khan_ger_fort` / `runestone_circle` / `obsidian_forge` / `jousting_arena` / `madrasa_dome` / `iron_rail_depot` / `pagoda_beacon` / `theodosian_bastion`）：`7600–10000`（1村 **38–50s**）
   - **防御工事 / 中心 / 要塞 / 奇观**：
     - `watch_tower`：`7200`（1村 **36.0s** / 3村 21.6s）
     - `keep_tower` / `harbor_fort`：`9600`（1村 **48.0s** / 3村 28.8s）
     - `stone_bastion`：`11000`（1村 **55.0s** / 3村 33.0s）
     - `town_center`：`15000`（1村 **75.0s** / 3村 45.0s / 4村 37.5s）
     - `castle`：`19000`（1村 **95.0s** / 3村 57.0s / 5村 40.7s）
     - `wonder`：`48000`（1村 **240.0s** / 6村 90.0s）
   - **时代地标（彻底修复 580 秒灾难，与 TC 升本形成真正有意义的战略取舍！）**：
     - `landmark_feudal_eco` / `landmark_feudal_mil`：`15000`（1村 **75s** / 3村 **45s** / 4村 **37.5s**，对比 TC 封建 70s）
     - `landmark_castle_eco` / `landmark_castle_mil`：`21000`（1村 **105s** / 3村 **63s** / 4村 **52.5s**，对比 TC 城堡 100s）
     - `landmark_imperial_eco` / `landmark_imperial_mil`：`27000`（1村 **135s** / 3村 **81s** / 4村 **67.5s**，对比 TC 帝王 130s）

---

## 二、独占写入边界（严禁越界）

- **允许写入**：
  - `packages/data/src/registry.ts`
  - `packages/sim/src/systems/economy.ts`
  - `packages/data/src/packs/base/entities/units.ts`（仅 `villager` 字段）
  - `packages/data/src/packs/base/entities/eco-buildings.ts`
  - `packages/data/src/packs/base/entities/mil-buildings.ts`
  - `packages/data/src/packs/base/entities/expanded-buildings.ts`
  - `packages/data/src/packs/base/entities/civ-buildings.ts`
  - `packages/data/src/packs/base/entities/m11w3-civ-buildings.ts`
  - `packages/data/src/packs/base/entities/m11w3-generic.ts`
  - `packages/data/src/packs/base/m10a-progression.ts`
  - `packages/data/src/packs/base/tactics.ts`
  - `packages/data/src/packs/base/techs.ts`
  - 新增经济/负重/建造时长单测（如 `packages/sim/src/__tests__/economy-carry-buildtime.test.ts`）
- **禁止触碰**：`packages/contracts/`、`packages/data/src/packs/base/index.ts`、`packages/data/src/packs/base/entities.ts`、`packages/data/src/packs/base/civilizations.ts`、`packages/data/src/packs/base/abilities.ts`、`packages/sim/src/ai/`、`packages/sim/src/mapgen/`、`packages/sim/src/nav/`、`packages/client/`、`packages/assets-gen/`。

---

## 三、验收命令

```bash
pnpm --filter @empire/data typecheck && pnpm --filter @empire/data test
pnpm --filter @empire/sim typecheck && pnpm --filter @empire/sim test
pnpm data:lint
pnpm sim:arena --matches 2 --ticks 1200
```
必须包含单测验证：① 初始负重 10 严格往返交付、科技研究后负重按预期提升至 15→25→33；② 完工营地自动入库；③ 多人建造严格服从 `(N+2)/3` 递减曲线且所有常规建筑与时代地标完工秒数落在设计区间。完成后简洁汇报改动与验证结果。
