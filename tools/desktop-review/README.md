# 桌面客户端审片与回归

**全项目只留最新验收通过的一套审片。** 独立输出目录用于隔离测试，不是永久归档。新版可用后，当轮按[交付回收](../../docs/DEV_TOOLKIT.md#交付回收)清掉旧页和专用媒体，保留测试报告。

使用已构建的 Bevy 客户端和桌面资产。默认读取 `target/debug/empire-client.exe` 与 `crates/empire-client/assets/`，换模型后运行资产同步即可。`--exe` 和 `--asset-root` 可指定其他构建。需要 Node 22+，像素对比还需要 `python` 和 Pillow。默认在 `tools/desktop-review/out/` 为每次运行新建结果目录。显式指定 `--out` 时也使用新目录，避免覆盖基准。

多个工作树编译时，Cargo 会把最近的客户端和 DLL 链接到 `target/debug/`。要固定到某次开发构建，可将 `--exe` 指向 `target/debug/build/empire-client/` 下对应的原始程序，并用 `--lib-dir` 指定该构建对应的 Bevy DLL 目录。

## 开场、实战帧时与声音重连

在仓库根用本轮桌面调试构建。下面是独立场次，输出写到新目录；重复时换 `--out`。脚本用私有窗口和独立存档，不需要操作正在玩的窗口。

```powershell
node tools/job-lock/cli.mjs run --name ground-retry --resource gpu -- python -B -X utf8 tools/desktop-review/terrain_handoff.py --out tmp/ground-retry
node tools/job-lock/cli.mjs run --name field-low --resource gpu -- python -B -X utf8 tools/desktop-review/field_trial.py throng --motion orders --quality low --out tmp/field-low
node tools/job-lock/cli.mjs run --name field-army --resource gpu -- python -B -X utf8 tools/desktop-review/field_trial.py army --quality high --size 1920x1080 --out tmp/field-army
node tools/job-lock/cli.mjs run --name field-audio --resource gpu -- python -B -X utf8 tools/desktop-review/field_trial.py throng --outage 6000:2500 --seconds 18 --out tmp/field-audio
```

* **开场真的画出来了吗？** `terrain_handoff.py` 默认跑五次：高档对照、故意漏绘的高档、低档、禁用缓存、密林街市。核对放行前的连续地表提交、树影与地表缓存漏绘重试、静止复用，以及开场、推进、平移后的实际截图。用 `--cases normal high` 可只跑同场缓存对照。检查 `report.json` 的 `faults`、`reuse` 和 `fieldViews`；黑底上只有人物、只有 HUD 的帧不合格。另看 `depthWarnings`：启用树冠缓存时，叶片和全屏复光阶段的顶点位置都应标为不变；若出现 Equal 深度比较警告，检查对应管线，不要只看重画成功次数。调试开关 `EMPIRE_TEST_SKIP_GROUND=1` 只用于这种故障注入，不是性能预设。
* **千人接战**：`node tools/job-lock/cli.mjs run --name field-sun --exclusive -- python -B -X utf8 tools/desktop-review/field_trial.py sun --hold --mute --backend vulkan --size 1920x1080 --quality high --zoom 7.8 --out tmp/field-sun`。每次用新目录。换成 `wings` 测骑兵和火器、`desert` 测驼骑和甲骑，视高 18 / 42 测中远景。种子 1221，双方各 8 种、500 人，关 AI，200 刻后采 12 秒。核对场景与内容摘要、帧时尾部和模拟速度，不能用场内人数代替同屏数。
* **分开测换装和伤亡**：`--hold` 只改输出目录的测试副本，兵种生命 ×40、扩大场地；每个采样点应有 1,000 人和两座城堡。战歌领主会被内容层还原血量，固定人数时换成掷矛手。去掉 `--hold` 复查正常伤亡与倒地，不能直接横比两种配置。旧、新模型在同一客户端按 A/B/B/A 顺序测；单验代码时不换资产。
* **卡在什么时候？** `field_trial.py` 的 `throng`、`army`、`siege`、`fog` 分别为两军接战、四席冲车与城墙、两倍速围攻、黑林开局。用 `--motion pan` 检查平移，`--passes` 单列 GPU 诊断，`--no-hud`、`--png` 可另跑差分。比较同机器、同客户端、同场景的 `frame.ms` 与实际推进速度；并发编译下的短局不能当独占基准，正式配对计时时另排独占。帧间隔来自客户端呈现后的打点，不是显示器扫描时间；PDH 记录客户端进程的图形分配，不代表硬件峰值。
* **远景低档是否值得？** 同一二进制、显卡、尺寸和镜头，先后各试一次带 / 不带 `--full-formation` 的 `army --motion pan`。前者强制保留所有步兵顶点索引，是对照组；后者看 `report.json → formation.variants` 的原始面数、远景面数和一次性建模耗时，另看 `changes` 的真实像素密度。圣盾西欧长枪兵和弓箭手用预制四档，另看 `formation.tiers` 的实际网格、档位、面数与每格像素。无对应记录、摄像机近或没有切低档时，不可归功于远景减面。
* **真正在用哪张卡？** `field_trial.py` 可加 `--adapter Intel --backend vulkan`。名称只作不区分大小写的子串匹配，实际型号与后端看 `report.json` 的 `gpuRequest`。指定后端时仅清理测试子进程的 SDK 覆盖并按显式参数选择；不改系统首选显卡。缺日志、名称不符或后端回退均判失败，不能当作该卡成绩。两项都不传则保持默认。
* **断开后有声吗？** `--outage` 是游戏音频线程的「起点毫秒:断开时长毫秒」，换 `0:2000` 可测初始无设备。不拔插、不改系统音量，不能与 `--mute` 同用。检查新流是否完整、非静音、无削波，并试听 `mix.wav` 和重连后的 `mix.resumed.wav`（初始无设备只有前者）。录制位置是游戏内最终立体声混合、设备格式转换前；不录制麦克风或其他应用，也不代表物理换设备验证。

### 美术改动的帧时对照

公共建筑用 `civic`：种子 1221，焦点 (20,20)，以城镇中心、市场、兵营、铁匠铺围出广场，外围重复布置工坊、摊位与住宅。市场按实际占地中心选模：左上角地块 (12,28) 树庭、(18,28) 秤厅、(23,18) 廊棚，另在 (28,18) 声明 4×3 跨街廊市。将下例的 `ward` 换成 `civic`，分别以 `--zoom 17` 和 `--zoom 9` 在新目录采集。默认封建时代，不强制替换选模；帝王时代、跨街净空另验，不混入帧时统计。

住宅用 `ward`：种子 1221，圣盾 28 块住宅、市场、城镇中心与磨坊，焦点 (20,20)。这是按真实地址和住区等级选模的固定布景，不是 AI 自建城市。将下例分别以 `--zoom 14` 和 `--zoom 6` 运行，替换每轮输出路径；计时后才取图。切换版本可给测试进程设置 `BEVY_ASSET_ROOT`（指向包含 `assets/` 的目录），不要在共享运行目录反复换件。

```powershell
node tools/job-lock/cli.mjs run --name ward-a1 --exclusive -- python -B -X utf8 tools/desktop-review/field_trial.py ward --quality high --size 1920x1080 --backend vulkan --zoom 14 --motion still --mute --no-hud --out tmp/ward/A1
```

每个场景单独比较。固定机器、镜头、地图、种子、输入、分辨率、画质和非试验变量，记录构建与资产版本。按 A1 → B1 → B2 → A2 的顺序分别运行上面的 `field_trial.py`，每次换到对应版本和新目录。正式计时在 job-lock 的 `run` 中加 `--exclusive`，不录屏、不加 `--passes`。近景另测 `--zoom 6`（仅设置审片初始视高，查看实际截图与每格像素）；不写玩家设置。

```powershell
python -B -X utf8 tools/desktop-review/frame_budget.py --before tmp/A1 tmp/A2 --after tmp/B1 tmp/B2
```

读取每场 `raw.json` 的计时窗口与 `report.json`。按两组各自时间顺序配对，列每对平均帧时、P95 的增幅及其中位数；`aboveReference` 列出超过 +2% / +3% 的项目，**提示复核，不是退件或自动通过**。样本重复、顺序单一、机位或场景不一致等无法比较的输入才报错。核对 P99、最长帧、超过 33/50 ms 的次数、推进速度、加载和显存，回看异常时刻；看不出差异时增加交替轮次。小样本不能证明没有卡顿，也不能由一个镜头推断全局。

`fps` 是窗口内完整帧数除以这些帧的总耗时，`low1Fps` 是最慢 1% 帧的平均帧时取倒数。`resources` 保留原峰值报告；`sustained` 使用窗口内原生进程的采样中位数，`privateWorkingMiB` 为私有驻留、`workingMiB` 含共享页、`privateMiB` 为私有提交。三者不能相加；独显分配也不等于物理常驻。`meanProcessCores` 按计数器首末两点的 CPU 时间差除以对应墙钟时长，`cpuMsPerFrame` 按同一段内完成的帧数分摊。计数器跨度不足窗口八成、可用样本太少或基线为零时不算对应变化率。原始 I/O 计数含设备与缓存，不是物理盘流量。以上进程读数均不含 WebView2 子进程。

另报本次游戏及其独立 WebView2 进程树：`meanFamilyCores`、`familyCpuMsPerFrame`、`familyPrivateWorkingMiB`（私有驻留，不重复累计共享 DLL）、`familyPrivateMiB`（私有提交）。只统计采样能看到的进程，已观察后退出的子进程仍计入已见 CPU，两个采样点之间快速退出的工作可能漏计。未能读取的数值留空。`webviewCount`、`otherCoresEstimate`（全机忙时减去进程树的估算）、`minAvailableMiB` 只作负载背景；系统回收驻留页时，不能拿工作集变小当作游戏分配减少。

**取真实对局测量**：`match` 默认是黑林 #1221、一名对手，正常模拟速度。也可续跑当前内容版本、所有席位由 AI 接管的离线 `.empire-lab` 检查点，不用玩家存档。探针检查席位、暂停、接档指纹和速度，续跑时先等 4 秒再发 P，开局或续跑至少 140 tick 后才计时。复验时保留原文件，核对 `report.json → match` 中的内容与存档 SHA-256、视角、起点和推进速度；不要用历史哈希代替当前内容复验。

```powershell
# 用当轮 profiling 客户端；下面各行分开排队。--limit 只写本次临时配置，0 为不设上限（显示器仍可能限帧）。
node tools/job-lock/cli.mjs run --name opening --exclusive -- python -B -X utf8 tools/desktop-review/field_trial.py match --size 1920x1080 --quality high --zoom 19 --motion pan --seconds 20 --limit 60 --out tmp/opening-A1
node tools/job-lock/cli.mjs run --name frontline --exclusive -- python -B -X utf8 tools/desktop-review/field_trial.py match --checkpoint tmp/late.empire-lab --seat 2 --focus 68,91 --zoom 18 --size 1920x1080 --quality high --seconds 20 --out tmp/frontline-A1
```

诊断另跑一组加 `--passes`。设备提供管线统计时，`diagnostics.log` 中的 `EMPIRE_GPU_WORK` 按渲染阶段列着色器调用和裁剪图元计数；它们不是耗时，也不是屏幕可见像素数。没有计数不能解释为零负载。

### 逐路静音和试听

```powershell
node tools/job-lock/cli.mjs run --name mixer-preview --resource gpu -- python -B -X utf8 tools/desktop-review/mixer_trial.py --out tmp/mixer-preview
node tools/job-lock/cli.mjs run --name mixer-recheck --resource light -- python -B -X utf8 tools/desktop-review/mixer_trial.py --audit tmp/mixer-preview
```

首次用空的新目录。第一条打开独立 1280×720「西市街」#813，暂停后在设置里实点五路试听和两级总开关。需有可用的游戏输出设备；不读麦克风、不采集别的应用、不改系统音量或个人存档。录下游戏输出前的 99 秒立体声，输入与配置写在私有目录。第二条只读已保存的 `report.json` 和 `mix.wav`，离线复算，不再启动窗口。

- 看 `channels.json` 的 `ok`，不能只看通过数。54 个窗口包括五路基准、每次单路静音并交叉听其余四路、恢复、关效果时音乐独响、总静音、全部恢复，以及语音→界面→语音、50% 静音再还原。最后两次语音需在 4.4 秒内各自发声，完整与半量的声峰应接近 2:1。
- 对照 `cases` 里的 `beginSec` 和 `endSec` 试听 `mix.wav`。切换时允许前一路退场，测量窗从点击时记录的混音位置后 105 毫秒起，下一步前 60 毫秒止。14 个应静音的窗口声峰须低于 0.0001，其余须高于 0.00075；语音、战场音效、界面还要核对真实声部与增益，不能用通用点击音冒充试听。这只检验路由和回放，不等于音乐辨识度盲听或物理扬声器测量。

### 区分管线编译与战局重帧

自动化探针、画面审查和性能测试默认给游戏子进程设置 `WGPU_DEBUG=0`，减少调试源码和行号变化引起的 Vulkan 重复编译。不同镜头、材质和管线仍可能产生缓存。不关闭验证，不改普通游戏启动或驱动设置。切换设置后的首次运行可能重新预热；对照测试保持同一设置。需要排查着色器时，普通入口可显式传入 `WGPU_DEBUG=1`，例如 `python -B tools/desktop-probe launch --env WGPU_DEBUG=1`。指定后端的隔离性能测试和便携版验收不继承外部 SDK 设置。

仅显式 `WGPU_BACKEND=dx12`（或 `d3d12`）且可用并发不少于 16 时，客户端将异步池的比例与上限调至 50%、8。默认选择、多后端候选、Vulkan 和较小并发仍由 Bevy 分配。选择发生在获取显卡之前；没有改变适配器、图形后端或回退顺序。异步池还承接资产任务，不是独立的着色器线程。

- `EMPIRE_PIPELINE_PROBE=1`：读取 `EMPIRE_PIPELINES` 的真实异步线程数、剩余管线和地表状态。显式对照可设 `EMPIRE_BACKGROUND_THREADS=4` 与 `8`；有效范围 1–16，受可用并发和 Bevy 池分配约束。不要以编译已结束或一次 present 代替可操作首帧。
- `EMPIRE_FRAME_US=1`：主交换链提交后的帧间隔，按整批的结束时间倒推，截取完全落在采样窗内的帧。不要和录屏 FPS、仿真 tick/s 或 GPU 单个 pass 耗时互换。隔离计时用 `--exclusive`，同一客户端、运行资产、冷暖策略和驱动下交错两组；另查后台任务，勿停系统服务。

## 固定机位

近战接触可在单独的演武演示子进程指定 `EMPIRE_LAB_FOCUS=20,20`、`EMPIRE_LAB_ZOOM=2.8`、`EMPIRE_LAB_SIDE=1`。只在焦点已指定、纵向视高介于 2 与 12 格时切为贴地侧拍。它不改变行动与伤害规则，也不是玩家可用的自由相机。侧拍检查脚和器械，之后仍须用默认镜头检查真实辨识度。

```powershell
node tools/desktop-review/cli.mjs capture --backend dx12 --out tools/desktop-review/out/baseline
node tools/desktop-review/cli.mjs capture --backend dx12 --out tools/desktop-review/out/candidate
node tools/desktop-review/cli.mjs compare --baseline tools/desktop-review/out/baseline --candidate tools/desktop-review/out/candidate
```

旧版客户端通过 `EMPIRE_LAB_SECONDS` 和 `EMPIRE_LAB_SHOT` 截取真实窗口。西欧村落和草原营地用默认等距镜头高度 34，中央全景用 46。默认黄金时刻，省略循环播放的 VAT 队伍。旧入口按秒等待，拍摄时请保持窗口尺寸和机位。每个机位保存 PNG、启动日志、实际后端和像素尺寸。`--views` 可指定自定义机位数组。

```json
[{ "id": "western-road", "focus": [-14, 12], "zoom": 34 }]
```

对比需要同场景、后端、光照、焦点、缩放和像素尺寸。报告按原图分辨率统计任一 RGB 通道变化超过 12/255 的像素比例，以及三通道平均绝对差。`--channel-threshold` 可调整差值门槛，`--max-changed-percent` 可启用验收预算，任一机位超出预算时保留报告并返回 2。并排图的第三列是放大四倍的 RGB 差异。

## 渲染侧协议

新版接口需由 Bevy 实现。截图请求就绪后再计稳定帧，由截图保存回调退出进程。统一使用 1280×800 的物理像素视口。

```powershell
node tools/desktop-review/cli.mjs review --asset v2_town_center_west_europe_castle --asset v2_farm_west_europe
node tools/desktop-review/cli.mjs path --backend dx12
node tools/desktop-review/cli.mjs path --backend vulkan
```

`capture`、`review` 和 `path` 通过共享队列独占运行。`path --keyframes` 可替换黑林默认镜头路径。每次记录保留原始帧间隔和汇总，便于复核。

- `EMPIRE_SHOT_REQUEST` 指向 UTF-8 JSON `{ "version": 1, "output": "绝对路径.png", "settleFrames": 60, "width": 1280, "height": 800 }`。
- `EMPIRE_SCENE=review` 与 `EMPIRE_REVIEW_ASSET=<桌面资产清单 ID>` 进入独立审片场景，以黄金时刻、正交高度 34 和资产实际比例排列八个模型。阵营色按 `packages/contracts/src/primitives.ts` 的 `TEAM_COLORS` 顺序，仅替换队色槽。待模型、材质和实例全部可绘制后再响应截图。
- `EMPIRE_CAMERA_PATH` 指向 UTF-8 JSON `{ "version": 1, "output": "绝对路径.json", "warmupSeconds": 5, "keyframes": [{ "atSeconds": 0, "focus": [-14, 12], "zoom": 34 }, { "atSeconds": 4, "focus": [0, 0], "zoom": 28 }] }`。固定首机位预热后，按真实时间在关键帧间线性插值，独占镜头控制。在路径播放期间记录相邻 Bevy 主循环帧的实际毫秒间隔，结束后交付 `{ "version": 1, "backend": "dx12", "adapter": "实际显卡", "frameTimesMs": [16.7, 19.2] }` 并退出。P50／P99 使用最近秩。记录期间无需发起截图读回。

```powershell
node --test tools/desktop-review/protocol.test.mjs
```
