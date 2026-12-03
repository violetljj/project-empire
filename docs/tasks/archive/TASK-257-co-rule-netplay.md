# TASK-257 · 多人共管一个帝国（局域网联机）

状态：**2026-12-03 验收归档**：契约 `be74f882`、实现 `1653ca89`；`pnpm verify` 串行 11/11，固定规则回放 31/31；接上 251 P4 托管后三项联机复验通过（两端同步军事托管，收回清掉 AI 在途指令；单人重连 3.21 秒追上；双向延迟下同回合冲突两端一致）。大厅界面、共管者标记与托管开关的 HUD 仍由主代理做。原派发：可立即开工，与 TASK-251、TASK-255、TASK-256 并行；托管部分等 TASK-251 P4 合入后接上。负责人：Codex（联机、宿主、平台）；大厅界面、共管者标记与托管开关的 HUD 由主代理做。依据 [GDD §0.8](../../GDD.md#08-多人共管一个帝国)。现有底座：`crates/empire-net`（TASK-225 帧同步客户端，接 `tools/mp-server` 中继）。

## 目标

1. **桌面版真正能联机开局**：宿主新增联机会话，用 `empire-net` 的 `LockstepClient` 驱动模拟，替代本地时钟推进。现有单机、场景与录像路径保持不变。
2. **一席多人共管**：
   - 房间里一个席位可以坐多名玩家，谁手快谁操作，不按职能锁权限。
   - 每条指令在回合包里记下发令的客户端，录像保留这个信息，宿主可以按客户端统计。模拟核不感知发令人。
   - 只要还有一名共管者在线，席位就算人类在控，不触发 AI 接管。全部掉线才按现有规则交 AI，任何一人重连都取回席位。
3. **托管对所有共管者一致**：任何共管者用 `set_delegation`（TASK-251 预审契约）交出或收回一个模块，各端看到的状态一致。P4 合入前先把指令透传通，P4 合入后补验收。
4. **开房与加入**：在现有原生选局器（`crates/empire-client/src/host/lobby.ps1`）里加"建房、加入、选席位"。正式的大厅界面由主代理在 HUD 里做，你留好宿主侧的数据接口（房间、席位、共管者名单、准备状态）。
5. **中继**：`tools/mp-server` 按下面的预审契约扩展，浏览器旧客户端不受影响（新字段可选，旧客户端忽略）。

## 预审契约（照此实现，单独提交，附 JSON 样例，不用等审）

- 房间配置加 `allowCoRule: boolean`，默认 `false`。
- `NetSeatState` 加 `coRulers: string[]`（客户端 ID 列表），旧的单人字段保留为第一位共管者。
- `turn_bundle` 里的每条指令加可选 `clientId`。`SimCommand` 本身不改。
- 宿主给 HUD 的可选字段 `coRule: { members: { clientId, name, online }[], you: clientId }`，只在联机局下发。
- `packages/contracts/src/multiplayer.ts` 的 Zod Schema 与 Rust 生成代码同步。

## 不做

- 公网穿透、账号与匹配。只做局域网和本机中继。
- 观战者与解说席。
- 浏览器版加入共管（浏览器版冻结，只保证不被新字段打坏）。

## 验收

- **无头共管**：本地起 `pnpm mp:server`，两个桌面无头客户端共管席位 0，对一个 AI 帝国，黑林隘道跑 20 分钟。两人交替发令，每回合 `stateHash` 一致；录像里每条指令都带 `clientId`。
- **掉线**：共管者之一断开，席位不交 AI，另一人照常操作；断开者 30 秒内重连后补帧追上，哈希一致。两人都断开才交 AI，任一人重连后取回。
- **延迟**：每方向 200 ± 100 ms，两人同一回合对同一单位发相反指令，各端结果一致（按回合包里的顺序生效）。
- **托管**（P4 合入后）：一人交出军事模块，另一人的 HUD 数据同步显示托管；收回后没有残留指令。
- **实机**：两台进程开两个桌面窗口，经原生选局器建房和加入，能共管打到第 10 分钟。截两端同一时刻的画面，存到 `tmp/task-257/`。
- `cargo test -p empire-net`、`cargo test -p empire-host`、`empire-client` 的 `clippy -D warnings` 与 `test` 通过；`tools/mp-server` 现有测试通过；浏览器版联机冒烟不回退。
- 门禁全绿后自行合入 `main` 并推送，契约、中继、宿主、客户端可以分开提交。

## 写法红线

- 联机会话写成宿主里的一个独立模块，和本地会话实现同一个接口，不在现有本地路径里到处加 `if online`。
- 单测只测协议与共管规则，总耗时 < 2 秒；20 分钟长测写成 `#[ignore]` 或脚本放在 `tmp/task-257/`。

## 文件边界

- Allowed：
  - `crates/empire-net/**`；
  - `crates/empire-host/src/` 下新建的联机会话文件，以及 `lib.rs`、`runtime.rs` 里挂接所需的最少改动；
  - `crates/empire-client/src/host/**`、`crates/empire-client/src/platform/**`；
  - `tools/mp-server/**`；
  - `packages/contracts/src/multiplayer.ts`、`crates/empire-contracts/src/generated/**`、`tools/contract-gen/**`（只限上面的预审契约，单独提交）。
- Forbidden：
  - `crates/empire-sim/**`（模拟核不为联机改动）；
  - `crates/empire-host/src/{hud.rs,hud/**,engine_runner.rs,engine_runner/**}`（TASK-251 P4 在改托管，联机侧需要的 HUD 字段等 P4 合入后再加，或交给主代理）；
  - `crates/empire-render/**`、`crates/empire-hud/**`、`crates/empire-input/**`、`docs/`。

## 在哪里做

在 `E:\rtx` 的 `main` 上直接做：只暂存自己的文件，编译走 `tools/job-lock`。改了 `empire-client` 才编 Bevy，日常先跑 `empire-net` 与 `empire-host` 的测试。
