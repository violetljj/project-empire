# 代号：帝国 · Project Empire

**Windows 桌面历史沙盘 RTS**　·　[第一次开局](#第一次开局)　·　[从源码运行](#从源码运行)　·　[进度与已知问题](./docs/PROJECT_BOARD.md)　·　[开发入口](#开发入口)

![长川王畿：河港帆船、两岸城镇与开局席位](./docs/art/desktop-hall.webp)

*长川王畿 · 桌面大厅实机，场景用代码绘制。实际战场由地图骨架与种子生成。*

一条街能让商车穿过市场，把收益送进附近的民居；敌骑也能沿同一条街冲进来。你可以把城建得更紧凑，也可以留出宽阔的通道，把防线推到渡口。**经营、战争和外交争的是同一块地。**

桌面版已能从大厅打到结算。八个文明有不同的升代方式。可以单人对战 AI，也可以[和朋友联机](#和朋友联机)。仍在开发中：**四档难度尚未稳定拉开，八国平衡和干净机器上的发行体验仍待验证**。详见[当前看板](./docs/PROJECT_BOARD.md)。

## 第一次开局

**有便携包**：在 Windows x64 上完整解压，保留 `empire-client.exe` 与旁边的资源目录，双击启动。需要 WebView2 Runtime。仓库的源码压缩包不是便携包。

**升级或换电脑**：先退出游戏，备份 `%APPDATA%\ProjectEmpire`（存档在 `saves`）。把新 ZIP 解压到另一处，不覆盖旧版。先用副本读档；可迁移的对局按新规则继续，旧录像不一定能重演。便携版没有安装或卸载程序，移走游戏目录时保留备份和个人目录。

**想边玩边学？** 大厅选「新手入门 → 开始引导」。在黑林隘道打一场休闲 1v1，用圣盾王国建农田、伐木场、房屋和兵营，再招兵、下令移动，点右上角王冠看胜利条件。居民会自己上工，不用先框人。完成或关闭引导都能继续打，不会替换上次的遭遇战设置。

**直接开正式局也有引导。** 点左上角顾问旁的「引导」，或按 **F1** 在快捷键页切换。默认关闭，本机记住选择；入门局单独开启。展开时会根据选中对象、资源和战况提示下一步，点标题可收成一行。关闭后保留原来的城市顾问。

**想试一次六国沙盘？** 「遭遇战 → 六川原」，种子填 `1000`，先用圣盾王国。先建一块农田，左右各紧靠一座住宅。等两座都有人住，打开左上「街坊志」。等农田成坊后，在能同时覆盖两宅的地方建兵营（预览看「7 格内 2 座住宅」），把农田从「优先」调回「普通」，连续训练四队民兵。招完再看「沿革」：同两户可以从种田转去练兵，再回来种田。想转商，在附近市场派车去渡口商埠，等跨区回款。遇到敌军拆毁街区，点「战后」可以回到旧址。详见[街坊与重建](./docs/GDD.md#街坊与重建)。

**想直接打仗？** 大厅选「短局挑战」。风磨渡有守渡、护商、反攻三局，每局限时 8 或 10 分钟。护商时能抢桥走近路，也能避战绕行。点左上角的旗或商车图标只会带你看地点，下令仍由你来。

默认按 **H** 回城，**空格**聚焦所选，**F3** 轮看遇袭地点，**退格**返回上个镜头。**F10** 打开菜单，可在设置里改常用键和界面大小；单人局用 **F5 / F8** 快速存档 / 读档。

给市场选址时按 **R** 切换紧凑铺面和跨街廊市，给商车留路。选中军队按 **D** 切换坚守和追击。时钟下方收到国书时，展开看我方得到和让出的地方；签约停战不代表停止称霸计时。

**读错档了？** 在「读档」里可返回切换前的进度，仅保留上一次，离开本局失效。读到另一张地图时会暂停，点时钟左侧 ▶ 继续。战后选「复盘练习」能回看最近一战，也能从关键时刻重打；练习用独立存档。

[城市与劳动](./docs/GDD.md#03-城市与劳动) · [胜利与终局](./docs/GDD.md#07-胜利与终局) · [文明选择](./docs/CIVS.md) · [战场与席位](./docs/MAPS.md)

## 和朋友联机

**六国争霸**：先在「遭遇战」选「草海 → 六国争霸」。直接开战就是你对五个 AI，先派人探路找军旗；也可以切到局域网或公网联机创建房间，真人各选一个席位，空位由 AI 补齐。保持默认的六支队伍、自由外交和关闭共管，就能一人一国。进入「列国」选择对方的国徽，确认示好后须对方也同意才结盟。对方未回应前仍能进攻；解盟后先回到中立，宣战须另行确认。

双方使用同一版本。连不上时，点「复制版本」核对协议、模拟和内容；这段文字不含房间码和地址。房主的电脑可以直接开房，不需要自己租服务器。

- **常一起玩**：支持好友的发行版里，两人都打开大厅右上角「好友」。第一次，一人把「我的好友号」告诉对方，对方输入 10 位数字点「添加好友」，收到申请的人点「同意」。以后选好地图，点在线好友旁的「邀请」就会自动创建临时公网房，朋友点「接受」即可加入；在自己开的临时房间中继续邀请，沿用同一间。邀请 90 秒有效，不用复制房间信息。
- **好友号保存在本机**：首次打开好友面板才联网，之后回到大厅自动上线，可手动下线。换电脑、换 Windows 用户或清除游戏 WebView2 数据后要重新互加。好友服务不可用时仍能手动联机或单机游玩。
- **同一局域网**：选「局域网 → 创建房间」。朋友在「加入房间」点发现的房间，或填 6 位房间码。没搜到时，房主复制正确网卡的备用地址，朋友选「自定义中继」填地址和房间码。
- **不在同一网络**：房主选「公网联机 → 邀请朋友」，建房成功后把自动复制的邀请私发给朋友。朋友复制整段，点「公网联机 → 加入房间 → 粘贴并加入」。系统不允许访问剪贴板时，房主可点「复制邀请码」，朋友可用 Ctrl+V 粘贴后加入。无需安装连接器；仅 6 位房间码不能定位临时房间。需要更换临时服务或自定义中继时，展开「连接设置」。
- **两人打两个电脑**：选黑林隘道的「组队对决」，两人分别坐第 1、2 席；第 3、4 席留空，由电脑补齐。想一起指挥一个国家，打开「允许共管」并选同席；「允许副官」另管能否把事务交给 AI。改队伍、文明或房规后重新准备，再由房主开战。

**优先直连**会使用 [Cloudflare STUN](https://developers.cloudflare.com/realtime/turn/) 尝试 UDP 穿透，并与对方交换 IP。只和信任的朋友使用；不希望交换地址时关掉此项。连接成功后对战数据直接发往房主；不能直连则由所选服务转发。对局中直连中断时，访客会尝试经原转发地址重连。点顶栏延迟图标可看状态。中继很远时，即使游戏时间正常推进，下令仍可能很慢。

**本机开房者退出，房间就关闭**，包括局域网自建房与临时邀请。连到独立中继时，退出不会关闭中继。断线会尝试重连；指令若显示「待确认」或「未确认」，先看队列和扣费，别急着重发。

临时邀请仍需第三方协助建联，持码者可尝试加入，请勿公开。选择 [localhost.run](https://localhost.run/docs/faq) 需要 Windows OpenSSH 客户端；选择 [Cloudflare](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) 首次下载约 56 MB。临时地址可能失效或限流，可换通道重新建房。已有固定中继也可用[预设短码服务或手动地址](./docs/DEV_TOOLKIT.md#联机与中继)。

## 从源码运行

在 Windows x64 主工作树根目录使用 PowerShell 7。准备 Git、Python 3（桌面启动与探针；交互验收需 `msgpack`，也可复用 pip 自带版本）、Node.js（推荐 24，需支持 `--experimental-strip-types`）、pnpm 11.3.0、支持 Rust 2024 的稳定版 MSVC 工具链、Visual Studio C++ 生成工具、Windows SDK 和 WebView2 Runtime。依赖版本见 [package.json](./package.json) 和 [Cargo.toml](./Cargo.toml)。

### 首次准备

```powershell
pnpm install --frozen-lockfile
node tools/job-lock/cli.mjs run --name contracts -- pnpm --filter @empire/contracts build
node tools/job-lock/cli.mjs run --name desktop-assets -- pnpm assets:desktop
```

转换器读取桌面创作源与已锁定的本地 Git 对象，不用检出浏览器旧模型，也不需要全量跑 Blender。无 Git 的源包需提供 EMPIRE_DESKTOP_SOURCE_ROOT，详见下方管线文档。首次准备纹理工具需要联网和 `tar.exe`。检查 `crates/empire-client/assets/manifest.json` 和 `texture-formats.json`；资源来源与单件更新见[资产管线](./docs/ASSET_PIPELINE.md)。

### 编译与游玩

```powershell
pnpm desktop:build
# 编译成功后，在主工作树启动。只改运行时资源时可复用此二进制。
$env:BEVY_ASSET_ROOT = (Resolve-Path .\crates\empire-client).Path
& .\target\debug\empire-client.exe
```

- 无参数 `pnpm desktop:run` 也进入原生大厅；它会调用 Cargo。多人共用构建缓存时推荐上面的分步方式，避免玩一局占着编译队列。
- 独立中继（可选）：`pnpm mp:server` 默认监听 8787；双方从「自定义中继」连接同一个地址。常规局域网开房无需另开终端。
- 发行：`pnpm verify:release --plan` 预览[发行验收](./docs/DEV_TOOLKIT.md#发行验收)。仅打便携包用 `pnpm desktop:package`；打包、仓外运行、安装和卸载是不同证据。

## 开发入口

| 我想做什么 | 从哪里开始 |
| --- | --- |
| 判断现在值得做什么 | [当前看板](./docs/PROJECT_BOARD.md) · [里程碑与验收](./docs/MILESTONES.md) · [工单索引](./docs/ARCHIVE_INDEX.md) |
| 修改模拟、输入、联机或 HUD | [协作规则](./AGENTS.md) · [桌面架构与依赖表](./docs/ARCHITECTURE.md) · [调试与验证](./docs/DEV_TOOLKIT.md) |
| 修改玩法和内容 | [桌面规则 §0](./docs/GDD.md) · [文明](./docs/CIVS.md) · [地图](./docs/MAPS.md) · [内容源](./packages/data/src/packs/) |
| 制作与验收资产 | [美术方向](./docs/ART_DIRECTION.md) · [资产管线](./docs/ASSET_PIPELINE.md) · [桌面审片](./tools/desktop-review/README.md) |

**先认版本。** 主线是 [Rust 模拟核](./crates/empire-sim/) + [Bevy 客户端](./crates/empire-client/) + [WebView2 HUD](./crates/empire-hud/)。`pnpm squad:status` 看工作区，`pnpm squad:status --docs` 单独检查文档，均不编译游戏。`--fast` 会额外跑按改动选择的验证。

**想先看到结果？** `node tools/dev.mjs dev:dashboard --quick --open` 跳过包管理器启动，打开本地快照，查看等待中的任务、各次验证、实机失败图和回放。去掉 `--quick` 对照当前输入指纹。只查失败场景用 `pnpm qa:desktop --failed --plan`；用 `pnpm qa:play` 实测大厅、框选、改令、建造、存读档与市场。两种实机检查都复用已编好的调试版，不自动构建。

**多人共用工作树时**，按[本轮改动选验证](./AGENTS.md#3-按改动选验证)。例如 `pnpm verify:smart --plan --explain --only crates/empire-input/src/keyboard.rs` 先看计划，去掉 `--plan` 才执行。桌面规则、冻结回放和浏览器模拟的[验证入口不同](./docs/DEV_TOOLKIT.md#桌面回归别把摆拍当实战)。

<details>
<summary>浏览器版与历史画廊（维护、规则移植对照）</summary>

`packages/` 下的内容、契约与资产工具仍服务于桌面版。`packages/sim` 冻结新功能，只修错误。构建共享包后用 `pnpm dev` 进入 Three.js 版；`pnpm desktop:run --scenario siege_battle` 也走浏览器沙盒。`empire-native/` 是停止独立开发的 wgpu 原型，保留测量工具。

[旧首页](./docs/media/hero-home.png) · [双模式大厅](./docs/media/lobby-dual-mode.png) · [开局](./docs/media/settlement-opening.png) · [双桥会战](./docs/media/battle-twin-bridges.png) · [固定指令回归](./tools/sim-parity/README.md)

</details>
