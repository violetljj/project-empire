# AGENTS.md — 《代号：帝国 (Project Empire)》双 AI 工程宪法

本文件是 **Antigravity** 与 **Codex** 在本仓库协作开发时的最高工程准则。任何新功能、算法、建模脚本或修复都必须严格遵守本文件规定的模块边界、确定性红线与验证流程。

> **2026-12 技术路线决议**：产品主线为 Windows 桌面原生，采用 **Rust 确定性模拟核 + Bevy 渲染 + WebView2 叠加 HUD**，详见 [docs/ARCHITECTURE.md §3](./docs/ARCHITECTURE.md)。`crates/` 是主线，`packages/` 中的内容、契约和资产工具仍供桌面使用；Three.js 浏览器版可玩，同时充当移植对照基准。**`packages/sim` 冻结新功能，只修 bug。** `empire-native/` 的手写 wgpu 渲染器停止开发，只保留工具。

---

## 1. 仓库定位与双 AI 分工边界

| 角色 | 主导模块 | 核心职责 |
| :--- | :--- | :--- |
| **Antigravity** | **美术方向与视觉表现**：`docs/ART_DIRECTION.md`（风格圣经）、`crates/empire-render`（含 look）、`crates/empire-hud`（含 WebView2 脚本）、`crates/empire-client-core`、`empire-client/src/main.rs`、配乐与环境声方向、`packages/client/src/ui/**`；**架构与集成**：`crates/empire-contracts` 手写部分、`packages/contracts`、`packages/data`、`docs/`、全局集成 | 画风、配色、材质、光影、后处理、地形与植被外观、界面与 HUD 设计、全部美术资产的审片定稿；Bevy 客户端骨架与渲染管线；契约维护；编写任务工单；统一集成与验收 |
| **Codex** | **模拟与工程**：`crates/empire-sim`、`crates/empire-net`、`crates/empire-host`、`crates/empire-client` 中的 `src/host/**` 与 `src/platform/**`，`crates/empire-input`、`crates/empire-audio`（音频运行时与音效），`tools/sim-parity`、`tools/sim-profile`、`tools/contract-gen`、`tools/desktop-package`，`packages/sim`（冻结，只修 bug）；**美术生产**：`packages/assets-gen`、`tools/desktop-assets` | Rust 模拟核移植与逐位对照、HPA*/流场/ORCA 避障与阵型、RMS 地图生成、四层智能 AI；模拟宿主、输入与指令、联机、打包；契约自动生成；**按风格圣经生产资产：概念设计稿（内置文生图）→ Blender 5.3.0 建模、贴图、蒙皮与动作全闭环**、顶点动画贴图烘焙、风格化贴图与 2D 美术 |

**分工检查**：`pnpm squad:status --files --owner codex` 或 `--owner antigravity`。工具对桌面 crate 做路径提醒，不是编辑锁，也不替代工单的 Allowed/Forbidden。例外：`empire-contracts/src/generated/` 由生成工具维护；`empire-client` 的 host/platform 归工程，运行资产由资产线维护，其中 `assets/audio/music/`、`assets/audio/ambience/` 归主代理。新 crate 同步 [分工映射](./tools/squad-status/src/status.ts) 和[架构清单](./docs/ARCHITECTURE.md)。

### 模块依赖红线（严格 DAG，禁止反向或循环依赖）

**主线：Rust crates**（“→”表示依赖，完整清单以各 Cargo.toml 为准）

- `empire-contracts` 无内部依赖；`empire-sim`、`empire-net` 各自只依赖 contracts。sim 不依赖 Bevy、wgpu、窗口或系统时间。
- `empire-host` → contracts、sim、net；负责模拟线程、视图交换、选择与指令规则、HUD 数据组装，不依赖 Bevy。
- `empire-client-core` 共享 Bevy 资源。render、input、audio、hud 各自是独立 crate；HUD 还用 input 的接口。最外层 `empire-client` 负责装配，不把表现层反向带入宿主。

内容仍以 `@empire/data` 的 `ContentPack` 为唯一真相源，编译成 JSON 后供 Rust 加载。

**浏览器版（维护模式，同时是移植对照基准）**
```text
@empire/contracts   (零内部依赖，纯类型 + Zod Schema)
        ▲
@empire/math        (依赖 contracts；定点数学 / PRNG / 空间索引 / 确定性哈希)
        ▲
@empire/data        (依赖 contracts；可拓展内容包 ContentPack 与注册表编译)
        ▲
@empire/sim         (依赖 contracts, math, data；100% 无头确定性模拟核，严禁引用 DOM / WebGL / Three.js)
        ▲
@empire/client      (依赖 contracts, math, data, sim；Vite + Three.js 渲染、Web Worker 宿主、微操、HUD、音效)
```

