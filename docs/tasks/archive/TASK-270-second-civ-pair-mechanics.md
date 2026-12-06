# TASK-270 · 第二批文明的通用机制：玄曜 × 新月

状态：2026-12-06 派发，同日验收合入（`97605e63`）。负责人：Codex 模拟线程。主代理验收。

## 为什么

按 [CIVS §6](../../CIVS.md#6-实施顺序)，竖切片之后的第二批是玄曜皇朝 × 新月商邦（坊区 vs 水源）。竖切片还在试玩打磨，但这批的通用模块可以先做：它们由数据声明，圣盾和苍穹不声明，所以竖切片的行为和哈希都不变。用户要求一次多派，本单分五段，**连续做，不等验收**：每段单独提交，做完全部再汇报一次；只有必须主代理拍板的设计问题才提前停。

## 分段

1. **契约**（主代理授权本单代写）：在 `packages/contracts/src/mechanics.ts` 给 `CivMechanics` 增加三个字段，然后用 `tools/contract-gen` 重新生成 Rust 端。
   - `ward`：网格尺寸、组合表（建筑标签集合 → 加成）、官吏单位 id、税额公式参数；
   - `network`：参与的建筑标签、连通距离、效果（共享视野 / 每节点修正）；
   - `mercenary`：市场建筑 id、刷新周期、每次提供几组、组合池、价格。
   - 另外两处扩展：`Influence` 的锚点支持地形水源（绿洲、河岸）；`AgeProgress` 支持用金币购买时代。
2. **模拟模块**：在 `crates/empire-sim/src/mechanics/` 下按模块拆文件实现，每个文件不超过 450 行，模拟核里不得出现文明 id。
   - **坊区**：建筑吸附到坊网格；同一坊凑齐组合后整坊得到加成；官吏巡行收税，官吏死了税就断；
   - **网络**：同类建筑连通成网，强度随节点数增长；
   - **雇佣**：每 60 秒刷新 3 组，花金币即时到场，不占训练队列；
   - 水源影响、金币购买时代。
3. **内容**：在 `packages/data/src/packs/desktop/` 中为 east_asia、desert_oasis 声明这些机制并填参数，数值按 CIVS §4.3 和 §4.6；同时加两个沙盒场景 `ward_city`、`mercenary_market`。缺桌面模型的建筑和单位，按资产降级规则用占位。
4. **宿主**：`empire-host` 组装 HUD 要用的数据：坊区组合进度、官吏状态、网络节点数、雇佣报价和刷新倒计时。HUD 的界面由主代理另做。
5. **AI 与对局**：`desktop_ai` 会用这些机制：按坊网格布局、凑组合、保护官吏，新月会买雇佣兵、打井扩张。用 `tools/sim-arena-rs` 跑玄曜对新月，换边打 10 局。

## 文件边界

- **Allowed**：`packages/contracts/src/mechanics.ts`、`crates/empire-contracts/src/generated/**`（只能经 contract-gen 生成）、`crates/empire-sim/**`、`crates/empire-host/**`、`packages/data/src/packs/desktop/**`（`content.json` 里只改 east_asia、desert_oasis 和新场景）、`tools/sim-arena-rs/**`、`tmp/task-270/**`
- **Forbidden**：`crates/empire-render/**`、`crates/empire-hud/**`、`crates/empire-client/src/render/**`，资产文件，圣盾和苍穹的内容参数

## 验收

- `cargo test -p empire-sim -p empire-host` 与对应 clippy `-D warnings` 通过；`pnpm verify:fast` 通过。
- 竖切片固定指令回归：黑林和 `city_life` 等现有场景的 `stateHash` 与改动前一致。
- 各模块单测：坊区凑齐/拆散、官吏死亡断税、网络节点增减、雇佣刷新与扣费、水源影响范围、金币升时代；同种子重放哈希一致。
- 玄曜对新月换边 10 局：全部打完不卡死，双方都升到帝王时代，并且各自用上签名机制；胜率写入汇报（这批只看能打完，不调平衡）。
- 编译一律走 job-lock，`--jobs 8`。
