# 系统架构 · Windows 桌面主线

[从源码运行](../README.md) · [分工与门禁](../AGENTS.md) · [开发手册](./DEV_TOOLKIT.md) · [桌面玩法](./GDD.md)

## 1. 三套目录，只有一条产品主线

| 目录 | 角色 | 边界 |
| --- | --- | --- |
| [crates/](../crates/) | 原生游戏：Rust 权威模拟、宿主、联机、Bevy 与 WebView2 | 新玩法和桌面表现落在这里；不是在浏览器外面套窗口 |
| [packages/](../packages/) | 共享的契约、内容及资产制作；另有可玩浏览器版 | `contracts`、`data`、`assets-gen` 仍在演进。旧 `sim` 冻结新功能，只修 bug，保留移植对照 |
| [empire-native/](../empire-native/) | 早期 wgpu 原型与回放测量工具 | 不作为新客户端；其 FPS、启动参数与当前客户端不通用 |

浏览器版的 Worker、Three.js、IndexedDB 和 F9 沙盒只适用于旧版。早期架构、迁移决议、移植分工及历史基准保留在文末，不能据此另建 Tauri 客户端或切换 WASM 主线。

## 2. 从改动找到入口

| 现象 | 首查 | 再查 |
| --- | --- | --- |
| 大厅选图或席位不符 | [地图骨架](../packages/data/src/packs/base/map-skeletons.ts) → [导出](../crates/empire-host/build.rs) | [大厅接线](../crates/empire-client/src/host/lobby.rs)、[新局装配](../crates/empire-host/src/skeleton_match.rs) |
| 点到了但命令没生效 | [原生输入](../crates/empire-input/src/) 或 [WebView2 消息](../crates/empire-hud/src/webview/bridge.rs) | [宿主选取与指令](../crates/empire-host/src/input/) → [模拟核](../crates/empire-sim/src/)；输入回显不等于模拟已接受 |
| 地图、人物或 HUD 与对局不符 | [发布视图](../crates/empire-host/src/runner.rs)、[HUD 组装](../crates/empire-host/src/hud/) | [场景与材质](../crates/empire-render/src/) 或 [HUD 脚本与样式](../crates/empire-hud/src/webview/web/) |
| AI 的选择不合理 | [桌面 AI](../crates/empire-sim/src/desktop_ai/) 与对应席位视野 | 先按种子复打、看拒单与胜因，再用演武台排查；不能读取未探索敌情 |
| 联机或存档分叉 | [联机宿主](../crates/empire-host/src/network/) / [录像](../crates/empire-host/src/replay.rs) | [Rust 对端](../crates/empire-net/src/) ↔ [中继](../tools/mp-server/src/)；先核版本、规则集与完整指令批次 |
| 静音或资产缺失 | [音频事件和混音](../crates/empire-audio/src/) / [桌面转码](../tools/desktop-assets/src/) | 区分作者源件、运行时副本和[发行清单](../tools/desktop-package/package.py) |

**战场表现的改动入口**：[actors.rs](../crates/empire-render/src/actors.rs) 只安排帧内同步、查询与命令顺序；同名子目录的 `library` 管动画加载，`models` 选模型，`spawn` 和 `scenery` 分别建实体与布景，`update` 处理在场状态和离场。不要把同步拆成多个会改变命令生效时机的系统。

[hud.js](../crates/empire-hud/src/webview/web/hud.js) 持有唯一战场快照并路由消息和焦点。同目录 `field-subjects.js` 查名称、图标和显示成本，`field-status.js` 画顶栏与空闲栏，`field-selection.js` 画档案与队列，`field-commands.js` 管命令提示和晋升。跨面板行为从入口协调，不复制权威状态。

## 3. 原生数据流与依赖

### 3.1 权威状态只在模拟核

```text
内容包 / 地图骨架 ─→ 对局配置 ─→ empire-sim（固定 20 TPS，独占 World）
                                     ↑ 标准指令批次        ↓ 视图 / 事件 / 哈希
本机输入 / HUD / 联机 / 录像 ─────→ empire-host（选取、会话、视野与发布）
                                     ↓ 不可变的相邻视图
                             empire-client-core（Bevy 共享资源）
                                     ↓
                   渲染、输入反馈、WebView2 HUD、声音
```

上图是**数据流**，不是 crate 引用方向。[main.rs](../crates/empire-client/src/main.rs) 装配平台、Host、Render、Audio、Input、HUD 六个插件。`empire-host` 不依赖 Bevy；窗口、后台探针、资源热载与系统接线不能进入权威模拟。HUD 不是另一套规则引擎。