---

## 2. 六条不可违背的工程红线

1. **模拟核 100% 确定性（Determinism Law）**：
   * 在 `packages/math` 与 `packages/sim` 中，**严禁调用 `Math.random()`、`Date.now()`、`performance.now()` 或依赖非确定性集合遍历顺序**。
   * 在 `crates/empire-sim` 中，**禁止浮点数参与权威状态，禁止读取系统时间，禁止用 `HashMap`/`HashSet` 的遍历顺序驱动逻辑**（需要时用 `BTreeMap` 或固定哈希器）。多线程只允许"固定分块，按顺序归约"，并开启 `#![forbid(unsafe_code)]`。
   * 所有位置、速度、距离计算在权威状态中统一使用 **32 位整型定点数（1 逻辑瓦片 = `1000` 毫瓦片 `MILLI_TILE`）** 与 `@empire/math` 提供的 `SeededRng` / 查表三角函数（LUT）。Rust 版的这些函数必须与 TS 版逐位一致。
   * 每新增或修改模拟逻辑，必须保证 `pnpm sim:arena --matches 2 --ticks 600` 的重放一致性（相同种子 + 相同指令，最终 `stateHash` 100% 相同）。
   * **移植逐位对照只管规则引擎**：地图生成、数学库和规则子系统（经济、战斗、寻路、外交终局、迷雾）以 TS 版为对照，用 `tools/sim-parity` 验收：地图逐字段一致，同一份**固定指令带**喂给两边后逐 tick `stateHash` 一致。发现 TS 版的 bug 先记录，不要在移植时顺手改掉行为。
   * **AI 不做逐位对照（2026-12-02 决议）**：Rust AI 在桌面主线上自主演进，不再要求与 TS AI 逐个决策或整局哈希一致，`seat-parity` 之类的 AI 决策对照不作验收门槛。AI 按行为验收：`sim-arena` 多局能打完整局、升到帝王时代、运用终局条款、不卡死，各文明胜率合理。AI 自身仍须确定性：相同种子 + 相同输入，重放哈希一致。
2. **零硬编码内容规则（Zero Hardcoded Civ/Unit Branching）**：
   * 禁止在 `packages/sim` 中写 `if (civId === 'xuanyao')` 或 `if (defId === 'knight')` 类特判。
   * 文明被动、时代解锁、科技加成、单位替换必须通过 `@empire/data` 的 `ContentPack`、`StatModifier`、`EffectHook` 与 `ArmorClasses` 标签系统表达。
3. **契约先行（Contract-First）**：
   * 任何跨包通信数据结构（`SimCommand`、`RenderSnapshot`、`SimEvent`、`ContentPack`、`AssetManifest`、`MapDocument`、`IAIController`）必须先定义在 `packages/contracts` 并同步更新 Zod Schema。
   * Rust 侧的同名结构定义在 `crates/empire-contracts`，由主代理维护，序列化格式与 Zod Schema 保持一致；新增字段时两边同步修改。
4. **AI 不作弊原则（Fog-of-War Honesty）**：
   * 所有 `IAIController` 实现只能读取经战争迷雾过滤后的 `PlayerView`，输出标准 `SimCommand`，不得直接读写 `World` 内部敌方未探索实体状态（除非显式开启测试用调试标志）。
5. **资产优雅降级（Asset Decoupling）**：
   * `packages/client` 通过 `assets/manifest.json` 解析 3D `.glb` 与 2D 贴图，缺失资产时必须自动降级到通用时代模型或程序几何占位，严禁抛未捕获异常阻塞游戏运行。
6. **严守 TypeScript 严格模式与 Rust 严格检查**：
   * 全仓库启用 `strict: true` 与 `noUncheckedIndexedAccess: true`，禁止新增 `@ts-ignore` 或无理由 `any`。
   * Rust 代码必须通过所改 crate 的 `cargo clippy -p <crate> -- -D warnings`（范围见 §4.1.1，里程碑合并时再跑全工作区）；除 `unwrap` 能证明不会失败的位置外，用 `Result` 传递错误；没有注明理由，不得写 `#[allow(...)]`。

---

