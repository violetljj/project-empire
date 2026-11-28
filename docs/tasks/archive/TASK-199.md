# TASK-199 — M22 路线 A（2 线）：M21 兵种失衡修复 · 八文明黑暗发育校准 · AI 全量拥抱 M21 新兵种/科技

## 背景与实测发现的 4 项真实问题

我们对 M21 进行了 `balance:lab --mode matchups`、`balance:lab --mode civ-economy --ticks 3600` 与实机 AI 出兵剖析，发现了 4 项明确问题：

1. **新兵种 #1 失衡 — `pavise_warden`（塔盾卫士）过强**：
   - 在等预算 9 兵种矩阵（1500 资源）中，塔盾卫士胜率高达 **87.5%**（超出 15%–85% 健康区间），不仅吊打弓弩，还通吃民兵、长枪、战垒工兵、火铳龙骑甚至投石车，仅输骑士。
   - **修正方向**：突出其「高远甲反弓盾墙」核心定位（继续压制弓手/劲弩手），适度回调近战输出、近甲或造价，让民兵/重步兵或攻城器在正面近战交换上能与之一战，使其矩阵胜率落回健康区间（约 40%–70%）。
2. **新兵种 #2 失衡 — `carbine_dragoon`（火铳龙骑）反制标签与实战相悖**：
   - `carbine_dragoon` 标有 `anti_cavalry` 与 `anti_siege` 标签，但等预算实测对骑士竟然 **0 胜 2 负**（总胜率仅 **25%**），沦为高价板凳兵！
   - **修正方向**：按火铳龙骑「帝王时代机动火药反骑/猎械精锐」定位增强（如提高对 `cavalry`/`heavy_cavalry` 特攻、基础穿甲火力、射程或适当调优造价/血量），确保其在等预算正面换边对阵 `knight` 时**稳定胜出**，同时依然怕弓弩齐射/重枪贴身，清零 `balance:lab` 潜在失衡告警与护甲泄露。
3. **八文明黑暗时代发育存在 3.2× 畸变鸿沟（`civ-economy --ticks 3600`）**：
   - 实测前 3 分钟累计入账：`玄曜皇朝 1,773`、`圣盾王国 1,581`、`新月商邦 1,557`，而 **`紫宸拜占庭仅 681`、`苍穹汗国仅 552`**！
   - **已定位根因**：
     - `aurelian_empire`（紫宸拜占庭）AI 在黑暗时代连造 **3 座 `aqueduct_cistern`（蓄水池）** 耗空木材与 4 名建造工人，严重拖垮食物与上封建节奏；
     - 多文明 AI 在黑暗时代（升封建并不需要黄金！）居然提前采了 **610–880 黄金**，同时 `landmark_feudal_eco` 长期卡在 `0%`；
     - `steppe_khanate`（苍穹汗国）黑暗时代吃羊/木金分配失衡导致前 3 分钟总产仅 552。
   - **修正方向**：梳理 AI 黑暗时代资源配比与特色建筑建造时机（黑暗时代克制无意义囤金、限制拜占庭黑暗时代重复建蓄水池、确保地标选址与派工不卡 `0%`），显著缩小 8 文明前 3–10 分钟开局发育差距，让所有 8 文明都能顺畅按期上封建/城堡。
4. **AI 对 M21 新增内容的实战运用不足**：
   - 实测城堡/帝王局 AI 已会出 `pavise_warden` 和 `field_pioneer`，但几乎不出 **`hospitaller_standard`（赭衣掌旗医官）** 与 **`carbine_dragoon`（火铳龙骑）**，也很少主动研发 `hand_cart`、`harvest_baskets`、`timber_sledges`、`mine_carts`、`pulley_scaffolding` 以及 `m21_*` 互斥军改 / 8 文明新 `ut_*` 专属科技！
   - **修正方向**：让 AI（按战局与文明特质，通过数据驱动标签/效果判断，**严禁在 `packages/sim` 硬编码 `civId`/`defId` 分支**）在合适时机主动编组战地医官随军治疗、帝王期用火铳龙骑反制敌方重骑与攻城器，并在中后期自动研究负重/建造/互斥/专属科技。

## 严格文件写入边界（零重叠）

**仅允许修改 / 新增以下文件**：
- `packages/data/src/packs/base/m21-units.ts`
- `packages/data/src/packs/base/m21-techs.ts`
- `packages/data/src/packs/base/civilizations.ts`（如需微调文明经济细节）
- `packages/sim/src/ai/**`
- `packages/sim/tests/m22-ai-m21-adoption.test.ts`（新增测试，验证 AI 主动使用 M21 负重科技/新兵种、黑暗时代不连造多座蓄水池且 8 文明正常升封建）

**严禁修改**：`packages/sim/src/systems/**`、`packages/sim/src/nav/**`、`packages/sim/src/mapgen/**`、`packages/sim/src/engine/**`、`packages/sim/src/sandbox.ts`、`packages/client/**`、`packages/math/**`、`tools/**`。遵守零硬编码文明/单位特判红线，单文件不超过 800 行。

## 验收命令

1. `pnpm balance:lab --mode audit`（必须 **0 处特攻护甲泄露**）
2. `pnpm balance:lab --mode matchups --budget 1500 --units pavise_warden,field_pioneer,carbine_dragoon,archer,heavy_crossbowman,knight,spearman,militia,mangonel`（**0 潜在失衡**，火铳龙骑正面击败骑士）
3. `pnpm balance:lab --mode civ-economy --ticks 3600`（8 文明发育差距大幅收敛，无异常拖垮）
4. `pnpm vitest run packages/data/tests/ packages/sim/tests/m22-ai-m21-adoption.test.ts packages/sim/tests/ai-macro-timing.test.ts packages/sim/tests/ai-autopilot-strength.test.ts`
5. `pnpm verify:fast`

完成后请简洁回报：修复前后兵种矩阵胜率、8 文明黑暗发育入账对比、AI 新兵种/科技采纳验证结果。
