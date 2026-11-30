# 中后期性能基准

基准使用《密林险道》96×96、种子 1000、六国宗师混战、1920×1009、DPR 1 和 R2。0 号席在 tick 0 收到固定的宗师托管指令，其余五席从建局起就是宗师 AI。每轮由真实模拟 Worker 推进至 tick 13,000，暂停完成预热和截图，再以默认 1× 或 `--speed 4` 运行采样。两边应使用同一套模拟和内容版本。

```powershell
# 每个目标 2 轮，每轮 15 秒
node tools/perf-bench/cli.mjs --url http://127.0.0.1:5173/ --seconds 15 --runs 2

# 严格门禁，5 对独立浏览器窗口，顺序 A1 B1 A2 B2 … A5 B5
node tools/perf-bench/cli.mjs --url http://127.0.0.1:5173/ --compare-url http://127.0.0.1:4173/ --seconds 60 --runs 5 --alternate

# 直接用两个已生成的产物目录，工具仅启动本机只读 HTTP 服务
node tools/perf-bench/cli.mjs --build E:/builds/baseline --compare-build E:/builds/candidate --seconds 60 --runs 5 --alternate

# 同一 URL 比较 Chrome 与桌面 Edge 窗口
node tools/perf-bench/cli.mjs --compare-browser edge-app --alternate --seconds 15 --runs 2

# 四倍速走过更多模拟 tick，报告实战中新出现的 Shader
node tools/perf-bench/cli.mjs --speed 4 --view combat --seconds 30 --runs 1
```

默认 `--view static --fog full`，与二阶段审计的镜头一致。 `--view pan` 按模拟时间往返平移，`zoom` 在 24 与 14 格之间往返，`combat` 从检查点的交战部队开始扫视，有序回落到一个存活单位。 `--fog normal` 使用 0 号席正常视野。所有模式共享同一组模拟命令。可用 `--expected-hash` 固定外部认可的起始校验值。

每轮都核对浏览器已呈现和 Worker 报告的 tick 13,000 哈希。多轮逐个核对已测过的同 tick 状态，首个分叉即失败。模型请求、入镜替换、排队贴图和着色器链接都通过安静期后才截图和采样。采样期的 Shader 编译、链接、活跃程序数和模型版本增量记在 `coldWork`。模型版本增加始终判为失败，`--strict-shaders` 同时把 Shader 编译或链接增量判为失败。失败轮仍会落盘。基准在私有页面固定 R2，保留硬件选出的画质预设。若正式配置或模拟版本改变，应重新建立基线。

- `protocol.json` 记录固定输入、命令与机器信息。每轮的 `A-01.json` 等文件包含逐帧数据、Worker tick、同 tick 哈希、预热记录和摘要。 `A-01.png` 是采样前同检查点的战场画布与叠层，`summary.md` 与 `summary.json` 汇总每个目标。
- 主线程时间覆盖游戏 rAF 回调。Worker 只包围 `sim.step`。GPU 计时使用 WebGL2 的 `EXT_disjoint_timer_query_webgl2`，结果在后续帧读取，disjoint 时作废待收结果。GPU 缺测保留为 `null`，统计给出有效样本数。CPU/GPU 时间可以重叠。
- E/M/B/G 读取渲染器自己的实体、矩阵、批处理与 WebGL 提交 CPU 耗时。 `syncSnapshot` 按实际应用调用单独计时。Beauty Top 20 按角色、对象名和材质汇总，分别按 Draws 与三角面排序。实例数累计每次提交的实例，帧数为该条目出现的采样帧数。
- 三角面和 Draws 使用 Three.js 帧计数，包含实际提交的多次绘制。单位独立 Draw 单列主场景，植被同时给全部 Pass 和主场景。蒙皮 LOD 命中率的分母是可见且满足远景姿态门槛的已登记部件。静态阴影优先读取缓存的实际命中与重建计数，旧版使用目标绑定和刷新计数推导。
- 分位数用最近秩。时间指标附 `>20 ms` 与 `>33.3 ms` 的样本比例。多轮总表取各轮指标的中位数，原始帧始终保留。

探针通过私有 CDP 会话拦截开发模块或 Vite 构建的主入口、模拟 Worker 和 Three.js 响应。探针位置无法识别、GPU 计时不可用或页面中途隐藏时会报错。浏览器使用独立临时用户目录并在退出后清理，结果仅保留在本目录的 `out/`。

## WebGL2 与 WebGPU 后端对照

```powershell
node tools/perf-bench/webgpu/cli.mjs --runs 3 --seconds 8
node tools/perf-bench/webgpu/cli.mjs --fixture tools/perf-bench/out/<run>/fixture.json --runs 1 --seconds 2
```

默认从同一组六国命令推进到 tick 13,000，记录平移范围内的实体、地形和八秒单位轨迹。三组共用冻结的捕获与 GLB。`gl` 使用 `WebGPURenderer` 的 WebGL2 后端，`gpu` 使用真实 WebGPU 设备，`gpu-bundle` 复用静态区块的阴影绘制命令。每轮轮换顺序，并与 golden audit 共用测量锁。

`summary.md` 和 `summary.json` 汇总帧间隔、CPU 和分 Pass 的 GPU 计时。`site/captures/` 保留两段镜头位置的截图及阴影覆盖对照。此实验使用录下的战局、简化的地表着色和统一的阴影 Pass，整局体验仍用本页前面的游戏基准测量。