## 3. Blender 5.3.0 本地资产管线规范

本机 Blender 安装路径（默认探测顺序：`BLENDER_BIN` 环境变量 → Steam 默认路径 → PATH）：
* **路径**：`F:\SteamLibrary\steamapps\common\Blender\blender.exe`
* **版本**：**Blender 5.3.0**

### Blender 5.x Python API 强制注意点（防止旧版 3.x 脚本报错）
1. **Principled BSDF 端口**：禁止使用已移除的旧名（如 `Specular`、`Subsurface Color`、`Transmission`）；使用 4.x/5.x 标准名称（`Base Color`、`Metallic`、`Roughness`、`IOR`、`Specular IOR Level`、`Coat Weight`、`Emission Color`、`Emission Strength`、`Alpha`）。
2. **平滑着色**：禁止调用已废弃的 `mesh.use_auto_smooth = True`；通过 `for p in mesh.polygons: p.use_smooth = False/True` 或按法线角分割/倒角修改器控制硬边风格化切面。
3. **动作与动画导出**：为动作兼容 Blender 4.4+/5.x Slotted Actions，优先使用高阶 API `obj.keyframe_insert(...)` 写入关键帧，或在操作 FCurves 时通过 `packages/assets-gen/blender/common_utils.py` 提供的兼容辅助函数处理。
4. **坐标系与原点**：建模完成后统一执行 Apply Transform，使 **底面几何中心位于 `(0, 0, 0)`**，glTF 导出开启 `export_yup=True`（导出后为 glTF 标准 `+Y` 向上、`+Z` 朝前），**`1.0 Blender meter = 1.0 logical tile`**。
5. **阵营色材质槽**：所有可随玩家阵营变色的部件（旗帜、屋顶饰带、盾牌、披风）必须使用名为 **`MAT_TEAM_COLOR`** 的独立材质槽；Three.js 与 Bevy 客户端加载时都按这个槽名替换为带阵营色的共享材质。
6. **强制校验**：任何新生成的 `.glb` 必须通过 `pnpm assets:validate` 校验（检查 GLB 头、节点原点偏移、尺度包络、三角面数预算、`MAT_TEAM_COLOR` 规范与动画名称）。

---

## 4. 极速调试、复用工具链与标准验收命令

**强制协作规范**：任何 AI（Antigravity / Codex）在日常迭代中**必须优先使用极速工具链**缩短反馈环，严禁动辄全量重烘 Blender 模型或靠肉眼盲调数值。完整参数见 [docs/DEV_TOOLKIT.md](./docs/DEV_TOOLKIT.md)。

### 4.1 场景 → 必用工具速查矩阵

| 你正在做什么 | 立刻调用的极速工具 | 典型耗时 |
| :--- | :--- | :---: |
| **只改文档、工单归档** | `pnpm squad:status --docs`；清单过期用 `pnpm squad:status --sync-docs` 后复查 | 无 Cargo |
| **改完代码日常快检** | `pnpm verify:fast`（含按改动选取的 Rust 测试；先看 `--plan`） | 视编译缓存 |
| **原生窗口、渲染与 HUD** | `pnpm desktop:probe --help` → 独立窗口实测 → `pnpm qa:desktop`；检查本轮二进制 | 视场景 |
| **桌面规则与 AI** | `pnpm data:lint --desktop`、`pnpm sim:lab`、`pnpm sim:arena:rs`，旧规则固定带另验 | 视局长 |
| **浏览器版 UI / Three.js 渲染** | `pnpm qa:visual --extra-scenarios civ_parade,slope_march` | ~15s |
| **改完 1~3 个 Blender 3D 模型** | `pnpm assets:build --only <id1,id2> --skip-previews` + `pnpm assets:inspect --id <id>` | ~5–8s |
| **新增实体 / 科技 / 文明被动** | `pnpm pack:scaffold ...` → `pnpm data:lint` → `pnpm balance:lab --mode matchups` | ~2–5s |
| **排查确定性哈希分叉 / 复现录像 Bug** | `F9` 调试台导录像 → `pnpm replay:doctor --file <replay.json>` | ~2s |
| **浏览器版秒测高低坡 / 8 文明 / 攻城 / 采集** | 浏览器按 **`F9`**（或直达 `?scenario=civ_parade&dev=1`、`?scenario=slope_march&dev=1`、`?scenario=siege_battle&dev=1`） | 1s |
| **多线并行检查工作区状态与边界** | `pnpm squad:status`（只读；`--fast` 会额外执行 verify:fast，可能启动编译） | 不含编译 |
| **里程碑提交 / 合并前最终门禁** | `pnpm verify`（包含工作区 clippy、测试、固定规则回归） | 视队列与缓存 |
| **改完 Rust 代码日常快检** | `cargo test -p <所改 crate>`（模拟核只编自己，不碰 Bevy） | 秒级 |
| **Rust 模拟核移植验收** | `tools/sim-parity`（TASK-217 建立，用法见其 README） | — |
| **Rust 提交前门禁** | 按改动范围执行，见 §4.1.1 | — |

