# TASK-088 — 功能型建筑深度科技树拓展（伐木/磨坊/采矿/市场/修道院/军营/马厩/靶场/攻城厂）

- **负责人**：Codex 2
- **所属阶段**：M10A 玩法与科技树深度拓展
- **授权与工作方式**：授予你**充分的科技机制与数值搭配自由度**——目标不是凑一堆枯燥的 `+5%` 换皮，而是让每一座功能型建筑都拥有**改变玩法决策、贴合历史工艺、时代梯度鲜明**的标志性科技！同时严格遵守零硬编码原则（全部使用 `@empire/contracts` 现有的 `StatModifier` / `EffectHook` 字段即可在模拟核与客户端 UI 自动生效，无需改模拟核！）。

---

## 0. 严禁越界声明（零冲突多线协作）

- **非常重要**：Codex 3 正在 `TASK-080` 中编辑现有 `packages/data/src/packs/base/{entities/*,techs.ts,ages.ts,m10a-progression.ts,civilizations.ts}`。
- **为保证 100% 零文件冲突，你只允许创建/修改以下独立新文件**：
  - 新建 **`packages/data/src/packs/base/functional-building-techs.ts`**（导出 `export const FUNCTIONAL_BUILDING_TECHS: TechDef[]`）
  - 新建 **`packages/data/tests/functional-building-techs.test.ts`**（使用 `TechDefSchema` 与临时组装的 `ContentRegistry` 完整校验每条科技：ID 唯一、前置无环、`researchedAtIds` 指向真实存在建筑、所有 `StatModifier` 均能被 `registry.resolveEntityDef` 实际生效到目标单位/建筑且产生物理数值变化！）
- **绝对禁止修改 `packages/data/src/packs/base/index.ts`、`techs.ts`、`entities/**`、`packages/sim/**`、`packages/client/**`、`tools/**`**！（待你交卷且 Codex 3 完成 `TASK-080` 后，由 Antigravity 2 行接入 `index.ts` 并联动 `balance:lab` 验收！）
- **严禁执行 `git commit`**。

---

## 1. 功能型建筑科技拓展蓝图（16–20 项高价值声明式科技）

请先快速阅读 `packages/data/src/registry.ts` 确认当前 `resolveEntityDef` 支持的全部 `StatModifier.stat` 路径（如 `gatherer.carryCapacity`、`gatherer.gatherPerTickMilli.*`、`gatherer.buildPowerPerTick`、`cost.*`、`health.maxHp`、`health.armorByClass.*`、`locomotion.speedMilliPerTick`、`combat.primaryAttack.*`、`combat.primaryMaxRangeMilli`、`trainTicks`、`visionRadiusTiles`、`resourceNode.initialAmount`、`populationProvided` 等），**只使用注册表真实支持的 stat 路径**确保 100% 生效无空壳！

覆盖以下 9 大功能型建筑，补齐从黑暗到帝王的工艺演进：

1. **伐木场（`lumber_camp`）**：
   - 黑暗/封建：**原木滑橇（`log_sleds`）** — 提升村民背负上限与移速（或伐木速率），减少往返损耗；
   - 城堡：**精木榫卯（`timber_framing`）** — 降低全建筑/攻城器械木材造价、提升建筑生命；
2. **磨坊 / 皇家粮仓 / 敖包牧栏（`mill` / `granary` / `ovoo_pasture`）**：
   - 黑暗：**畜牧驯养（`pastoral_herding`）** — 提升村民采食速率与村民自保生命（前期抵御斥候骚扰）；
   - 城堡：**水力碾磨（`waterwheel_milling`）** — 显著提升农田储量与采食效率（与 `horse_collar` 形成协同阶梯）；
   - 帝王：**丰年仓廪（`imperial_harvest`）** — 终极农业爆发（农田储量与建造/采食综合加成）；
3. **采矿营地（`mining_camp`）**：
   - 封建：**矿脉勘探（`ore_prospecting`）** — 采矿营地视野大幅提升（兼作矿区预警哨！）+ 采金/采石速率微增；
   - 城堡：**深井采石（`stone_shaft_mining`）** — 补齐原先缺失的高阶采石科技（采石效率 +20%，支撑城堡/要塞体系）；
   - 帝王：**富矿精炼（`vein_refining`）** — 采金与采石终极提速；
4. **市场（`market`）**：
   - 封建：**商队账簿（`caravan_ledgers`）** — 降低商车木材造价并提升移速，让早期陆上贸易真正可玩；
   - 城堡：**王室铸币权（`coinage_charter`）** — 提升商车生命与市场视野；
   - 帝王：**万邦商盟（`grand_merchant_guild`）** — 大幅缩短商车训练时间并提升移速（后期黄金枯竭后的贸易决胜科技）；
5. **修道院（`monastery`）**（此前 `researchableIds` 为空！）：
   - 城堡：**虔诚行军（`fervor`）** — 僧侣移速 +18%（大幅提升拾圣物与前线治疗/招降机动性）；
   - 城堡：**圣洁护佑（`sanctity`）** — 僧侣生命 +20、双防 +1（不再一箭即死）；
   - 帝王：**修院编年史（`monastic_chronicles`）** — 宗教建筑生命与视野强化、村民建造速度小幅提升；
6. **四大军事功能建筑补齐经典战术工艺**：
   - **兵营（`barracks`）**：`squires`（城堡 · 侍从行军：步兵移速 +10%）、`arson`（城堡 · 纵火破城：步兵对建筑额外伤害 +3）；
   - **马厩（`stable`）**：`bloodlines`（封建 · 良驹血统：骑兵与骆驼生命 +15）、`husbandry`（城堡 · 良马驯养：骑兵与骆驼移速 +10%）；
   - **靶场（`archery_range`）**：`thumb_ring`（城堡 · 扳指射术：弓手与骑射穿刺攻击 +1、生命 +5）；
   - **攻城武器厂（`siege_workshop`）**：`iron_axles`（城堡 · 精铁轮轴：攻城器械移速 +15%、生命 +10%）。

*(注：若某项科技在 `packages/data/src/registry.ts` 中暂不支持对应 `stat` 路径，务必改用受支持的真实 `stat` 路径，并在测试中实证数值生效！不要留空壳科技！)*

---

## 2. 验证与交付标准

1. 跑完类型检查与你新建的独立单测：
   ```bash
   pnpm --filter @empire/data exec tsc --noEmit
   pnpm exec vitest run packages/data/tests/functional-building-techs.test.ts
   ```
2. 确认没有修改任何既有文件（`git status` 中仅新增这 2 个文件），严禁 `git commit`，回复时列出全部新增科技清单、所属建筑与实测生效验证结果！