**联机也只有一套模拟。** [原生大厅](../crates/empire-client/src/host/lobby/lan.rs)按连接方式选择地址，托管[内置中继](../tools/mp-server/src/embedded.ts)的子进程只随本机开房者存活。UDP 发现不传邀请路径、重连凭据或指令；临时公网房只转发回环端口。固定中继独立运行。三者共用同一个房间、指令、回放协议，见[联机与中继](./DEV_TOOLKIT.md#联机与中继)。

[房间管理](../tools/mp-server/src/room-manager.ts)按地图对称单元初始化桌面分队，四席默认前二对后二；改席位与房规时重置其他玩家准备状态。开战后 [LanSimulation](../crates/empire-host/src/network/simulation.rs) 使用中继确认的开局名单；断线重连保留开局作者身份，重建初始局并按序补回合。同席还有人在线时该席不停，末人断线才进入等候和 AI 接管流程。延迟、补帧进度和同席操作摘要是展示数据，不参加权威哈希。发现哈希分歧会提示，不承诺自动修正。

**公网房不是全员互连。** 访客的[本地桥](../tools/mp-server/src/p2p/guest.ts)通过一次性回环 WS 连接原生客户端，另一端经 [WebRTC DataChannel](../tools/mp-server/src/p2p/peer.ts) 直接接入房主的房间管理器。每名访客独立选路，直连与转发玩家可以同场。信令通过临时 WSS 交换，使用邀请密钥保护 SDP 和 ICE 候选；直连握手成功即关闭该信令连接。临时隧道保留用于其他人进房和掉线时回退。只有普通访客权限，不开放任意端口转发。重连复用原 WSS 和席位凭据，补帧成功才切换状态。

**自适应锁步**：[中继](../tools/mp-server/src/room-lockstep.ts)仍只发两个引导回合。桌面自适应局到第 4 个已确认回合才把提交窗口扩大到 4，按最大 RTT、速度和抖动余量取 1–10 tick；[客户端](../crates/empire-net/src/turns.rs)按截止时间发令，停顿后有限追赶。预留的是提交机会，不是预演未来帧。每个正常回合仍等所有有效真人提交，重放记录实际回合长度和指令顺序；固定同步与旧浏览器保持原策略。

#### 桌面联机与存档的版本边界

- 桌面联机检查锁步协议、[宿主规则](../crates/empire-host/src/saves/identity.rs)（当前 `desktop-26.r8`）和[内容标记](../crates/empire-host/src/network.rs)（注册表、地图目录与桌面内容）。创建、加入和重连使用同一个 `simulationBuild`；不同代不能同房。发现和「复制版本」只公布版本三元组，不公布邀请码、地址或重连凭据。版本标记用于排障，不是身份凭证。
- [中继](../tools/mp-server/src/desktop-session.ts)通过端到端 `welcome.serverVersion` 的 `+field8` 后缀宣告能力，不改变 `LOCKSTEP_PROTOCOL_VERSION` 或指令带格式。当前客户端对 `+field1` 至 `+field8` 可用私密信号与收回共管；当前 r8 只在 `+field8` 开放单方认输。中继分别接受 r2 至 r8 房内本席原主控的认输；较早客户端不认识新后缀时禁用扩展功能，需配套更新。无能力时不把私密句子降级到全局聊天。
- [单机存档](../crates/empire-host/src/saves/)在引擎兼容、玩法内容校验通过时允许 r1 至 r7 迁移到 r8（旧档缺少的街坊记录从空白开始，不倒推战损），原件不因读取而改写。更早未标记档走既有结构和内容检查，不推断等价性。迁移后按现规则推进，原始指令的旧版本标记不改写。若桌面旧局的指令版本和当前不同，新快照另记当前版本；从恢复点开始只回看后来新录的续局片段，不尝试重演旧指令。[最近一战](../crates/empire-host/src/replay/review.rs)只回看同规则代且内容匹配的完整记录，旧录像提示使用录制时的游戏包。公共 `desktop-26` 与固定指令回归输入没有随宿主修订号改变。

### 3.2 工作区清单

根 [Cargo 工作区](../Cargo.toml) 包含 `crates/*` 和 [offset-allocator 的本地补丁](../third_party/offset-allocator/README.md)。后者只替换 Bevy 网格分配器的空闲节点存储：按峰值生长，保持原分配顺序、容量和偏移，不参与权威模拟。升级 Bevy 时复核覆盖版本；独立检查用 `-p offset-allocator`。下表只列产品 crate，从各 crate 的 Cargo.toml 读取直接本地依赖，分工例外见[开工与分工](../AGENTS.md#1-开工与分工)。刷新：`pnpm squad:status --sync-docs`。

[原生竞技场](../tools/sim-arena-rs/Cargo.toml)和[地图预览](../tools/map-preview/Cargo.toml)各有独立工作区，根目录的 `--workspace` 不覆盖它们。修改工具 Rust 源码时按[所属 manifest 验证](./DEV_TOOLKIT.md#g-rust-工具链)。 `pnpm verify` 和 `verify:full` 已按两份 manifest 分别补上 Clippy 与测试，不是根工作区自动覆盖。

<!-- auto:crates -->
| 模块（清单） | 默认分工 | 直接依赖的本仓 crate |
| --- | --- | --- |
| [empire-audio](../crates/empire-audio/Cargo.toml) | codex | empire-client-core、empire-contracts、empire-host |
| [empire-client](../crates/empire-client/Cargo.toml) | antigravity | empire-audio、empire-client-core、empire-host、empire-hud、empire-input、empire-render |
| [empire-client-core](../crates/empire-client-core/Cargo.toml) | antigravity | empire-contracts、empire-host |
| [empire-contracts](../crates/empire-contracts/Cargo.toml) | antigravity | — |
| [empire-host](../crates/empire-host/Cargo.toml) | codex | empire-contracts、empire-net、empire-sim |
| [empire-hud](../crates/empire-hud/Cargo.toml) | antigravity | empire-client-core、empire-contracts、empire-host、empire-input |
| [empire-input](../crates/empire-input/Cargo.toml) | codex | empire-client-core、empire-contracts、empire-host |
| [empire-net](../crates/empire-net/Cargo.toml) | codex | empire-contracts |
| [empire-render](../crates/empire-render/Cargo.toml) | antigravity | empire-client-core、empire-contracts、empire-host |
| [empire-sim](../crates/empire-sim/Cargo.toml) | codex | empire-contracts |
<!-- /auto:crates -->

### 3.3 契约、内容与地图不是一条生成链

**跨端协议**（指令、快照、事件等）：

1. 在 [TS 契约](../packages/contracts/src/) 同步修改类型和 Zod 校验，先明确字段缺省、取值范围与兼容性。
2. 跑 `pnpm contracts:gen`。核对 [JSON Schema](../tools/contract-gen/contracts.schema.json) 和 [Rust 绑定](../crates/empire-contracts/src/generated/) 的差异。若生成结果不对，修源定义或生成器再生成，不手改输出。
3. 更新 [Rust 手写适配](../crates/empire-contracts/src/)和收发两端。`pnpm contracts:gen --check` 只读检查生成物是否同步，不证明两端行为一致。改序列化形状、默认值等时补[往返验证](../tools/contract-gen/README.md)，检查实际读写结果。

**内容与地图**走各自的构建链，不由 `contracts:gen` 发布：

- **内容**：`@empire/data` 的 ContentPack 是源；[桌面内容](../packages/data/src/packs/desktop/content.json) 提供文明机制、经济与规则参数。[客户端宿主](../crates/empire-client/src/host/mod.rs) 嵌入 `registry.generated.json`。这份基础注册表不能独自说明桌面有哪些规则；例如[机制配置](../crates/empire-sim/src/mechanics/config.rs)另行嵌入桌面 JSON。修改数据时核对实际加载链和规则集，不直接在 Rust 分支判断文明 ID。
- **地图**：宿主构建脚本调用 [skeletons.mjs](../tools/map-preview/skeletons.mjs)，从骨架生成构建产物。大厅选择地图、席位和种子，再创建会话。生成器输出权威地形；画面上的河岸、桥面和迷雾必须与选择和通行规则一致。
- **资产**：原生运行时由 [desktop-assets](../tools/desktop-assets/) 处理共享旧模和桌面 v2 作者源件，角色动作使用 VAT。修改素材通常不需要重编客户端；改编译时嵌入的内容需重编。详情见[资产管线](./ASSET_PIPELINE.md)。

### 3.4 入口与运行模式

常规启动经 [launch.mjs](../crates/empire-client/src/host/launch.mjs) 打开原生大厅；显式 `--scenario` 或 `--port` 切换旧浏览器工具。调原生场景用 `EMPIRE_SCENARIO`，名称见[场景派发](../crates/empire-host/src/scenarios.rs)。指定 `EMPIRE_CONTENT_REGISTRY` 与 `EMPIRE_MATCH_CONFIG` 可加载文件会话；`EMPIRE_FAKE_UNITS` 是压力测试，不是常规开局。

### 3.5 规则与 AI 的验收分开

大厅、常规直启和局域网使用 `desktop_v1`。先确定比较对象，再选[回归方法](./DEV_TOOLKIT.md#桌面回归别把摆拍当实战)：

| 问题 | 固定什么 | 比较什么 |
| --- | --- | --- |
| 旧规则是否仍与 TS 基准一致 | [冻结内容、地图和指令带](../tools/sim-parity/README.md#冻结规则回归门禁) | 日常回归对初始、每 100 tick 和末态哈希及结算；移植验收另比地图字段，用 `--every-tick` 对每个边界 |
| 桌面新规则能否重放 | 同一版本、内容、地图、种子、席位和实际指令 | 录像校验点与末态哈希；再对照预期行为，不能只看哈希 |
| 桌面 AI 是否稳定、是否更强 | 复现时同版本同开局重跑 AI；评估强弱时固定赛程并换边 | 前者比较决策与结果；后者分列升代、出击、胜法、胜率、难度、超时和拒单。不与 TS AI 对齐 |

AI 只读本席 `PlayerView`，输出标准 `SimCommand`。固定指令重放绕过自主决策，不能单独证明 AI 的确定性。位置、速度与距离为毫瓦片定点数，平方距离用宽整数；宿主墙钟只负责调度。详见[确定性与公平](../AGENTS.md#21-确定性与公平)。

### 3.6 预算与可观察性

20 TPS 对应 50 ms/tick；4×、8× 的理论工作预算分别为 12.5、6.25 ms/tick。记录均值和尾部延迟之外，还要报告实际墙钟倍率与运行环境。帧率、冻结画面、模拟步耗时是三种测量。参见[里程碑证据](./MILESTONES.md)和[实测工具](./DEV_TOOLKIT.md)。

### 3.7 桌面 `SimRunner` 约定

* `SimRunner: Send + 'static` 由模拟线程独占。`tick(&[SimCommand])` 处理当前开放 tick 的完整指令批次，顺序与接收顺序一致。
* `write_view(&self, &mut WorldView)` 写入可复用的渲染缓冲。视图按实体 ID 升序排列，x/y 为战场平面，z 为高程，距离单位为毫瓦片。宿主负责填入发布边界的 `tick` 和录像哈希。
* `WorldView.player_view` 随同一发布边界提供本席迷雾过滤后的实体和地形，供选取、指令和 HUD 使用。假模拟器发布实体坐标视图，`player_view` 为空。
* 原生会话在相邻视图间共享 `native_map` 和 `local_civilization`。渲染实体来自同一发布边界，模型键由 `model_ids[model_index]` 取得。模拟的 x、y 对应 Bevy 的 X、Z，高程 z 对应 Bevy 的 Y。
* `take_events(&mut Vec<SimEvent>)` 按事件产生次序交出本 tick 事件。`state_hash()` 给出最近一次引擎录像校验点的哈希，首 tick 前给出开局哈希。录像校验点标记处理该批命令时的 tick 编号。
* `take_replay_commands(external)` 默认交回外部命令，普通 AI 席位可以把当 tick 录入录像的 AI 指令一并交回。托管席位按录像中的交接指令重生成决策。
* `HostRuntime::sample_view()` 提供前后两个不可变视图以及宿主时钟给出的插值系数。实体配对使用 ID，出生和死亡按 tick 边界交接。读档处用 `sample_with_generation()` 一次取视图与世代；同 tick 再读也清理旧选择、待播音效和交互。换图等待渲染回执；同图不额外切帘。
* 固定 20 TPS，支持 0.5×、1×、2×、4×、8×、暂停与单步。一次最多补四个 tick，超额积压重置墙钟，逻辑 tick 连续推进。假模拟默认 2,000 单位，`EMPIRE_FAKE_UNITS` 可设 10–10,000。
* 录像每 100 tick 记一个校验和，`finalTick` 是右开边界。`FileSaves` 读写录像 JSON 与不透明存档，存档兼容以现行宿主和对应模拟版本为准。

### 3.8 桌面战场地图资源 `BattlefieldMap`

常规开局来自大厅选择或显式启动配置，不固定为某张 96×96 的测试地图。宿主侧的 [BattlefieldMap](../crates/empire-host/src/battlefield.rs) 由 [client-core](../crates/empire-client-core/src/battlefield.rs) 包装为 Bevy 资源。

**从大厅开战**：[客户端](../crates/empire-client/src/host/lobby/opening.rs)先发布地图和会话，保留大厅画幅。[渲染端](../crates/empire-render/src/opening.rs)检查本席开局实体、建筑网格、地表绘制管线与连续两次呈现后，才切换到战场 HUD。单人局从 tick 0 暂停创建，收到首份状态已绘制的 `field_ready` 后按原设置放行；联机仅等待本机画面，不改房间时钟。渲染或 HUD 异常时分别有 45 秒、5 秒的超时退路并记录警告。直启场景、无窗口测试和进程级 `EMPIRE_READY` 不使用这套交接。

`empire_client_core::BattlefieldMap` 在真实会话开局发布一次。`document` 与每帧的 `WorldView.native_map` 共享同一份 `MapDocument`。`width`、`height` 是瓦片数，`terrain` 和 `elevation` 都按 `y × width + x` 索引。高程为整数层，每层 750 毫瓦片。模拟的 `x, y, z` 换算到 Bevy 世界坐标为 `(x, z, y) ÷ 1000`。

| 字段 | 内容 |
| --- | --- |
| `document` | 地形类型、高度场、出生槽和桥面定位。浅水、深水仍取原始地表格。 |
| `water_areas` | 按四邻相连归组的水面格索引，记录北、东、南、西外边界接触。河道由同一水面格表达，桥梁过水位置取 `document.bridges`。没有独立的水流方向或中心线。 |
| `cliffs`、`rock_cells` | 高差大于一层的相邻格按低、高顺序成对列出。岩面的格索引由 `rock` 地表给出。 |
| `seats`、`initial_entities` | 开局席的文明、建筑风格和颜色，以及引擎开局实际生成的实体 ID、定义 ID、资源键、归属、位置、朝向和占地。 |
| `forest_entities`、`resource_points` | 按内容的 `tree` 标签和采集结点归类，索引指向 `initial_entities`。资源点同时给出资源类型和开局储量。 |

渲染静态地表可直接使用此资源。运行后的位置、存亡、可见性和归属由本席过滤后的 `WorldView` 驱动。

### 3.9 长局执行

- 多种子长局一次全部排入池，线程数取局数、半数可用核心（至少 1）与 8 的最小值；重放作为独立任务进同一个池。
- 结论一出就停：只判某个窗口的局跑到窗口结束为止，要整局结论的才跑满。
- 确定性抽两局，各重放一次。
- 直接执行 `./tools/long-match-gates.ps1 -Suites Raid,P1`：脚本按 `compile` → `sim` 两段排队。先以 `--jobs 8` 编译并复制当次二进制，释放共享 target 后再开长局。并行报告用不同的 `-OutputDirectory`。分步可用编译票 `-PrepareDirectory <目录>`，再用 8 线程模拟票 `-RunPrepared <同目录>`；隔离计时才用外层独占包住整轮。
- 汇报写明每组门禁的编译与运行墙钟。整轮门禁超过 20 分钟的，主代理验收时先退回提速。

---

<details>
<summary>历史原文 · 浏览器 M15、早期迁移方案与 12 月 1 日基准（含已替代的路径、计划与门禁）</summary>

### 1. 核心架构原则与模块 DAG

```text
@empire/contracts   (零内部依赖：纯 TypeScript 类型 + Zod Schema + 预算合同)
        ▲
@empire/math        (定点数 / Xoshiro128** PRNG / LUT 三角表 / 动态空间网格 / FNV-1a 哈希)
        ▲
@empire/data        (可拓展 ContentPack / ContentRegistry / 声明式 Modifier & EffectHook)
        ▲
@empire/sim         (100% 无头确定性模拟核：20 TPS / 寻路 / ORCA / 生态 RMS / 四层 AI / 帧同步校验)
        ▲
@empire/client      (Vite + Three.js WebGL2 渲染 / Web Worker 宿主 / 帧同步客户端 / HUD / 音频引擎)
```

1. **Simulation / Presentation 物理隔离**：
   * `packages/sim` 运行在独立 Web Worker（或 `sim:arena` 多核 Node 无头进程）中，以固定 `20 TPS`（`50 ms/tick`）推进。
   * 主线程 `packages/client` 只发送可序列化的 `SimCommand`，接收 `RenderSnapshot` 与离散 `SimEvent`，在帧间以平滑插值驱动 60–240 FPS 画面。
2. **全确定性定点数内核**：
   * 权威坐标与距离统一采用 **32 位整型毫瓦片（`MILLI_TILE = 1000` = 1 逻辑瓦片）**，严禁 `Math.random()` / `Date.now()` / 非确定性遍历。
   * 随机数唯一来源 `@empire/math` `SeededRng`，三角计算使用整型查表，定期输出 FNV-1a `stateHash` 供录像回放、单测与帧同步联机比对。

---

### 2. 七大核心子系统与原生拓展机制

### 2.1 内容包注册表（`ContentRegistry`）与声明式引擎
* 所有实体（121）、科技（91）、文明（8）、地图模板（16）、政策/国策/敕令/战技均声明于 `ContentPack`（`packages/data/src/packs/base`），支持多包依赖拓扑合并。
* 禁止在 `packages/sim` 中写硬编码文明或兵种特判；文明机制通过 `StatModifier`、`EffectHook`、`buildingAura` 与 `ArmorClasses` 标签系统统一求值，科技/时代变更时增量重算玩家 `ResolvedEntityStats`（$O(1)$ 查询）。

### 2.2 确定性模拟、寻路与生态 RMS（`packages/sim`）
* **导航与物理接触**：HPA* 分层寻路 + 共享流场 + ORCA 避障 + `resolveContacts` 扫掠接触求解 + 停靠泊位分配（`work-approach.ts` / `building-approach.ts`，含 `buildingStrikeReach` 近战贴墙攻城约束与城门通道调度）。
* **立体战场与四季**：高地射程/伤害修正、浅滩渡河惩罚、密林伏击隐蔽、石墙城垛登兵、炮塔升级与野战拒马、四季轮转与霜冬窄河冰封。
* **生态公平 RMS**：16 张差异化与文化地貌地图共享 `habitat.ts` 生态栖息约束，保证资源自然归位且各方公平可达。
* **不作弊四层 AI**：严格读取经战争迷雾过滤的 `PlayerView`，具备文明个性档案、联合兵种微操、海战/野兽应对、盟友信标协同与决胜倒计时孤注一掷反扑。

### 2.3 指令流、录像回放与帧同步联机
* 指令层统一抽象 `ICommandTransport`：
  * `LocalTransport`：单机零延迟投递；
  * `ReplayTransport`：确定性录像播放器，配合 `tools/replay-doctor` 可二分定位首个哈希分叉 Tick；
  * **Lockstep 多人联机（M14 已实装）**：零外部依赖 Node 22 原生 WebSocket 帧同步房间服（`tools/mp-server`，`pnpm mp:server`），支持 2–8 席位、3-tick 帧步缓冲、防冒充校验、每回合 `stateHash` 同步验证与断线 AI 无缝接管。
* **多核无头批跑**：`SimEngine.step()` 与 `SimEngine.forSettlement(...).runUntilVictory()` 共用同一 `TickPipeline`，支撑 `sim:arena` 与 `balance:lab` 高速并行验证。

### 2.4 次世代 Three.js WebGL2 渲染管线（`packages/client/src/render/`）
* **相机与视锥裁剪**：`OrthographicCamera`（45° 等距，支持中键 360° 自由旋转与缩放）+ 地形行区间视锥裁剪 + 模型实例化合批与 Vite 代码分包。
* **光影与材质融合**：
  * `BattleLighting`：影棚云带 HDR PMREM 天空 IBL + `PCFSoftShadowMap`（默认 `3072px`，高/极高最高 `4096px`）+ 动态紧贴 `normalBias` + 地形受影面冷天光反色；
  * `PostFx` / `SsaoGradePass`：WebGL2 深度图半分辨率接触 AO（SSAO）+ 选择性泛光（Selective Bloom）+ ACES 电影色调映射；
  * `SceneryFog` + `AssetManager`：世界空间微风化与粗糙度反差着色、织布微法线 `MAT_TEAM_COLOR` 动态换色、建筑与资源自然融地贴合（`scenery-grounding.ts`、`foundation-sediment.ts`、`meadow-grass.ts`）。
* **动态体积战争迷雾（FOW）**：
  * `terrain-fog.ts` 维护 `RGBAFormat` 四通道 GPU 纹理（安全内区 / 已探索剔除 / 实时视野 / 切比雪夫内缩羽化距离）+ $O(\text{perimeter})$ `stepFog` 约 `140ms` 丝滑逐帧揭雾；
  * `FOG_GLSL` 实现三层域扭曲实时缓流体积云雾（`uFogTime`）、8 方向高斯云卷羽化与柔光雾带、未探索区极淡古舆图经纬纹、已探索记忆区保留 `42%` 低饱和清晰地貌与建筑幽灵快照。

### 2.5 音频与三语语音管线（`packages/client/src/audio/`）
* **流式原声（`streamed-ost.ts`）**：按清单自动发现全部 27 首 Lyria 3.5 `-16 LUFS` 交响曲，支持 8 文明三部曲轮播、时代偏好与交战滞回防抖。
* **空间声场与拟音**：四层动态环境声床（`AmbienceBed`）+ 8.45× 3D 空间声像物理拟音 + 顶栏四滑块实时调音台与 F10 四标签持久化偏好（`game-preferences.ts`）。
* **三语男女分轨语音（`voice-bank.ts`）**：支持中/英/日在线即时切换（共 330 条），村民按实体 ID 奇偶确定性绑定男女模型与对应声轨。

### 2.6 存储与桌面跨端抽象（`IStorageAdapter`）
* 录像、自动/手动存档（IndexedDB）、偏好设置、大厅配置均通过统一持久化接口管理，预留无缝接入 `apps/desktop`（Tauri）原生文件系统打包 Windows 客户端。

---

### 3. 技术路线：全力迁往桌面原生（2026-12 决议）

第 1、2 节描述的是现行浏览器架构，迁移完成前它仍是可玩版本；本节是迁移的目标与执行方式。决议是全力投入，不再做方案对比，Rust 加 Bevy 就是最终技术栈。

### 3.1 为什么迁

* **目标平台定为 Windows 桌面**（以后上 Steam）。表现力、战场规模和系统复杂度的上限都在桌面：完整的 DX12/Vulkan、真正的多线程、没有垃圾回收、没有 4 GB 内存上限，资产可以从硬盘流式加载。
* **战场规模的天花板是模拟核**：34k 行 TypeScript（163 个文件）在单线程上跑寻路、ORCA 和战斗。迁到 Rust 后单核快 2–4 倍，还能确定性地并行。
* **现在卡顿的成因必须在新架构里消除，不能照搬**。黑林隘道对照中，相同的冻结场景 Three.js 跑 238 FPS、原生 wgpu 跑 240 FPS，完整游戏却只有 70 FPS（P99 帧间隔 25 ms）。差距来自每帧序列化快照、DOM HUD 每帧更新、后处理和场景细节。

### 3.2 目标架构

```text
crates/empire-contracts  serde 类型：SimCommand、渲染视图、SimEvent、HUD 状态；用 ts-rs 生成 HUD 需要的 TS 类型
        ▲
crates/empire-sim        Rust 确定性模拟核：i32 毫瓦片定点数，Xoshiro128**、查表三角函数、FNV-1a stateHash 与 TS 版逐位一致
        ▲                内容仍以 @empire/data 的 ContentPack 为唯一真相源，编译成 JSON 供 Rust 加载
crates/empire-client     Bevy 渲染、输入与音频：模拟核在同进程独立线程以 20 TPS 推进，渲染侧直接读双缓冲世界状态
        +                HUD：透明 WebView2 叠在窗口上，复用现有 DOM 界面；只按约 10 Hz 推送差量 HUD 状态，指令以 JSON 回传
```

* **为什么是 Bevy**：纯代码、文本化，适合以 AI 为主力的开发方式；与模拟核同语言、同 ECS 思路；0.16 起支持 GPU 驱动渲染（含蒙皮网格），0.17 起有实时光追照明 Solari 和 DLSS，2026-10 已发布 0.20。框架年轻、版本间有破坏性改动，所以锁定一个小版本，升级单独开工单。
* **Bevy + 自研 RTS 渲染插件**：PBR、阴影、环境光、后处理、资产加载用 Bevy 现成的；RTS 特有的部分写成自定义渲染插件，接进 Bevy 的渲染调度。自研部分包括地形材质、植被、战争迷雾、阴影缓存，以及大规模单位动画（顶点动画贴图或 GPU 批量蒙皮）。`empire-native` 已有的 WGSL 着色器和地形、迷雾烘焙，按这个方式改写成插件并入主线。
* **模拟核与引擎解耦**：`empire-sim` 不依赖 Bevy，可以独立运行、测试，也能编译成 WASM。以后即使要换渲染层，游戏逻辑也不用再迁一次。
* **资产**：现有 GLB 即 glTF，Bevy 直接加载；`MAT_TEAM_COLOR` 用材质扩展实现。Blender 管线与 `assets:validate` 不变。
* **联机**：帧同步协议不变；模拟核内禁止浮点数，保证跨机器结果一致。
* **`empire-native/`**：作为独立产品线停止开发。着色器和烘焙并入 Bevy 插件；资产导入、`qa/` 对比与测量工具保留，黑林隘道回放作为性能基准。
* **桌面资产**：Blender 工程和浏览器版 GLB 仍是唯一美术源。`tools/desktop-assets` 自动生成桌面副本（解压 Draco、去量化、WebP 转 PNG），并逐个校验包围盒、骨骼层级、动画名称与时长、材质、`MAT_TEAM_COLOR`、UV 和透明模式在转换后没有变化。
* **模拟预算**：20 TPS 的 4 倍速下，每 tick 预算 12.5 ms。M2 起，各子系统的验收都要报告高倍速下的吞吐量和尾部耗时（P99、最大值），不能只看帧率。

### 3.3 执行方式

| 阶段 | 内容 | 负责 | 完成标准 |
| :--- | :--- | :--- | :--- |
| M1 | 模拟核地基（TASK-217）：契约 crate、数学库、内容加载、RMS 地图生成 | Codex | 16 张模板 × 每张 5 个种子，`MapDocument` 与 TS 版逐字段一致 |
| M1 | 桌面客户端地基（TASK-218）：第一周先排掉五个硬风险（GLB 资产、WebView2 叠加、DX12/Vulkan 后端、2000 个以上动画单位、实时状态交换），之后搭建地形、镜头、实体渲染 | 主代理 | 能加载一张真实地图，看得到建筑、植被和会动的单位，HUD 面板能叠加交互 |
| M2 | 模拟核按子系统移植，顺序由 TASK-217 的方案决定 | Codex | 录像逐 tick `stateHash` 一致；`sim:arena` 与 `balance:lab` 结果不变 |
| M2 | 客户端接上模拟核：选择、指令、迷雾、建造、HUD 全量迁入 | 主代理 | 能在桌面版完整打一局 |
| M3 | 画质与规模：阴影、后处理、植被、粒子、大战场性能 | 主代理（资产配合 Codex） | 黑林隘道 P99 帧间隔 ≤ 7 ms，画质不低于浏览器版 |
| M4 | 桌面版成为唯一主线，浏览器版退役 | 全体 | — |

* **TS 模拟核冻结**：从 TASK-217 开工起，`packages/sim` 只修 bug，不加新功能，这样移植目标才不会漂移。终局调参等子系统移到 Rust 后在 Rust 版里做。
* **逐位对照是规则引擎移植的安全网，不可省**：每个规则子系统用 TS 版作对照，同一份固定指令带下以逐 tick `stateHash` 验收，不一致时用二分法定位第一个分叉的 tick。
* **AI 不做逐位对照（2026-12-02 决议）**：AI 有几千个决策分支，任何一处取整或遍历顺序不同，整局就会分叉，逐决策对齐 TS 没有尽头，也把 Rust AI 锁死在 TS 的设计里。TASK-234 起 AI 按行为验收（见 AGENTS.md §2.1），此后 AI 的改进与终局调参直接在 Rust 版做。
* **浏览器版维持现状**：只修影响可玩性的 bug，不再做性能和画面投入。

**移植工单通用规则**（TASK-229 至 TASK-235 都适用）：
1. 开工条件：TASK-217 的 §3.5 接口设计已经合入。目录划分以 §3.5 为准，各工单写的路径只是建议。
2. 先做函数级对照：用 TS 版生成输入输出夹具，Rust 版逐个函数对上之后，再接入 tick 管线。
3. 只能改自己目录下的文件。需要改公共接口（实体存储、tick 管线、渲染视图）时，向 TASK-229 提出，由它统一修改。
4. 发现 TS 版的 bug 先记在工单里，保持行为一致，等整局对照通过后再统一修。
5. 每个工单都要报告该子系统在 4 倍速下的吞吐量和尾部耗时，对比 TASK-219 测出的 TS 基线。
6. [全仓验收](./DEV_TOOLKIT.md#快测与慢测)已含根工作区和独立工具的 Clippy 与测试，勿重复编译。按工单补齐实测后提交、推送。

### 3.4 退路

技术选型到此结束。除非 TASK-218 的硬风险检查暴露出无法接受的架构问题，否则不再重新讨论 Unity、虚幻 5 或纯手写 wgpu。

真遇到硬阻碍时，按问题处理：
* WebView2 无法透明叠加：界面改用 Bevy 原生 UI 重写；
* Bevy 内置管线在某个后端缺功能：用自研插件补上；
* 大规模单位动画瓶颈：改用顶点动画贴图。

模拟核的迁移不受这些影响。

### 3.5 模拟核公共接口与移植顺序

* M1 的入口是 `mapgen::generate_fair_map(&ContentRegistry, &MapGeneratorConfig) -> Result<MapDocument, MapError>`。`content::ContentRegistry::from_json` 读取保留 TS 声明顺序的实体、地图模板及其他内容表。`math` 提供定点运算、Xoshiro128**、空间网格及 FNV-1a。地图栅格按 `y * width + x` 寻址，桥拱高度供渲染使用。
* TASK-229 统一维护 `engine/`、实体存储、tick 管线和视图接口。`World` 拥有有序玩家、递增实体 ID、格网和各系统状态。实体按 ID 访问稠密槽位，删除保留空位，活实体名单保留 TS 顺序。位置、速度用 i32 毫瓦片，距离平方用宽整数。内容声明顺序与查找索引独立。
* `Engine::step(&[SimCommand])` 按固定 tick 分派指令，跟随 TS 的系统顺序。生产在当 tick 加入实体，战斗移除实体后再推进移动，迷雾按原偶数 tick 或商站视野变化更新。`state_hash()` 按 TS 的字段与名单顺序计算 FNV-1a，并提供逐 tick 对照入口。
* TASK-229 先定引擎和录像接口。TASK-230 在 `nav/` 接空间索引、寻路、ORCA 和阵型。TASK-231 在 `economy/` 接经济、生产和城建。TASK-232 在 `combat/` 复用 230 的邻域查询。TASK-233 在 `rules/` 接外交、迷雾和胜利。TASK-234 在 `ai/` 先对照纯评分，再接迷雾过滤的 `PlayerView`，保留原决策 tick。TASK-235 验整局后接 Worker WASM 与命令行工具。
* 并行阶段先从只读状态收集意图，按固定实体 ID 区间分块，再按块号和块内 TS 顺序归并。共享 PRNG 按原顺序取值，伤害和指令按原顺序提交。迷雾可按玩家切片，AI 各读本玩家的过滤视图，汇集指令时保留玩家和指令顺序。
* 模拟线程独占 `World`。TASK-229 通过客户端侧适配器实现 §3.7 的 `SimRunner`，写入可复用的 `WorldView`，交出事件与哈希。宿主发布不可变的相邻 tick 视图。渲染以实体 ID 配对，用宿主时钟插值位置和朝向，新生和死亡按 tick 边界呈现。HUD 按玩家过滤后差量推送。
* 各子系统先对照函数夹具，再接进引擎做逐 tick 回放。4× 的 20 TPS 即 80 TPS，每 tick 预算 12.5 ms。黑林隘道和六国乱世中盘分别报告吞吐量、P99 和最大值，注明 CPU、人口与采样窗。并行顺序以 §3.6 的 TS 阶段基线为依据。

### 3.6 TypeScript 每 tick 性能基线

Windows Core Ultra 7 251HX、Node 24.16。固定 4 个 P 核与 AboveNormal 优先级，两套独立模拟每 16 tick 交错采集。保留录像和统计，每 8 tick 发布增量快照。各场景两轮末哈希一致，均值偏差 1.2%／1.5%／1.7%，P99 偏差 3.0%／2.8%／3.1%。未交错的双轮有负载漂移，保留原始报告。 [复测命令](../tools/sim-profile/README.md)

| 场景 | tick 窗口 | 存活单位 | 首轮平均 / P50 / P99 / 最大 (ms) | 超过 12.5 ms |
| --- | --- | ---: | --- | ---: |
| 黑林隘道 3v3 | [4780, 9580) | 99–160 | 13.456 / 8.508 / 71.918 / 295.928 | 1314 / 4800 |
| 六国乱世中局 | [4800, 10800) | 122–170 | 3.821 / 2.419 / 16.162 / 47.570 | 180 / 6000 |
| 扩编双桥会战 | [0, 1800) | 803–1152 | 11.110 / 9.973 / 25.900 / 125.258 | 580 / 1800 |

按两轮实采 tick 加权，前五项为快照 2.550、AI 含视图 2.010、移动与寻路 1.600、战斗 0.547、经济与生产 0.449 ms/tick。大会战的移动与寻路为 5.845、ORCA 与接触为 1.743 ms/tick。千人以上的 tick 均耗时 14.1–14.5 ms。

**Rust 完整 tick（2026-12-01）。** release 构建，单轮，绑 4 个 P 核（`0x00C3`），TS 在同样绑核下复测。整 tick 含模拟、视图与 AI，格式为平均 / P99 ms · 超过 12.5 ms 的 tick 数：

| 场景 | Rust 整 tick | Rust 模拟层 | TS 整 tick（同绑核） | 主线程热点 |
| --- | --- | --- | --- | --- |
| 黑林隘道 3v3 | 12.531 / 35.368 · 1,777 | 8.983 / 25.886 · 595 | 6.586 / 38.703 · 683 | 实体定义按字符串查找，约 39% |
| 六国乱世中局 | 1.737 / 3.727 · 0 | 1.532 / 3.126 · 0 | 2.195 / 9.160 · 15 | — |
| 扩编双桥会战 | 7.766 / 21.728 · 251 | 7.715 / 21.720 · 248 | 9.619 / 22.667 · 385 | 绕停驻单位的寻路，约 36% |

黑林两端各自运行原生 AI，存活单位不同（Rust 103–222，TS 99–160），倍率只作参考。复测命令与采样汇总在 `tools/sim-parity/out/full-tick/`（不入库）。

宿主共享视图可省掉重建快照。AI 按席位并行，路径请求与 ORCA 单体求解按固定块并行，战斗先并行读候选。指令、接触回写和伤害按原顺序归约，再用录像逐 tick 对照。

黑林按存档原配置用当前 TS 重跑。存档和现版同标 `m24`，普通播放和续档均在 tick 100 校验点分叉。

### 3.9 竖切片工单通用规则（TASK-244 至 TASK-250）

依据 [GDD §0](./GDD.md#0-桌面版核心玩法-v12026-12-03-定)，在 Rust 模拟核上搭桌面版的新底盘。

1. **新旧规则并存**：新底盘由对局级规则集开关启用（`ruleset: desktop_v1`，写进内容包和 `MatchConfig`）。旧内容包的固定指令对照（`tools/sim-parity`）不得回退，它是规则引擎的回归门禁。
2. **契约先行**：模拟工单先由 Codex 在 `packages/contracts` 起草 Zod schema 并生成 Rust 类型，单独提交，主代理审定后再接处理器。审定记录写在工单里。
3. **零特判**：模拟核里不出现文明 id 或兵种 id，参数全部来自 `packages/data/src/packs/desktop/**`。
4. **确定性**：定点数、`BTreeMap`、固定分块归约；AI 只读 `PlayerView`。相同种子与指令，重放哈希一致。
5. **看得见再交付**：每张模拟工单附一个宿主场景（`EMPIRE_SCENARIO=<名字>`），主代理能在桌面客户端里直接看到新规则在运转。单测只测核心不变量，日常测试 < 2 秒。
6. **分工**：新状态由 Codex 经宿主视图暴露（`empire-host`），画面与 HUD 由主代理在 TASK-249 里做。
7. **小步提交**：每一步编过、门禁全绿就提交；门禁按 AGENTS.md §4.1.1。需要改引擎公共文件（`engine/entity.rs`、`engine/commands.rs` 等）时单独提交，并在汇报里写明。

</details>
