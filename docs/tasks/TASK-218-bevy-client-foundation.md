# TASK-218 · Bevy 桌面客户端地基

> **2026-12-19 DX12 追踪（分支记录，未关单）**：RTX 5060 Laptop、无 HUD、同一调试客户端。相对 ready，FXC 最后一条渲染管线创建日志在实验场 / 城镇分别为 12.027 / 14.340 秒；用 SDK 10.0.26100.0 的 DXC 为 3.220 / 3.114 秒。相同启动第 7 秒与第 17 秒画面变化比例由 98.71% / 34.70% 降到 0.17% / 0.08%。这是启动时编译迟滞的一组证据，不保证首帧或消除拖动长帧。
>
> **2026-12-20 接线复核**：[审片入口](../../tools/desktop-review/client.mjs)默认单选 DX12；[源码启动器](../../crates/empire-client/src/host/launch.mjs)须显式设 `WGPU_BACKEND=dx12`。仅在 Windows x64、未指定编译器、未发现抢先加载的同名 DLL 且 SDK 双库通过版本和微软签名校验时，才给客户端子进程优先使用 SDK 路径，设 `WGPU_DX12_COMPILER=auto`，保留 wgpu 30 加载不到动态库时的 FXC 回退。Vulkan 不变。子进程验证按名称加载到 SDK 10.0.26100.0 双库（1.8.2502.11）；本次未重测游戏画面和耗时，发行版、无 SDK 机和 HUD 拖动仍需复测。

> **2026-12-19 核对**：原生大厅、会话和插件已落地，见[当前架构](../ARCHITECTURE.md)及 [242 完整对局](./archive/TASK-242-playable-match.md)。下面是早期风险清单。请核对文末 DX12 缺景与后端对照的后续证据，不要从零重搭客户端。
>
> 以下保留原派发与阶段记录。

状态：进行中。负责人：主代理（渲染与界面）。路线依据：[ARCHITECTURE §3](../ARCHITECTURE.md) 的 M1 阶段。这是正式客户端的第一步，不是试点。

## 第一周：先排掉五个硬风险

| 风险 | 验收内容 |
| :--- | :--- |
| GLB 资产 | 经 `tools/desktop-assets` 转换后，建筑、植被和带蒙皮动画的单位都能正确显示；动画能播放；`MAT_TEAM_COLOR` 换成阵营色；材质没有退化 |
| WebView2 叠加 | 加载一块真实 HUD 面板；输入能正确分流（点面板由界面处理，点空白处穿透到战场），键盘焦点正确，透明合成正确，拖动镜头时没有长帧 |
| DX12 / Vulkan | 两个后端都跑；记录实际启用的 GPU 功能（GPU 预处理、剔除、间接绘制）和帧时间 |
| 2000 个以上动画单位 | 分开测 CPU 端的动画采样与层级变换、GPU 蒙皮、阴影各自的开销。GPU 蒙皮不等于动画全在 GPU 上，如果 CPU 端撑不住，就改走顶点动画贴图 |
| 实时状态交换 | 大量单位每 tick 移动时，模拟线程到渲染侧的数据交换不能拖长帧时间 |

任何一项走不通，就按 ARCHITECTURE §3.4 处理，并立刻告诉用户。

## 之后：地基

3. 地形：读取 `MapDocument`。在 TASK-217 完成前，先读 TS 版导出的 JSON。
4. 镜头：45° 等距视角，平移、缩放、旋转，与浏览器版手感一致。
5. 实体渲染：按定义 ID 映射到 GLB，同模型合批，动画状态机（待机、移动、采集、攻击、死亡）。
6. HUD 通道：模拟侧约 10 Hz 推送差量 HUD 状态给 WebView，界面通过 JSON 回传 `SimCommand`。

## 文件边界

- Allowed：根 `Cargo.toml`、`crates/empire-client/**`、`crates/empire-contracts/**`（与 TASK-217 共用，地图类型由 Codex 新增）、本工单。
- Forbidden：`crates/empire-sim/**`、`packages/sim/**`、`empire-native/src/**`。

## 完成标准

能加载一张真实地图，看得到建筑、植被和会动的单位，阵营色正确；HUD 面板能叠加并交互。

## 风险检查记录（2026-12-01，RTX 5060 Laptop，驱动 617.42，开发构建，Bevy 依赖 opt-level 3）

