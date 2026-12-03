# TASK-243 · 构建与协作效率工具

状态：2026-12-04 归档。共享缓存、重活队列（job-lock）与清理命令已在日常使用；八席审片与镜头路径工具等渲染侧接入时另行派单。负责人为 Codex，主代理验收。

## 背景（2026-12-01 实测）

- E 盘写满（os error 112），主代理的整套 Bevy 编译中途失败。已手动清理到 `target/` 24 GB、E 盘空闲 56 GB，本工单防止再次堆积。项目文件夹 98.8 GB，其中 `target/` 61 GB：十几条构建通道各编一份 Bevy，开发特性稍有不同就整套重编。`tmp/` 里 8 GB 是已结束任务的临时目录，一直没清理。
- 一次被打断的编译占着构建锁 20 分钟；Codex 的对照任务、Blender 烘焙和主代理的编译同时运行，互相拖慢，性能数据测不准。
- Codex 的电脑操作助手 node 进程不断累积，最老的已经运行 100 多个小时。

## 目标

1. **一份共享的编译缓存，所有人复用**：
   - 所有构建（Codex、主代理、`E:\rtx-art` 工作树、测试、工具）都用 `E:\rtx\target`，不再单独开通道；
   - 开发特性固定为一套，写进 `crates/empire-client/Cargo.toml` 的 `default`：`dynamic_linking`、`embedded_watcher`、`webview2-hud`。谁都不在命令行另加 `--features`，Bevy 只编一次，所有人复用；
   - 发布构建用 `release` 配置，同样只保留一套特性；
   - 加 sccache 作第二层缓存，即使有人用了别的目录，依赖也从缓存直接取；
   - 链接器换成 rust-lld；
   - 报告全量和增量编译用时。
2. **日常工作不编 Bevy**：
   - 门禁按 AGENTS.md §4.1.1 的改动范围执行：只改模拟核、契约或工具时，只编那个 crate；
   - 宿主和输入里不依赖 Bevy 的逻辑（选择规则、情境指令判定、指令转换、HUD 数据组装、视图插值）挪进新 crate `empire-host`，依赖 contracts 和 sim、不依赖 Bevy，单测几秒完成。`empire-client` 的 `host/`、`input/` 只留 Bevy 接线（系统注册、资源、窗口和鼠标事件）；
   - 现有测试随逻辑一起迁移；`input/tests.rs` 里不需要 Bevy 的部分改成 `empire-host` 的单测；
   - 在引擎里审资产，直接运行共享缓存里已编好的客户端，换资产不重编。
3. **重活排队**：一个小工具 `tools/job-lock`。Bevy 全量编译、整局对照、Blender 批量烘焙、性能测试都要先领锁再运行，同时最多 2 个；其余排队，并打印"在等谁"。轻活不受限制。
4. **缓存、临时目录与进程清理**：
   - 新增 `pnpm clean:target`：删除当前特性组合用不到的旧变体，以及过期的 `incremental` 会话。判断依据是"当前依赖图是否还引用"（用 `cargo` 的构建计划或 sccache 的命中记录），不能按写入时间判断。2026-12-01 主代理按写入时间手动删过一次（1298 个变体，腾出 19 GB），误删了仍在复用的 Bevy 变体，导致它们被重编。这个工具只由 Codex 运行；`target/` 超过 35 GB 时自动提醒；
   - 每个任务收尾时删除自己在 `tmp/` 下的目录；
   - 新增 `pnpm clean:stale`：列出 24 小时没有写入、也不在运行中的缓存和临时目录，确认后删除；
   - 子代理和电脑操作助手结束时退出自己的 node 进程。
5. **引擎内审片卡**：`cargo run -p empire-client` 配合 `EMPIRE_SCENE=review` 和资产列表，在真实渲染器里为每件资产出图：默认缩放、黄金时刻光照、8 种阵营色并排。资产交付前先跑一遍，主代理只审自查通过的。截图机制可复用 `render/diagnostics.rs` 里的 `EMPIRE_SHOT_REQUEST`。
6. **画面与性能回归**：固定几个机位，`EMPIRE_LAB_FOCUS` 加缩放截图，与基准图做差异对比；再跑一段固定镜头路径，记录 P50/P99。在空闲时段通过第 3 项的锁运行。