### 4.1.1 Rust 门禁按改动范围执行（2026-12 起）

Bevy 编译又重又贵，而且 `check`、`clippy`、`build`、`test`、`release` 各存一份 Bevy 编译结果。**只有真正改了客户端代码才编 Bevy。**

| 本次改动 | 必跑门禁 | 编 Bevy |
| :--- | :--- | :---: |
| 只改 `empire-sim`、`empire-contracts`、`empire-net`、`empire-host`、`tools/*` 的 Rust | `cargo test -p <crate>` + `cargo clippy -p <crate> -- -D warnings`；改了模拟逻辑再加 `tools/sim-parity` 固定指令回归 | 否 |
| 只改资产、Blender 脚本、文档 | 各自的资产或文档命令，不跑 cargo | 否 |
| 改了客户端层（`empire-client`、`empire-client-core`、`empire-render`、`empire-input`、`empire-audio`、`empire-hud`） | 对实际改动的 crate 跑 `cargo clippy -p <crate> -- -D warnings` + `cargo test -p <crate>`；改接线同验 client | 增量 |
| 里程碑合并 | `cargo clippy --workspace -- -D warnings` + `cargo test --workspace` + `pnpm verify` | 是 |

- 所有 cargo 命令只用一份共享缓存 `E:\rtx\target`，不另设 `CARGO_TARGET_DIR`，不在命令行另加 `--features`（开发特性固定在 Cargo.toml 的默认值里，见 TASK-243）。
- **编译排队与限核**：凡是编译、测试、clippy 或长局，一律经 `node tools/job-lock/cli.mjs run --name <标签> --exclusive -- cargo ...` 排队，两条线程不能同时编译。cargo 统一加 `--jobs 8`，长局线程池不超过 8，避免把本机（18 核）吃满。
- **编译配置一改就全量重编**：`Cargo.toml` 的 `[profile.*]`、`.cargo/config.toml`、依赖版本和默认特性，只要改了任何一项，Bevy 就要整体重编（约 15 分钟）。这类改动由主代理趁另一条线程空闲时做，推送后在转发里通知对方。收到通知后，另一条线程必须先把分支 rebase 到 `origin/main` 再编译；用旧配置编一次，双方都得再全量重编一遍。
- **dev 只留行号表**（2026-12-05 起）：本仓 crate 的 `debug = "line-tables-only"`，依赖不带调试信息。panic 和回溯照常带文件与行号。需要调试器逐变量查看时，临时设 `CARGO_PROFILE_DEV_DEBUG=full`；这同样会触发全量重编，先和另一条线程错开，用完即撤。
- **`.meta` 固定为 LF**：`.gitattributes` 已为 `*.meta` 指定 `eol=lf`。如果 `git status` 又列出大批 `.meta`，而 `git diff` 为空，那只是索引里记的文件状态过期了：运行 `git add -- <这些文件>` 刷新即可，暂存区不会产生改动。不要提交只改了换行符的 `.meta`。
- **cargo 收尾清扫**：本机的 `cargo.cmd` 会把 build、test、check、clippy 转交给 `tools/clean-workspace/cargo-build.mjs`，结束后清扫共享缓存，删除已不再引用的编译单元。清扫阈值为：共享 target 超过 35 GB，或 E 盘剩余不足 20 GB 时，立即清扫。
- 在引擎里审资产，直接运行共享缓存里已编好的客户端；资产在运行时加载，换模型不需要重编。
- 未编译验证的代码不放进 `E:\rtx` 工作区；主代理在 `E:\rtx-art` 工作树开发，验证后再合入。
- 常驻工作树只保留 `E:\rtx` 和 `E:\rtx-art`。临时工作树合并当天由创建者移除，并清理该树独有的 target 产物。
- 临时产物统一放在 `tmp/<任务名>/`，由产生方在交付后清理。大于 2 GB 的中间产物用完立即删除。
- 日常运行 `pnpm clean:cache` 和 `pnpm clean:tmp`，也可用 `--preview` 查看将清理的目录。

