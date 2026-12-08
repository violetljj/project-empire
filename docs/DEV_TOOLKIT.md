# 《代号：帝国 (Project Empire)》极速开发、测试与调试工具手册

> 本手册面向开发者与所有协作 AI（**Antigravity** + **Codex**），汇总仓库内置的全部可复用提效工具、URL 沙盒直达入口与标准调试工作流。

---

## 1. 游戏内神模式调试台（`F9`）与 5 大一键沙盒场景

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

## 2. 命令行极速工具大全

### Windows 桌面版

从仓库根目录运行。探针只需 Python 3 标准库，直接复用共享的 `target/debug/empire-client.exe`。改过客户端源码时运行一次 `pnpm desktop:build`。

**后期性能复测**：先编 `cargo build -p empire-client --profile profiling`，再设 `EMPIRE_PROBE_EXE=E:/rtx/target/profiling/empire-client.exe`，用 `--size 1920x1080 --env EMPIRE_OBSERVE=1 EMPIRE_MAP_SEATS=4 EMPIRE_SPEED=8 EMPIRE_FREEZE_AT=8000 EMPIRE_GPU_PASSES=1` 启动，冻结后取 60 秒的 `EMPIRE_GPU_PASSES`、`EMPIRE_RENDER_PHASES` 和 `EMPIRE_CPU_SPLIT` 的中位数。比较两个版本时只比 GPU 各通道：CPU 分段受后台编译影响，能差三倍。`prepare_views_acquire` 大，说明在等 GPU；小，说明 CPU 是瓶颈。`EMPIRE_GRAPHICS=high|medium|low` 会覆盖玩家存的画质档位，用来比较各档。

```powershell
$r = (python tools/desktop-probe launch --size 1280x720 --env EMPIRE_SCENARIO=economy EMPIRE_AI=off EMPIRE_FREEZE_AT=20 | ConvertFrom-Json).run
python tools/desktop-probe --run $r shot economy
python tools/desktop-probe --run $r stable --frames 8 --every 60
python tools/desktop-probe --run $r close
```

- 每局把 exe / DLL 复制到 `tmp/desktop-runs/<id>/`。探针用 `EMPIRE_WINDOW_BACKGROUND=1` 启动 debug 窗口，等 HUD 挂载和第一帧呈现后返回 `run`、`pid`、`hwnd`。两人同时操作时各传自己的 `--run`。
- `shot 名称 [--crop x,y,w,h] [--zoom N]` 和 `burst N --every 毫秒` 都用 PrintWindow。`stable` 返回左、中、右的连续帧差，`max` 是所有栏和帧对的最大值。
- `click x,y`、`drag x1,y1,x2,y2`、`key H`、`resize 1920x1080` 均作用于指定窗口。坐标从客户区左上角起算，单位是物理像素。`launch --scale 1.25` 设置界面缩放。
- `EMPIRE_SCENARIO` 支持 `opening` 开局、`economy` 采集施工、`battle` 双方交战、`town` 城堡时代城镇、`fog` 已探索地形与记忆建筑。场景使用固定种子和开局镜头。
- `EMPIRE_AI=off` 停用 AI 决策。`EMPIRE_FREEZE_AT=N` 发布第 N tick 后暂停模拟，渲染继续更新，可在日志中查 `EMPIRE_FROZEN tick=N`。
- `EMPIRE_LAB_FOCUS=x,z` 将镜头对准地图坐标。`EMPIRE_HUD_REVIEW_SELECT=town_center`（或 `villager`）让 HUD 展示本地玩家该类型实体的指令卡。
- `pnpm qa:desktop` 每局冻结后依次检查 1280×720 和 1920×1080，共十组。每组要求日志无 ERROR、三栏帧差均 < 0.3、HUD 已发布该尺寸的点击区域、帧率 ≥ 60 FPS。
- `EMPIRE_PROBE_FPS=1` 每秒记录主窗口交换链呈现帧数。QA 在冻结和 HUD 就绪后统一预热 3 秒，再用两个连续区间的总帧数除以总时长。`pnpm qa:desktop --min-fps 90` 可指定其他门槛。
- 十景拼图和逐场报告分别位于 `tools/qa-desktop/out/overview.png` 和 `tools/qa-desktop/out/report.json`。
- dev 配置只给本仓 crate 留行号表（panic 和回溯照样带文件与行号），依赖不带调试信息。客户端 PDB 从 527 MB 降到 129 MB，Bevy 动态库的 PDB 从 1.6 GB 降到 78 MB；改一个渲染文件后的增量编译从约 21 秒降到 10–15 秒。要用调试器逐变量查看时，临时在命令前加 `CARGO_PROFILE_DEV_DEBUG=full`，查完再去掉。这样做会让整个工作区重编一遍，要先和另一线程错开。
- 独立工作树首次运行 `pnpm install --offline --frozen-lockfile --config.package-import-method=hardlink`，再运行 `pnpm verify:fast`。新机首次安装去掉 `--offline`。同一卷上的工作树共用 pnpm 存储中的包文件，各自保留 `node_modules` 和指向本树源码的链接。

