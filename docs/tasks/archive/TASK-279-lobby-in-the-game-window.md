# TASK-279 遭遇战大厅搬进游戏窗口

状态：2026-12-09 合入。主代理做了页面与桥接（`8c04a71a`），模拟线程做了宿主侧（`c2d0cb43`）。实机验收：启动即见大厅页，点 2 对 2 后开战，同一窗口进入黑林四席对局；`skirmish-lobby.json` 与 WinForms 版同格式，重启后恢复上次设置；退出按钮正常退出。局域网页签只做了宿主侧烟测，未在实机弹窗验收。

## 目标

启动游戏后直接进入游戏窗口里的大厅页（`crates/empire-hud/src/webview/web/lobby.html`，已在 `c1515a1c` 落地，浏览器里可跑演示数据），不再先弹 WinForms 窗。选好开战，同一个窗口进入战场；结算页“返回大厅”回到这一页。局域网暂时仍用 WinForms：大厅页的“局域网”页签发 `{action:'lan'}`，宿主照旧拉起 `lobby.ps1` 的联机模式。

## 交接契约（主代理先落在 `empire-client-core`）

- `LobbyCatalog(serde_json::Value)`：宿主插入。内容就是 `lobby.rs::picker_data` 现在给 WinForms 的 JSON，再加 `saved`（上次的设置，格式同出参 `settings`）。页面收到 `{type:'lobby', ...}`。
- `LobbyChoice(serde_json::Value)`：HUD 收到页面消息后写入，宿主消费后移除。三种：
  - `{action:'skirmish', settings:{skeleton, seed, seats, competitive, civs:[id|null], difficulties:[...]}}`，与 WinForms 出参逐字段相同；
  - `{action:'lan'}`；
  - `{action:'cancel'}`。

## 主代理（Allowed）

`crates/empire-client-core/src/**`、`crates/empire-hud/src/webview/**`（页面、`bridge.rs` 解码、`native.rs` 在大厅页与战场页之间导航）。

## 模拟线程（Allowed）

`crates/empire-client/src/host/mod.rs`、`host/lobby.rs`、`host/lobby.ps1`、`crates/empire-host/src/skeleton_match.rs`（如需导出解析函数）。

1. `interactive()` 为真时不再阻塞在 `choose()`：窗口照常打开，不建 `HostRuntime`，插入 `LobbyCatalog`。
2. 消费 `LobbyChoice`：`skirmish` 走 WinForms 现有的同一条解析与保存路径（`%APPDATA%/ProjectEmpire/skirmish-lobby.json`），然后建 `HostRuntime` 开局；`lan` 拉起现有 `lobby.ps1` 的联机流程，结果同样建局；`cancel` 写 `AppExit`。
3. 没有 `HostRuntime` 时，渲染、输入、音频系统都安静地什么也不做，不 panic，不刷错误日志。
4. “返回大厅”可以保留现在的重启进程方案，新进程自然落在大厅页。

## Forbidden

两边都不碰对方的 Allowed 文件；不改 `skirmish-lobby.json` 的格式；不改直启环境变量（`DIRECT_LAUNCH` 列表照旧绕过大厅）。

## 验收

- `cargo clippy -p empire-client -- -D warnings` + `cargo test -p empire-client`；
- 启动即见大厅页，四张图、二人和四人、八文明加随机、四档难度都能选，开战后进入对应对局，`skirmish-lobby.json` 与 WinForms 版写出的一致；
- 局域网页签能拉起联机窗并建局；退出按钮正常退出；
- 直启变量（`EMPIRE_MAP_SKELETON` 等）和 `EMPIRE_OBSERVE=1` 仍跳过大厅。