### 4.2 常用命令一览

完整的首次准备与原生启动见 [README](./README.md)，跨工作树共用 target 的排队规则见上节。工具自带队列时直接使用入口。

```bash
# === Rust 主线（crates/） ===
node tools/job-lock/cli.mjs run --name sim-test --exclusive -- cargo test -p empire-sim --jobs 8
node tools/job-lock/cli.mjs run --name sim-lint --exclusive -- cargo clippy -p empire-sim --jobs 8 -- -D warnings
pnpm desktop:probe --help                                    # 原生实机排查
pnpm squad:status --docs                                    # 只读文档体检；不触发 verify:fast

# === 日常极速反馈 ===
pnpm verify:fast                                             # 按改动选快测（可能编译 Rust）
pnpm squad:status                                            # 多线分区、文档、浏览器资产与最近巡检
pnpm data:lint                                               # <1s 声明式数据引用/循环前置/资产缺口静态体检

# === 视觉与浏览器沙盒调试 ===
pnpm dev                                                     # 启动开发服 (http://127.0.0.1:5173/)；页面内按 F9 呼出神模式调试台
pnpm qa:visual                                               # 自动化 Chrome 实机巡检 (1280x800 + 1024x768, 0报错/0溢出断言 + 拼图)
pnpm qa:visual --extra-scenarios civ_parade,slope_march      # 追加抓拍内置沙盒场景

# === 仿真、平衡与录像诊断 ===
pnpm balance:lab --mode matchups --budget 1000               # 兵种等造价自动对撞克制热力表
pnpm balance:lab --mode civ-economy --ticks 1800             # 8 文明发育曲线对比
pnpm replay:doctor --file <replay.json>                      # 确定性录像回放 + 首个分叉 Tick 二分定位（支持 --emit-test 生成单测）
pnpm pack:scaffold --kind unit --id <id> --name <名称>       # Zod 校验通过的声明式内容脚手架
pnpm sim:arena --matches 2 --ticks 600                       # 无头确定性仿真与重放哈希校验（支持 --civA/--civB/--round-robin）

# === Blender 5.3.0 增量资产管线 ===
pnpm assets:build --list                                     # 列出全部资产 ID 与所属生成器
pnpm assets:build --only stone_mine,mangonel --skip-previews # 增量重导单个/多个模型（安全合并 manifest.json）
pnpm assets:inspect --id mangonel                            # 3 秒输出单体三视图 + 轮廓 + 蓝红阵营色审片卡
pnpm assets:build                                            # 全量构建全部 .glb / 贴图 / 图标与 manifest.json
pnpm assets:validate                                         # 校验全部 .glb 合同（面数/原点/尺度/MAT_TEAM_COLOR/动画轨）

# === 全量构建与最终验收（提交/合并前必跑） ===
node tools/job-lock/cli.mjs run --name ts-types -- pnpm typecheck
node tools/job-lock/cli.mjs run --name ts-tests -- pnpm test
node tools/job-lock/cli.mjs run --name ts-build -- pnpm build
pnpm verify
```

---

## 5. 文档索引与任务工单

* **项目总控看板（里程碑/工单/技术债/平衡）**：[docs/PROJECT_BOARD.md](./docs/PROJECT_BOARD.md)
* 玩法与数值总设：[docs/GDD.md](./docs/GDD.md)
* **美术方向与风格圣经**：[docs/ART_DIRECTION.md](./docs/ART_DIRECTION.md)（电影感微缩写实；新画风的一切资产、着色、光照与界面以它为准）
* **文明设计圣经（八文明的玩法与视觉身份，桌面版）**：[docs/CIVS.md](./docs/CIVS.md)
* **地图设计圣经（骨架加填充、设计出来的运气与底线、大厅五图与各席位，桌面版）**：[docs/MAPS.md](./docs/MAPS.md)
* 浏览器版历史灵感与 M4–M7 蓝图：[docs/INNOVATION_GAMEPLAY_BLUEPRINT.md](./docs/INNOVATION_GAMEPLAY_BLUEPRINT.md)
* **极速开发、测试与调试工具手册**：[docs/DEV_TOOLKIT.md](./docs/DEV_TOOLKIT.md)
* 技术架构与拓展规范：[docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)
* 美术与 Blender 5.3 资产合同：[docs/ASSET_PIPELINE.md](./docs/ASSET_PIPELINE.md)
* 桌面阶段证据与建议验收：[docs/MILESTONES.md](./docs/MILESTONES.md)
* 当前进行中工单：[docs/tasks/](./docs/tasks/)（已完成工单统一归档于 [docs/tasks/archive/](./docs/tasks/archive/)）