### A. 日常快测与视觉巡检
```powershell
# 1. 日常快测：全仓类型检查、核心回归，以及完整 M8B 文明与 M9 AI 测试
pnpm verify:fast

# 2. 多线工程体检（0.2 秒：分区文件改动、冲突检测、资产计数、最近视觉巡检得分）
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

#### 城堡攻防实机快验

```powershell
pnpm desktop:run --scenario siege_battle           # 桌面版直接进入已列阵的城堡攻防
pnpm qa:combat                                    # 实机下令并批进 240 tick
pnpm qa:combat --url http://127.0.0.1:18787/       # 用正在运行的桌面服验同一场
pnpm qa:combat --realtime                         # 以 1× 速度复验，对照最终哈希
```

快验按需构建并复用桌面客户端。Chrome 使用独立测试配置，从固定种子进入沙盒，关闭背景音乐并保留战斗音效。工具用键鼠给开场选中的单位下达攻击移动指令。每推进 20 tick，等战场画面接收新状态后再推进下一批。报告记录双方可见战损、局面哈希和耗时。双方均出现战损且页面、WebGL 和战场画面检查通过才返回成功。默认 240 tick 相当于 12 秒游戏时间。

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
pnpm sim:arena --round-robin --ticks 2400 --fast --workers 12 --profile --json "$env:TEMP/arena-before.json"
pnpm sim:arena --round-robin --ticks 2400 --fast --workers 12 --profile --json "$env:TEMP/arena-after.json" --compare "$env:TEMP/arena-before.json"
```

`--summary` 直接读命令日志，时间轴记录下令时刻。APM 和最长无指令时段按录像覆盖的游戏时间计算。排查 M10A 状态分叉时，用 `--compare` 对照政策冷却、信条、繁荣度、驿站争夺、贸易货物、地标目标时代及老兵等级。

竞技场 `--fast` 默认单次实跑，胜负已定时结束。`--verify-replay first` 可追加首场重放校验，`--dump-replay <目录>` 可保存录像。`--json` 写对局数据，配套的 `.timing.json` 记录性能；A/B 两次保持种子、文明席位、地图和测试参数一致。

### D. Blender 5.3.0 增量构建与批量审片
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

# 5. 全量重建、合同硬校验与资产防浪费审计
pnpm assets:build
pnpm assets:validate
pnpm assets:audit                                            # <0.5s 体积预算/PNG/Draco/重复贴图/孤儿/缓存膨胀体检（--clean-caches 可清过期缓存）
```

---

### E. Windows 原生黑林隘道回放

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

### F. 黑林隘道实时 3v3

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

Windows x64 需要 Rust stable（`x86_64-pc-windows-msvc`）、Visual Studio Build Tools 的 C++ 工具集和 Windows SDK。`rustup component add clippy rustfmt` 安装检查工具，`rustup target add wasm32-unknown-unknown` 用于无头核的 WASM 编译。

```powershell
cargo check -p empire-client --jobs 6
cargo check -p empire-sim --target-dir target/sim-lane --jobs 6
cargo test -p empire-sim --lib mapgen --target-dir target/sim-lane --jobs 6
cargo desktop-dev --jobs 6                             # 开发时动态链接 Bevy
cargo desktop-dev-build --bin empire-client --jobs 6   # 复用依赖，只重编客户端
pnpm verify:fast                                      # TS 快检和 workspace Cargo check
pnpm verify                                           # 提交前统一跑，Rust 和 TS 并行
pnpm squad:status --files --owner codex                # 逐 crate 计数和桌面模块分工提醒
```

两个 Codex 线程共用两条通道。客户端与 Bevy 使用 `target/`，独立的 `empire-sim` 检查和模块测试使用 `target/sim-lane/`，每条通道最多一个 Cargo 作业，每个 6 jobs。主代理 Claude 独占 `target/art-lane/`，只编 `empire-client`，另计。该目录的写入和清理由主代理负责。取消构建时以启动记录的 PID 为准，仅结束本次命令启动的进程及其子进程。

提交前的全仓 Clippy 和全仓测试复用 Codex 客户端通道，按顺序跑一次，同时运行 TS 门禁。`squad:status --fast` 会执行 `verify:fast`，也要排客户端通道。用 `--owner antigravity` 从主代理的视角查看桌面分工提醒。Windows x64 默认用 Rust 工具链自带的 `rust-lld`。桌面开发启用 `desktop-dev` 动态链接 Bevy。原生发行打包显式指定 MSVC `link.exe`，并按静态 Bevy 构建。

## 3. 推荐标准工作流（AI 与人通用）

1. **改仿真/玩法逻辑**：
   - `pnpm verify:fast` → 涉及数值变动跑 `pnpm data:lint` + `pnpm balance:lab` → 提交前跑 `pnpm verify`。
2. **改前端 UI / Three.js 光影 / 移动动画**：
   - 浏览器打开 `?scenario=slope_march&dev=1` 或 `?scenario=civ_parade&dev=1` 实时热更新调试 → 跑 `pnpm qa:visual --extra-scenarios civ_parade,slope_march` 看 `overview.png` 确认 0 报错/0 溢出/高 FPS。
3. **改或新增 3D 资产**：
   - 概念参考图 → Blender 5.3 脚本 → `pnpm assets:build --only <id> --skip-previews` → `pnpm assets:inspect --id <id>` 读图自检 → `pnpm assets:validate`。
4. **定位诡异战斗/寻路/同步 Bug**：
   - 浏览器 `F9` 点「导录像」保存 `replay.json` → `pnpm replay:doctor --file ... --emit-test ...` 秒级锁定根因并固化永久回归测试！
