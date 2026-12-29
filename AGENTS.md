# Project Empire · 协作与验收

**产品主线：Windows 原生桌面。** 新玩法写在 Rust 模拟核，Bevy 负责渲染，WebView2 叠加 HUD。
`packages/contracts`、`packages/data` 和 `packages/assets-gen` 仍服务桌面。Three.js 版保留可玩与移植对照，`packages/sim` 冻结新功能、只修 bug；`empire-native/` 的手写 wgpu 渲染器停止开发，只保留工具。

[启动游戏](./README.md#从源码运行) · [看板](./docs/PROJECT_BOARD.md) · [工单](./docs/tasks/) · [按改动选验证](#3-按改动选验证) · [开发手册](./docs/DEV_TOOLKIT.md)

## 1. 开工与分工

1. 先确定要改变什么、用什么操作或数据证明。查对应工单和看板；开放工单可能只剩复验，不代表整单待做。
2. 看 `git status --short --branch` 和 `pnpm squad:status --files --owner codex`（主代理用 `--owner antigravity`）。确认已有改动、暂存区和本轮可写文件。
3. 常驻工作树用 `E:\rtx`。分工是默认负责人，不是编辑锁；按用户任务和工单的 Allowed / Forbidden 划界。并行前明确互不重叠的写入范围，含生成文件、清单和报告。

| 默认负责人 | 范围 |
| --- | --- |
| Antigravity（主代理） | 架构、集成、工单与文档；`packages/contracts`、`packages/data`、`empire-contracts` 手写部分；`empire-client-core`、`empire-render`、`empire-hud`、客户端装配与浏览器 UI；美术方向与定稿、配乐和环境声 |
| Codex | `empire-sim`、`empire-net`、`empire-host`、`empire-input`、`empire-audio` 运行时与音效；客户端 `src/host/`、`src/platform/`；规则对照、性能工具、契约生成、桌面打包、浏览器模拟修复；`packages/assets-gen`、`tools/desktop-assets` 与运行资产生产 |

客户端 `assets/audio/music/`、`assets/audio/ambience/` 归主代理。新增 crate 时同步[分工映射](./tools/squad-status/src/status.ts)、[验证选包](./tools/verify-hub/src/planner.ts)和[架构清单](./docs/ARCHITECTURE.md#32-工作区清单)。

**按问题读文档，不必通读全库：**

- 规则与内容：[玩法](./docs/GDD.md) · [文明](./docs/CIVS.md) · [地图](./docs/MAPS.md) · [数据流与源码入口](./docs/ARCHITECTURE.md)。[浏览器玩法蓝图](./docs/INNOVATION_GAMEPLAY_BLUEPRINT.md)仅供历史参考。
- 画面、声音与资产：[美术方向](./docs/ART_DIRECTION.md) · [制作与发布](./docs/ASSET_PIPELINE.md) · [原生审片](./tools/desktop-review/README.md)。
- 复现与交付：[开发手册](./docs/DEV_TOOLKIT.md) · [阶段证据](./docs/MILESTONES.md) · [已归档工单](./docs/tasks/archive/)。

## 2. 工程红线

### 2.1 确定性与公平

- 同版本、相同内容、种子和指令，重放哈希必须一致。权威位置、速度、距离用 32 位定点数（1 瓦片 = 1000 毫瓦片），平方等中间量用宽整数。移植的随机数、三角查表和定点运算与 TS 逐位一致。
- `empire-sim` 保持 `#![forbid(unsafe_code)]`。权威逻辑不用浮点、系统时间或 `HashMap` / `HashSet` 的遍历顺序；需要顺序就排序或用 `BTreeMap`。并行只做固定分块、按序归约。
- `packages/math` 和 `packages/sim` 禁用 `Math.random()`、`Date.now()`、`performance.now()` 和非确定性遍历；模拟核不依赖 DOM、WebGL 或 Three.js。
- AI 只读本席经战争迷雾过滤的 `PlayerView`，只发标准 `SimCommand`。除显式测试调试开关外，不得读取隐藏敌情或直接改 `World`。Rust AI 自身须确定，但不要求与 TS AI 逐决策一致。
- 旧规则移植按地图逐字段、固定指令逐 tick 比对；发现 TS 缺陷先记录，不在移植时顺手改变行为。桌面新规则做同版本重放与行为验收，不能拿旧规则通过代替。

### 2.2 依赖、内容与契约

- 保持[单向依赖](./docs/ARCHITECTURE.md#3-原生数据流与依赖)：contracts 无内部依赖，sim 和 net 各自只依赖 contracts，host 组合三者。不得把 Bevy、窗口或渲染依赖带回宿主或模拟核。客户端负责装配，HUD 不另写权威规则。
- `@empire/data` 的 `ContentPack` 是内容源。文明被动、时代、科技、兵种替换等用数据、修饰器、效果钩子和护甲标签表达；两端模拟都不按文明或单位 ID 写特判。
- 跨端结构先改 `packages/contracts` 类型与 Zod，再跑 `pnpm contracts:gen`，核对手写适配，最后跑 `pnpm contracts:gen --check`。不手改 `crates/empire-contracts/src/generated/`，详见[生成和往返验证](./docs/ARCHITECTURE.md#33-契约内容与地图不是一条生成链)。
- TS 保持 `strict` 与 `noUncheckedIndexedAccess`，禁用 `@ts-ignore` 和无理由的 `any`。Rust 用 `Result` 传递错误；只在能证明不会失败时 `unwrap`，`#[allow(...)]` 须说明理由。

### 2.3 资产与可维护性

- **桌面美术不设统一硬上限。** 按[制作与运行预算](./docs/ASSET_PIPELINE.md#桌面美术预算)办。母版精度、离线采样、风格和变体数量由镜头效果决定；单件面数、贴图尺寸、旧工单配额和帧时百分比用于提示复核，不据此拒绝、自动降质或要求特批。比较相同机位的实机效果、帧时、卡顿、显存和加载；不能因取消配额就关闭 LOD 或放宽格式正确性、占地、阵营色、可读性、迷雾和发行检查。
- 先定设计与游戏镜头，再选制作手段。遵守[资产合同](./docs/ASSET_PIPELINE.md#阵营色按交付形态区分)：区分独立材质槽、建筑图集和 VAT 单位，不给所有模型强加同一个槽。作者源、运行副本、审片样稿不能混用。
- 浏览器客户端按 `assets/manifest.json` 解析资产，缺件回退通用模型或程序占位，不让未捕获异常阻断游戏。桌面另验部署清单，不能拿浏览器资源代替。
- 新源码原则上 ≤450 行，数据表按领域拆分；超过 800 行的文件不再塞新子系统。优先提取单一职责模块，避免为凑行数或假想异常层层封装。
- 测试聚焦核心不变量和真实回归，日常单测目标 <2 秒。优先增量验证，不为小改动克隆整仓、重烘全库或做无关压测。

## 3. 按改动选验证

**只改文档或资产，直接看表。** 改代码先按本轮文件选范围。高频命令可把 `pnpm` 换成 `node tools/dev.mjs`，省去包管理器启动，脚本与排队规则不变（`--help` 列支持项）。例如：

```powershell
node tools/dev.mjs verify:smart --plan --explain --only crates/empire-sim/src/nav/grid.rs  # 路径 → 检查及原因
pnpm verify:fast --only crates/empire-sim/src/nav/grid.rs          # 迭代时快测
pnpm verify:smart --only crates/empire-sim/src/nav/grid.rs        # 严格检查、短带与桌面重放
```

可重复 `--only` 覆盖多处改动，指定路径必须命中；0 项、跳过或缓存复用都不算本轮实跑。足以直接验收时跳过快测。**选路径不是隔离工作区**，仍会读到同树改动。涉及多类改动时合并下表要求，已通过的相同步骤不重复跑。 用 `pnpm dev:dashboard --quick --open` 查队列、失败项和证据；核对版本时去掉 `--quick`。

| 改动 | 验什么 |
| --- | --- |
| 仅文档、工单 | `pnpm squad:status --docs`；清单过期用 `pnpm squad:status --sync-docs`，复核差异再查。不跑 Cargo。 |
| Rust 源码 | 所改包 `clippy -- -D warnings` 和 `test`，改接线同验 `empire-client`。独立工具用自己的 manifest。仅改核心包不编 Bevy。见 [Rust 示例](./docs/DEV_TOOLKIT.md#g-rust-工具链)。 |
| 桌面模拟与内容 | `pnpm data:lint --desktop`、`pnpm sim:lab --verify`。smart 只跑短冻结带且可复用；涉及长局补对应用例，正式门禁全带实跑。移植逐 tick 加 `--every-tick`，见[回归](./tools/sim-parity/README.md)。 |
| 桌面 AI | 演武台加 `--repeat` 检查自主复跑。用 `pnpm sim:arena:rs --desktop` 指定局长和独立输出目录，换边检查升代、终局、卡死和胜率。见[桌面回归](./docs/DEV_TOOLKIT.md#桌面回归别把摆拍当实战)。 |
| 原生输入、渲染、HUD | 用本轮构建。迭代 `pnpm qa:desktop --failed` 或 `--scene battle`，交付跑全矩阵；交互跑 `pnpm qa:play`，未覆盖操作用[独立窗口](./docs/DEV_TOOLKIT.md#windows-桌面版)补验。仅改 WebView 的 `web/` 资源不重编。 |
| 模型、Blender 脚本 | [按 ID 增量构建与检查](./docs/ASSET_PIPELINE.md)，新 GLB 跑 `pnpm assets:validate`。只换运行资产复用已编客户端，不编 Bevy。 |
| 桌面美术成本变化 | 对受影响的镜头同机交替复测；[帧时对照](./tools/desktop-review/README.md#美术改动的帧时对照)看平均、P95、长帧和推进速度。只改离线母版且交付物未变，不重跑实机。 |
| 音频 | 核对[音频清单](./crates/empire-client/assets/audio/manifest.json)或[曲表](./crates/empire-client/assets/audio/music/cues.json)，触发对应事件并试听。改音频运行时同验 Rust。 |
| 浏览器维护 | 模拟修复跑 `pnpm sim:arena --matches 2 --ticks 600`；UI / Three.js 跑 `pnpm qa:visual --extra-scenarios civ_parade,slope_march`。不代替桌面验证。 |
| 里程碑合并 | `pnpm verify`（不用 `--retry`）含根工作区、独立 Rust 工具、工具自测、双内容、全资产、演武台与全冻结回放。补慢测和递归构建；可改用 `pnpm verify:full --with-build` 一次覆盖。发行用 [`pnpm verify:release`](./docs/DEV_TOOLKIT.md#发行验收)，不叠跑。 |

### 编译与资源

- 编译、测试、Clippy 和长局走 job-lock。自带队列的入口直接运行；优先用 `verify:smart` 让连续 Cargo 检查一次排队。手动 Cargo 用 `--resource compile` 单编译、8 jobs；独立长局 `--resource sim --threads N`（总计 ≤8），实机 `gpu`，轻量检查 `light`。共享输出声明 `--output`，隔离计时或需要全局独占才用 `--exclusive`。
  ```powershell
  node tools/job-lock/cli.mjs run --name sim-lint --resource compile -- cargo clippy -p empire-sim --jobs 8 -- -D warnings
  ```
- 只用 `E:\rtx\target`，不另设 `CARGO_TARGET_DIR` 或临时加 `--features`。改构建配置、依赖或默认特性先错开其他编译并同步版本，见[构建协作](./docs/DEV_TOOLKIT.md#g-rust-工具链)。

### 用实际结果验收

- 框选要核对选中了谁、下令后谁动了；建造要看扣费与落地；动画与声音要连续看、听。静帧不能证明交互，演武台短局不能证明联赛平衡。
- 报告版本、场景或种子、关键操作、结果和未验证项。遇到失败先区分本轮改动与已有问题，不能把未跑的检查写成通过。达标即交付。

## 4. 协作与交付

- 工单控制在 30–50 行，列目标、约定、Allowed / Forbidden 和验收命令。主代理直接派单与集成，不层层转派。
- 向本机 Codex 桌面线程派单前读 `$HOME\.codex\policies\windows-codex-cli.md`，只用下列入口，不用 `codex exec resume` 或不可见的 `--ephemeral`：
  ```powershell
  & "E:\codex-tools\bin\codex.exe" queue --resume --thread "<THREAD_UUID>" --message "<工单说明>"
  ```
- 验证通过后按文件核对 `git diff` 和 `git diff --cached`；只提交本轮已验收改动，不覆盖、暂存或夹带他人的工作。里程碑确认门禁和 `pnpm squad:status` 通过，独立的视觉检查可并行。
- **推送和发行分开。** 用 Conventional Commits 小步提交，在 `main` 安全提交后执行 `git push origin main`，只推已验收的提交，核对远端 SHA。日常推送不跑发行流程，不要求打包、签名、访问 CNB 或更新版本号。
- **只有用户明确要求发行时才发行。** 提交、合并、推送、本机试玩或仅要求打包都不代表授权发布。发行时按[发行手册](./tools/desktop-package/updates/README.md#下一次发版)核对目标提交与包来源，验收后发布并匿名验签版本标签和 `stable`。CNB 只放可公开的游戏成品，不传源仓、存档或密钥。
- 工单验收并合入后移到 [archive](./docs/tasks/archive/)，更新[看板](./docs/PROJECT_BOARD.md)、相对链接和自动清单。待复验项保留，不能靠移动文件代替验收。设计、工具和结论更新对应权威文档，不另建零散笔记。
- **美术资产只提交定稿，所有分支都一样。** 试制、候选、对照、试烘和逐轮导出放在已忽略的 `tmp/<任务名>/`，不要用临时提交再回滚或删除来保存迭代。按资产 ID 完成构建、检查和审片后，只暂存本轮选定的最终源稿、必要依赖、按发布规则须入库的运行文件和最小验收证据。提交前用 `git diff --cached --stat` 逐项核对，排除旧版、备份和无关重导出。新版定稿直接替换原路径，不并存淘汰版。
- **Agent 负责收尾，过程件默认不留。** 临时产物放已忽略的 `tmp/<任务名>/`，测试在 `finally` 清理。每轮确认替代版本可用后即回收自己生成的废稿、帧序列、试烘缓存、探针副本和重复导出，不攒到交付才处理；不因“用户以后可能想看”保留整轮素材，不用跨盘迁移代替清理。
- **全项目审片只留最新验收通过的一套，不按任务、线程或日期各留一套。** 日常验收不默认制作审片页。新版入口和所需媒体验证可用后，交付者当轮清掉旧页及其专用截图、视频、缩略图和打包副本；不等自动清扫或 E 盘告急。新一套需要的前后对比算同一套。按[交付回收](./docs/DEV_TOOLKIT.md#交付回收)核对依赖、并行占用和清理后的 E 盘余量。
- 保留游戏成品及依赖、源稿、玩家数据、测试报告、最小复验证据和仍需定位的失败现场。优先记录版本、种子、命令、指标和代表性对照，不保留可重建的每个快照。交付、暂停或换手前核对本轮残留及占用，清理不能破坏其他 Agent 的工作。入库每批最多 5 张最终审片图、每提交新增非资产合计 ≤1 MB。
- 多轮专项任务首次试做前按[交付回收](./docs/DEV_TOOLKIT.md#交付回收)用 `-Watch` 登记最终入口，把可丢弃的中间件分批写进 `tmp/<任务名>/_scratch/<批次>/`，必须混放时把临时件放在批次内的 `discard/`。成品、源稿、存档、复验证据及成品依赖留在外面，验收通过后最后写入口。单次任务沿用封账；批次外混放的过程文件用 `-Retire` 逐文件登记。自动回收只兜底，禁止按目录年龄整批删除。
- 仅需隔离时开临时工作树，不预复制部署资产。合并当天由创建者核对独有改动、忽略文件及占用再回收，不丢未合入工作和验收材料。结束时释放自己启动的进程、探针和算力。
