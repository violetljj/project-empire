# TASK-267 · 效率专项：自主找瓶颈、自主优化

状态：2026-12-05 派发，按长程自主模式推进（用户离开期间不停）。负责人：Codex（模拟与工程），主代理事后按批审阅、合入。依据 AGENTS.md §2、§4.1.1、§6.6。

## 为什么

2026-12-05 的两处改动（dev 只留行号表、cargo 收尾清扫节流）说明，还有不少时间耗在没人量过的地方。本单不预设清单，由你先测量，再按收益排序，自己决定先做什么。

## 做法

1. **先测再改。** 先盘点三条线，量出基线，写进本文末尾的「效率台账」，每行包括：项目、现状数字、测量命令、预计收益、改动范围。
   - 开发循环：各 crate 的 `cargo test` 与 clippy、`pnpm verify:fast` / `verify`、长局门禁、`sim:arena`、desktop-probe 启动、`assets:build --only` 与 `assets:validate`、job-lock 排队。
   - 运行时：模拟每 tick 耗时（`tools/sim-profile`）、宿主线程、视图交换与 HUD 数据组装、客户端启动到第一帧、资产加载与显存。
   - 资产：GLB 与贴图体积、KTX2 覆盖率、单个模型的重烘耗时。
2. **按「收益 ÷ 改动量」排序**，从排第一的做起，不用等批准。每项单独提交，提交信息写明前后数字。
3. **改了没快就撤。** 主要指标提速不到 10%，或者代码明显变复杂，就撤回，并在台账里注明「试过，无效」。
4. 每完成约三项，在台账里追加一段进度：前后对照表、提交号、下一批候选。写完直接接着做，不等回复。

## 长程自主模式（2026-12-05 起）

用户和主代理暂时都不在。**中途不停，不提问，不等确认。**
- 全部在 `codex/task-267` 分支上做，每项一个提交，每完成三项就 rebase 一次 `origin/main`。不推 main，不合并别人的分支。
- 遇到需要批准的事（见「边界」），把提案写进台账的「待批」一节，附测量数据和改法，然后接着做下一项。
- 某一项卡住超过约 1 小时，就记下卡在哪、试过什么，标「搁置」，换下一项。
- 已经出错时不要停下来等人：测试或哈希不一致，就回到最后一个绿色提交，查清原因再继续。
- 只有两种情况才收工：下面的硬指标全部达成，并且台账里再找不出 ≥10% 的候选；或者所有剩余项都处于「待批」或「搁置」状态。收工时在台账末尾写总结。

## 硬指标（相对本单开工时你自己测的基线，同一台机器、同一条命令、取三次中位数）

| 指标 | 目标 |
|---|---|
| 空的 `cargo check -p empire-contracts` 总耗时（含 cargo.cmd 与 job-lock） | ≤ 1.2 秒（现约 2.3 秒） |
| `cargo test -p empire-sim` 热跑总耗时 | 减半 |
| `cargo test -p empire-host` 热跑总耗时 | 减半 |
| `pnpm verify:fast` | ≤ 2 秒 |
| `pnpm verify` | 减少 40% |
| 长局门禁整轮（`tools/long-match-gates.ps1` 或现用入口） | 减半 |
| 模拟每 tick 均值（黑林 3v3 冻结规则长局与 slice_match，sim-profile） | 再降 40%，哈希不变 |
| desktop-probe 从 `launch` 到 `stable` 通过 | 减半 |
| 客户端冷启动到第一帧（日志时间戳） | 减少 40%，只改宿主、平台和加载编排 |
| `assets:build --only <单个模型> --skip-previews` | 减半 |
| `assets:validate` 全量 | 减半 |

暂时达不到的指标，在台账里写清卡在哪个环节（附剖析数据），并给出下一步该怎么拆；如果瓶颈在禁区里，就写成给主代理的提案。

## 硬约束

- 模拟行为不变：`tools/sim-parity` 固定指令带逐 tick 哈希一致，`pnpm sim:arena --matches 2 --ticks 600` 的重放哈希一致。AI 也一样，相同输入的结果必须一致。
- 本机资源：编译、测试一律经 job-lock，cargo 加 `--jobs 8`，长局不超过 8 线程，同一时间只开一个游戏窗口，放在后台。
- 长程运行的安全：E 盘剩余空间保持在 20 GB 以上；只删除自己产生的临时产物；不结束不是自己启动的进程；不改本机的全局配置（PATH、cargo.cmd、系统设置）。
- 不为提速削减测试覆盖；可以合并或加速测试，但断言的不变量不能少。
- 守 §6 红线：单文件不超过 450 行，不做过度抽象，临时产物放 `tmp/task-267/`，交付后清理。

## 边界

Allowed：`crates/empire-sim`、`empire-host`、`empire-net`、`empire-input`、`empire-client-core` 中的非渲染部分，`crates/empire-client/src/{host,input,platform}/**`，`tools/**`，`packages/sim`（只修 bug），`packages/assets-gen`、`tools/desktop-assets` 的管线速度，`scripts` 与 `package.json` 里的命令编排，以及本工单文件。

先提案、等主代理批准：`Cargo.toml` 的 profile、依赖、默认特性和 `.cargo/`（这些改动会触发 Bevy 全量重编，约 15 分钟，由主代理择时执行）；任何改变玩法、数值或画面的改动。

Forbidden：`crates/empire-render/**`、`crates/empire-hud/**`、`empire-client` 的 `src/render/**`、`src/look/**`、`src/hud/**`、`web/**`。在这些范围里测到的瓶颈只写进台账，附测量数据，交主代理处理。TASK-265 与 TASK-266 正在改的文件，等对应工单合入后再动。

## 验收（每批）

所改 crate 的 `cargo test -p` 与 `cargo clippy -p ... -- -D warnings` 通过；改了模拟就跑 sim-parity 与 sim:arena；`pnpm verify:fast` 通过；台账更新到最新。

## 效率台账

| 项目 | 基线 | 测量命令 | 预计收益 | 状态 |
|---|---|---|---|---|
| dev 只留行号表 | 改渲染文件后重编约 21 秒 | 改 empire-render 后执行 `cargo build -p empire-client` | 10–15 秒 | 已完成 `83483f9c`（主代理） |
| cargo 收尾清扫节流 | 空检查约 5.3 秒 | `cargo check -p empire-contracts` | 2.3 秒 | 已完成 `aefc20e2` |

### 待批

（暂无）
