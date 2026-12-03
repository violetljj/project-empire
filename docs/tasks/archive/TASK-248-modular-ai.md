# TASK-248 · 模块化 AI 与副官托管

状态：2026-12-04 随 [TASK-251](./TASK-251-vertical-slice-closeout.md) 验收归档。

状态：2026-12-03 并入 [TASK-251](./TASK-251-vertical-slice-closeout.md) 的 P1–P4 连续执行；托管指令契约已在 TASK-251 预审。负责人：Codex（AI 与宿主）。依据 [GDD §0.8–§0.9](../../GDD.md#09-ai-的结构)，通用规则见 [ARCHITECTURE §3.9](../../ARCHITECTURE.md#39-竖切片工单通用规则task-244-至-task-250)。

## 目标

在新底盘上写桌面版 AI，拆成三个能单独接管的模块。

1. **经营**：选址建造、调工位、照顾需求与住宅升级、推进时代进度、用好本文明机制（庄园布田、放牧迁营）。
2. **军事**：按威胁和目标编组、清理中立营地、占领与守卫地区、按交战预判选择接战或撤退。
3. **外交**：按国力、厌战度、地区得失与文明性格提出或接受条款（割地、纳贡、称臣、议和）。
4. **副官托管**：玩家可以把任一模块交给 AI，随时收回（宿主指令）。AI 帝国就是三个模块都托管的席位。
5. AI 只读 `PlayerView`、输出 `SimCommand`；按席位并行，结果按固定顺序归约。

旧 AI（`crates/empire-sim/src/ai/**` 现有文件）只供旧内容包使用，不再加功能；新 AI 放在新目录，不复用旧 AI 的决策代码。

## 文件边界

- Allowed：新目录 `crates/empire-sim/src/desktop_ai/**`、`crates/empire-host/**`、`packages/data/src/packs/desktop/**`（AI 性格参数）、`packages/contracts`（只限托管指令，单独提交）。
- Forbidden：`crates/empire-render/**`、`crates/empire-hud/**`、旧 `ai/**` 的行为改动、`packages/sim`。

## 验收

- 竖切片沙盘（玩家席位交给全托管、对两个 AI 帝国）无人值守 10 局：全部打完或到 45 分钟，零报错、零卡死；至少 6 局出现过一次以条款收场的有限战争。
- 托管切换：对局中把军事模块交给副官再收回，指令流正确，无残留命令。
- 重放两次哈希一致。
