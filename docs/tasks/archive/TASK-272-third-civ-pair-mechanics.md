# TASK-272 · 第三批文明的通用机制：霜狼 × 曦阳

状态：2026-12-06 派发，同日验收合入。负责人：Codex 模拟线程。主代理验收。

## 为什么

TASK-270 打通了第二批（玄曜 × 新月），按 [CIVS §6](../../CIVS.md#6-实施顺序) 接着做第三批：霜狼公国 × 曦阳神国。做法和 270 相同，模板也相同：新模块只由这两国声明，竖切片和第二批的行为与哈希都不变。分五段连续做，每段单独提交，做完汇报一次；只有必须主代理拍板的设计问题才提前停。

## 分段

0. **外交称霸门槛（用户 2026-12-06 拍板，先做，单独提交）**：TASK-270 的 10 局全部以外交称霸收场，门槛太低。把 `content.json` 中默认的 `hegemony.minRegionPermille` 从 285（7 个地区占 2 个）改成 428（占 3 个），同步更新旁边的注释。`hegemony_review` 等地图里的单独覆盖值不动。
   - 改完后，受影响的固定指令哈希重新定基线，汇报里列出哪些场景变了、为什么变；
   - 用新门槛重跑玄曜对新月换边 10 局，报告胜利方式的分布。
1. **契约**（本单授权代写 `packages/contracts/src/mechanics.ts`，再经 `tools/contract-gen` 生成 Rust 端）。新增三个模块：
   - `fame`：名望来源及权重，用于升时代、招募英雄；
   - `veterancy`：按参与击杀升级，最多 3 级，每级小幅加成，三级时命名并写入编年史；
   - `capture`：生命低于阈值时改为俘获；俘虏押回祭坛，换成资源或无食物劳力；途中可被救回。

   同时扩展三处：
   - 长船登陆后的限时加成（通用的"卸载后 buff"）；
   - 梯田的坡地产出系数；
   - 建筑分层加建：每层解锁一项能力，用通用的分阶段建筑表达。
2. **模拟**：在 `crates/empire-sim/src/mechanics/` 下按模块拆文件实现，单文件不超过 450 行，不得出现文明 id。
   - "太阳历相位"用模拟 tick 推出确定性的日内相位，不读系统时间；
   - 霜狼的兵营、塔、哨站可以建在领地外，用现有 `Influence` 的豁免名单表达。
3. **内容**：在 `content.json` 里只给 nordic_viking、meso_sun 声明机制，数值按 CIVS §4.4、§4.5；新增沙盒场景 `longship_raid`、`capture_altar`；缺模型的建筑和单位用占位。
4. **宿主**：`empire-host` 组装 HUD 要用的数据，包括名望、老兵等级和名字、俘虏数与押送状态、神殿层数、日内相位。界面由主代理做。
5. **AI 与对局**：`desktop_ai` 要会用这些机制：
   - 霜狼会长船劫掠、积名望；
   - 曦阳会抓俘虏、押送、加建神殿。

   用 `tools/sim-arena-rs` 跑霜狼对曦阳，换边 10 局。

## 文件边界

- **Allowed**：第 0 段可改 `content.json` 的默认 `hegemony.minRegionPermille` 与注释；`packages/contracts/src/mechanics.ts`、`crates/empire-contracts/src/generated/**`（只经 contract-gen）、`crates/empire-sim/**`、`crates/empire-host/**`、`packages/data/src/packs/desktop/content.json`（只改 nordic_viking、meso_sun 与新场景）、`tools/sim-arena-rs/**`、`tmp/task-272/**`
- **Forbidden**：`crates/empire-render/**`、`crates/empire-hud/**`、`crates/empire-client/src/render/**`，资产文件；圣盾、苍穹、玄曜、新月的内容参数。

## 验收

- `cargo test -p empire-sim -p empire-host` 及对应 clippy `-D warnings` 通过；`pnpm verify:fast` 通过。
- 固定指令回归：黑林、`city_life`、`ward_city`、`mercenary_market` 等现有场景的 `stateHash` 与第 0 段定下的新基线一致。
- 各模块都有单测；同种子重放一致。
- 换边 10 局：全部打完、不卡死，双方都升到帝王时代并用上签名机制。汇报写明每局的胜利方式（上一批 10 局全是外交称霸，这次要单独统计）。
- 编译一律走 job-lock，`--jobs 8`；开发在独立工作树进行，合入后由创建者删除工作树和分支。