| 风险 | 结果 | 结论 |
| :--- | :--- | :--- |
| GLB 资产 | 转换后的旧 GLB 正常加载；6 个蒙皮动作分别播放；`MAT_TEAM_COLOR` 换色正确；贴图、阴影正常。TASK-215 试点民居用了第 3 套 UV，Bevy 只支持 2 套 | ✅ 通过。新资产规格加一条：最多 2 套 UV |
| DX12 / Vulkan | 两个后端都报告"GPU 预处理 + GPU 剔除"全部可用；间接绘制首实例和多重间接绘制计数也都支持 | ✅ 通过。默认后端是 Vulkan |
| 2000 个以上动画单位 | 48 单位：193 fps，P99 7.3 ms（开着 TAA、SSAO、体积雾、泛光、景深）。2000 单位：Vulkan 18 fps（54 ms），DX12 先 56 fps 后降到 16 fps（64 ms）；每单位约 25 µs 的 CPU 动画开销 | ❌ 内置骨骼动画撑不住 RTS 规模。**改走顶点动画贴图**：单位用实例化静态网格加 VAT 着色器（TASK-228 管线），由主代理写渲染插件 |
| WebView2 叠加 | DX12 与 Vulkan 均通过命中、焦点、集结指令往返。Vulkan 截图可见完整战场与 HUD，叠加组 4,743 帧无一超过 50 ms。DX12 叠加组 1,784 帧中有 5 帧超过 50 ms，同场景 DX12 画面还有缺失。 | Vulkan 原型通过。DX12 拖动长帧和画面缺失待定位。 |
| 实时状态交换 | 宿主侧已由 TASK-223 测过：1 万单位写视图加交换 P99 0.17 ms；渲染侧接入后复测 | 宿主侧 ✅ |

画面开发第一轮（`render/look.rs`）：
- 正交 RTS 镜头下，距离雾会变成一层平铺的面纱，已去掉，层次靠低空体积雾、光和景深来表现；
- 曝光定在 EV 10.4；
- 逆光下单位朝向镜头的一面全在阴影里，读起来是黑剪影，需要在自研材质里加边缘光；
- 深度景深在正交镜头下看不出效果，移轴感要改用基于屏幕位置的模糊来做。
地形材质是下一项。

### 顶点动画贴图（VAT）实测（`render/vat.rs`，Vulkan，开发构建）

| 测试 | 结果 |
| :--- | :--- |
| 48 个 VAT 村民 | 212 fps，P99 6.5 ms；姿势、影子（预通道也走 VAT）、阵营色都正确 |
| 2000 个旧村民（每个 24,298 顶点） | Vulkan 31 fps（32 ms），DX12 20 fps；同样数量的骨骼动画分别是 18 和 16 fps |
| 2000 个低多边形替身（619 顶点） | 63–69 fps（14–16 ms） |
| 5000 个低多边形替身 | 37–39 fps（26 ms） |

结论：
1. VAT 去掉了 CPU 端的骨骼动画开销，方向是对的。
2. 剩下的开销有两块。一块是顶点数：旧村民 2.4 万顶点太重，新单位的 6k 预算是必须的。另一块是**每个单位作为 ECS 实体的固定成本**，约 5–7 µs：一个单位是 1 个父实体加 2 个子实体，每帧都要做变换传播、可见性判断和渲染世界提取。
3. **决定：单位不再一个单位一个实体**。每种单位只有一个实例化批次，模拟的 `WorldView` 每帧直接把位置、朝向、动作和相位写进 GPU 实例缓冲。这属于自研 RTS 渲染插件，是下一项工作。
4. 旧村民身体发白：它的颜色存在顶点色里，VAT 网格没有保留。新资产把颜色烘进贴图，不再依赖顶点色，所以不修这个问题。

### VAT 修正：动画时间改从全局变量读取

之前每帧把动画时间写进材质。Bevy 里材质一被改动，用它的每个网格都要重新特化和排队，于是有 2000 个单位时，每帧白白多出约 9 ms。现在主通道和预通道都直接读 Bevy 的全局时间，材质不再逐帧改动（预通道的全局变量在第 0 组第 1 个绑定，主通道在第 11 个）。