## 文件边界

- Allowed：`tools/**`、`.cargo/config.toml`、根 `package.json` 的脚本、`crates/empire-client/Cargo.toml`、根 `Cargo.toml` 的 workspace 成员、新建的 `crates/empire-host/**`、`crates/empire-client/src/host/**` 和 `src/input/**`、本工单。
- 第 5、6 项需要渲染侧配合时，向主代理提接口需求，不直接改 `src/render/**`。

## 验收

- `E:\rtx` 项目文件夹 ≤ 60 GB，其中 `target/` ≤ 35 GB；全员只用一份共享缓存，Bevy 每种配置（开发、发布）各只有一个变体。
- 修改一个渲染文件后的增量编译、改着色器后的热重载生效时间，各给出实测数据。
- 同时发起 4 个重活时，锁按顺序放行，没有失败。
- `cargo test -p empire-host` 不编 Bevy，冷启动编译 ≤ 2 分钟、增量 ≤ 15 秒；只改模拟核的一次提交，门禁全程不出现 bevy 相关的 Compiling 行。

## 当前使用方式与验证

- `cargo run -p empire-client` 使用统一的默认特性。主工作树和 `E:\rtx-art` 的 `target` 指向同一个目录。`pnpm desktop:build` 通过重活队列使用共享缓存，并在本机可用时启用 sccache。发布构建用 `release`、静态链接和 WebView2，沿用 `rust-lld`。
- 在其他 Git 工作树的根目录运行 `node E:\rtx\tools\build-cache\cargo.mjs run -p empire-client`。Cargo 在同一 `target` 内复用 Bevy，并按工作树区分本仓库 crate 的产物。实测表明，两个工作树的同名 crate 共用同一产物名时，Cargo 可能运行上一工作树的测试二进制。
- 统一开发特性后的客户端首次编译加单测耗时 **8 分 28 秒**，12 项通过。缓存就绪后生成客户端可执行文件耗时 **34.95 秒**，编译日志只有 `empire-client`。在隔离工作树仅修改一处渲染诊断常量，增量编译耗时 **12.39 秒**，启动器与队列的总墙钟 **14.30 秒**。主树客户端严格 Clippy 仍有 `render/vat.rs` 的两条既有告警。
- Vulkan 地形着色器运行中修改后，**0.60 秒**观测到 Bevy 的资产变更事件，**1.80 秒**时引擎截图已显示改色，期间无需编译。倾斜移轴着色器在 **0.37 秒**触发资产变更事件，**5.05 秒**时的截图仍未显示测试色。两次在隔离工作树使用对应构建的客户端和 DLL，测后已还原探针源码和着色器。
- `cargo test -p empire-host` 通过 20 项，2 项保留为手工验证。改动相机投影测试与 HUD 导入后，增量墙钟 **7.69 秒**，测试本身 **0.13 秒**。严格 Clippy 通过，过程无 Bevy 编译。
- `node tools/job-lock/cli.mjs run --name <任务> -- <命令>` 提交重活。四进程实测按顺序全部完成，同时最多两个。`--exclusive` 用于清理和性能测量。
- `pnpm clean:target` 和 `pnpm clean:stale` 默认预览。清理只接受已保存计划，并在同一独占队列中重新核对依赖证据、锁与路径。一次现场清理确认 74 个空闲 Codex 辅助进程已退出，退出前合计 **1,991 MiB** 私有内存，当前桌面工具调用复测通过。
- 原 `target/sim-lane` 的开发和发布 Cargo 产物已退役。在取得该通道的文件锁并核对使用进程后，移除了 2,265 个可重建文件，合计 **3.75 GB**。
- `pnpm desktop:review` 提供固定机位截图与同尺寸像素对比。已在 Vulkan 实机生成黑林的三个固定机位截图，均为 1280×720。同一组截图自比为 0 差异。八席审片与镜头路径工具等待渲染侧接入，协议见 [工具说明](../../../tools/desktop-review/README.md)。
