# TASK-225 · 桌面版联机：帧同步客户端

状态：待派发，可立即开工。负责人：Codex。依据：[ARCHITECTURE §2.3、§3.2](../../ARCHITECTURE.md)。

## 目标

用 Rust 实现帧同步客户端，接现有的中继服务器 `tools/mp-server`（Node，协议见 `packages/contracts/src/multiplayer.ts`），协议本身不改。

1. 新建 `crates/empire-net`：WebSocket 客户端、房间加入与准备、`turn_commands` 上行、`turn_bundle` 下行、3 tick 指令缓冲、每回合 stateHash 上报与分叉检测、断线重连和超时处理。
2. 与模拟核解耦：只依赖 `empire-contracts`，通过一个类似 `TurnSink` 的 trait 把整理好的回合交给宿主（TASK-223）。
3. 测试：
   - 启动本地 `pnpm mp:server`，用 2–8 个无头 Rust 客户端，加上一个"回声哈希"的假模拟器，连续跑 10 分钟，没有分叉、没有卡死；
   - 模拟丢包和延迟（200 ms，抖动 100 ms）；
   - 一个客户端掉线后，其余客户端照常推进，按现有规则由 AI 接管。
4. 互通：Rust 客户端和浏览器版客户端进同一个房间，能互相看到对方的指令。

## 文件边界

- Allowed：`crates/empire-net/**`、本工单。
- Forbidden：`tools/mp-server/**`（有问题提给主代理）、`packages/**`、`crates/empire-client/**`。

## 验收

- 上面的测试全部通过；`cargo clippy --workspace -- -D warnings` 通过。
- 按工单格式提交并推送。

## 实测

- 8 个无头客户端连接现有中继，600.126 秒各收到 3,704 个回合，推进到 tick 11,112，回声哈希一致为 `06de0cf4`。零分叉、掉线、超时，最慢回合间隔 421 ms，负载下平均 18.52 TPS。
- 4 客户端每方向 200 ± 100 ms 变化延迟，分别注入一次丢回合与一次断开连接。两次均按现有协议触发 AI 接管，重连补回最多 47 tick 后取回席位。其余端持续推进，tick 480 四端哈希 `e8d3ae1f`。
- Chrome 的现有 `LockstepClient` 与 Rust 同房，两端各收到两个席位的指令，tick 90 的回声哈希一致为 `5c592583`。另测两端固定 3 tick 回合，并覆盖现有中继的自适应回合。
- 保留中继已使用的 `systemCommandCount`、`waitForOpening`、`match_opening_ready`、`match_finished` 兼容字段或消息。正式 Rust 引擎的混合对局在 TASK-235 做模拟一致性验收。
