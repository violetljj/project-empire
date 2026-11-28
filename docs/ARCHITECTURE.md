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
