# TASK-273 · 终局方式诊断与第四批文明机制：紫宸 × 赤铁

状态：2026-12-07 验收归档。原状态：2026-12-06 派发。负责人：Codex 模拟线程。主代理验收。

## 为什么

- **终局太单一。** 外交称霸门槛提到 7 个地区占 3 个后，玄曜对新月 10 局仍然全部以外交称霸收场，霜狼对曦阳也有 9 局。经济称霸一局都没出现，征服只有 1 局。GDD §0.7 要的是三条胜利路线都打得出来，先查清楚原因。
- **第四批文明。** 按 [CIVS §6](../../CIVS.md#6-实施顺序)，最后一批是紫宸拜占庭 × 赤铁工坊邦，做法与 270、272 相同。

做法：分六段连续做，每段单独提交，做完汇报一次。只有必须主代理拍板的设计问题才提前停下来问。

## 分段

0. **终局诊断：只查原因、提方案，不改数值。**
   - 用现有 20 局记录，加上圣盾对苍穹在黑林的换边 10 局，统计每局三条路线各自离门槛还差多少，以及走到哪一步卡住。重点看：
     - 外交称霸的"握有地区"里，藩属和停战割地各占多少；
     - 经济称霸卡在商路护卫、财富还是持有时间；
     - 征服为什么很少打到底。
   - 写进 `tmp/task-273/endgame.md`，结尾给出 2–3 套调参方案和各自预计的效果，交主代理和用户拍板。拍板之前不改胜利参数。
1. **契约**：在 `packages/contracts/src/mechanics.ts` 加以下字段（本单授权代写），再经 `tools/contract-gen` 生成 Rust 端。
   - `subvert`：价格公式、可策反目标（兵力低于半数的残部、雇佣兵、中立建筑、AI 的盟友与藩属），老兵和功勋编队不能收买，停战 30 秒；
   - `chain`：只做一级加工，矿石加木炭得到甲械，作为训练和科技的造价；
   - `rail`：木轨马拉矿车，不占居民；切断只影响本段；
   - 扩展：军区征召（半价本地兵，离开军区后战力下降）；升时代时城防免费升一档；用专利点升时代；军械坊就地换装。
2. **模拟**：在 `crates/empire-sim/src/mechanics/` 下按模块拆文件实现，单文件不超过 450 行，不得出现文明 id。紫宸的蓄水池网络复用现有的 `Network`，橄榄园复用 `Estate`。
3. **内容**：`content.json` 里只给 byzantine_med 和 ironforge_guild 声明机制，数值按 CIVS §4.7 和 §4.8，新增沙盒 `cistern_walls`、`forge_line`。
   - 遵守时代边界：不用蒸汽，浏览器版的 `steam_*` 旧 ID 在桌面内容里改名。
   - 缺模型的用占位。
4. **宿主**：组装 HUD 用的数据：收买报价与可选目标、甲械库存与流水线各段状态、专利点、军区范围、城防档位。界面由主代理做。
5. **AI 与对局**：AI 要会用这些机制：
   - 紫宸会守城、收买残部、征召军区兵；
   - 赤铁会保护流水线、换装。

   紫宸对赤铁换边打 10 局。

## 文件边界

- **Allowed**：`packages/contracts/src/mechanics.ts`、`crates/empire-contracts/src/generated/**`（只经 contract-gen）、`crates/empire-sim/**`、`crates/empire-host/**`、`packages/data/src/packs/desktop/content.json`（只改 byzantine_med、ironforge_guild 和新场景）、`tools/sim-arena-rs/**`、`tmp/task-273/**`
- **Forbidden**：渲染、HUD、资产；其余六国的内容参数；胜利参数（第 0 段只出方案）。

## 验收

- `cargo test -p empire-sim -p empire-host -p empire-contracts` 与对应 clippy `-D warnings` 通过；`pnpm verify:fast` 通过。
- 固定指令回归：黑林、`city_life`、`ward_city`、`mercenary_market`、`longship_raid`、`capture_altar` 的 `stateHash` 与改动前一致。
- 新模块都有单测；同种子重放一致。
- 换边 10 局全部打完，不卡死；双方都升到帝王时代并用上签名机制；每局写明胜利方式。
- 开发在独立工作树进行，合入后由创建者删除；编译一律走 job-lock，`--jobs 8`。