---

## 6. 项目管理、仓库治理与反“屎山”红线

随着系统与多 AI 并行规模扩大，任何提交必须严格遵守以下仓库与代码洁净准则：

1. **单文件复杂度红线（防止上帝文件）**：
   * 新增源码文件原则上控制在 **`≤ 450` 行**，数据表按领域目录拆分（如 `entities/buildings.ts`, `entities/units.ts`），**严禁继续向已超过 `800` 行的单文件无脑堆砌新子系统**；新功能必须优先抽取独立、职责单一的模块再做薄壳接入。
2. **临时文件零污染**：
   * 任何测试、基准压测、审片脚本生成的临时目录必须在测试 `finally` 中自动清理，且禁止落盘到源码目录中；所有工具输出目录必须纳入 `.gitignore`（如 `tools/qa-visual/out/`、`.task*-benchmark/`）。
   * 排查材料存入已忽略的 `tmp/<任务名>/`。仓库只留结论文字和最终审片图，每批最多 5 张。单个提交新增的非资产文件合计不得超过 1 MB。
3. **工单生命周期闭环**：
   * `docs/tasks/` **只保留当前进行中或待派发的工单**；工单验收通过并合并提交后，立即移入 `docs/tasks/archive/` 并同步更新 [docs/PROJECT_BOARD.md](./docs/PROJECT_BOARD.md)。核对相对链接并用 `pnpm squad:status --sync-docs` 刷新清单，不能用自动归档代替验收。
4. **文档单一真相源（Single Source of Truth）**：
   * 禁止随意在根目录或子包乱建零散 `.md` 笔记；所有设计、工具、架构、里程碑更新必须落入第 5 节指定的对应权威文档。
5. **多 AI 并发文件边界、Codex 桌面端派单与小步提交**：
   * 并行派单前必须明确零重叠的文件写入边界；
   * **向本机 Codex 桌面端线程派活**必须使用 `& "E:\codex-tools\bin\codex.exe" queue --resume --thread <THREAD_UUID> --message "<工单说明>"`（将指令直接排入用户可见的 Codex 桌面会话，**严禁**误用 `codex exec resume` 撞写锁或私自改跑桌面端不可见的 `codex exec --ephemeral`）；
   * 每个绿灯里程碑完成后及时执行 `pnpm verify` + `pnpm squad:status` 体检并以规范 Conventional Commit（`feat(mX): ...`、`refactor(...): ...`、`chore(repo): ...`）安全提交，**每次在 `main` 安全提交后顺带执行 `git push origin main` 同步至 GitHub 仓库（`https://github.com/violetljj/project-empire`）**（仅推送已验收提交，工作区未提交的外部改动继续保持隔离）。
   * **快收口与极简工单**：日常里程碑验收提交与 Codex 派单由主代理单线直跑（不额外套多层 `/swarm` 传话），`pnpm verify` 与 `pnpm qa:visual` 等独立门禁优先并发拉起、遇到 1–2 处集成小冲突就地快修；派单文档控制为 **30–50 行极简结构**（目标条目、核心约定、`Allowed/Forbidden` 零重叠边界、验收命令），主看板 [PROJECT_BOARD.md](./docs/PROJECT_BOARD.md) 保持轻量，避免反复读写超长历史明细。
6. **务实简洁与反过度工程原则（Anti-Over-Engineering）**：
   * **拒绝“雷霆大测试”**：单测聚焦核心玩法不变量与真实回归场景（日常测试目标 `< 2s`），**严禁**为了验一个小改动而克隆整个仓库跑全量镜像基准、或生成大量临时脚手架文件做冗余暴力测试。
   * **克制防御性编程**：信任同仓库内经 Zod Schema 与 TS `strict` 校验的内部契约，不为假想的极端输入层层套娃兜底，也不做无意义的过度抽象（模块拆解以“职责单一、好读好改”为准，而非机械凑细碎文件）。
   * **达标即交付，不钻牛角尖**：满足工单验收标准并跑通指定验证命令后立即收工交付，避免在边角优化上无休止返工拖慢整体节奏。
