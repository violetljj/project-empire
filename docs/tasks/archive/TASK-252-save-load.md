# TASK-252 · 存档与读档

状态：**2026-12-03 验收归档**，合入 `c3190c39`（契约 `b60ae397` 单独提交）：四个 crate 121 项测试、严格 Clippy、4 项存读档专项与冻结规则 31/31 通过；812 人口存档约 349 KiB，模拟线程拷贝 3.14 ms，后台写盘 561 ms，读档 108 ms。存档界面仍由主代理在 HUD 里做。原派发：排在 [TASK-251](../TASK-251-vertical-slice-closeout.md) 之后，由同一线程在 `E:\rtx-art` 接着做（两单都改模拟核和宿主，不并行）。负责人：Codex（模拟与宿主）；存档界面由主代理在 HUD 里做。

## 目标

1. **随时存、随时读**：单人对局任意 tick 都能存档。读档后从同一刻继续，不靠重新推演整局。
2. **存档内容**：
   - 文件头：格式版本、模拟版本、内容包 id、地图名、种子、tick、保存时间、各席位文明与名字；
   - `MatchConfig`、完整世界状态、桌面 AI 各模块的内部状态；
   - 到存档时刻为止的指令日志和校验和（存档能直接导出成完整录像），以及存档时的 `stateHash`。
3. **格式**：二进制 serde 加压缩，库由 Codex 选。高人口后期存档 ≤ 20 MB。版本不兼容时给出明确的中文提示并拒绝读取，首版不做迁移。
4. **不卡顿**：
   - 模拟线程只做状态拷贝（≤ 20 ms），压缩和写盘放到后台线程；
   - 自动存档每 5 分钟一次，三个槽位轮换；
   - 读档 ≤ 3 秒。
5. **位置**：`%APPDATA%/ProjectEmpire/saves/`。平台层还没有数据目录函数的，在 `crates/empire-client/src/platform/` 里补一个最小实现，供 TASK-226 以后沿用。
6. **快捷键**：F5 快速存档，F8 快速读档（走 `src/input/**`）。

## 预审契约（照此实现即可）

- HUD 动作新增：
  - `save_game { slot: string, name?: string }`
  - `load_game { slot: string }`
  - `delete_save { slot: string }`
  - `list_saves {}`
- 桌面 HUD 新增可选字段 `saves: [{ slot, name, savedAt, tick, mapName, civs: string[], autosave: boolean }]`，只在 `list_saves` 之后下发一次。
- 存读档结果走现有的提示通道，文案用中文。
- 契约单独提交，附 JSON 样例。

## 核心不变量（必须有测试）

- **读回一致**：存档 → 读档，`stateHash` 与存档时相同。
- **续玩一致**：同一盘对局在 tick T 存档，一路不断地跑到 T+1200，与读档后跑到 T+1200（喂相同指令）的 `stateHash` 完全一致。在 `slice_match`（含三个 AI 模块）和 `city_life` 上各测一次。
- **录像一致**：存档导出的录像从头重放到 T，哈希与存档时相同。

做不到续玩一致，多半是某处缓存、随机数、AI 状态或迷雾记忆没进存档。补进存档，不要绕开测试。

## 写法红线

- 能从规则推出的缓存（寻路网格、空间索引、视图缓存）读档时重建，不写进存档。`Arc<ContentRegistry>` 读档时按内容包 id 重新挂接。
- 只给需要的类型加 serde 派生，不做通用反射或存档框架。改引擎公共文件时单独提交。
- 单测总耗时 < 2 秒。长局续玩测试写成 `#[ignore]`。

## 文件边界

- Allowed：
  - 模拟：`crates/empire-sim/src/**`（只限给状态类型加 serde、新增 `engine/save.rs`）；
  - 宿主与客户端：`crates/empire-host/**`、`crates/empire-client/src/platform/**`、`crates/empire-client/src/input/**`；
  - 契约：`packages/contracts`（只限本单字段）。
- Forbidden：`crates/empire-render/**`、`crates/empire-hud/**`、`packages/sim`、`docs/`；联机存档不在本单。

## 验收

- 三条核心不变量测试通过；sim、host、client 门禁按 AGENTS §4.1.1；`sim-parity` 不回退。
- 高人口 2v2 后期实测：存档大小、模拟线程停顿、后台写盘耗时、读档耗时，填进简报。
- 桌面客户端实机：F5 存档，继续玩一会儿后 F8 读档，画面回到存档时刻，没有残留单位或残留特效。
