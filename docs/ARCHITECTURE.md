# 《代号：帝国 (Project Empire)》系统架构与高拓展性规范（M15 版）

## 1. 核心架构原则与模块 DAG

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

## 2. 七大核心子系统与原生拓展机制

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

## 3. 技术路线：迁往桌面原生（2026-12 决议）

第 1、2 节描述的是现行浏览器架构。本节记录迁移的目标与步骤。在 Bevy 试点通过验收之前，AGENTS.md 的分工与依赖图保持不变。

### 3.1 为什么迁

* **目标平台定为 Windows 桌面**（以后上 Steam）。表现力、战场规模和系统复杂度的上限都在桌面：完整的 DX12/Vulkan、真正的多线程、没有垃圾回收、没有 4 GB 内存上限，资产可以从硬盘流式加载。浏览器的长处是分发方便，与上限无关。
* **现在的卡顿不是技术栈造成的**。TASK-216 期间 Codex 做的黑林隘道对照显示：相同的冻结模型和简化地表，Three.js 跑 238 FPS，原生 wgpu 跑 240 FPS；完整游戏只有 70 FPS，P99 帧间隔 25 ms。差距来自快照传输、DOM HUD、后处理和场景细节，迁移时必须一并解决，否则会原样带到新平台。
* **战场规模真正的天花板是模拟核**：34k 行 TypeScript（163 个文件）在单线程上跑寻路、ORCA 和战斗。迁到 Rust 后单核快 2–4 倍，还能确定性地并行。

### 3.2 目标架构

```text
crates/empire-sim     Rust 确定性模拟核：i32 毫瓦片定点数，Xoshiro128** 与查表三角函数与 TS 版逐位一致，FNV-1a stateHash
        ▲                 内容仍以 @empire/data 的 ContentPack 为唯一真相源，编译成 JSON 供 Rust 加载
crates/empire-client  Bevy 渲染与输入：模拟核在同进程的独立线程以 20 TPS 推进，渲染侧读双缓冲状态，不再序列化快照
        +             HUD 保留网页技术：透明 WebView2 叠在 Bevy 窗口上，现有 DOM 界面基本复用
```

* **为什么选 Bevy**：纯代码、文本化，适合以 AI 为主力的开发方式；与模拟核同语言、同 ECS 思路；0.16 起支持 GPU 驱动渲染（含蒙皮网格），0.17 起有实时光追照明 Solari 和 DLSS，2026-10 已发布 0.20。代价是框架仍年轻，每个版本都有破坏性改动，部分高级渲染需要自己补。
* **资产**：现有 GLB 本身就是 glTF，Bevy 可以直接加载；`MAT_TEAM_COLOR` 改用 Bevy 的材质扩展实现。Blender 管线和 `assets:validate` 不用改。
* **联机**：帧同步协议不变。模拟核内禁止浮点数，保证跨机器结果一致。
* **`empire-native/`（Codex 的手写 wgpu 原型）**：渲染器本身只作为试点对照组，不再往前推进。它的导入工具、`qa/pair_film.py`、`qa/dashboard.py`、测量脚本和 `live/` 宿主桥接，继续用于各方案的对比与模拟核宿主接口的设计。

### 3.3 迁移步骤（全程浏览器版都能玩）

| 阶段 | 内容 | 负责 | 通过标准 |
| :--- | :--- | :--- | :--- |
| P0 | 浏览器版性能体检：拆清完整游戏每帧开销，做低成本修复 | 主代理 | 黑林隘道 P99 帧间隔明显下降，不再出现超过 50 ms 的卡顿 |
| P1a | Bevy 渲染试点（TASK-218） | 主代理 | 见 3.4 |
| P1b | Rust 模拟核方案与第一刀（TASK-217）：数学库移植，加上 RMS 地图生成 | Codex | 16 张模板 × 多个种子生成的 `MapDocument` 与 TS 版逐字段一致 |
| P2 | 模拟核按子系统移植，用 TS 版作对照：TS 版冻结新功能，只修 bug；Rust 版编译成 WASM 后，在现有 Worker 里替换 TS 版 | Codex | 录像逐 tick `stateHash` 一致；`sim:arena` 与 `balance:lab` 结果不变 |
| P3 | Bevy 客户端功能追平：镜头、选择、指令、迷雾、HUD 叠加、音频 | 主代理 | 能完整打一局；画质在双盲分屏对比中不低于 Three.js 版 |
| P4 | 桌面版成为默认版本，浏览器版退役或只保留演示 | 全体 | — |

终局调参（看板待办）应在 P2 冻结之前，在 TS 版里做完。

### 3.4 Bevy 试点的通过标准

在黑林隘道同一场景、1913×1005 分辨率下，与 `empire-native` 的 Three.js 回放和 wgpu 原型用同一套测量工具对比：

1. 用现有 GLB 渲染建筑、植被和带蒙皮动画的单位，阵营色正确；
2. P99 帧间隔不超过 7 ms；
3. 双盲分屏对比中，画质不低于 Three.js 回放；
4. 透明 WebView2 叠加一块真实 HUD 面板：点击能正确分流到界面或战场，叠加带来的额外开销不超过 1 ms；
5. 增量编译不超过 20 秒。

**不通过的退路**：模拟核照样迁到 Rust，因为这一步在任何方案里都有价值；渲染则改走 Three.js WebGPU 渲染器，套 Tauri 打包成桌面版。之后再评估虚幻 5。
