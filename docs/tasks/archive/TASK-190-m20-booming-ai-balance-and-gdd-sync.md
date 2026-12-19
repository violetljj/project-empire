# TASK-190: M20 M18 新经济下后期大兵团 AI 压测优化 · 8 文明平衡校准 · GDD 数值同步

- **负责线程**：Codex 3 (`01a21814-10d9-7ca3-9106-00db19fa29c4`)
- **阶段**：M20（性能终极大优化 + Draco 瘦身 + 新经济 AI 平衡 + 微操/引导 + 3 文化军事建筑 + 桌面封装）
- **状态**：进行中

---

## 1. 背景与目标

M18 将资源储量扩容 2.2×–3×、开局 4 村民、民居人口 5→10、采集 +45%、训练加速 30% 并允许 1–2 小时大帝国鏖战。但现有 AI 宏观参数和 [docs/GDD.md](../../GDD.md) 仍基于 M13 旧保守经济标定，极易在繁荣新经济下出现：
- AI 中后期手握几千/几万溢出资源却舍不得多开城镇中心、多拍兵营/马厩/靶场同步爆兵；
- 200+ 人口大战下攻城推进断档或陷入僵局；
- 8 文明在新经济节奏下的胜率分布可能发生偏移。

本工单用仓库现有多核压测工具（`balance:lab` / `sim:arena` / `sim:batch`）做一次彻底的**新经济大兵团 AI 调优 + 8 文明平衡校准 + GDD 文档真相源同步**！

## 2. 核心改造目标

1. **跑 M18 新经济基线压测（先数据后动手）**：
   - 使用 `pnpm balance:lab --mode audit`、`pnpm balance:lab --mode civ-economy --ticks 6000` 与 `pnpm sim:arena --round-robin`（覆盖 15–30 分钟中后期对局），实测 8 文明在当前 M18 经济下的：时代曲线、TC 数量、军事生产建筑数量、峰顶军队规模、资源囤积率与 8 文明胜率/领先率分布。
2. **AI 繁荣大帝国宏观升级（`packages/sim/src/ai/`）**：
   - **顺畅多开 TC 与高人口运营（`macro-expansion.ts` / `economy-manager.ts`）**：在丰饶经济下鼓励城堡/帝王期果断扩建至 2–4 座 TC、村民目标上限随人口上限按比例增长（如 200 人口局健康扩至 65–85 农，避免卡在 35 农浪费大矿），并充分利用 10 人口民居防卡人口。
   - **多营同步爆兵泄资源（`civ-production.ts` / `assault-waves.ts` / `endgame-sweep.ts`）**：当任意资源溢出且军事建筑排队已满时，果断增建兵营/靶场/马厩/攻城厂（支持多营并发训练），组建 **40–100+ 人的多波次宏大合成军团 + 攻城集群（投石机/加农炮/冲车）** 持续平推破城，根治中后期囤金囤木发呆。
   - 严守确定性红线（零 `Math.random` / 零 `Date.now`）与零硬编码文明特判（全部经由声明式文明档案/数据驱动）。
3. **8 文明新经济平衡校准 & `docs/GDD.md` 真相源同步**：
   - 若 8 文明在 M18 新经济下出现显著过强/过弱偏科，在 `packages/data/src/packs/base/civilizations.ts` 做克制微调并保证 `pnpm balance:lab --mode audit` **0 护甲泄露**、8 文明表现健康均衡。
   - 同步更新 `docs/GDD.md` 中过时的第 2 节（矿脉储量：金矿 750 / 石矿 550 / 树 220+ / 农田等）与第 3 节（四时代升级成本、10 人口屋、4 村民起手、可短可长 15min–2h 节奏与新实测窗口），确保文档与实装 100% 一致。
4. **单测验收（`packages/sim/tests/m20-booming-ai-balance.test.ts`）**：
   - 验证在 M18 繁荣经济下，AI 能在合理时间内晋升并扩展多 TC / 多军营形成可观军团且无严重囤金死锁，同时确定性重放 100% 比特同哈希。

## 3. 严格文件边界

- **仅可写入**：
  - `packages/sim/src/ai/macro-expansion.ts`
  - `packages/sim/src/ai/economy-manager.ts`
  - `packages/sim/src/ai/assault-waves.ts`
  - `packages/sim/src/ai/civ-production.ts`
  - `packages/sim/src/ai/age-advancement.ts`
  - `packages/sim/src/ai/endgame-sweep.ts`
  - `packages/data/src/packs/base/civilizations.ts`（仅必要平衡微调）
  - `docs/GDD.md`
  - `packages/sim/tests/m20-booming-ai-balance.test.ts`（新建）
- **禁止修改**：`packages/client/**`、`packages/assets-gen/**`、`packages/sim/src/engine/**` 等其他线程文件。

## 4. 验收命令

```powershell
pnpm balance:lab --mode audit
pnpm exec vitest run packages/sim/tests/m20-booming-ai-balance.test.ts
pnpm sim:arena --matches 2 --ticks 1200
pnpm verify:fast
```

要求 0 护甲泄露、单测与确定性仿真全绿、AI 后期爆兵与 8 国数据显著提升，完成后简洁回报调优前后核心指标对比。