| 低多边形替身（619 顶点），Vulkan，开发构建 | 帧率 | 帧时间 |
| :--- | :--- | :--- |
| 2000 个静止 | 152 fps | 6.6 ms |
| 5000 个静止 | 145 fps | 6.9 ms |
| 2000 个全部在走 | 131 fps | 7.6 ms（P99 10 ms） |
| 5000 个全部在走 | 53 fps | 19 ms（P99 55 ms） |
| 2000 个旧村民（2.4 万顶点，静止） | 29 fps | 34 ms，顶点数是瓶颈 |

结论：**按单位逐个实体的方案保留**，前面"改成自定义实例化批次"的决定撤回。后续优化有两项：
1. 每个单位合成一个实体：网格里加一个阵营色通道，去掉父子层级；
2. 新单位守住 6k 顶点的预算。

### WebView2 HUD 叠加原型

`webview2-hud` 功能把 WebView2 的 DirectComposition 视觉树挂到 Bevy 主窗口上。原型页显示本席资源、人口和城镇中心的集结按钮。面板按 DPI 发布命中区域，透明背景的 Win32 鼠标消息直接交给战场。一段拖动从按下至释放沿用起点接收方。仅战术便笺编辑时，键盘焦点由 WebView2 接管。点击战场或结束编辑后焦点回到战场。[WebView2 Composition API](https://learn.microsoft.com/en-us/microsoft-edge/webview2/reference/win32/icorewebview2compositioncontroller?view=webview2-1.0.3967.48)

页面约每秒接收十次本席最新状态。集结按钮使用现有 `SimCommand::SetRally` JSON，宿主校验发送席位与城镇中心后提交模拟线程。模拟确认后，原型页回显已设置的集结点。

手动启动时启用编译功能 `webview2-hud`，并设置进程环境变量 `EMPIRE_WEBVIEW2_HUD=1`。

```powershell
cargo build -p empire-client --features desktop-dev,webview2-hud --bin empire-client --jobs 6
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File crates/empire-client/src/hud/webview/measure.ps1 -Mode interactive
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File crates/empire-client/src/hud/webview/measure.ps1 -Mode benchmark
```

交互探针按页面的物理尺寸定位按钮和输入框，并向被测窗口投递鼠标和键盘消息。DX12 与 Vulkan 各复现两次面板点击、零次战场点击落在面板内、透明区点击到达战场、便笺输入一个 `W`、编辑前后各一次 `W` 到达战场。集结点由模拟实际更新后回显。测试使用同一张 RTX 5060 Laptop GPU、驱动 617.42、Bevy 0.20.1 和 WebView2 158.0.4370.45。

帧时间探针用同一可执行文件，交替测量无叠加和展开 HUD 的 1280 × 720 金色斜光场景。场景包含 48 个 VAT 村民。每组各跑三轮，每轮预热 7 秒、采样 10 秒，约 60 次/秒输入中键拖动。四组每轮实际处理 509–681 个拖动位置。帧时间取 Bevy `Time<Real>` 连续帧间隔。表中平均值和 P99 取各轮中位数，最长帧与长帧次数汇总三轮。

| 后端与条件 | 平均（ms） | P99（ms） | 最长帧（ms） | >33.33 ms | >50 ms | 帧数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DX12，无 HUD | 17.02 | 29.95 | 35.29 | 6 | 0 | 1,844 |
| DX12，有 HUD | 16.01 | 29.94 | 63.01 | 15 | 5 | 1,784 |
| Vulkan，无 HUD | 7.48 | 14.89 | 35.32 | 2 | 0 | 4,435 |
| Vulkan，有 HUD | 5.85 | 8.93 | 37.44 | 1 | 0 | 4,743 |

各轮有可见的波动。DX12 叠加组的平均值和 P99 接近基线，但出现五个超过 50 ms 的帧。Vulkan 两组这一阈值的计数都是零。DX12 的桌面截图两组都有场景缺失。关闭 HUD 后使用 Bevy 自身截图，在第 17 秒也可复现地表缺失。渲染链路的对照保留给 TASK-218 继续定位。逐帧数据、日志和 Vulkan 交互截图在本机 `target/webview2-hud-probe/final/`，DX12 截图对照在 `target/webview2-hud-probe/visual-dx12/`，关闭 HUD 的 Bevy 截图为 `target/webview2-hud-probe/visual-dx12-readback/native-0.png`。
