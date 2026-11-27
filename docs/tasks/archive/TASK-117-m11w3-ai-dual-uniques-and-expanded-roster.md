# TASK-117: M11-W3 智能 AI — 精通双特色建筑、4 大海上旗舰与扩编兵种建筑体系

- **负责人**：Codex 5（`packages/sim/src/ai/**` 智能 AI 子系统）
- **前置契约（已落地并编译通过）**：
  - `packages/contracts/src/content.ts`: `CivilizationDef.extraUniqueBuildingIds?: string[]`
- **严格文件写入边界（零重叠）**：
  - 仅允许修改/新增：
    - `packages/sim/src/ai/**`（严守迷雾诚实与控制器导入隔离红线，单文件 `< 750` 行）
    - `packages/sim/tests/ai-m11w3-roster.test.ts`（新建）
  - **严禁触碰**：`packages/sim/src/engine/**`、`packages/sim/src/systems/**`、`packages/sim/src/mapgen/**`、`packages/data/**`、`packages/contracts/**`、`packages/client/**`、`packages/assets-gen/**`。

---

## 核心交付要求（100% 声明式零硬编码，通过标签/属性/光环自发现）

### 1. 全面接入 `extraUniqueBuildingIds`
- **`hierarchical-ai.ts` & `ai-context.ts`**：
  - 收集所有文明的 `[uniqueBuildingId, ...(extraUniqueBuildingIds ?? [])]`：禁用他国全部专属建筑，并在 `AIFrame` 中提供 `uniqueBuildings: ReadonlySet<string>`（保留 `uniqueBuilding?: string` 兼容旧调用）。
- **`civ-doctrine.ts` & `civ-districts.ts` & `strategic-director.ts`**：
  - 当文明进入城堡时代且拥有尚未建造的第 2 专属建筑（`uniqueBuildings` 中 `age <= currentAge` 且尚未建成）时，AI 在经济健康且无紧急危机时优先规划建造第 2 专属建筑，并根据其 `buildingAura`（如采矿/防御/步兵/威望光环）合理选址（矿点旁、前线、或主城军营区）！
  - 确保不破坏现有 `m8b-civ-buildings-and-units.test.ts`（封建期依然先建第 1 专属建筑）与 `ai.test.ts` 全 8 文明城堡/独特科技节奏！

### 2. 海军 AI 优先运用文明专属海上旗舰
- **`naval-fleet.ts` & `naval-ai.ts`**：
  - 在计算码头可训练战舰评分时，若文明拥有专属战舰（`tags.includes('ship') && frame.uniqueUnits.has(u.id)`，如维京龙头长船、拜占庭喷火德罗蒙、新月商战帆船、郑和巨型宝船），在对应时代与反制需求匹配时给予合理加权，使 AI 在海战与峡湾图中真正打出各国特色舰队！

### 3. 扩编通用兵种与建筑智能运用
- **`civ-production.ts` & `strategic-director.ts` & `construction-priorities.ts`**：
  - 识别无金垃圾兵（`cost.gold === 0` 且带 `anti_cavalry` 或 `light_cavalry` 标签，如 `halberdier`、`hussar_raider`）：在黄金紧缺或面对敌方重骑/僧侣/攻城时主动混编；
  - 识别高远甲重盾步兵（`pierceArmor >= 4 && infantry`）用于反制敌方密集弓手阵容；
  - 识别高连发火药攻城（`gunpowder && siege`）与超远程长弓（`maxRangeMilli >= 8000`）用于阵地对轰；
  - 在富石或后期经济充裕时，合理建设带被动产金/采矿光环的金库类建筑或高防棱堡（通过 `buildingAura.passiveGoldPer40Ticks` / `tags.includes('defense')` 声明式识别，严禁写死实体 ID！）。

---

## 验收标准与必跑命令
1. 新增 `packages/sim/tests/ai-m11w3-roster.test.ts`，覆盖：
   - 城堡期 AI 不越权建造他国第 2 专属建筑，并能自主建造本国第 2 专属建筑（抽检至少 4 个不同类型文明，如 `xuanyao_dynasty`、`frostwolf_jarldom`、`aurelian_empire`、`ironforge_guild`）；
   - 海图城堡期拥有专属旗舰的文明（如 `frostwolf_jarldom` / `aurelian_empire`）能自主建造码头并训练本国海上旗舰；
   - 保持 `packages/sim/tests/ai.test.ts` 的 `isolates controller imports` 与全 8 文明测试 100% 通过！
2. 必须通过（待 `TASK-114` 数据合入后完整通过；若先于 `TASK-114` 完成，先保证对现存内容包零回归并随时复跑）：
   ```bash
   pnpm typecheck
   npx vitest run packages/sim/tests/ai-m11w3-roster.test.ts packages/sim/tests/ai.test.ts packages/sim/tests/ai-naval-and-wildlife.test.ts packages/sim/tests/m8b-civ-buildings-and-units.test.ts
   ```
3. 严守 `AGENTS.md` 红线：迷雾诚实、零 `Math.random()`、零硬编码 `civId`/`defId`、单文件 `< 750` 行。
