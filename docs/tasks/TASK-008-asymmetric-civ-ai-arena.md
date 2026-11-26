# TASK-008：八大非对称文明自适应 AI 战略与 Arena 压测升级

- **指派方向**：Codex（智能战术 AI — 线程 `01a21814-10d9-7ca3-9106-00db19fa29c4`）
- **文件写权限边界**：
  - 允许修改：`packages/sim/src/ai/**`、`packages/sim/tests/ai.test.ts`、`tools/sim-arena/**`。
  - 严禁修改：`packages/sim/src/engine.ts`、`packages/sim/src/systems/**`、`packages/contracts/**`、`packages/data/**`、`packages/client/**`、`packages/assets-gen/**`。

## 1. 核心目标：让四层战术 AI 真正驾驭全部 8 个非对称文明并具备中后期攻城破局能力

### A. 数据驱动尊重文明禁限与开局偏好（零硬编码特判）
1. 在 `ai-context.ts` / `strategic-director.ts` / `base-planner.ts` 中严格核查：
   - 任何文明若在 `civ.disabledEntityIds` 中禁用了建筑（如 `solaris_dominion` 禁用 `stable`；`steppe_khanate` 和 `frostwolf_jarldom` 禁用 `stone_wall`）或禁用了兵种（如 `frostwolf_jarldom` 和 `crescent_sultanate` 禁用 `knight`），AI 绝不能尝试建造或训练它们，也不会因为偏好标签卡死建造循环（例：无马文明 `solaris_dominion` 应顺滑围绕步兵与射手推进）。
   - 尊重 `civ.disabledTechIds` 与 `tech.requiresTechIds`：研发前校验前置科技是否齐备，避免发起必然失败的科技研发消耗判断。

### B. 封建/城堡/帝王时代科技、铁匠铺与城堡精锐运营
针对 `standard` / `hard` / `grandmaster` 难度：
1. **铁匠铺与经济科技研发**：
   - 在适当时机建造 `blacksmith` 并依据当前主力兵种方向（步/弓/骑）有序研发一级、二级攻防科技（如 `forging`, `fletching`, `scale_mail_armor`, `scale_barding`）以及伐木/农田/轮轴经济科技（`double_bit_axe`, `wheelbarrow`, `horse_collar`）。
2. **城堡与文明专属精锐 (`civ.uniqueUnitId` + `civ.uniqueTechIds`)**：
   - 进入 `castle` 时代且石材足够（≥ 650）时，选址前沿/防线建造 `castle`，随后允许训练 `civ.uniqueUnitId` 并研发 `civ.uniqueTechIds`。
3. **攻城破防联动 (`siege_workshop` + `battering_ram` / `mangonel`)**：
   - 当敌人拥有高血量防御建筑/城墙或进入城堡时代僵持阶段时，`hard` 与 `grandmaster` AI 建设 `siege_workshop` 补充 `battering_ram` / `mangonel` 随主力编队进攻。
4. **保持 100% Fog-of-War 不作弊与确定性**：
   - 所有决策严格仅读取 `PlayerView` 与自身记忆 `ScoutMemory`，严禁 `Math.random()` / `Date.now()`。

### C. `tools/sim-arena` 多文明循环压测升级
在 [tools/sim-arena/src/cli.ts](file:///e:/rtx/tools/sim-arena/src/cli.ts) 与 `statistics.ts` 中：
1. 保持现有 `pnpm sim:arena --matches 2 --ticks 600` 完全兼容与默认快速输出。
2. 新增可选参数：
   - `--civA <civId> --civB <civId>` 指定双边测试文明；
   - `--round-robin` 对全部 8 个文明跑一轮快速交叉/对称基准对局并输出胜率、资源采集效率、升时代时间与确定性校验汇总表。

## 2. 验收标准
1. 在 [packages/sim/tests/ai.test.ts](file:///e:/rtx/packages/sim/tests/ai.test.ts) 新增测试：
   - 覆盖全部 8 个文明在标准/困难开局下运行至封建/城堡期前段，验证无马文明 `solaris_dominion` 不造马厩、禁骑士文明不造骑士，且不产生报错或经济停滞；
   - 验证所有 `civId` 的独立重放哈希 100% 一致；
   - 保证原有 7 项 AI 测试依然快速稳定全过。
2. 全部校验 100% 通过：
```powershell
pnpm --filter @empire/sim typecheck; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm --filter @empire/sim test; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm sim:arena --matches 2 --ticks 600
```
