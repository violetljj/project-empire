# 开发手册 · 按要验证的结果选工具

[首次准备和启动](../README.md) · [架构与源码入口](./ARCHITECTURE.md) · [分工与验收](../AGENTS.md) · [命令索引](#根命令索引)

| 目标 | 第一条命令或入口 | 结果的边界 |
| --- | --- | --- |
| 查工作区，不编译 | `pnpm dev:dashboard --quick --open` 或 `pnpm squad:status --files --owner codex` | 快照查排队、历史耗时、验收和实机失败图；终端查分区、文档和资产。`squad:status --fast` 会额外启动验证 |
| 改文档或归档 | `pnpm squad:status --docs` | 不运行游戏或 Cargo。发现清单过期再执行 `pnpm squad:status --sync-docs`，复核差异 |
| 改原生画面或输入 | [Windows 桌面版](#windows-桌面版) · `pnpm qa:desktop --failed --plan` · `pnpm qa:play` | 静帧、手势反馈和模拟结果是三种不同证据；自定义操作用 `pnpm desktop:probe --help` |
| 改桌面规则、AI、内容 | [演武台与桌面回归](#桌面回归别把摆拍当实战) · `pnpm data:lint --desktop` | 桌面联赛用 `pnpm sim:arena:rs --desktop`。短局复现、长局统计与冻结规则回放分开 |
| 改原生模型 | [作者源与增量管线](./ASSET_PIPELINE.md) · [桌面审片](../tools/desktop-review/README.md) | 审片卡检查单件，实机检查道路、选取、阵营色及动作 |
| 选测试范围 | `pnpm verify:smart --plan --explain --only <路径>` · [Rust 工具链](#g-rust-工具链) | 共享工作树按本轮路径选包。里程碑见[全仓门禁](#快测与慢测) |
| 修浏览器版 | `pnpm dev` → F9 · `pnpm qa:visual` | 仅 Three.js；`--scenario` 或 `--port` 也让 desktop:run 走浏览器工具 |
| 复查旧性能 | [历史实测](#h-性能复测) · [二轮提速](#i-二轮提速与复现) | 不把早期 wgpu 回放、浏览器或冻结帧速度写成当前原生对局指标 |

### 工作台与迭代

**少等一次包管理器。** 高频命令可直接 `node tools/dev.mjs <根脚本> [参数...]`，例如 `node tools/dev.mjs verify:smart --plan --explain --only tools/qa-desktop/case.py`。`--help` 列出支持项。直接读 package.json 中的 Node 入口和默认参数，仍使用相同的计划器、队列和报告，不模拟 shell、工作区递归或生命周期钩子。依赖安装和其他命令照旧用 pnpm。

- `pnpm dev:dashboard --open` 从当前检出和本机记录生成 `tmp/dev-dashboard/index.html`。无需起服，不联网，不自动重跑失败项。快速查看加 `--quick` 跳过当前指纹核对；`--json` 只导出汇总，`--out <文件.html>` 自定位置，`--arena <目录>` 加载指定联赛。刷新快照须重新生成。
- `pnpm jobs:status --json` 查实时队列。验收记录在 `tmp/verify-hub/<id>/report.json`，包括本轮选择、命令、版本、总耗时、可取得的等待与执行时间、失败摘要和跳过项。多个任务会重叠，不能把各步骤相加当墙钟。报告的提交号与脏树只描述检出，不证明二进制来自本次源码。
- 赶时间先用 `--plan --explain --only <路径>` 核对范围，重复 `--only` 只取本轮改动，不做全树扫描。定向修复后再跑相关大门禁。显式点名的慢测不会被快测排除；未命中路径、空计划不能当通过。`--plan` 不执行检查、不发通过记录。

### 快测与慢测

先看 `--plan`，核对实际命令再执行。下面的范围来自[门禁计划](../tools/verify-hub/src/planner.ts)和[根命令](../package.json)，不是按步骤名称推测。

| 入口 | 实际覆盖 | 还要注意 |
| --- | --- | --- |
| `pnpm verify:fast --only <路径>` | 迭代反馈。按路径选 Rust 测试、HUD 静态检查或 TS 类型与冒烟测试 | 不含严格 Clippy；只改文档直接跑 `pnpm squad:status --docs` |
| `pnpm verify:smart --only <路径>` | 按路径选严格检查。Rust 选 Clippy 与测试；模拟源码另跑短冻结带（可复用）、桌面内容检查与演武台。工具脚本优先选邻近测试、语法及专用校验 | 不推断所有下游，装配改动纳入接线文件。长带和实机按改动补跑 |
| `pnpm verify` | 根工作区与两个独立 Rust 工具 Clippy/测试、类型、[Vitest 快测](../vitest.fast.config.ts)、Node/Python 工具自测、TS 竞技场、契约、双内容、全资产、HUD、仓库体检、桌面打包清单、Vite、桌面演武台双验与全冻结回放 | `git:guard`、桌面输入索引查暂存树，其余仍读工作树。正式验收不用 `--retry` |
| `pnpm verify:full` | 同组门禁，完整 Vitest 替换快测。加 `--with-build` 用递归 `pnpm build` 替换单独 Vite 构建 | 不自动开游戏、打包或跑联赛。发行另见[下节](#发行验收) |

**里程碑合并**：优先 `pnpm verify:full --with-build`。已跑 `pnpm verify` 时，只需补下列两项；[慢测清单](../tools/verify-hub/src/slow-tests.ts)同时供 Vitest 与计划器使用。

```powershell
node tools/job-lock/cli.mjs run --name ts-slow --resource light --threads 6 -- pnpm test:slow
node tools/job-lock/cli.mjs run --name ts-build --resource light --threads 6 --output packages/sim/dist --output packages/client/dist -- pnpm build
```

**门禁覆盖。** `assets:validate` 与[独立入口](../packages/assets-gen/qa/validate-assets.mjs)同源，含模型、VAT、建筑图集、地形摆件、街区和音频。`data:lint` 对浏览器与桌面分别严格执行。`sim:arena` 是 TS 版；桌面另跑 `sim:lab --verify --repeat` 并在本轮目录独立落盘。全冻结回放在前置通过后启动，失败时看 SKIP，不能算缓存命中。

### 发行验收

- **推送不等于发行。** 日常按改动验收，执行 `git push origin main` 并核对远端 SHA 即可。只有用户明确要求发行时，才按[发行步骤](../tools/desktop-package/updates/README.md#下一次发版)将指定版本发布到 CNB。仅要求本地打包或验包时，完成对应本地操作就停，不上传、不切换 `stable`。
- `pnpm verify:release --plan` 看计划；去掉 `--plan` 跑 `verify:full --with-build`、桌面构建、全矩阵、交互实测、新便携包和仓外启动检查。工序失败即停止，报告在 `tmp/release-check/<id>/report.json`，新 ZIP 在 `dist/desktop/<id>/` 下。单独 `pnpm desktop:package --out-dir <新目录>` 可避免覆盖同版本产物。
- `pnpm verify:release --check` 只读源码部署清单；加 `--zip <包>` 或 `--dir <目录>` 只查已有包结构，不解压、不启动。`--smoke --zip <包>` 或 `--smoke --dir <目录>` 只对自有可信包执行仓外运行验收：需一份临时展开空间，可能短暂激活真实窗口。核对独立资源、WebView2、HUD 热区、冻结 tick 与哈希，保留启动日志和截图。
- 带版本清单的新包还要跑一轮**只读安装目录下的真实游戏**。发起 F5、继续、F8、认输，分别撤去 HUD 与音效清单核验提示，恢复后重启并再次读档。打包中继的离线检查、受限路径与游戏进程均不借用源码树的资产或 SDK 搜索路径。明细在同一报告目录的 `launch.json`。独立应用数据目录不是另一台电脑，也不是切换 Windows 账户。
- 跨版本时可在完整验收或新包 `--smoke` 后加 `--upgrade-from <上一版测试局的快速档.empiresave>`。用首席、未结束、还能推进几秒的 F5 样本。另建空配置，**只复制该文件**，从正常开局 F8 回原刻，核对原地重存后的地图、种子、首席资源与存活对象的位置、血量；再推进、存档、继续、倒回并核对同版状态和检查点。复验前后比对原件 SHA-256，不要求新旧规则下整战录像相同。
- 默认在仓库的同级目录展开。工作盘放不下 ZIP 和展开副本时，完整验收或 `--smoke` 可加 `--temp-stage`，仅将本次展开副本与隔离用户目录放到 Windows 当前用户的本地 Temp；验收后核对归属并移除本次临时副本。完整验收还可用 `--out-dir <不存在的新目录>` 把 ZIP 放在另一卷；可以与 `--temp-stage` 同用，不改报告与 Cargo 位置。
- 结构预检、已有包启动、完整发行不能互相冒充；以上不发布到外部，不验证安装/卸载。
- [CNB 试玩发布与更新](../tools/desktop-package/updates/README.md)：使用验收过的 Windows ZIP。准备、上传、匿名回读分开，玩家只拿启动器。启动器更新游戏，不会替换自身。

复查 12 月 19 日的浏览器版模拟问题，可只跑以下五个文件：

```powershell
node tools/job-lock/cli.mjs run --name browser-sim-recheck -- pnpm exec vitest run packages/sim/tests/ai.test.ts packages/sim/tests/ai-m11w3-roster.test.ts packages/sim/tests/ai-naval-and-wildlife.test.ts packages/sim/tests/m22-ai-m21-adoption.test.ts packages/sim/tests/m23-compute-explosion.test.ts
```

#### 便携包与设备选择

| 目标设备 | 单独出包 | 贴图路径 |
| --- | --- | --- |
| 不确定、换机或共用安装 | `pnpm desktop:package` | 默认通用包；实际图形适配器支持 BC 就用预生成的 KTX2，否则用原 PNG |
| 已确认支持 BC7 | `pnpm desktop:package --bc` | `-bc.zip` 不带可省的 PNG 回退。已知不支持时提示 P07；兼容启动不会补回资源 |
| 已确认不支持 BC7 | `pnpm desktop:package --png` | `-png.zip` 使用通用版的同一份 PNG，不附 KTX2。支持 BC7 的机器别为节省下载量选它，解码、生成 mip 和显存开销可能更大 |

不要按显卡名称猜支持性。三个选项互斥（通用版不加参数），解压到各自的新目录，不能互相覆盖。可加 `--check` 预检源码清单，或用 `--assets-dir <新目录>` 只部署资源：匹配的调试客户端以该目录（不是其 `assets` 子目录）作为 `BEVY_ASSET_ROOT`，设 `EMPIRE_ASSET_WATCH=0`。资源目录不含程序和启动自检，不替代发行包。

**同版复用与容量对照。** 先出通用包并验收，把可信 ZIP 内容完整解压到新目录。保持打包源码、清单和原始运行资产不变；以下例子中 `$install` 含 `empire-client.exe`，两个输出路径的父目录已存在、文件不存在。用 Python 3.14+、NumPy 和[同一 ZIP 写入器](../tools/desktop-package/measure.py)；不重复编译或重烘。只要对照数字时省略两个输出选项和对应的 `--output`；PNG 版统计随 `--png-zip` 生成。

```powershell
node tools/job-lock/cli.mjs run --name portable-layouts --resource light --threads 1 --output $bcZip --output $pngZip -- python -B tools/desktop-package/measure.py $universalZip $install --bc-zip $bcZip --png-zip $pngZip
pnpm verify:release --smoke --zip $bcZip   # 在支持 BC7 的机器验
pnpm verify:release --smoke --zip $pngZip
```

每份 ZIP 各自携带 `support/version.json`、SHA-256 安装清单和检查脚本；若构建树使用本地显存分配器，随包保留 `third_party/offset-allocator/LICENSE-MIT`。分开比较 `original → universal`、`originalBc7 → bc7`；原布局是用本次资源、程序和中继重建的对照，不是历史发行包。安装字节、下载字节和实际磁盘分配的区别见[桌面便携交付](./ASSET_PIPELINE.md#桌面便携交付)。

#### 便携包增量更新

用 [delta.py](../tools/desktop-package/delta.py) 按压缩后的实际字节复用旧包成员。制作端持有两份可信 ZIP，客户端只要保留原始旧 ZIP。不是游戏内自动更新，不改安装目录。旧包不匹配、输入截断或校验不符时不发布结果；输出文件须不存在。

```powershell
node tools/job-lock/cli.mjs run --name make-update --resource light --output $patch -- python -B tools/desktop-package/delta.py make $oldZip $newZip $patch
# $sha256 是从可信发布渠道独立取得的新版 ZIP 摘要。check 不落盘；apply 同样执行完整校验。
node tools/job-lock/cli.mjs run --name check-update --resource light -- python -B tools/desktop-package/delta.py check $oldZip $patch --sha256 $sha256
node tools/job-lock/cli.mjs run --name apply-update --resource light --output $restored -- python -B tools/desktop-package/delta.py apply $oldZip $patch $restored --sha256 $sha256
```

比较 `patchBytes` 和 `targetBytes` 决定是发送增量还是完整 ZIP。增量节省的是更新下载量，不是装好后的占用。恢复后仍按正常发行流程检查，不能把小样本的复原测试当成整包验收。

## 桌面原生 · 操作与回归

### 桌面回归：别把摆拍当实战

| 要证明的结果 | 最短可用入口 | 证据边界 |
| --- | --- | --- |
| 桌面规则能重放 | `pnpm sim:lab --verify`；查 AI 自身是否确定再加 `--repeat` | 前者按本局指令重放，后者重跑自主决策。对局报告另查拒单和目标行为 |
| 桌面 AI 能完成对局 | [原生竞技场](#桌面竞技场从整轮联赛定位到一局) `pnpm sim:arena:rs --desktop`，指定 `--max-ticks` 和 `--out` | 无 `--desktop` 的新赛程默认旧规则；默认 600 tick 不是完整长局。抽样重放不代表每局都重放 |
| 旧规则未回退 | `pnpm sim:regress` 可复用相同输入的通过记录；正式门禁重新跑 | 默认对初始、每 100 tick、末态和结算。移植逐边界验收用 `node tools/sim-parity/fixed-rules.mjs --every-tick`，另按[移植说明](../tools/sim-parity/README.md)核地图字段 |
| 浏览器模拟修复可重放 | `node tools/job-lock/cli.mjs run --name ts-arena -- pnpm sim:arena --matches 2 --ticks 600` | 只测 TS 版，不是桌面 AI 证据 |

**实机取证**：写明构建版本、地图或场景、种子、窗口尺寸与关键操作。先确认输入到了哪一层，再核对操作对游戏的实际影响。例如：

- **框选与改令**：在独立窗口框住混合兵种，核对入选名单，下移动令后中途改向。确认选中者改道、框外单位未跟随，不能用预选指令卡或选中光圈代替。
- **动作与音效**：连续观察进入、循环和退出动作；触发对应命令或事件，试听应答的对象、时机和重叠。静音巡检只验运行，不证明听感。

**存读档与续打**

- `pnpm sim:lab resume --config tmp/<任务>/battle.empire-lab --ticks 600`：在演武台镜像上续打，半程在内存重存并读回，逐 tick 与未中断分支核对后半程的指令和状态哈希，列出第一批指令、拒单总数和前八条原因；不改输入，不写玩家存档槽。支持自定义 `--registry`。旧局可按原地区规则继续，不代表其指令带能跨模拟版本播放。
- 复测中途故障：在单局（多局用 `--case` 选一局）后加 `--snapshot tmp/<任务>/before.empire-lab` 留下终点，再运行 `pnpm sim:lab resume --config tmp/<任务>/before.empire-lab --ticks 600 --snapshot tmp/<任务>/after.empire-lab`。验证续打后可从后一个镜像继续。显式指定新路径，父目录需存在；不与 `--at`、`--fixed` 合用，不覆盖文件。省略此项不保留镜像。镜像不带未来的外部指令，脚本局须跑完指令带（例如 `ford --case recall` 最早保存于 `--ticks 3101`，中途取景用 `--at 3000`）。续打若显示无后续 tick 可比对，只能确认存档可读。
- 主机槽位兼容：将 `EMPIRE_ARCHIVE_CASES` 设为旧版内置内容包产生的 `.empire-lab` 路径列表（Windows 用分号），运行 `node tools/job-lock/cli.mjs run --name slots --resource compile -- cargo test --jobs 8 -p empire-host archive_versions_survive_quickslot_round_trip -- --ignored --nocapture`。使用测试槽验证列表、读取、覆盖、继续与清除，不碰玩家数据。

- 实机放置：用 `EMPIRE_PROBE_INPUT=1` 启动隔离的 `tools/desktop-probe` 窗口，依次用 `--run <id> click <x> <y>` 点建造按钮、`--run <id> hover <x> <y>` 看落点、`--run <id> key R` 轮换，再 `shot`、`click`、`stable`、`close`。坐标均为客户区实际像素。hover 不按键鼠、不移系统指针，后台时不会因真实鼠标停在别处而立刻清空预览。审片预选只用于看指令卡；落单要用真实选择或城建规划模式，核对扣费与地基。
- `EMPIRE_SCENARIO=market_street`：40×40 双向穿街。镜头 `EMPIRE_LAB_FOCUS=18,18.5`、`EMPIRE_LAB_ZOOM=9.6`。换成 `oath_street` 可测霜狼英灵长厅。第 40 tick 起商车（霜狼为英雄）和敌骑各走一条道；看门柱、压旗、出廊、点选与脚下铺地。另在实战放置时按 R 检查两朝向及紧凑市场，Shift 连建应遵守实际资源。
- `regiment_clash` 与 `regiment_recovery`：前者展示枪阵迎冲与无掩护弓手承伤，后者在河两岸复现相同的弓手、后置枪阵和轻骑，只在南岸多发一次移动命令（第 86 步，推荐镜头 `EMPIRE_LAB_FOCUS=23.3,25.6`、`EMPIRE_LAB_ZOOM=13.5`）。宿主测试另测第 102 步才撤、无掩护时才撤两组对照。以上场景验证表现和因果，不计入对局胜率。
- 比较 AI 时，固定地图、难度、版本和种子，每一对都换边。报告不同胜法、席位、未决与首个异常，别拿 8 局冒烟结果当八国平衡。重放用固定指令带查检查点和终局；自主决策换版后胜负改变不等于确定性失败。

### 草海六国长局

从仓库根目录运行，输出选一个未用过的目录。每个游戏分钟记录模拟耗时、含宿主视图的总耗时、人口、外交事件与哈希。用相同版本和种子另跑一局核对哈希；未终局时可取第 12、20、25 分钟或末分钟的存档，按记录中的 `camera` 在 [实机评审](../tools/desktop-review/README.md) 中复测。模拟余量不等于渲染帧率。

```powershell
node tools/job-lock/cli.mjs run --resource compile --name grass-build -- cargo build --locked --release -p empire-host --example grass_six --jobs 8
node tools/job-lock/cli.mjs run --resource sim --threads 1 --name grass-long -- pwsh -NoProfile -Command '$env:EMPIRE_OBSERVE="1"; & .\target\release\examples\grass_six.exe tmp/grass-long 1000 30; exit $LASTEXITCODE'
```

### 联机与中继

**可选的好友面板**：打包时用 `EMPIRE_FRIENDS_URL=wss://你的域名/mp/friends`（实际填写小写 ASCII 域名）或本机 `%LOCALAPPDATA%\ProjectEmpirePublisher\friends.txt` 单行配置；只在冻结后的大厅写入该地址和限定路径的 CSP。未配置不展示，同一频道保持地址稳定。属于大厅在线服务，不修改对局中继和直连设置。私钥不可导出，存在本机 WebView2 IndexedDB；常驻服务工作目录的 `friends.sqlite` 保存公钥指纹、好友号、昵称、好友关系与申请，不进发行包或版本库。只有互加后才能邀请，邀请只存内存，90 秒过期。当前同时在线上限 24，每人最多 64 位好友。

**好友复验**：用 `node tools/job-lock/cli.mjs run --name friends-live --resource light -- uv run --script tools/desktop-playtest/friends.py --live --zip <已配置的便携包>`。创建两个隔离的临时身份，真实连接包内 WSS，验证互加、重载、婉拒、复用房间、接受、下线和删除。这里模拟了原生房间接口，不代替两个游戏进程互联。

快捷邀请在「公网联机」页建房成功后复制一次；剪贴板读取只发生在点击「粘贴并加入」时。用 `node tools/job-lock/cli.mjs run --name friends-invite --resource light -- node tools/desktop-playtest/invitation.mjs` 跑实际大厅控件和模拟收发，覆盖重载、无关剪贴板内容和手动中继切换。它不开公网房，不能证明外网穿透。

玩家操作见[和朋友联机](../README.md#和朋友联机)。桌面大厅启动的中继只服务本机房间，不提供静态文件。开发版从仓库运行 `node.exe --import tsx tools/mp-server/src/embedded.ts`；发行版随包携带 `relay/node.exe`、`server.cjs` 及许可。保留整个目录。退出或取消时由 stdin EOF 收尾；房主进程退出不是房主权限转移。

| 方式 | 解析与排查 |
| --- | --- |
| 局域网 | UDP 37877 查询，响应只含大厅摘要。客户端按响应源 IPv4 和动态 TCP 端口连接。检查专用网络入站权限、同一子网及无线客户端隔离。只在自己电脑使用 127.0.0.1。 |
| 临时公网邀请 | 本地中继只监听回环。EM2 通过 [localhost.run](https://localhost.run/docs/security) 匿名 SSH，隔离用户配置和密钥，固定主机公钥；若已有指向回环地址且无凭据的 HTTP 代理（优先 `HTTPS_PROXY`，未设置时查 Windows 已启用的静态代理），仅把该 SSH 连接经它转发。EM1 通过 [Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)，按需校验并缓存固定版 cloudflared 到 `%LOCALAPPDATA%\ProjectEmpire\relay`，可用 `EMPIRE_CLOUDFLARED` 复用同一校验值的本机文件。两者均仅在房主主动创建时启动。邀请码含访客路径，不能进日志或截图。 |
| 固定公网服务 | 在单个常驻中继前做 WSS 反向代理并保留 WebSocket Upgrade；同房连接及重连必须回到同一进程。对局在内存中，重启中继不能续局。开发或打包前设 `EMPIRE_PUBLIC_RELAY=wss://你的域名/mp`（或根路径），包内 `relay/public.txt` 仅含公开地址，不放密钥。双方使用同一预设才可只填 6 位码。没有预设则不展示该选项。 |

**独立 Windows 中继**（不是嵌入式房主）。从源码根运行 `node tools/job-lock/cli.mjs run --name hosted --resource light -- node tools/mp-server/build-hosted.mjs <新的绝对路径.cjs>`。用已授权的管理通道把产物改名为 `relay.cjs`，和 [install-hosted.ps1](../tools/mp-server/install-hosted.ps1) 一起放在目标机 `%LOCALAPPDATA%\ProjectEmpireRelay`；核对两端 SHA-256，以该用户运行安装脚本并传 `-ExpectedHash <本地构建哈希>`。需要带内置 SQLite 且支持 DatabaseSync.isOpen 的 Node（已验 Node 24.15）。开机计划任务 ProjectEmpireRelay 以有限权限运行，绑定 127.0.0.1:8787，不提供静态内容。确认无对局后可用 `Stop-ScheduledTask -TaskName ProjectEmpireRelay` 停止；启动用 `Start-ScheduledTask`。首次安装拒绝覆盖已有任务。

只将已授权的 WSS 路径 `/mp` 映射到该回环服务。此服务面向桌面客户端，最多 40 个同时连接，无玩家账号或准入名单，知道入口者可尝试建房；不要公开管理入口。选用 Tailscale Funnel 时先查服务映射；本次副机独占 HTTPS 443 的 `/mp`，撤销前复核无其他服务共用，再在副机执行 `tailscale funnel --https=443 off`。不要用 MagicDNS 内网耗时代替公众体验。设置进程变量 `EMPIRE_TEST_URL` 为自有服务地址、`EMPIRE_TEST_EDGE` 为公网解析出的 IP（同网实测填 private），用 `node tools/job-lock/cli.mjs run --name relay-check --resource light -- uv run --script tools/mp-server/check_hosted.py` 验证 TLS、20 次往返、建房、加入、开战和掉线重连。此项是双协议客户端，不跑异地两台游戏的模拟。12 月 29 日副机经两个公网入口回连的中位往返分别为 341 / 328 ms，作为手动备用，不默认代替直连。

**联机复验**（[版本与兼容边界](./ARCHITECTURE.md#桌面联机与存档的版本边界)）：

- 草海六国：`node crates/empire-host/examples/grass_link/run.mjs` 启动本机中继与六个 Rust 客户端，核对六支胜利队、三对同盟、盟友标记隔离、第六席掉线恢复、解盟与宣战，并逐回合比对世界哈希。只测回环，不代替跨机与异地。
- `pnpm lan:check --portable`（长版加 `--long`）使用打包中继和本机两个进程。同一局先断真实 WebRTC 直连、切到中继，再切断并接回回环 WebSocket。记录切换前后各段的生效回合与命令耗时，不能仅凭最后世界一致认定恢复正常。此项不能替代外网双机。
- 保持 `EMPIRE_LAN_RELAY` 未设置，运行 `node tools/lan-check/cli.mjs`，自带编译与模拟队列。黑林 #1000 双端分队、下令与重连、同席冲突、托管与收回。加 `--long` 跑共管 20 分钟；另跑 `--escort`，三端检查同席护车请求、对方收不到标记、护送复运及实际卸货。
- 先构建调试客户端，再用 `node tools/job-lock/cli.mjs run --name lan-gui --resource gpu -- python -B tools/lan-check/native.py`。两个真实本机窗口在独立测试配置下走回环服务；实点信号、定位、静音与收回，切断副手连接后验证重连发令和相同回合世界。操作样本由脚本驱动，不是异地网络或两名真人。
- 双窗加 `--saver`，副手从实际菜单开启节能、失焦收令、断线重连和复焦后发令。另用 `node tools/job-lock/cli.mjs run --name lan-rescue --resource gpu -- python -B tools/lan-check/rescue.py --test-bin <同构建的empire-host单测程序>`，分别不加和加 `--saver`。一扇原生窗口用鼠标选侦骑、护车、重新通商；主控准备现场，另一无界面对手核对隔离与真世界。只给独立测试窗口投递应用激活消息；帧率只取完整的 5 秒段，不能据此推断真实设备功耗、拔插外设或系统休眠表现。
- 双机或分账户复核：`node tools/lan-check/cli.mjs --field-kit tmp/lan-field-test` 生成 Windows x64 测试目录。使用双方约定的私有中继与同一份测试目录；按[复核卡](../tools/lan-check/field-checklist.md)交互输入地址和房码，避免留在命令行历史。独立中继用 `pnpm mp:server`。短段、长局、异地、直连与故障恢复分开记录。
- 复核包本机自检：`node tools/job-lock/cli.mjs run --name lan-field --resource sim --threads 2 -- node --import tsx tools/lan-check/field-local.mjs tmp/lan-field-test 1`，末尾改为 `20` 跑长版。独立两进程、各 40 令、中断访客回环链路、恢复后实际移动、房主认输、验证双方全部回合。不要把这条本机测试当成不同物理机的结果。

真实大厅后端（不启窗口）：设置 `EMPIRE_LAN_TEST_LOOPBACK=1`，运行 `node tools/job-lock/cli.mjs run --name lan-room --resource compile -- cargo test -p empire-client --jobs 8 embedded_room_discovery_to_match -- --ignored --nocapture`。公网测试仅在获准对外开放临时测试房时单独运行，把过滤名换成 `temporary_public_invitation_to_match`，并显式设置 `EMPIRE_TEST_TUNNEL=localhost.run` 或 `cloudflare`；不要在日常验证里开启。两项检查都要确认实跑 1 项。

**P2P 与延迟**：便携包还包含 `relay/node_modules/` 中的 [node-datachannel](https://github.com/murat-dogan/node-datachannel) 运行依赖；开发版拉取后先执行 `pnpm install --frozen-lockfile`。双方仅在临时邀请且启用「优先直连」时尝试 ICE。上面公网大厅测试加 `EMPIRE_TEST_DIRECT=1` 会断言访客实际直连，不接受静默回退。

`node tools/lan-check/timing.mjs <模式>` 自动排队编译并运行黑林 #1000。复用本轮二进制加 `--built`。可选 `--warm 7500 --duration 42000`（毫秒），结果在 `tmp/lan-latency/`。不主动打开公网的模式：

- `local` 回环 WS；`direct` 两个本机助手走真实 RTC；`cut` 中途断开直连，验证切换回本机中继、补帧和恢复发令。
- `nat --delay 25` 在同一私网适配器模拟两个端口受限映射，单向附加 25 ms，只交换映射候选，验证两向转包计数；`jitter` 走双向独立注入 100–300 ms 延迟的 TCP 代理。

外部测试单独选用：`mapped` 只通过 Cloudflare STUN 获取真实映射后尝试本机回流（出口可能不支持），`public-direct` 用 localhost.run 信令后强制真实直连，`public-relay` 强制对战经该服务中转。后两项会临时开放独立测试房，探针结束时关闭。同机直连可能选中本地路径，不能当异地双机网速。

读数：RTT 采样保留首次及变化值；`ackMs` 是提交到本端在同步回合中看到该指令的时间，不含单位执行或上屏。游戏面板另报同步到网页显示机会的估算，非 GPU 呈现时刻。比较两端录像的共同前缀；默认 `hashKind=checkpoint` 是周期校验点，加 `--audit-worlds` 才逐回合算完整世界，另有末态实值，两种模式的耗时不能混报。推进速度是样本首末两次模拟更新间游戏时间与实耗之比，追帧可短时超过 1；还要看最长更新间隔与尾部延迟。

#### 同局对照传输字节数

每个连接独立协商，重连时重新协商。只有 WebSocket 升级响应和远端房间的欢迎消息都支持 V3，原生端才发送 `@turns:3`；否则沿用 V2、V1 或 JSON。V3 压缩空提交、重复校验值、选中单位编号和只变延迟的席位表；仍逐回合提交、回报真实校验、验证席位和指令。重连历史中每个行尾 `.` 只还原一个同速空回合，不重复上一道命令。

```powershell
node tools/lan-check/timing.mjs local --orders formation --wire 2 --warm 4000 --duration 30000 --audit-worlds
node tools/lan-check/timing.mjs local --orders formation --wire 3 --warm 4000 --duration 30000 --audit-worlds --built
```

- 黑林 #1000，双人对两 AI。`formation` 用本席侦骑和村民连续列队行军，核对两端相同回合、作者、单位、目标、阵形及整局共同前缀的逐回合世界哈希；每席至少两名成员在首次确认后沿一轴移动 0.25 格。改用 `--orders scout` 对照单骑低频发令。复用同一探针，交替重复并倒序换席；并行编译时可用 `--probe-bin <本轮探针副本>` 代替 `--built`。
- `--wire` 指定访客版本，房主使用另一个。回环代理仅在 V2 端移去 V3 可选响应头，不改 WebSocket 帧。按访客预热后首末发布取样，`wire.v2/v3.total` 是双向 TCP 载荷字节（含帧头、掩码，不含握手、TCP/IP 头），按两版各自字节总和算降幅。
- 将 `local` 换为 `nat --delay 25` 核对 RTC。此时上述 TCP 数字只代表本机助手连接；`wire.udp.total` 才是该局访客直连的双向 UDP 载荷（含 SCTP、DTLS 和 ICE，不含 UDP/IP 头）。按访客版本跨局分组，各组总字节分别除以总实耗秒、总游戏刻数（`summary.guest.gameMs / 50`）。`wire.udp.sizes` 只统计包长，不能单凭大小认定包内是确认还是数据。不能将本机回环降幅当作公网节省。
- 单测编码分布可用 `node tools/job-lock/cli.mjs run --name turn-wire --resource light -- node --import tsx tools/mp-server/probes/turn-traffic.mjs 5 v2 32 checkpoint mixed`。参数为每几回合发令、基线、选中数量、哈希模式、指令组合。它用真实中继和合成指令对比 1,200 回合及重连，不代表实战。
- `node tools/job-lock/cli.mjs run --name turn-history --resource light -- node --expose-gc --import tsx tools/mp-server/probes/turn-history.mjs` 用 72,000 回合、每 20/5/1 回合一道令，比 V8 回收后历史占用、编码期间采样峰值和重连编码毫秒，并逐份核对还原摘要。广播另测 2/8/32 个连接的编码 CPU；不计模拟和套接字，也不等同于整机内存或 CPU。

#### 联机实测：为什么直连流量没有减半

2026-12-26，同机黑林 #1000，V2 与 V3 同房。按上例各跑 6 场回环和单程 25 ms 双 NAT，每种网络各 4 场列队、2 场单骑，访客版本对半互换。7,911 个共同回合逐回合核对世界，1,066 条指令全部确认。只计预热后的流量：

| 计量位置 | V2 | V3 | 降幅 |
| --- | ---: | ---: | ---: |
| 12 场两版各自的 WebSocket 双向 TCP 载荷总和 | 555,370 B | 232,862 B | 58.1% |
| 6 场 NAT 按访客版本分组，RTC 双向 UDP 载荷 / 游戏刻 | 371.65 B | 310.81 B | 16.4% |
| 同一批直连流量 / 游戏刻，另估每包 28 B 的 IPv4 + UDP 头 | 486.23 B | 423.33 B | 12.9% |

别把回环和直连相加。直连时，提交、下行回合、哈希回报通常分三个时刻发送。V3 访客的 1,773 次回报里，只有 6 次和提交落在回环计量器的同一次读取里。**不能等下次发令再交重复哈希**：数值相同仍是新刻的校验。反例中双方上次都报 17，本次房主报 18、访客仍报 17；访客助手等候合包时断线，两端都漏掉告警，重连回放也不会补报。

**先查指令有没有错过封包。** 用 `node tools/lan-check/timing.mjs nat --delay 500 --orders formation --wire 3 --warm 8000 --duration 25000`，轮换 `--wire 2`、`--wire 3`，常态对照改用 `--delay 25 --warm 4000 --duration 30000`。探针报整段确认耗时；定位边界需另记发令、取令、计划截止和实际封包时间。对照只改本地取令顺序：等包时若轮到提交，在原定唤醒时先读指令队列再立即封包；进入等待前已到期则直接发。无需加包、改时钟或退回 V2。

在回环、抖动和双 NAT 共 30 场诊断中，等待期间发令、到实际封包后才交给网络客户端的次数从 114/1,537 变为 0/1,541（时间戳记在入队前，不能据此断定每条都能赶上）。只看默认周期校验、单程 500 ms、稳定 7 刻一回合的客席连续指令，3 回合内确认从 2/30 到 15/33；仍有指令因上一回合到达晚而需要第 4 回合。常态两席的确认中位数并非都降低。

**未采用的隔离试验：**

- 一份 30,000 刻存档的 857 条指令中，689 条带选择，选中数中位数为 4、P95 为 6。模拟双方每 45 刻各对固定 4 人下令，用 8 KiB 滚动字典再压命令，按每刻三枚单片数据包和一枚独立确认估算，UDP 仅再省 0.23%；这不是原存档的网络记录。
- 单条有序可靠 QUIC 流做本机单程 25 ms 对照，3 场预热后约 185 B/刻，计入估算包头约 311 B/刻，相对 V2 的每秒发包数反增约 10%，未涵盖穿透和信令。
- 双 NAT 单程 25 ms，V3 访客，默认周期校验，双方各选 5 人连续行军。只在独立助手进程设置 `delayedSackTime`，按默认、1、20、40 ms 顺序各测一局再倒序复测。8 局 768 条指令全部确认，UDP 分别为 310.72、334.46、316.24、305.04 B/刻。40 ms 仅低 1.8%，小于默认两局间的波动，不能据此保证弱网表现。

### Windows 桌面版

从仓库根目录运行。探针只需 Python 3 标准库，直接复用共享的 `target/debug/empire-client.exe`。改过客户端源码时运行一次 `pnpm desktop:build`。

**桌面冷编译。** `pnpm desktop:build` 走单编译队列、8 个 Cargo 作业，复用主树 target。需要定位耗时才加 `--timings`，读 `target/cargo-timings/cargo-timing.html`；无需清空 target。分开记录排队、Cargo 编译、收尾清扫；Cargo 的 Compiling 数不能当作 sccache 未命中数。对照前后用相同口径，不能把只编完 Bevy 的时间当作整个游戏构建时间。

桌面只启用实际需要的 Bevy 组件：WebView2 之外的建造标注仍用 Bevy 图像 UI。dev 的第三方运行库通常用优化 2，热路径保留 3，过程宏和构建脚本用 0；本仓各包的优化级别不变。不要给 `[profile.dev.package."*"]` 加统一优化等级，会覆盖构建脚本的设置；也不要把三方库都降到 1，Windows 下会使 bevy_dylib 超出导出上限。运行性能验收仍用 profiling。两棵树的 Cargo.toml 和 Cargo.lock 要同步，防止切换工作树后重建。

2026-12-19 Windows 实测：从首个依赖的 Cargo 指纹起点到 bevy 库生成，12-12 历史记录 687.6 秒，本次 327.9 秒。成功这轮完整客户端 Cargo 用时 8 分 44 秒，475 个编译单元均非 fresh，期间观察到 sccache 命中 40 次；不是完全空缓存 A/B。清扫后两次无改动构建分别为 7.84 秒、1.44 秒（均不含排队）。两次提权 WizTree 扫描中共享 target 分配空间 29.19 → 20.67 GB，含清退历史产物，不能推断每次新编译都能省这么多。

**历史试玩按需装载**：当前 LivingWard 直接读现役资产。旧版 game、casting 和 harbour 沿用 tools/desktop-assets/hearthford 下的启动脚本，按需生成单次视图，退出即回收。保留 dist/hearthford 下的场景配置、验收材料及**整个 .editions**（生成件硬链接、可变音频与清单独立快照、差异包、索引与校验）；单独备份 ZIP 无法还原。源文件只能按资产管线原子替换，不能原地改写共享内容。

- 老安装迁移：`pnpm demo:editions` 预览，`pnpm demo:editions -Action Archive` 新建并验证存档，不覆盖原件。`-Action Verify` 检查全部，`-Action Probe -Edition harbour` 试还原后清扫。
- `-Action Retire` 只预览，加 `-Apply` 才清退已封存且未变动的常驻版本。需重做旧版时，`-Action Restore -Edition harbour` 生成一份独立可写副本，不覆盖已有目录。

**圣盾 · 风磨渡试玩**：运行 `python -B tools/desktop-assets/hearthford/living_ward.py`，在 `dist/hearthford/LivingWard/` 双击 `Convoy.cmd`（护市守渡）、`Wharf.cmd`（沿街补仓）、`Oaths.cmd`（从二阶选誓约）或 `Crossing.cmd`（与标准 AI 争夺南桥头）。它们复用桌面客户端和正式资产，不是独立安装包。南桥头的三地争夺、控二守两分钟仅用于该入口。护市守渡从二阶开局，对手会先抢南岸。派兵守西驿与镇内旗位，按 D 坚守（再按恢复追击）。选商车右键西侧商驿，保住 1 条受护商路和 4,900 库存 100 秒；也可反攻，实控五区中的三区 390 秒。缺守时点右上王冠，再点账簿内的地区名定位。两套短局门槛均不写入正式地图。

用 `--check` 只核对开局与启动文件。要连同四个真实窗口一起回归，运行 `node tools/job-lock/cli.mjs run --exclusive --name hearthford-smoke -- python -B tools/desktop-assets/hearthford/living_ward.py --check --smoke`。脚本在后台静音启动，检查 HUD、横屏截图尺寸、模拟时钟、AI 席位与退出状态；不替代实际建造和胜负测试。

**战争迷雾与地表缓存复测**：在相同构建、资源和画质下比较，不把暂停截图当实战。启动参数用 `EMPIRE_GRAPHICS=high EMPIRE_MAP_SEED=1000 EMPIRE_SCENARIO=fog EMPIRE_AI=on EMPIRE_SPEED=1 EMPIRE_PROBE_INPUT=1 EMPIRE_PROBE_FPS=1 EMPIRE_GPU_PASSES=1`，各向平移约 1.28 秒；另测 `battle` 与上述四 AI 直到冻结前。取实际呈现总帧数 / 总时间。CPU 用进程树 CPU 秒 / 墙钟秒，另算每帧 CPU 毫秒。恢复种子并核对检查点。用 `EMPIRE_AI=off EMPIRE_FREEZE_AT=20` 看画面，检查树叶间隙、土路、施工、脚下阴影和视野边缘。不要手动清空用户配置或改变缩放。

- 默认缓存整冠最前层和静止镜头的地表材质，不缓存光照或玩家视野。镜头移动时地表走原路径；树木变动、路网变化或资产替换后重建相关层。每层附件按当前像素数 × 24 字节估算，另计驱动对齐。用 `RUST_LOG=info,empire_render::grove=debug` 看 `reuse` 和 `raster`。
- `EMPIRE_GROVE=0` 对照关闭两层；`EMPIRE_GROUND_CACHE=0` 只关地表。另可分开切换 `EMPIRE_FOREST_PACKING=0`、`EMPIRE_PREV_MIST=1`、`EMPIRE_PREV_CASTERS=1`。这些切换不是旧版二进制。低画质缺少预通道或布局不兼容时自动走原绘制。
- `EMPIRE_COMPUTE_THREADS` 控制 ECS 计算池上限，默认 4，0 用引擎默认。小地图 `EMPIRE_CHART_SAMPLE` 只量原生到 WebView 的消息字节，非联网流量。支持 BC7 的目标机可选 `pnpm desktop:package --bc --check` 和 `pnpm desktop:package --bc`，默认通用包不变。

**后期性能复测**：先编 `node tools/job-lock/cli.mjs run --name profiling --resource compile -- cargo build -p empire-client --profile profiling --jobs 8`，再设 `EMPIRE_PROBE_EXE=E:/rtx/target/profiling/empire-client.exe`，用 `--size 1920x1080 --env EMPIRE_OBSERVE=1 EMPIRE_MAP_SEATS=4 EMPIRE_SPEED=8 EMPIRE_FREEZE_AT=8000 EMPIRE_GPU_PASSES=1` 启动，冻结后取 60 秒的 `EMPIRE_GPU_PASSES`、`EMPIRE_RENDER_PHASES` 和 `EMPIRE_CPU_SPLIT` 的中位数。比较两个版本时只比 GPU 各通道：CPU 分段受后台编译影响，能差三倍。`prepare_views_acquire` 大，说明在等 GPU；小，说明 CPU 是瓶颈。`EMPIRE_GRAPHICS=high|medium|low` 会覆盖玩家存的画质档位，用来比较各档。

```powershell
$r = (python -B tools/desktop-probe launch --size 1280x720 --env EMPIRE_SCENARIO=economy EMPIRE_AI=off EMPIRE_FREEZE_AT=20 | ConvertFrom-Json).run
if (-not $r) { throw '未获得本次探针编号' }
try {
    python -B tools/desktop-probe --run $r shot economy
    python -B tools/desktop-probe --run $r stable --frames 8 --every 60
} finally {
    python -B tools/desktop-probe --run $r close
}
```

- 每局把 exe / DLL 复制到 `tmp/desktop-runs/<id>/`。探针用 `EMPIRE_WINDOW_BACKGROUND=1` 启动 debug 窗口，等 HUD 挂载和第一帧呈现后返回 `run`、`pid`、`hwnd`。两人同时操作时各传自己的 `--run`。
- `shot 名称 [--crop x,y,w,h] [--zoom N]` 和 `burst N --every 毫秒` 都用 PrintWindow。`stable` 返回左、中、右的连续帧差，`max` 是所有栏和帧对的最大值。
- `click x y`、`drag x1 y1 x2 y2`、`key H`、`resize 1920x1080` 均作用于指定窗口。点击和拖拽默认左键，可追加 `--button right` 测右键改令、取消和列阵。坐标从客户区左上角起算，单位是物理像素。`launch --scale 1.25` 设置界面缩放。
- 交互排查：调试版 `launch --env EMPIRE_PROBE_INPUT=1 EMPIRE_PROBE_TRACE=1`，操作后 `--run <id> feedback --last 8` 读取选中、框选、建筑预览、列阵线和末次订单回显。有变化才记录。按操作语义匹配（如右键用新增的 `echo.seq`），`(publishedUs - sentUs) / 1000` 是从投递松键或悬停到桌面渲染层拿到状态的毫秒数，两者取本机 Unix 微秒。不是模拟确认，也不含屏幕显示延迟。
- 移动机位计时：`profiling` 对客户端和 `empire-client-core` 同时保留后台窗口探针，发行版不变。查采样窗口内的 `EMPIRE_INPUT_FRAME`：平移看 `camera` 实际位移，推拉看 `zoom` 的范围（战场正交镜头为可见高度，单位格）。只有按键或滚轮投递记录不能证明镜头动过。旧构建若只记录正交倍率，居中推拉时倍率可能一直是 1。
- 大厅实测：调试版 `launch --env EMPIRE_PROBE_INPUT=1 EMPIRE_PROBE_LOBBY=1` 可在后台从选图进入对局。不要同时指定直达场景、地图、内容表或 `EMPIRE_LAB_SECONDS`；读写的是本次 WebView2 临时目录内的开局设置。
- 画面响应对照：默认只让透明 WebView2 界面使用软件合成，3D 仍用显卡。若要对比帧率与交互延迟，启动前设置 `EMPIRE_WEBVIEW2_GPU=1` 可恢复 WebView2 默认合成；不同模式并测请使用各自的 `EMPIRE_WEBVIEW2_DATA_DIR`。
- `EMPIRE_SCENARIO` 支持 `opening` 开局、`economy` 采集施工、`battle` 双方交战、`town` 城堡时代城镇、`fog` 已探索地形与记忆建筑。场景使用固定种子和开局镜头。
- `EMPIRE_AI=off` 停用 AI 决策。`EMPIRE_FREEZE_AT=N` 发布第 N tick 后暂停模拟，渲染继续更新，可在日志中查 `EMPIRE_FROZEN tick=N`。
- `EMPIRE_LAB_FOCUS=x,z` 将镜头对准地图坐标。`EMPIRE_HUD_REVIEW_SELECT=town_center`（或 `villager`）让 HUD 展示本地玩家该类型实体的指令卡。
- `pnpm qa:desktop` 每局冻结后依次检查 1280×720 和 1920×1080，共十组。每组要求日志无 ERROR、三栏帧差均 < 0.3、HUD 已发布该尺寸的点击区域、帧率 ≥ 60 FPS。
- `EMPIRE_PROBE_FPS=1` 每秒记录主窗口交换链呈现帧数。QA 在冻结和 HUD 就绪后统一预热 3 秒，再用两个连续区间的总帧数除以总时长。`pnpm qa:desktop --min-fps 90` 可指定其他门槛。
- `pnpm qa:desktop --scene battle --size 1280x720` 只查一格；`--failed [报告路径]` 复查失败项，默认读最近全量报告，可与场景及尺寸取交集。加 `--plan` 只列出实际集合，不占显卡。全量别名 `tools/qa-desktop/out/report.json`、`overview.png`，定向别名 `focused.json`、`focused.png`；每次有独立编号，抽验不覆盖全量。
- 帧差超标保留峰值前后帧与热图。`pair` 从 0 编号；`share` 是全图抽样通道绝对差占比，`gateShare` 才指向超限栏原采样贡献。热点和 HUD 矩形提供位置线索，不证明原因。手工 `stable` 加 `--evidence-at 0.3`，或 `0` 强制留图。程序、检出输入和运行资产指纹用于提示过期，不是全资产内容哈希或构建证明。
- `pnpm qa:play` 复用调试版，1280×720、缩放 1。`--scene lobby`：从黑林隘道 #1000 开战，先验整备期间停在 tick 0、放行时出生地已有地面（`opening.png` 和报告的 `opening`），再验时钟推进、村民框与含斥候的大框（军事优先）、右键移动与改令、房屋地基和木材扣减，最后暂停快存、推进、暂停读档并复存核对 tick、状态哈希及检查点。`--scene market`：独立 `market_street` #813 点击市场买木材，核对订单、库存、报价和黄金净支出；期间可能有被动收入。加 `--plan` 不启动客户端。
- 交互检查通过窗口定向消息操作，每轮独立 APPDATA 与 WebView2 配置，不使用玩家存档。优先使用带原生扩展的 Python `msgpack`（缺失时回退到 pip 随附版本）。`tmp/desktop-playtest/<id>/` 保存报告、截图和私有快存，报告链接探针日志。视口或 UI 变化须重核坐标；反馈时间是输入释放到发布帧，不是显示延时。
- dev 配置只给本仓 crate 留行号表（panic 和回溯照样带文件与行号），依赖不带调试信息。客户端 PDB 从 527 MB 降到 129 MB，Bevy 动态库的 PDB 从 1.6 GB 降到 78 MB；改一个渲染文件后的增量编译从约 21 秒降到 10–15 秒。要用调试器逐变量查看时，临时在命令前加 `CARGO_PROFILE_DEV_DEBUG=full`，查完再去掉。这样做会让整个工作区重编一遍，要先和另一线程错开。
- 独立工作树首次运行 `pnpm install --offline --frozen-lockfile --config.package-import-method=hardlink`，再运行 `pnpm verify:fast`。新机首次安装去掉 `--offline`。同一卷上的工作树共用 pnpm 存储中的包文件，各自保留 `node_modules` 和指向本树源码的链接。

## 1. 浏览器版 · 游戏内神模式调试台（`F9`）与 5 大一键沙盒场景

在开发服 `http://127.0.0.1:5173/` 中，**平时界面 100% 保持纯净**；按键盘 **`F9`** 或在 URL 添加 **`?dev=1`** 即可展开右上角「神模式极速调试台」：

### 一键直达 URL（推荐贴在浏览器书签或传入 `qa:visual`）
| 场景 | 直达 URL | 核心用途 |
| :--- | :--- | :--- |
| **八文明大阅兵** | `http://127.0.0.1:5173/?scenario=civ_parade&dev=1` | 同屏检阅全部 8 个文明的阵营色、城镇中心、民居、城堡、大学、奇观、攻城器与 8 种专属精锐 |
| **高低坡与浅滩行军** | `http://127.0.0.1:5173/?scenario=slope_march&dev=1` | 4 级高程阶梯坡 + 河道双木桥浅滩，6 种兵来回巡逻，专验贴地、斜坡选区圈、坡度俯仰、平滑转向与射线点击精度 |
| **城堡攻防战** | `http://127.0.0.1:5173/?scenario=siege_battle&dev=1` | 冲车、投石车、骑士、弓手、僧侣进攻山堡与双塔，专验溅射伤害、最小射程、抛射物、治疗、圣物抢夺与团战 FPS |
| **采集微操压测** | `http://127.0.0.1:5173/?scenario=eco_stress&dev=1` | 8 名村民开局同时伐木/采矿/浆果/建房/种田，专验采集循环与飘字反馈 |
| **上帝视角 AI 观战** | `http://127.0.0.1:5173/?scenario=ai_watch&dev=1` | 全图亮视野高倍速观看 `grandmaster` vs `hard` AI 完整运营与团战 |

### `F9` 调试台能力清单
- **资源与时代**：一键 `+1000` / `+5000` 全资源，秒切黑暗/封建/城堡/帝王时代（实时触发建筑外观演进）。
- **规则开关**：`秒建秒训 (Aegis)`、迷雾切换（`正常迷雾` / `已探索` / `全图视野`）、清除当前选中目标。
- **时间与录像**：`暂停 / 1× / 4× / 8× / 16×` 倍速、`+1 Tick` / `+20 Tick` 逐帧单步、**一键导出确定性录像 JSON**（可直接丢给 `pnpm replay:doctor`）。
- **点地刷兵/建筑笔刷**：任选注册表内任意单位/建筑/圣物 + 选我方/敌方/自然，左键战场瞬间刷出，右键或 `Esc` 退出。
- **3D 调试叠加层**：按需勾选 `寻路折线 (Waypoints)`、`射程与最小射程圈`、`阻挡/浅滩/高程格 (E0~E5)`、`鼠标三维射线坐标 (wx, wy, wz)`。

---

## 2. 分项工具

### A. 日常快测与视觉巡检
```powershell
# 1. 先预览再执行；在共享工作树只检查本轮路径
pnpm verify:fast --only packages/client/src/ui --plan
pnpm verify:fast --only packages/client/src/ui

# 2. 多线工程体检；--fast 是附加验证，不是更快地列出状态
pnpm squad:status
pnpm squad:status --fast

# 3. 自动化无头 Chrome 多分辨率视觉巡检（1280x800 + 1024x768 + 0 报错/0 溢出断言 + 拼图）
pnpm qa:visual
pnpm qa:visual --extra-scenarios civ_parade,slope_march
pnpm qa:visual --only main,siege_battle           # 仅检查 1280×800 主界面和攻城战
pnpm qa:visual --only main,villager --no-overview # 保留逐场 PNG 与报告，跳过拼图

# 4. HUD 图标审片（需 pnpm dev）：按游戏内方式渲染蒙版图标（19–56px · 暗影/亮地形/选中态），与 Glyph v2 样板并排
node tools/icon-review/cli.mjs --set buildings                 # 输出 tools/icon-review/out/buildings.png
node tools/icon-review/cli.mjs --set units --names villager,archer,knight
node tools/icon-review/cli.mjs --pilot --names town_center,knight   # 与 6 件样板逐尺寸对照
node packages/assets-gen/export-glyphs.mjs                     # glyphs/*.svg → ui/generated 128px + hud 160px 白色蒙版

# 5. 固定机位真机性能基线（golden_town / siege_battle / epic_late_war，1×/4×，out/<tag>/profiling.json）
node tools/qa-visual/golden-audit.mjs --rounds 3 --tag <tag>
node tools/qa-visual/golden-audit.mjs --rounds 3 --scenes epic_late_war --require-quiet   # 机器忙则判失败
```

#### 性能基线的可信度规则

- **默认自起私有 Vite 服**，测的是本检出的工作区；`--reuse-server http://127.0.0.1:5173/` 才复用共享开发服（它可能在跑别的会话未提交的代码）。
- **同一检出同时只跑一个审计**：`out/.golden-audit.lock` 排队，进程退出的锁会自动回收。
- **每轮计时前检查后台 CPU**：超过 `--max-background-cpu`（默认 `0.2`）就最多等 `--quiet-timeout` 秒（默认 180）；仍忙则该轮记为 `contendedRounds`，加 `--require-quiet` 时判失败。其他会话的 Blender、`balance-lab`、另一个无头 Chrome 都会让同一份代码的帧率相差一倍。
- **报告写明测的是什么代码**：`dirty`/`dirtyFiles`（未提交的运行时源码）与 `staleLibraries`（`contracts`/`math`/`data`/`sim` 的 `src` 比 `dist` 新，浏览器加载的是旧库代码，先跑对应包的 build）。
- **看 `cpuBusyMs`，别只看 FPS**：帧间隔会对齐到显示器刷新周期（如 4.17ms 的整数倍），FPS 很粗。`cpuBusySpread` 超过 15% 的场景记为 `noisy`；少于 3 轮时，25% 以内的差异都在噪声范围内。
- **比较两个版本**：分别用干净检出（`git worktree add --detach <dir> <commit>`，`pnpm install` 并构建四个库）在同一时段交替跑，不要拿历史报告直接对比。

#### 浏览器城堡攻防快验

```powershell
pnpm desktop:run --scenario siege_battle           # 浏览器沙盒：城堡攻防，不是 Bevy 场景
pnpm qa:combat                                    # 实机下令并批进 240 tick
pnpm qa:combat --url http://127.0.0.1:18787/       # 用正在运行的浏览器版静态服验同一场
pnpm qa:combat --realtime                         # 以 1× 速度复验，对照最终哈希
```

快验按需构建并复用浏览器版客户端。Chrome 使用独立测试配置，从固定种子进入沙盒，关闭背景音乐并保留战斗音效。工具用键鼠给开场选中的单位下达攻击移动指令。每推进 20 tick，等战场画面接收新状态后再推进下一批。报告记录双方可见战损、局面哈希和耗时。双方均出现战损且页面、WebGL 和战场画面检查通过才返回成功。默认 240 tick 相当于 12 秒游戏时间。

`--only` 可选 `home`、`main`、`villager`、`narrow`（1024×768）、`lobby`、`techtree` 和 `--help` 列出的沙盒 ID。每次运行的截图清单、FPS、溢出和错误数见 `tools/qa-visual/out/report.json`。其中 `drawCallsPerFrame` 与 `peakDrawCalls` 是游戏画布在采样窗口内每个完整显示帧的 WebGL 绘制调用均值和峰值，缺少样本时为 `null`。默认另生成 `overview.png`。

巡检同时检查玩家看到的画面。战场与沙盒出现结算或意外弹窗、启动画面仍在遮挡时，该项标为 `FAIL` 并保留现场 PNG。`home` 检查主页入口（遭遇战 / 快速开始 / 文明百科 / 沙盒阅兵场 / 游戏设置），`lobby`、`techtree` 检查各自的弹窗和八文明入口。`civ_parade` 按当前玩家可见的存活单位或建筑统计八个不同文明，报告列出各文明的实体数。`villager` 实际点击闲置村民与建造按钮，核对三维预览及 Escape 取消，再右键资源，等待同一村民对该资源采集并在面板显示背货。

同组首屏启动超时，首项记为 `FAIL`；后续依赖该页面的项目记为 `SKIP`（`startup timeout; skipped`），独立页面继续运行。报告分别统计三种结果，整体仍返回失败退出码。运行 `node --test tools/qa-visual/*.test.mjs` 可复查语义断言与超时归因。

### B. 数据体检、数值平衡与内容脚手架
```powershell
# 1. <1 秒静态扫描内容包：引用完整性、科技 DAG 环检测、文明禁用死链、manifest 模型/图标缺口
pnpm data:lint
pnpm data:lint --strict

# 2. 查特攻泄露、兵种性价比、封建／城堡对位、破拆时间与经济回本
pnpm balance:lab --mode audit --budget 1000
pnpm balance:lab --mode matchups --budget 1000
pnpm balance:lab --mode matchups --budget 600 --units militia,spearman,archer,skirmisher,knight,imperial_camel

# 八文明同图发育，比较闲置率、繁荣档位、政策与实际升代时间
pnpm balance:lab --mode civ-economy --ticks 1800
pnpm balance:lab --mode civ-economy --ticks 7200 --workers 8 --difficulty grandmaster --json "$env:TEMP/empire-economy.json"
pnpm balance:lab --mode all

# 3. Zod 校验通过的新单位/建筑/科技/地标声明脚手架
pnpm pack:scaffold --kind unit --id royal_halberdier --name 皇家戟兵 --age castle
pnpm pack:scaffold --kind building --id frontier_outpost --name 边疆哨所 --age feudal
pnpm pack:scaffold --kind tech --id steel_stirrups --name 精钢马镫 --age castle
```

经济实验默认使用 `standard`，可选 `casual`、`standard`、`hard`、`grandmaster`。闲置率按全程闲置农工 tick 除以存活农工 tick 计算。升代列记录实际到达的游戏秒数，尚未到达时 JSON 为 `null`。用 `--workers 1` 串行复查，Markdown 和 JSON 均按文明 ID 排序，运行耗时输出到 stderr。

### C. 确定性录像诊断与多文明 AI 竞技场

#### 桌面演武台：短测、换边、定位到实机

双击 `tools/sim-arena-rs/lab/open.cmd` 或在根目录运行 `pnpm sim:lab`。不启动 Bevy 即可使用桌面原生规则和迷雾下的 AI。构建和对局自动排队，队列、编译、模拟与校验分别计时。无需另开一轮手动游戏。

```powershell
pnpm sim:lab                                              # 黑林、双河各换边；4 局 × 5 分钟
pnpm sim:lab ford --verify --check                         # 护市守渡：7 种打法、独立重放、检查错令
pnpm sim:lab duel --seeds 2 --workers 8 --profile          # 两张地图，1207 / 1304，每种开局正反两局
pnpm sim:lab duel --civs aegis_kingdom,xuanyao_dynasty --levels standard,hard --map twin_river_crossings
pnpm sim:lab ford --case escort --at 02:35                 # 实机暂停打开，按 P 继续
pnpm sim:lab ford --case escort --at 3100 --focus 43,46 --zoom 16 --shot tmp/escort.png
pnpm sim:lab duel --map blackwood_pass --case blackwood_pass-1207-a --at 10:00 --view 1  # 离线全 AI，按 playerId 看指定席的迷雾
pnpm sim:lab custom --config match.json --registry registry.json --tape manual.json
```

- 默认输出 `tmp/sim-lab/latest.html`（本地独立战报）和 `latest.json`，下次滚动覆盖。终端区分本轮滚动文件和命名留存的写入量（不含共享编译缓存）。点「对局总览」的高亮数字或筛选事件可定位。点时间轴左侧的时钟复制本地链接（局次、时刻、筛选和视角），重开无需重跑；旧链接与新战报的局名或终局哈希不符时不会误跳。地图为抽样示意，单位位置量化到 ¼ 格，非录像。空格播放、方向键切事件，普通内置开局可复制实机命令。滞留指移动或返程中连续 20 秒采样未推进半格；点总览的「滞留」优先定位局部峰值（每 5 秒采样，同一方在同一片 3×3 格至少 3 个同时滞留）。停工、滞留、短时间往返改令和同格战损只是线索。`--check` 只把明确失效的非单位护卫目标和未走完的外部指令带判为失败。
- `--at` 接受分:秒或整数 tick（20/s），从当前代码重算，按真实模拟存档交给调试版客户端，核对 tick 和哈希；不恢复历史特效或后续外部操作。`--shot` 在后台取景，不含独立 WebView，指定未使用的 PNG 文件名。临时存档用完自动释放。交互观察不占着编译队列。客户端缺失或版本不符时：`node tools/job-lock/cli.mjs run --resource compile --name lab-client -- node tools/build-cache/cargo.mjs build --jobs 8 -p empire-client`。
- `quick`、`duel`、`ford` 默认分别到 6,000 / 72,000 / 9,400 tick；提前终局即停。换边时难度跟随文明；未决不算平局或胜场；达到 10 分钟的未决局可直接跳到最后 5 分钟检查地权变化和损失。可用 `--case` 选局、`--ticks` 缩短、`--interval` 调位置采样；`--no-html` 不做地图帧，仅滚动写 `batch.json`。`--profile` 列出模拟阶段成本和峰值所在时刻，不代表实机帧率。大规模断点续跑仍用下节联赛。
- `ford` 读取 `dist/hearthford/LivingWard/convoy.json` 及相邻的 `convoy.registry.json`。没有本地小镇时自动使用内置 5.3 KiB 开局样本、当前桌面注册表及局部胜负配置。临时展开的地图和注册表用完即清，不改正式规则。自定义指令带是按 tick 递增的 `[{ "tick": 80, "commands": [...] }]`，相同 tick 合并一组，只填外部输入，不要重复录制 AI。

```powershell
pnpm sim:lab --save before --trace --verify                 # 明确留一份命名基线和压缩双方指令
pnpm sim:lab --against before --repeat                      # 同开局，AI 自主重跑两次，再对照旧版
pnpm sim:lab --fixed before --against before --strict       # 不跑第二套 AI，复用录到的双方指令
```

`--save` 保留命名摘要，不覆盖旧名；`--trace` 才另外保留 gzip 指令带。`--fixed` 只运行到录制实际末帧，须使用原模式、地图、种子、席位和外部操作。`--verify` 独立重放本次真实双方指令，核对录像里的每个校验点及末态；`--against` 显示最早不同的**校验点**，不冒充精确分叉 tick；`--strict` 要求校验点、终局时刻和哈希一致。需要逐 tick 检查冻结 TS 规则时，仍使用 `tools/sim-parity`。

#### 桌面竞技场：从整轮联赛定位到一局

**先分清你在量什么。** 默认 600 tick 仅 30 秒；下方 180 tick 的 A/B 示例只验证工具和输出，不判断胜负平衡。真正测难度时，按[赛程生成器](../tools/sim-arena-rs/src/cli/schedule.rs)把同文明镜像与八国换边分开。记录提交、内容、起始种子、局长、席位与重放抽样，使用未占用的输出目录。

[原生竞技场](../tools/sim-arena-rs/src/cli.rs)一般抽查编号 0、1000、2000……，`--cycle-maps` 另查每轮首局，`--verify-all` 逐局核对。要核对指定局，保留赛程参数，另加 `--fixture <从零开始的编号>` 并换新输出目录。只重放指令不等于复跑 AI。

**频繁调参先固定程序。** 用新的空目录构建一次，之后只排模拟队列。固定版按清单核对 exe 摘要，不会自动吸收后来的源码或内容修改；换引擎时换目录。只试内容用完整桌面包，不要传局部补丁。下例在 PowerShell 执行：

```powershell
pnpm sim:arena:rs --prepare tmp/tune/bin
$arena = @('--prepared', 'tmp/tune/bin', '--desktop', '--workers', '8')
# 13 组 × 3 距离 × 换边。每场用正式攻移、战斗与指令重放；不跑经济与战略决策，不计入联赛胜率。
node tools/sim-arena-rs/run.mjs @arena --min-workers 2 --encounters tools/sim-arena-rs/encounters.json --out tmp/tune/contact
# 56 局自主 AI 开局，各 600 刻；测开局，不按比分猜整局胜者。
node tools/sim-arena-rs/run.mjs @arena --round-robin --matches 1 --max-ticks 600 --out tmp/tune/open
# 6 轮 × 56 局同池；每 8 局种子加 97，下一轮首种加 679。地图按轮轮换。
node tools/sim-arena-rs/run.mjs @arena --round-robin --cycle-maps blackwood_pass,twin_river_crossings --matches 6 --seed 1000 --max-ticks 216000 --endgame --out tmp/tune/base
# 在副本里改数，再用原赛程和新目录重跑。这里不改文件可验证全部复用。
Copy-Item -LiteralPath packages/data/src/packs/desktop/content.json -Destination tmp/tune/trial.json
node tools/sim-arena-rs/run.mjs @arena --reuse-from tmp/tune/base --trial-pack tmp/tune/trial.json --out tmp/tune/test
pnpm sim:diff tmp/tune/base tmp/tune/test
pnpm sim:lab duel --prepared tmp/tune/bin --trial-pack tmp/tune/trial.json --verify --repeat --no-html --out tmp/tune/duel
```

**要反复打到终局**，Windows x64 可把上面的第一条改成 `pnpm sim:arena:rs --prepare tmp/tune/bin --pgo`。需要当前 Rust 工具链的 `llvm-tools-preview`。先编译带计数的程序，在黑林和双河用独立种子各打 8 局，再按实际走得最多的代码路径为本机 CPU 优化重编。训练不参与联赛，不改变对局输入。首次准备比较慢；训练、编译、排队分开记在 `build.json`，后续只用 `--prepared`。不要把本机优化版拷到另一型 CPU。

**PGO 不要按改参次数重编。** 一次性训练路径会改变每个依赖的 Cargo 指纹。这两次编译不自动启用共享 sccache；各自在归还编译名额前，锁住目标平台的 release 目录，核对本次参数与指纹，整批检查通过才回收匹配的私有编译单元。日志 `generate retired` / `use retired` 是实际数量，显示 0 时先核对 Cargo 目录布局。训练结束另收回计数文件和插桩版，保留指定目录里的程序和清单。反复改文明时只换 `--trial-pack`。

**边调边跑**：长赛把 `--workers 8` 换成 `--background`，默认占 6 路；所有后台赛合计也不超过 6 路，给不指定并发的 `--encounters` 留 2 路模拟名额。若同时编译（8 路）和跑实机（2 路），后台总计控制在 4 路（如 `--background --workers 4`），否则整机 16 路用满，短测仍须排队。输出目录要分开。不能越过独占任务或抢已分配的资源；不要在固定并发测速中使用。

- 演武台试调镜像只用原程序和同一份 `--trial-pack` 续打；常规镜像的格式不变。实机暂停取景 `--at` 使用工作区和已编客户端，不传 `--prepared` 或 `--trial-pack`。对冲报告的 `trialPackDigest` 标记试调内容；未试调为 `null`。
- `--min-workers 2 --workers 8` 允许排到时按空位一次分配 2–8 路，运行中不再伸缩。短战 `--encounters` 未指定并发时默认如此；普通联赛和显式指定 `--workers` 仍默认固定，测速两边用相同固定值。后端 `--min-threads` 仅供能按实际租约限流的模拟工具使用，不给固定并发的进程套这个参数。
- `--reuse-from` 只接受已完成、流水摘要一致、相同程序和赛程的桌面批次。仅改开局资源、开局单位、文明修饰器或本席机制、禁用项、牲畜费用时，重算该文明在任一席位的局。全局兵种、科技、专属清单及无法证明局部的变化均重算全批。正式复验用新目录，不带复用。竞技场可把已完成的试调目录传给 `--trial-pack`，按流水内保存的包复现，不依赖被改过的文件。
- `timing.json` 的 `runner.queueMs`、`runner.buildMs` 是排队和构建；`wallSeconds` 为进程内准备、对战与汇总，`elapsedSeconds` 只计对战批次（含抽查）。`liveWorkerSeconds` 与 `replayWorkerSeconds` 是各线程用时之和，不是墙钟。`completedThisRun`、`ticksThisRun` 只算本轮新局，`reusedGames` 已含在 `resumedGames` 中；重放量另看 `replaysThisRun` 和 `replayTicksThisRun`。诊断 `--profile` 内的 `aiSpans` 划分视野投影和决策，不能再加到总时长中。

```powershell
# 相邻一组：3 轮 × 8 文明，黑林/双河交错，90 分钟上限。另两组换参数与输出目录。
pnpm sim:arena:rs --desktop --ladder casual,standard --mixed-ladder --matches 3 --max-ticks 108000 --workers 8 --out tmp/ladder/casual-standard
# 八国对位：28 对 × 2 个席位方向 × 6 轮。局长、地图、种子应与所复测的联赛记录对齐。
pnpm sim:arena:rs --desktop --round-robin --matches 6 --max-ticks 108000 --workers 8 --out tmp/league/round-six
```

**以下只做短测**：

```powershell
# 8 文明 × 7 个对手 × 3 轮，含换边。输出目录要新建；中断后用 --resume。
pnpm sim:arena:rs --desktop --round-robin --matches 3 --max-ticks 180 --workers 4 --out tmp/league-a
pnpm sim:arena:rs --desktop --round-robin --matches 3 --max-ticks 180 --workers 4 --compact --out tmp/league-b
pnpm sim:diff tmp/league-a tmp/league-b --assert-identical
pnpm sim:arena:rs --desktop --round-robin --matches 3 --max-ticks 180 --fixture 157 --out tmp/game-157
pnpm sim:arena:rs --out tmp/league-b --resume
```

- `sim:diff` 按原场次编号配对，不依赖并行完成顺序。赛程、种子、双方文明与难度、地图和时限须可比。分别报整条记录、终局哈希、胜负、时长和回放凭据变化。出现差异时给出编号最小的一局、首次可见人口/库存差异的**共同采样点**（不是精确分叉 tick），以及复打参数。加 `--json` 取结构化报告。输入不可比或损坏返回 2；加 `--assert-identical` 时不一致返回 1。只在同路数、全新批次、结果及凭据完全相同才显示批次速度比，不把续跑当加速。
- `--fixture` 从 0 编号，保留原轮数、座次、地图和种子序列；即使原先不在抽查点，也强制用新世界实跑命令录像核验。默认至多 8 路；有新结果时定期报进度和剩余时间估计。
- 默认明文兼容旧工具；`--compact` 将流水和有序结果写为 `checkpoint.jsonl.gz`、`games.json.gz`，摘要与计时仍是 JSON。每条流水为独立 gzip 成员；续跑自动识别格式、校验原程序和输入身份。中断的尾记录会补跑，完整但 CRC 错误的记录会报错，不自动丢弃。汇总只保留计数和每局文件位置，不常驻全部战报。
- `sim:bench` 用两份已构建的 Windows 竞技场 exe 做交错 A/B（CPython ≥3.11）。在各版本构建后，先将 `E:\rtx\target\release\empire-sim-arena.exe` 分别复制到下方两个位置。它独占队列、禁止续跑，每轮校验程序摘要、路数、完整局数、解压后战报和汇总 SHA-256，相同才给速度比。程序启动和写盘算在内；CPU 时间、峰值工作集只计竞技场进程，文件大小指四份结果的逻辑字节。每轮结果与 `bench.json` 留在指定新目录，失败也不覆盖。用 `--compact-after` 可单独测新版开启压缩的代价。

```powershell
pnpm sim:bench --before tmp/perf/base.exe --after tmp/perf/new.exe --rounds 5 --workers 2 --out tmp/perf/ab -- --desktop --matches 2 --max-ticks 3600
# 全终局验收示例：同规则、同内容、56 局全部从头打完。两轮顺序为旧新、新旧。
pnpm sim:bench --before tmp/perf/base.exe --after tmp/tune/bin/empire-sim-arena.exe --rounds 2 --workers 8 --require-finished --min-speedup 5 --max-seconds 31.5551 --out tmp/perf/endgame -- --desktop --endgame --round-robin --matches 1 --max-ticks 216000 --seed 1000
```

`--require-finished` 拒绝任何超时；`--min-speedup 5` 要求两侧耗时中位数之比 ≥5（耗时至少降 80%），`--max-seconds` 另限新版中位秒数。示例中的绝对值取自同机原版 157.78 秒，换机器要重新定标。门槛不满足会返回非零并保留计时报告。不能拿改过兵种、地图或 AI 的版本与原版做逐字节测速。

#### 批量调数值与算法回归

用 `pnpm sim:batch` 跑几千到几万局。相邻两局共用一个种子并交换席位，种子决定战术布阵或 RTS 地图。兵种实验里 A、B 分别是 `--units` 的第一、第二项。两方均按预算取整，每方至少 1 名、最多 20 名。快速和正式两种交战模式使用相同的阵型、单位和基础数值。

| 模式 | 每局怎么跑 | 看什么结果 |
| --- | --- | --- |
| `skirmish` | 平地单目标逐兵交战，按接敌、装填和命中事件推进 | 数值变化的方向、候选参数敏感区。省略寻路、碰撞、冲锋和架枪等机制，带溅射等不支持的兵器会提示切换引擎 |
| `engine` | 真实 `SimEngine.step()`，两军进行平地攻移 | 正式移动、碰撞、伤害和弹道共同作用后的换边结果 |
| `rts` | 两文明在 64×64 开阔平原随机图上，用相同难度的真实 AI 经营、争夺目标，直至正式结算或达到上限 | 战略 AI、经济和胜利机制。20 tick 为 1 游戏秒，36,000 tick 是 30 分钟 |

```powershell
# 1 万局兵种快筛，并在相同赛程里抽 32 局与正式引擎核对
pnpm sim:batch --matches 10000 --units spearman,knight --budget 1000 --calibrate 32 --json tmp/batch/base.json

# 只在内存中将骑士设为 180 HP；比较逐项胜负、时长和生还数
pnpm sim:batch --matches 10000 --units spearman,knight --hp knight=180 --compare tmp/batch/base.json --json tmp/batch/variant.json

# 同一对阵与数值，2,000 局改由真实引擎逐 tick 跑，8 线程
pnpm sim:batch --mode engine --matches 2000 --units spearman,knight --hp knight=180 --workers 8

# 检验 AI 改动：两边同难度、两张图各换边，允许自然结束；扩大赛程可增加 --matches
pnpm sim:batch --mode rts --matches 4 --ticks 36000 --difficulty standard --seed 202611 --workers 4

# 从标准开局一直跑到官方胜利；每个种子换边，所有局均须正式结算才出报告
pnpm sim:batch --mode rts --until-victory --matches 1000 --workers 8 --seed 202611 --json tmp/batch/official.json

# 定位单处变化：门洞通过率、迷雾情报下的补兵决策、单组兵种参数
pnpm sim:quick nav
pnpm sim:quick ai
pnpm sim:quick combat --units spearman,knight --hp knight=180
```

报告单列正式胜负、到时领先与同分。小队交战到时比较剩余总血比例，RTS 到时比较引擎积分。RTS 的 `timing.officialMatchesPerSecond` 按收到 `game_over` 的局数除以整批耗时，分母包含打到上限仍未结算的对局花费的时间。小队生还数按单位计，RTS 含村民、不含建筑。同一命令使用当前工作树源码，修改算法或数值后可立即重跑。`--compare` 检查种子、局数、时限、模式、对阵等条件是否一致，允许 HP、工作线程数或代码变化；不同模式用 `--calibrate` 逐局比对。若快模与引擎在临界点给出相反方向，以引擎结果评估平衡。

快模默认抽取最多 16 局对照正式引擎。反向获胜的数量、生还误差及可复现的差异样例都会输出。`--calibrate 0` 可单独测快模吞吐。批次计时从规则初始化到所有 worker 汇总，命令启动和额外抽查耗时另计。JSON 保留每类结果的首个索引 `summary.firstIndex`。要复现第 i 局，可将 `(起始种子 + floor(i/2)) mod 2³²` 作为 `--seed`，按同样配置跑两局。偶数索引对应 A 在西，奇数索引对应 A 在东。需要逐 tick 哈希、命令录像或经济遥测时，使用下方的 `sim:arena` 与 `replay:doctor`。

长赛程可以分机器或分时段运行。下面两条模拟命令共覆盖 10,000 局，各自处理 5,000 局；两台机器使用同一份仿真源码、锁文件和 Node 版本。某片中断只需重跑该片。收齐报告后执行合并命令，工具校验源码指纹、赛程连续性和计数，重复、缺失或配置不一致的分片均会报错。

```powershell
pnpm sim:batch --mode rts --until-victory --matches 10000 --shard 1/2 --json tmp/batch/p1.json
pnpm sim:batch --mode rts --until-victory --matches 10000 --shard 2/2 --json tmp/batch/p2.json
pnpm sim:batch --merge tmp/batch/p1.json --merge tmp/batch/p2.json --json tmp/batch/combined.json
```

`--until-victory` 默认不限时。可另给 `--ticks N` 作为诊断上限，触顶仍未产生正式结果时整批报错，输出原始 seed、index 和 tick。双方均已战败且无法再产生胜方时也会报错。其他有存活方的僵局会继续按游戏规则推进。交互游戏、录像和无人值守对局共用同一套逐 tick 系统；结算模式只保存本局必需状态，调试录像可按同种子、席位和配置在录制模式下重跑。

有多台机器时可让一个进程统一派局。下面的 `sim-a` 是要替换的 SSH 主机名，每台工作机需要 Node.js 22 或更新版本，远程节点需要事先配好免交互 SSH 登录和主机密钥。本机把当前仿真源码、内容包和 AI 打包一次，走 SSH 标准输入发给所列节点。每个工作进程每次领一局，按全局编号返回结果，报告附仿真包的 SHA-256。批次用时包括打包、启动和收齐结果。

```powershell
pnpm sim:batch --mode rts --until-victory --matches 10000 --host local=6 --host sim-a=16 --json tmp/batch/fleet.json
```

要验证“10 秒产出 10,000 个正式赛果”，在上述命令中添加 `--deadline-seconds 10`。计时包括仿真包构建、工作进程启动和对局计算。超时时会退出并显示已正式结束的场数，只有整批成功才写结果报告。

#### 录像与全量遥测

游戏内存档和录像记录 `simulationVersion`。M19、M20 的模拟、地图生成与内容包随游戏按需加载，未标版本的旧档用状态校验点匹配规则。同一房间的客户端须使用相同的模拟构建指纹。发布新的模拟规则前，先固定上一发行版的源码提交并加入兼容列表，再更新 `REPLAY_SIMULATION_VERSION`。用 `node tools/replay-doctor/build-legacy.mjs` 重建已固定的历史包。

```powershell
# 1. 从 F9 或竞技场录像查玩家命令频次、APM、最长空窗及政策／升代／信条指令
pnpm replay:doctor --file path/to/empire-replay.json --summary

# 重放校验；有参考录像时，定位首个分叉 tick 的玩家与实体字段
pnpm replay:doctor --self-test
pnpm replay:doctor --file path/to/empire-replay.json
pnpm replay:doctor --compare replayA.json replayB.json
# 一键把 bug 录像转成 Vitest 永久回归单测：
pnpm replay:doctor --file path/to/bug-replay.json --emit-test packages/sim/tests/bug-repro.test.ts

# 2. 无头确定性 AI 对战与 8 文明交叉基准
pnpm sim:arena --matches 2 --ticks 600
pnpm sim:arena --civA xuanyao_dynasty --civB solaris_dominion --matches 2 --ticks 3600
pnpm sim:arena --round-robin --ticks 2400

# 用同一赛程比较改动前后，分开保存两次报告
pnpm sim:arena --round-robin --ticks 2400 --fast --workers 8 --profile --json "$env:TEMP/arena-before.json"
pnpm sim:arena --round-robin --ticks 2400 --fast --workers 8 --profile --json "$env:TEMP/arena-after.json" --compare "$env:TEMP/arena-before.json"
```

`--summary` 直接读命令日志，时间轴记录下令时刻。APM 和最长无指令时段按录像覆盖的游戏时间计算。排查 M10A 状态分叉时，用 `--compare` 对照政策冷却、信条、繁荣度、驿站争夺、贸易货物、地标目标时代及老兵等级。

竞技场 `--fast` 默认单次实跑，胜负已定时结束。`--verify-replay first` 可追加首场重放校验，`--dump-replay <目录>` 可保存录像。`--json` 写对局数据，配套的 `.timing.json` 记录性能；A/B 两次保持种子、文明席位、地图和测试参数一致。

### D. Blender 5.3.0 增量构建与批量审片

桌面优先看[制作与发布](./ASSET_PIPELINE.md#桌面版增量出片2026-12-12)。查明 ID 和作者源，增量构建后先跑 `pnpm assets:validate --only <id>`，交付新 GLB 再跑全套。下方 `assets:sync` 和旧模型审片卡不代替桌面转换、实机审片或 VAT 验证。

```powershell
# 1. 列出全部可定向构建的资产 ID 与生成器映射
pnpm assets:build --list

# 2. 增量只重导修改过的 1~3 个模型（安全合并 manifest.json，不清空其余模型）
pnpm assets:build --only stone_mine,mangonel --skip-previews

# 3. 直接导出 GLB 后同步清单、补齐缺失头像并校验；--portraits 可指定要重画的头像
pnpm assets:sync
pnpm assets:sync --portraits villager,knight

# 4. 审片卡写入 packages/assets-gen/previews/inspect_<id>.png
pnpm assets:inspect --id mangonel
pnpm assets:inspect --id farm,gold_mine          # 一次启动 Blender，每个模型单独出卡
pnpm assets:inspect --id farm --id gold_mine     # 等价写法，重复 ID 只处理一次

# 5. 独立入口，按需选用。验证现有资产不需要先全量重建
pnpm assets:build                                            # 仅明确需要全量重建时使用
pnpm assets:validate
pnpm assets:audit                                            # 只读：分清 Web、桌面源、部署副本、审片和缺件；--json 给出路径
pnpm clean:assets                                            # 默认预览：本工作树的过期贴图及与 GLB 完全相同的缓存 PNG
pnpm clean:assets --apply                                    # 独占队列内重新核验再清理；不删除模型、原稿、VAT 或审片
pnpm clean:tmp --preview                                     # 当前工作树：只预览已关闭且冷却 12h 的探针 WebView 缓存；去掉 --preview 清理。各树单独执行，Cargo 缓存仍共用主树
pnpm assets:share                                            # 单树无需操作；有临时美术树时预览重复部署资产，--apply 归并
pwsh -NoProfile -File tools/desktop-assets/retire-png.ps1   # 预览可移除的工作树 PNG 副本；迁移步骤见下
pnpm clean:tests                                             # 预览本树过期的测试缓存和有完成凭证的临时件；加 --apply 执行
```

**工作树与版本库体积。** 常驻主树，确需隔离时再开临时工作树；复用主树 target。`pnpm git:assets` 按唯一 blob 区分当前版与历史独有内容，数字不是删档可回收空间。`pnpm git:guard` 查暂存增量，`node tools/clean-workspace/git-binaries.mjs --range BASE..TIP` 逐提交查新增，包括中途加入又删除的大文件。大于 1 MB 的归档、生成品和非美术文件不入库；超过 50 MB 的美术件或超过 1 MB 的原始媒体需逐路径复核（--allow）。不改历史，不自动迁移 LFS。完整门禁同时检查暂存树的桌面输入引用。

**资产只存一份，改动仍分开。** 同卷的主树与同仓登记的 `-art` 树可共享被 Git 忽略、相同路径且内容相同的桌面生成文件（≥64 KiB 的 V2 GLB、VAT 位置/法线图、按内容命名的编码贴图）。首次归并独占排队，核对 SHA-256 后只原子替换美术树副本。后续桌面 `publish` 比较本次写入与另一树的同名生成品，匹配就链接，否则正常写入。不支持硬链接时仍可构建。不会自动合并创作源、Git 跟踪文件、音频、清单或自定义输出目录。文件长度相加会重复计算硬链接。

共享文件不是可编辑的源稿。通过资产管线修改，始终写临时文件再改名替换，**禁止就地覆盖或截断共享文件**。临时设 `EMPIRE_ASSET_SHARE=0` 可关闭发布时的新链接（不拆现有链接）。日常 Cargo、测试和热加载不扫描资产。

### 单树 PNG 去重

标准工作树的 `pnpm assets:desktop` 对新生成的 V2 动作双图和共享/饰条材质改记 `assets/.desktop-cache/checkout-png.json`，不把可编辑源稿链接到运行目录。已有实物优先。

1. 迁移旧树先构建新版客户端并同步资产，关闭旧客户端。运行 `pwsh -NoProfile -File tools/desktop-assets/retire-png.ps1` 预览，再加 `-Apply`。只回收已忽略、无链接、索引和两端 SHA-256 都一致的文件。
2. 曾启用本地 VAT2 时再跑 `pwsh -NoProfile -File tools/desktop-package/motion-cache.ps1` 更新加速缓存。不要整删资产索引；误删后用 `pnpm assets:desktop` 重建。
3. 需要旧工具读取实物时，单次设 `EMPIRE_DESKTOP_COPY_PNG=1` 重新同步。自定义输出始终独立，便携包不依赖源码。

### 交付回收

**Agent 每轮用完就收，自动清扫只兜底。** 替代版本验收后，清掉自己生成且已无使用者的中间帧、试烘缓存和重复导出。默认只交付成品及依赖、源稿和能说明结论的最少证据；用版本、命令、种子和代表性对照代替整轮转储。不要额外保存“可能想看”的版本。暂停或换手也核对残留，确需保留的失败现场写明待查问题。不要用跨盘迁移代替清理。

**审片只留最新一套，全项目共用。** 实机验收照常做，不默认每轮另建展示页。各次运行用独立目录防止覆盖基准，不代表每个目录都要留存。

1. **制作前**核对 E 盘可用空间，先回收已确认无用的过程件。并行线程约定同一套交付入口；需要多场景或新旧对比时，把必要素材合入这一套。
2. **替换前**实际打开新入口，检查图片、视频播放及对照切换，确认不依赖将删除的文件。新版未通过时保留上一套可用审片，失败试稿只留定位所需材料。
3. **通过后当轮清理。** 交付者核对 `tmp/`、`dist/` 和相关工具的 `out/`，删除旧页及其专用录屏、截图、帧序列、缩略图、重复导出和归档包。混合目录逐文件核实，不删游戏依赖、源稿、存档、测试报告或仍在使用的材料。并行占用解除后由交付者补清。最后复查最新入口、清理结果和 E 盘余量。

下述封账和自动清扫只处理各自识别的文件，不会替交付者淘汰旧审片；自动清扫的冷却时间不适用于已核实的手动回收。

**先分开，再封账。** 例如最终页面放在 `tmp/town-review/index.html`，只把确定可丢的渲染帧、试算数据放进同级 `_scratch/`。源文件、失败现场、复验所需材料和页面加载的资源都留在外面。确认交付不依赖中间件后运行：

```powershell
pwsh -NoProfile -File tools/clean-workspace/complete-task.ps1 -Task town-review -Final index.html
pnpm clean:tests          # 预览达到回收条件的文件；加 --apply 执行
```

封账只写 `_scratch/.completed.json`，不会立即删除。清扫时要求成品仍在、SHA-256 一致，中间文件全量清单与内容相符，且已闲置 6 小时；修改、锁定或链接异常则保留。任务根放 `.keep` 可阻止这批回收。不要用封账代替超大中间件用完即清，也不要给不明旧目录补签。

**专项任务多轮试做（PowerShell 7）。** 在已建任务目录、尚未创建首批中间件时登记一次。下面两种方式均由 `clean:tests` 和本机计划任务处理，不会在登记时删除：

```powershell
# 首次登记；之后每轮新建 _scratch/r01、_scratch/r02 等，结果发布后不必逐轮封账
& ./tools/clean-workspace/complete-task.ps1 -Task town-review -Watch -Final 'view/index.html','proof/summary.json'
# 旧任务混放：交付后列出确切的过程文件（相对任务根，用正斜杠），绝不传目录或通配符
& ./tools/clean-workspace/complete-task.ps1 -Task old-study -Final 'film.mp4','audit.json' -Retire 'trial/a.png','trial/b.png'
pnpm clean:tests
```

- `-Watch` 在任务根创建 `.watch-scratch.json`。**首个 Final 是发布信号**，验收后最后写入；其余列出关键交付或复验文件。只处理登记后新建、名称为字母数字及连字符或下划线的一级批次目录。全批文件及目录均须早于发布，成品齐全非空并闲置 6 小时；已有单次封账时让原流程先处理。旧目录和散放在 `_scratch` 顶层的文件不追溯。
- **已登记的混合批次**：脚本、模型、JSON 或未知格式不再导致整批跳过。只回收批次根或 `frames/` 下的编号帧（如 `frame000.png`）、明确放入批次 `discard/` 的白名单过程件（含临时 NPY/NPZ），以及下列可验证副本。不要把源数据或页面依赖放进这些位置。
- 美术批次的 `issued/desktop/` 中，只有与作者库同路径、SHA-256 一致的 V2 导出 GLB 和 VAT 位置/法线 PNG 才能回收。批次根的 `角色-color.png`、`-normal.png`、`-surface.png` 需与导出 GLB 内实际嵌入的 PNG 字节一致；不同版本的 GLB 留在原地。脚本、母版、普通 JSON、未识别文件及混合目录本身不删。混合回收不保证从每一步断点续烘。
- `-Retire` 仅处理批次外的逐文件清单。在任务根写 `.retire-<id>.json`，同时绑定交付与清单文件的路径、大小、时间和 SHA-256。闲置 6 小时后只删凭证中的原件与用过的凭证，改动会阻止本批。失败现场、母带、动态拼接的资源必须分开放；文本入口能检查明链，但不能证明动态依赖不存在。
- 任务根或批次根放 `.keep` 可保留。扫前复读全批清单、检查进程和文件占用，锁定成品及比对副本并校验内容；链接或异常保留。回执见 `tmp/clean-workspace/last-tests.json` 的 `specialTasks`：完整回收记在 `retired`，混合批次按文件记在 `partial`。不自动登记历史目录或执行其中的脚本。

**实机探针。** 正常关闭只处理本次程序副本和隔离 WebView 缓存白名单。`clean:tests` 对已关闭 12 小时的探针重试回收缓存、凭证吻合的 exe / DLL 及正式 QA 目录中已有同内容图片的传输副本。以 `tools/qa-desktop/out/<id>/report.json` 中通过的检查和 `screenshot` 为准，`probe` 记录的是当时的取图路径。有就绪日志、无失败信号、文件全部符合已知布局时，还会回收该探针私有的 `webview/EBWebView`，不碰玩家目录、日志、存档或回放。探针根放 `.keep` 可保留现场。

**试玩截图。** `tmp/desktop-playtest/<id>` 按范围和有序用例分组，保留每组最新通过批次。只回收通过满 24 小时、每步均通过、在本次测试时间内产生且有新版同名截图的白名单 PNG。保留报告点名的图、失败批次和查到的引用；回收前查 `tmp`、`docs`、`dist`、`tools/qa-desktop/out` 的页面、脚本和清单，旧回执里的引用只会增加保护。外部引用和动态拼接的地址不一定能查到，关键对照在批次根放 `.keep`。新旧图不要求内容相同，清理后不再保证能逐次还原画面。

**触发与审计。** Windows 上成功的 `verify` / `verify:full` / accept 会尝试后台清扫。配有本机计划任务 `Project Empire - Tmp Retention` 的主树另每两小时检查一次，只维护 `tmp`，不要求当天运行门禁。使用普通用户权限、空闲检查、共享独占队列和同一份 `tmp/clean-workspace/last-tests.json`，自动清扫每 6 小时至多成功一次。手动预览不改回执。设 `EMPIRE_AUTO_CLEAN=0` 可关闭后台清扫，不影响探针自身收尾；计划任务使用登录用户环境，可单独在任务计划程序中禁用。定时入口使用独立冻结版，不从工作树自动更新。

---

### E. 历史工具 · wgpu 黑林隘道回放（非 Bevy）

在仓库根目录使用 PowerShell。开发环境需要 Rust stable MSVC、Windows SDK、Node.js 24、仓库的 pnpm 依赖和带 Pillow 的 Python。历史地表离线烘焙使用 Chromium。发行目录内的 EXE 只需配套的 `scene/`。

```powershell
# 从历史提交 7ff0871 恢复 3v3 回放，校验第 7180 tick，构建 Windows x64 发行目录
./empire-native/package.ps1 -RebuildScene -Zip
& ./empire-native/dist/Blackwood-Windows-x64/empire-native.exe

# 用相同输入构建轻量 Three.js / 原生渲染对照，测三个往返镜头
node empire-native/import/pack.mjs empire-native/local/history empire-native/local/history-scene
node empire-native/bench/build-replay-reference.mjs
node empire-native/bench/measure-reference.mjs three-replay 3
./empire-native/measure.ps1

# 重建历史完整游戏，抓取原版同机位与应用帧间隔
node empire-native/bench/build-reference.mjs
node empire-native/bench/measure-reference.mjs old-game 3

# 用发行画质交替测两个后端，每个测三轮
./empire-native/measure.ps1 -SceneDirectory empire-native/local/history-terrain-scene -Label release
$runs = 'empire-native/local/comparison'

# 分别抓取每秒 12 张的定点画面，合成八秒分屏视频及离线报告
node empire-native/bench/measure-reference.mjs old-game 1 film
& ./empire-native/dist/Blackwood-Windows-x64/empire-native.exe --backend dx12 --film "$runs/native-film"
python empire-native/qa/pair_film.py --reference "$runs/old-game/film" --native "$runs/native-film" --out empire-native/local/report/film
python empire-native/qa/dashboard.py --old-game "$runs/old-game" --three-replay "$runs/three-replay" --dx12 "$runs/native-dx12" --vulkan "$runs/native-vulkan" --extra "发行 DX12=$runs/release-dx12" --extra "发行 Vulkan=$runs/release-vulkan" --out empire-native/local/report --archive
```

默认回放第 7180 tick 起的八秒。空格暂停，鼠标拖动平移，滚轮缩放，R 复位。正式采样锁定 1913×1005，与截图读回分时运行。实机对照资料写入 `empire-native/local/comparison/`。同输入 Three.js 回放用于鉴别渲染差异，历史完整游戏另计 Worker、HUD、后处理和场景细节的成本。重新采样时给原生测量传新的 `-Label`。

首次实测使用 RTX 5060 Laptop、240 Hz、1913×1005。每端三轮，每轮 8 秒。按三轮中位数计，历史完整游戏为 70.23 FPS、应用帧间隔 P99 为 25.10 ms，发行版 DX12 为 239.52 FPS / 5.07 ms，Vulkan 为 237.79 FPS / 6.76 ms。完整游戏累计 3 次超过 50 ms，两种发行后端各 0 次。冻结模型并使用相同简化地表后，Three.js 为 238.13 FPS / 4.40 ms，原生 DX12 为 240.00 FPS / 5.09 ms。上表中的原生回放版播放采样轨迹；接入实时模拟的版本见下一节。

### F. 历史工具 · wgpu 黑林隘道实时 3v3（非当前大厅）

实时版使用 Rust/wgpu 窗口和独立的 20 TPS 时钟，随包的 Node/V8 进程执行历史版本的整张地图、经济、寻路、战斗和 AI。原生窗口按玩家 0 的视野接收实体增删、姿态和迷雾。双击默认从 tick 7180 接着打，`--start-tick 0` 从开局开始，空格暂停或继续，R 重置镜头。运行发行包无需安装开发工具。

```powershell
# 打包实时场景与本机运行时
./empire-native/package.ps1 -Live -RebuildScene -Zip
& ./empire-native/dist/Blackwood-Live-Windows-x64/empire-native.exe --start-tick 0

# 旧客户端基线和原生正式测量各自独占显卡
node empire-native/bench/build-reference.mjs
node empire-native/bench/measure-reference.mjs old-game 3 all --live --clock worker --out empire-native/local/live-comparison/old-game-paired
./empire-native/measure.ps1 -Live -Backends dx12 -Rounds 3
./empire-native/measure.ps1 -Live -Backends vulkan -Rounds 1
./empire-native/measure.ps1 -Live -StartTick 0 -Seconds 367 -Rounds 1 -Backends dx12 -OutputDirectory empire-native/local/live-comparison/native-full

# 对照原版逐 tick 参考与每个实测窗口收到的权威哈希
$audit = 'empire-native/local/live-audit'
node empire-native/bench/oracle-blackwood.mjs $audit
& ./empire-native/local/live-runtime/node.exe ./empire-native/local/live-runtime/host.mjs --verify "$audit/final-host.ndjson"
node empire-native/bench/oracle-compare.mjs $audit "$audit/final-host.ndjson" "$audit/parity.json"
node empire-native/bench/oracle-windows.mjs "$audit/reference.ndjson" empire-native/local/live-comparison "$audit/window-parity.json" native-dx12:3 native-vulkan:1 native-full:1
```

每个原生 run.json 记录测量期的逐帧间隔、这一帧使用的模拟 tick、每个权威状态哈希和每席 AI 的决策计数。采样截止时已显示的 tick 和最后一个模拟结果抵达的时间分别记录。旧存档止于 7180；之后的权威参考由同一历史版本的旧客户端继续运行产生。

首次全长测量归档在 `native-full-first-build/round-1`，实测 367 秒的 DX12 平均为 225.84 FPS，P99 为 8.88 ms，累计 5 帧超过 50 ms，最慢 255.39 ms。该包有 53 种模型，早期最多 12 只羊使用了通用外形。最终包补上原版羊模型，从 tick 0 到 7340 的视野核查覆盖全部 54 种模型。复核这次实测时，将上方 Windows 核验命令最后一项改为 `native-full-first-build:1`；重新运行完整测试则使用默认的 `native-full:1`。

在 RTX 5060 Laptop、240 Hz、1913×1005 的同一段八秒镜头中，旧版正式游戏三轮中位数为 73.45 FPS / P99 29.20 ms，最终原生 DX12 三轮为 217.48 FPS / P99 8.84 ms。三轮最慢一帧分别为 100.10 ms 和 10.29 ms。Vulkan 单轮为 189.70 FPS / P99 10.27 ms。旧版包含历史客户端 HUD 和后处理，原生版为实时战场观战窗口。原生 DX12 三轮均在 8.024 秒以内交付全部 160 个 tick，两端均执行了六席的 96 次决策、80 条提议指令。原始帧间隔、截图、系统负载与逐 tick 验收在 `local/live-report/index.html` 可离线查看。

### G. Rust 工具链

Windows x64 需要 Rust stable（`x86_64-pc-windows-msvc`）、Visual Studio Build Tools 的 C++ 工具集和 Windows SDK。用 `rustup component add clippy rustfmt` 安装检查工具。

**共用构建缓存。** 所有工作树共用 `E:\rtx\target`。不另设 `CARGO_TARGET_DIR`，不在命令行追加 `--features`。改 profile、`.cargo/config.toml`、依赖版本或默认特性可能使 Bevy 大范围重编。由主代理协调空档，推送后通知其他线程；临时分支先保全本地工作、同步主线配置和锁文件再编译，不在共享脏树上直接变基。

**队列只进一次。** `verify` 系列、`desktop:build`、`desktop:run`、`qa:desktop`、`qa:play`、`test:tools`、`sim:lab`、`sim:arena:rs` 和固定回放均直接用入口。手工用 `node tools/job-lock/cli.mjs run --name <标签> --resource <类别> -- <命令>`。同一输出声明 `--output <路径>`（可重复）。队列按声明计预算，不是系统强制限核。

| 类别 | 并发与预算 |
| --- | --- |
| `compile` | 全机一份编译；Cargo 的 `--jobs 8` 放在 Cargo 自己的 `--` 之前。构建并复制私有二进制后释放，不把共享 target 锁到对局结束 |
| `sim` | `--threads 1..8`，长局合计 ≤8，命令实际线程池也要限额。默认联赛、演武台和回放可与下一次编译重叠 |
| `gpu` / `light` | GPU 串行，轻量作业可并行；默认各计 2 线程。所有分类总预算 16 |
| `--exclusive` | 隔离基准、打包和全局清理等仍独占。旧式未分类的普通票和独占票保持原语义，不跨越老票抢跑。精确计时不与其他任务并跑 |

**连续 Cargo 步只排一次。** Windows 下直接用 `verify:smart` 选包，或用 `verify` / `verify:full`。当 Cargo 步只有一条无外部前置的依赖链，CLI 会用一张 `compile` 票依次执行，保留每条原命令、输出和状态。整仓是根工作区、地图预览、原生竞技场共六步。第一步计入等待和启动开销；任一步失败，后续标 SKIP。非连续依赖不合并，回放、演武台、实机与 Vite 不占这张票。只对新发起的命令生效。

**按所属工作区选包。** 下方是替代示例，不是要求逐行全跑。优先用 `smart`，仅缺少相应步骤时手动补。`tools/sim-parity` 等工具下的 Rust 示例先查注册它的 Cargo.toml，不能仅凭目录名推断包名。

```powershell
# 预览：根工作区按包；独立工具按 manifest；模拟源码另有固定回放
pnpm verify:smart --plan --only crates/empire-sim/src/nav/grid.rs --only tools/sim-arena-rs/src/cli.rs

# 根工作区
node tools/job-lock/cli.mjs run --name sim-lint --resource compile -- cargo clippy -p empire-sim --jobs 8 -- -D warnings
node tools/job-lock/cli.mjs run --name sim-test --resource compile -- cargo test -p empire-sim --jobs 8

# 独立工具示例，不能从根目录用 -p empire-sim-arena 替代
node tools/job-lock/cli.mjs run --name arena-lint --resource compile -- cargo clippy --manifest-path tools/sim-arena-rs/Cargo.toml --locked --jobs 8 -- -D warnings
node tools/job-lock/cli.mjs run --name arena-test --resource compile -- cargo test --manifest-path tools/sim-arena-rs/Cargo.toml --locked --jobs 8
```

**缓存收尾。** 本机 `cargo.cmd` 将 build、test、check、clippy 交给[构建清扫器](../tools/clean-workspace/cargo-build.mjs)。共享 target 超过 35 GB 或盘上剩余不足 20 GB 时触发清扫。手动检查可先用 `pnpm clean:cache --preview` 和 `pnpm clean:tmp --preview`，不得按目录名删掉别人的产物。

**其他常用入口**

```powershell
node tools/job-lock/cli.mjs run --name mapgen --resource compile -- cargo test -p empire-sim --jobs 8 --lib mapgen
node tools/job-lock/cli.mjs run --name client-check --resource compile -- cargo check -p empire-client --jobs 8
pnpm jobs:status                             # 运行者、等待顺序、PID 和入队时长；可加 --json
pnpm verify:fast --plan                      # 查看整个工作树会触发哪些检查，不实际执行
pnpm verify:fast --only crates/empire-hud/src/webview/web   # 只查桌面脚本和样式，不启动 Cargo
pnpm verify:fast --only crates/empire-host/src/hud.rs  # 实跑宿主测试，自动用日常编译档
pnpm verify:fast --only crates/empire-host/src/hud.rs --check-tests  # 连测试代码一起检查，不链接、不跑测试
pnpm verify:smart --only tools/verify-hub    # 只验这个工具；多处改动可重复 --only
pnpm verify:smart --staged                   # 暂存路径选范围，实际读工作树，不是隔离的暂存快照
pnpm verify --retry                          # 仅本地复验，可复用一致的固定回放记录
pnpm verify:smart --since HEAD~1 --plan      # 只看计划，包含已提交的变更和当前工作区
pnpm verify:smart --since HEAD~1             # 实际运行所选门禁
pnpm test:tools                              # 自动发现独立 Node 工具测试；嵌套夹具另用专用入口
pnpm sim:regress                             # 日常快查：同一回放器和输入才复用通过记录
pnpm sim:timing                              # 只读最近黑林实跑分段；可指定 --case、--run 或 --json
pnpm verify                                  # 合并前全仓门禁，固定规则回放不读通过记录
pnpm squad:status --files --owner codex       # 逐 crate 计数和桌面模块分工提醒
```

`squad:status --fast` 与体检并行启动快检。同工作区的 Rust crate 合并为一次多包调用，独立工具按自己的锁文件执行。等待队列优先监听文件变化，定时兜底回收失活票据；通知不可用时会提示并回退到轮询。取消构建时仅结束本次启动的进程及子进程。Windows x64 的开发构建使用 `rust-lld`，原生发行打包显式指定 MSVC `link.exe`。

**容易误读的计划项。** 原生 HUD 的 `web/` 运行时资源只查两页入口、重复 ID、模块链接和 CSS 语法，不能代替实机审片；上级目录内嵌的 HTML 仍须编译。Rust `--check-tests` 只查包括 `#[cfg(test)]` 在内的编译错误，随后仍要实跑测试。全仓门禁等其他步骤都通过才排固定回放。

**核心包日常快测。** 当这次 Cargo 选包只涉及 empire-contracts、empire-sim、empire-net、empire-host 时，`verify:fast` 和 `verify:watch` 只给这四个包的 test profile 传 `opt-level=0`，不改测试选择、第三方依赖或桌面游戏。只改集成测试时 watch 和整包快测复用此档。直接 `cargo test`、`verify:smart`、正式门禁和混合客户端选包仍用原优化档，性能基准不要用快测。一次宿主 `test --lib` 对照（第三方已缓存、四个本仓包均重编，不计排队）编译 265 → 81 秒，执行 0.76 → 1.89 秒，均通过 115 项、忽略 20 项；不是从空 target 编译 Bevy 的耗时。

固定指令回归仍逐例验证压缩文件与解压数据、官方结局和指令带结构。普通门禁每 100 tick 和末尾比哈希；`--every-tick` 单独记录逐边界凭据。日常 smart 的短带、`sim:regress` 或 `verify --retry` 才会读本地通过记录，回放器、注册表、指令带、检查密度、执行脚本或平台环境变化会触发实跑。日志分列 `reused` 与新跑 tick 数，详见[规则回归](../tools/sim-parity/README.md#冻结规则回归门禁)。

### H. 性能复测

2026-12-13，本机 Windows，基线 `049f37ee`。以下为不同工作负载，不能相乘，也不是客户端画面帧率。CPU 是累计时间，不是瞬时占用率。快模、正式 Rust 模拟、重用既有结果分别计量。

| 工作负载 | 旧 → 新 | 验证和口径 |
| --- | --- | --- |
| Rust 桌面黑林，2 路共 2 局，每局 3,600 tick | 2.690 → 1.571 s（1.71×），CPU 3.672 → 2.219 s，峰值工作集约 45 MiB 持平（+0.13%） | 上述 `sim:bench` 命令，release exe，5 轮交错中位，含启动、抽查回放与写盘。10 次战报、摘要逐字节相同 |
| 同图，2 路共 2 局，每局 18,000 tick | 15.089 → 9.725 s（1.55×），CPU 22.25 → 14.42 s，峰值工作集 50.3 → 50.0 MiB | 单次配对，两局均到 15 游戏分钟上限，非自然完赛。记录、结果、终局哈希及回放凭据均一致 |
| Rust 八文明三轮联赛，168 局，每局 180 tick | 464,041 → 145,949 B（−68.5%） | 新版明文对比 `--compact`，4 路各跑一次，四个输出文件合计。解压后战报、摘要相同，墙钟 3.76 → 3.79 s |
| 固定规则 31 例，同一 release 程序和指令带 | 实跑 262.10 s；紧接着 `sim:regress` 全命中 2.51 s（约 105×） | 同版工作流比较，含增量构建和输入核验，不含排队。实跑 188,338 tick、1,916 个哈希；复用时新跑 **0** tick。非模拟提速 |
| 八文明经济实验，1,800 tick | 2.643 → 1.419 s；CPU 16.015 → 5.077 s；峰值 RSS 1,225,552 → 415,308 KiB | 同一 JSON，默认 8 → 3 路，内核一次打包；Node CLI 含启动和工作线程，不含独立 esbuild 子进程，交错 3 轮中位 |
| `squad:status --fast`，235 个非 Rust 路径，热类型检查，59 项冒烟 | 3.972 → 3.176 s（−20.0%），Node 合计 CPU −2.2% | 含 pnpm，交错 3 轮中位，无 Rust 编译。调度进程峰值 RSS 145 → 57 MiB，但 Vitest 仍约 480 MiB；单跑体检 275 → 286 ms |
| 兵种快模，长枪/骑士 2 万局、弓手/民兵 1.5 万局 | 单路计算段 1,248 → 956 ms、1,586 → 1,250 ms | 各 3 次中位；6 组对位 × 4 档预算 × 3 档时限 × 221 场另做新旧逐局核对，15,912 局一致 |
| 近战极限压力，双方 10 万 HP × 100 局 | 计算段 3,950 → 13 ms；含 CLI 启动 4,655 → 540 ms | 仅在无人移动且无弹道时合并必不致死的攻击，潜在致死 tick 仍按先手逐兵算。人为拉长的压力用例，不能代表普通对局 |
| VAT，273 件、69,519 帧、446,775,059 顶点样本 | 9.305 → 6.377 s；CPU −59.1%，峰值 RSS −47.5% | Node 24.16，两次交错均值。复用同帧骨矩阵及完全相同的蒙皮输入，不跳帧 |
| 建筑，368 件 | 1.183 → 0.594 s；CPU −55.7%，GLB 读取 1,205,795,012 → 230,072,478 B | 两次交错均值。读几何和贴图头；Node 读取字节不是物理磁盘流量 |
| 同房新旧连接，1,200 回合 | 每 5 回合下令：354,832 → 151,552 B（−57.3%）；每回合下令：−30.0% | 两端每回合报哈希，含双向 WebSocket 帧头和掩码，不含握手、TCP/IP、TLS。仅双方协商 `X-Empire-Turns: 1` 才用紧凑帧 |
| 分布式快测启动包 | 1,560,437 → 525,025 B（−66.4%） | 同一内核 JSON 对比 gzip + Base64；只计发给一个 worker 的应用层字节，不是跨机网速 |
| 36,000 回合合成重连，5 回合一次下令 | 快照体 3,419,419 → 1,295,421 B，发送至就绪 88.34 → 36.51 ms，CPU −66.7%，峰值工作集 −65.8% | Rust 回声宿主，交错 3 轮中位，CPU 含启动且计时粒度为 15.625 ms。追加一回合至 tick 108003，六次哈希均为 `56c358fd` |

```powershell
pnpm balance:lab --mode civ-economy --ticks 1800
pnpm sim:batch --workers 1 --units militia,spearman --budget 1000 --hp militia=100000 --hp spearman=100000 --ticks 500000 --calibrate 0 --matches 100
pnpm assets:validate --profile vat --quiet         # 单阶段；不能替代完整 assets:validate
pnpm assets:validate --profile buildings --quiet
node --import tsx tools/mp-server/probes/turn-traffic.mjs 5   # 换成 1 测每回合都下令
node --import tsx crates/empire-net/probes/reconnect-profile.mjs E:/rtx/target/debug/examples/probe.exe
```

### I. 二轮提速与复现

**调平衡先找变化点，再复打。** `sim:sweep` 对闭区间内每个整数用相同种子和换边顺序，不假定胜率单调。快模 HP 以双方击杀所需命中数分段，超时局按各点真实剩余血量重判。预算按可购买的双方人数分段，支持正式 TS 引擎平地攻移。输出 `bands` 可还原逐点汇总；快模相当于 `sim:batch --calibrate 0`，不替代桌面 AI 实战。

```powershell
pnpm sim:sweep --units knight,templar_paladin --hp knight=90:190 --matches 512 --json tmp/perf/hp.json
pnpm sim:sweep --mode engine --units knight,templar_paladin --budget 800:900 --matches 4
pnpm sim:arena:rs --desktop --matches 2 --workers 2 --max-ticks 18000 --profile --compact --out tmp/perf/league
pnpm sim:arena:rs --extend-from tmp/perf/league --matches 3 --out tmp/perf/league3
```

- Rust 对战不再让大量中立静物参加作战、驻军和指令队列遍历；同批共享只读的内容索引和桌面规则，玩家状态独立。抽查仍重建引擎，从实际指令带逐个核对检查点与终局哈希。加 `--profile` 后每个新场次输出 `phase-序号.json`，含引擎阶段占比、最慢 tick 和每 1,200 tick 的分段；计时仅在工具侧，测速关闭剖析。
- `--extend-from` 是给**已完成**的赛程增加样本，`--matches` 填新总数，不是增量。新建输出目录，保留原始日志，核对完成摘要、程序、阵容、地图、注册表、参数及导入的场次。仅增加轮数，不能换种子、改版本、导入单场或套用旧版无摘要日志。看 `timing.json` 中的 `resumedGames` 和 `completedThisRun` 区分继承与实跑。未完成的批次仍用原程序 `--resume`。
- `sim:bench` 可在分隔符 `--` 前按需加 `--min-speedup 50 --max-cpu 0.5 --max-memory 0.5 --max-bytes 0.5`。按交错中位数检查速度倍数、CPU 时间/峰值工作集/四份报告字节相对基线的上限。只对完整新局生效；未达标仍写 `bench.json` 后非零退出，零 CPU 读数不作达标依据。**网络字节另测**。

**追一次异常，而不是每次展开整本战报。** TS 竞技场用 `--compact` 或文件名 `.json.gz` 写分块 gzip；保留旁边的 `.timing.json` 索引。指定从 0 开始的场次及精确采样 tick 时，只读并核对相关块，不插值、不证明其他块完好。省略 tick 取一整场；完整比较仍检查全文件。对照时分别报首次输入差异和首次状态差异。

```powershell
pnpm sim:arena --matches 5 --ticks 1800 --workers 1 --fast --sample-every 1 --json tmp/perf/traces.json.gz --dump-replay tmp/perf/replays
pnpm sim:arena --extract tmp/perf/traces.json.gz --fixture 4 --tick 1567
pnpm verify:watch tools/verify-hub crates/empire-sim
pnpm verify:watch --once crates/empire-sim/tests/math_vectors.rs
pnpm verify:watch --plan tools/balance-lab/tests/sweep.test.ts
pnpm assets:validate --watch
# 管线模式：每行一次检查，可填逗号分隔的资产 ID 或源文件路径
pnpm assets:validate --stdin
```

- `verify:watch` 前台监听。指定文件先检查一次，目录从下次保存开始。排队期间合并保存，失败路径连同新改动一起复检。只有刚通过的上一批才按文件 SHA-256 过滤重复通知；有失败、运行中再写、手动回车或文件超过 1 MiB 时不复用。只改 Rust 集成测试入口时按 Cargo 目标执行，涉及共享代码仍回到整包。回车重跑，q 退出；`--once` 检查指定文件后退出。常规 `verify` 失败立即展示原因，其他独立门禁继续。汇总表分开显示总耗时、共享队列等待和扣除排队后的耗时（仍含编译）；无配对入队/启动记录时显示 —，不把等锁算作测试性能。局部检查不能代替合并验收。
- 资产监听只查后续变动的源 GLB 和 VAT 文件，250 ms 内的写入合并。每轮重读文件，不把相同大小或时间戳当成内容不变。注册表变化会提示改用新进程；会话遇错继续，退出码保留历史失败。全量仍跑 `pnpm assets:validate`。

- 共享编译缓存：保留有效桌面构建依赖和普通检查结果。成功的检查、测试与 Clippy 按工作树和选包保留；失败不替换成功记录。容量充足时近 6 小时活跃的 empire_* 每 crate 最多留 6 份增量会话，容量凭据无效时回退为 2 份。进入清扫后按下表优先保留最近使用的完整选包依赖和最新的安全增量会话。GB 为十进制；预算仅指增量逻辑大小，不是整棵 target 的物理上限。占用、发布或安全检查不通过的产物不强删。

| 可用空间（先匹配较紧档） | 增量总预算 | 每 crate 会话 | 每工作树每类选包记录 | 保留窗口 |
| --- | ---: | ---: | ---: | ---: |
| <4 GB | 0 | 0 | 1 | 2 h |
| 4 至 <8 GB | 1.5 GB | 1 | 2 | 6 h |
| 8 至 <12 GB | 2.5 GB | 1 | 3 | 24 h |
| 12 至 <20 GB，或可信 target >35 GB | 4 GB | 2 | 4 | 72 h |

**2026-12-13 本机抽测**：以下只比上一轮 `6120ff50`（扩样另列），不相乘，不代表渲染帧率。CPU 是进程累计时间，存储是指定产物的逻辑字节。

| 路径 | 测得结果 | 口径与边界 |
| --- | --- | --- |
| Rust 桌面黑林 2 路 × 2 局，3,600 tick | 1.778 → 0.784 s（2.27×），CPU 2.422 → 1.078 s（−55.5%），峰值工作集 −8.2% | sim:bench，5 轮交错中位，含启动、回放抽查及写盘。新增摘要等元数据使 4 份文件多 63 B |
| 同配置延至 18,000 tick | 14.786 → 7.484 s（1.98×），CPU 20.969 → 11.422 s（−45.5%），峰值工作集 −7.6% | 3 轮交错中位。本机负载波动大（旧版 10.35–17.50、新版 7.06–12.27 s）。两组完整战报及汇总均逐字节相同；另测双地图 8 文明阶梯和旧规则两局也相同 |
| 已跑 120 局再增 1 局，每局 240 tick | 全部重跑 4.149 s → 扩样 0.106 s（39.1×），CPU 4.125 → 0.094 s | 同一新版 release，桌面单路压缩，交错 3 轮中位。原目录摘要不变，121 场战报和汇总与从头跑逐字节相同。只算扩样成本，不是单局提速 |
| 已跑 120 局再增 1 局，每局 1,200 tick | 全部重跑 14.165 s → 扩样 0.176 s（80.3×），CPU 13.859 → 0.156 s | 同上，另测 1 对，读回旧目录逐文件比摘要、压缩战报和汇总均校验通过。第一次跑完 120 局的成本不计入扩样 |
| HP 90–190，101 点 × 512 局 | 138.437 → 1.856 s（74.6×）；CPU 83.199 → 0.890 s；峰值 RSS −5.8%；JSON −87.3% | 旧版逐点启动 Node，单次完整扫描；复用注册表的进程内计算 963 → 111.8 ms（8.6×）。101 份汇总逐项相同，不只比指纹 |
| 单件审查，20 个建筑依次保存 | 24.671 → 3.040 s（8.12×）；进程树 CPU 29.781 → 1.905 s；10 ms 采样合计峰值 RSS 217 → 192 MiB | 老入口 10 次、新版一轮 20 行、老入口再 10 次；转换收据已热，每件重查。一次性把 20 ID 合在一批时旧版只需 5.975 s |
| 全组 Vitest 快测（不是抽样或缓存结果） | 28.03 / 26.35 → 17.68 s；CPU 92.75 / 86.19 → 72.52 s；峰值 RSS 1853 / 1727 → 2081 MiB | 同机独占 2+2 线程，旧配置 2 次、终版 1 次。184 文件、1,392 条用例名逐个匹配，1,388 过、4 条原有跳过。托管入口检查编译产物后复用 ESM，保留 mock 场景源码，4,800 tick 沙盒单独隔离。优先速度，不采用更慢的低内存方案（19.06 s、1736 MiB）。此前并发门禁 62 秒含争用，不是这个对照的基线 |
| 提速配置的线程选择（同一版另测） | 2+2：13.43 s；3+3：12.01 / 11.23 s；4+4：11.07 s | 同名同状态 1,392 项，独占，不含外层启动与排队。18 线程主机合并门禁用 3+3，为同时跑的 Cargo 和 Vite 留余量；相邻一对里 4+4 只省 0.16 s、CPU 65.70 → 78.62 s。独立 pnpm test:fast 默认最多 4+4，直接读源码 |
| Rust 数学向量集成测试 | 首次 91.53 s，原样再验 1.15 s | 同一新版 verify:watch --once，第一遍实际编译了 empire-sim，第二遍复用编译产物、重新执行测试。仅 Cargo 步骤，不计外层启动与排队，不是版本间加速 |
| 反复运行同一组 30 条 Node 测试 | 1.377 → 0.853 s（1.61×） | 旧版 verify:smart 仅改 probes.mjs，对比已启动 verify:watch 回车重跑，同租约交错 3 轮中位，不计排队。连续 12 次写入实测合并成一批 |
| TS 逐 tick 战报、索引及录像 | 42,301,693 → 590,132 B（−98.6%）；峰值工作集 380.68 → 257.35 MiB | 上述 5 局命令，ABBA 均值；9,005 个样本和 5 份解压录像一致。此处显式选快跑，非门禁回放 |
| TS 随机读样本 | 12 次进程内独立查询约 119×；冷启动单次 211.37 → 84.59 ms（2.50×），CPU −70.6%，峰值工作集 116.18 → 42.02 MiB（−63.8%） | 原版读取并解析整份 JSON；新命令读对应压缩块，冷启动按 Node 直接运行编译版 3 轮中位。不是模拟提速 |
| 联机协商 v2 对 v1，1,200 回合 | 每回合下令双向 477,952 → 158,136 B（−66.9%），其中上行 −51.5%、下行 −73.4%；每 5 回合下令双向 151,552 → 72,696 B（−52.0%） | 上节同房探针，双端报哈希；计 WebSocket 帧头及掩码，不含握手、TCP/IP、TLS。未协商继续兼容 v1 或 JSON |
| 36,000 回合回声重连 | 快照体 1,295,421 → 586,221 B；就绪 24.28 → 47.75 ms | 开发构建，3 轮中位，终局哈希均为 `56c358fd`。省带宽有解码代价；本机回声重连反而更慢 |

#### 12 月 19 日：工具启动与定位

| 对照 | Windows 本机结果 | 范围 |
| --- | --- | --- |
| `pnpm verify:smart` → `node tools/dev.mjs verify:smart` | 2.084 → 0.750 s（各 5 次中位） | 交替执行 `--plan --explain`，分别 `--only` 指定 `crates/empire-sim/src/nav/grid.rs`、`tools/qa-desktop/case.py`、`packages/sim/tests/ai.test.ts`，23 行计划一致。不含实际编译或测试 |
| `verify:smart --only tools/qa-desktop/case.py` | 19.32 → 2.33 s（各一次，不计外层排队） | 旧路线误跑根类型检查与 184 个 Vitest 文件；新路线用脚本语法与 14 个 QA/探针测试。缩短来自纠正选测范围，不是同一套测试加速 |
| 长局与编译调度 | 后到任务等待中位 3.119 → 0.211 s，整组 4.070 → 3.432 s | 三对独立队列实验：占位任务 3 s，另一编译类占位 250 ms；只改首票独占或模拟类。实际还观察到实机交互 2、快测 6、Clippy 8 同时运行。不代表编译器本身变快，旧独占任务仍会阻塞 |
| 交互快存解码 | 765.2 → 89.9 ms（各 5 次中位） | 同一黑林 #1000、tick 1068、4,830 槽存档在内存中解码，MessagePack 1.2.4 纯 Python 与原生扩展全部字段相同。不是客户端读档或启动时间 |
| 固定带分段 | 0–3,000 tick 为 0.612 ms/tick；39,000–42,000 为 6.100 ms/tick | 历史 `run-T2eGB0` 黑林 3v3，说明为何应单看后段；早期速度不能外推全局。短带、缓存和排队改善不代表规则引擎每 tick 变快 |

## 3. 验收与记录

1. **复现条件**：注明提交或工作树差异、构建、规则集、场景或种子。按[桌面回归](#桌面回归别把摆拍当实战)分开记录实际操作、观察结果、抽样范围与未验证部分，结束后只关自己的探针。
2. **暂存复核**：只暂存本轮文件，核对 `git diff --cached --stat` 和 `git diff --cached --check`。改资产输入时跑 `pnpm assets:desktop --check-index`，检查新增二进制用 `pnpm git:guard`。`*.meta` 统一 LF；先核实实际内容和暂存差异，不能因换行提示批量暂存。
3. **归档**：先核验主线提交与未决项，移动工单后修复相对链接、同步看板。默认体检检查 README、AGENTS、docs 顶层和开放工单：相对链接、扫描范围内的标题锚点、显式桌面源码路径、带冒号的根命令、看板与清单。单独运行 `--docs` 还检查归档工单与美术记录的链接，发现问题返回非零。不会访问外网、执行示例、用今天的命令要求旧工单，或判断玩法正确性。
4. **自动清单**：`--sync-docs` 只更新归档补表、架构依赖表、下方根命令表的标记区，不推断工单已验收、不改人工摘要。文档之外的编译和测试仍按 [AGENTS](../AGENTS.md) 执行。

## 根命令索引

依据 [package.json](../package.json) 的 scripts 生成；这里列入口，不代表所有命令都适用于桌面。

<!-- auto:commands -->
| 命令组 | 根目录下用 `pnpm <命令>` 调用 |
| --- | --- |
| 根命令 | `accept` · `build` · `dev` · `test` · `typecheck` · `verify` |
| assets | `assets:audit` · `assets:build` · `assets:desktop` · `assets:draco` · `assets:inspect` · `assets:share` · `assets:sync` · `assets:validate` |
| balance | `balance:lab` |
| clean | `clean:assets` · `clean:cache` · `clean:stale` · `clean:target` · `clean:tests` · `clean:tmp` |
| contracts | `contracts:gen` |
| data | `data:lint` |
| demo | `demo:editions` |
| desktop | `desktop:build` · `desktop:launcher` · `desktop:package` · `desktop:probe` · `desktop:review` · `desktop:run` |
| dev | `dev:dashboard` |
| git | `git:assets` · `git:guard` |
| jobs | `jobs:status` |
| lan | `lan:check` |
| map | `map:preview` |
| mp | `mp:host` · `mp:server` |
| pack | `pack:scaffold` |
| qa | `qa:combat` · `qa:desktop` · `qa:play` · `qa:visual` |
| replay | `replay:doctor` |
| sim | `sim:arena` · `sim:arena:rs` · `sim:batch` · `sim:bench` · `sim:diff` · `sim:lab` · `sim:quick` · `sim:regress` · `sim:sweep` · `sim:timing` |
| squad | `squad:status` |
| test | `test:fast` · `test:slow` · `test:tools` · `test:watch` |
| verify | `verify:fast` · `verify:full` · `verify:release` · `verify:smart` · `verify:watch` |
| web | `web:package` |
<!-- /auto:commands -->
