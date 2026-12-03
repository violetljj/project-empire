# TASK-259 · AI 争称霸、防称霸

状态：2026-12-03 派发，给做完 TASK-256 的线程。等 TASK-251 P4 合入 `main` 后再开工，避免和 P4 同时改 `desktop_ai/**`。负责人：Codex（AI 与模拟）。依据 [GDD §0.7](../GDD.md#07-胜利与终局)、[TASK-256](./archive/TASK-256-hegemony-victories.md)。

## 为什么

TASK-256 的黑林 2v2 十局里，各席库存峰值只有开局的 925–1,025，受护商路全是 0，实控地区最多 3/7，没有一局启动称霸倒计时。规则能用，但 AI 不会去争，也不会去拦。

## 目标

1. **争**：AI 在国力领先、或战局僵持超过一个时代时，按性格选一条称霸路线去争：
   - 经济路线：经营跨区商路并派兵守护，压低开支、囤积库存；
   - 外交路线：拉藩属、拿地区，用现有条款（割地、称臣）把实控面积推过阈值。
2. **拦**：任何敌席的称霸倒计时一启动，AI 就把它当成最高优先级：
   - 经济路线：袭扰对方商路；
   - 外交路线：夺回地区，或者策反对方藩属。
3. **主动开战（2026-12-03 并入，来自 TASK-251 P5）**：AI 帝国在国力占优、或与邻国有地区争端时，按性格主动去夺对方的地区，打不下去就走现有条款收场。没有这个，`slice_match` 去掉脚本袭击后十局零议和。
4. **不作弊**：只读 `PlayerView` 里的 `HegemonyProgress` 和倒计时，只发标准 `SimCommand`。

## 写法

- 新建 `crates/empire-sim/src/desktop_ai/hegemony/**`，就是普通的函数加数据。
- 在 AI 决策入口加一行挂接，其余不动 P1–P4 的模块；需要经营或军事配合时，通过它们已有的目标或优先级输入表达。
- 性格参数放 `packages/data/src/packs/desktop/**`，代码里不出现文明 id。
- 每席每 tick 的 AI 耗时 p99 < 0.5 ms；按节拍决策，不扫全图。
- 单测只测核心不变量：倒计时启动后的下一个决策拍，AI 的优先级切换到拦截。长局写成 `#[ignore]` 测试，不新建报表工具。

## 验收

- 黑林隘道四席标准 AI 2v2，种子 1000–1009，每局 45 分钟：
  - 至少 4 局启动过称霸倒计时；
  - 至少 1 局以称霸收场；
  - 每次倒计时启动后 2 分钟内，对手都有拦截动作（袭扰商路或夺地），以录像里的指令为证。
- `slice_match` 不加脚本袭击跑 10 局（种子 1000–1009，45 分钟）：至少 6 局出现由 AI 自主开战、以割地或纳贡收场的有限战争，割地和纳贡各至少一次。
- 抽 2 局各重放两次，哈希一致。
- 所改 crate 的 test 和严格 clippy 通过；`tools/sim-parity` 旧规则 31/31 不回退。
- 交一张表（格式同 TASK-256 的 `outcomes.md`），每局增加两列：首次倒计时的 tick 和拦截方。

## 文件边界

- Allowed：
  - `crates/empire-sim/src/desktop_ai/hegemony/**`（新建）；
  - AI 决策入口的一行挂接；
  - `crates/empire-sim/tests/**`；
  - `packages/data/src/packs/desktop/**`（只限性格参数）；
  - `tmp/task-259/**`。
- Forbidden：
  - 称霸规则本身（`rules/territory/**`、`rules/victory.rs`），阈值不改；
  - `crates/empire-render/**`、`crates/empire-hud/**`、`crates/empire-client/**`；
  - `packages/sim`、`docs/`。
