# 《代号：帝国 (Project Empire)》系统架构与高拓展性规范

## 1. 核心架构原则
1. **Simulation / Presentation 物理隔离**：
   * `packages/sim` 运行在独立 Web Worker（或 Node 无头压测进程）中，以固定 `20 TPS`（`50 ms/tick`）推进。
   * 主线程 `packages/client` 只发送可序列化的 `SimCommand`，接收 `RenderSnapshot`（含连续实体坐标、状态、迷雾数组）与离散 `SimEvent`（特效、音效、提示通知），在渲染帧间以 `alpha = accumulator / 50ms` 平滑插值至 60–144 FPS。
2. **全确定性定点数内核**：
   * 世界坐标系单位为 **毫瓦片（`MilliTile = 1000` 表示 1 个逻辑瓦片）**，以 32 位整数存储，杜绝跨浏览器/跨平台浮点漂移。
   * 随机数唯一来源为 `@empire/math` 的 `SeededRng`（`Xoshiro128**`）。
   * 三角函数使用 `@empire/math` 的整型查表（`TRIG_LUT`）。
   * 定期计算 FNV-1a 32 位 `stateHash`，用于验证录像回放与未来帧同步联机的一致性。

---

## 2. 七大原生拓展机制实现细节

### 2.1 内容包注册表（`ContentRegistry`）与声明式修正器（`ModifierEngine`）
* 所有游戏内容以 `ContentPack` 格式组织（`packs/base` 为官方基础包），支持多包按 `dependencies` 拓扑排序合并、覆盖字段与新增实体/文明/科技/地图模板。
* 运行时每个玩家维护一个 `PlayerModifierState`：
  * 开局应用所选文明的 `civModifiers` 与开局事件钩子；
  * 每次研发科技、升级时代或获得光环时增量重算受影响 `EntityDef` 的缓存属性表（`ResolvedEntityStats`），查询开销 $O(1)$。

### 2.2 组合式 ECS（Dense Component Stores）
* 实体句柄 `EntityId` 为单调递增整型（未来可扩展为 `(index, generation)` 打包 32-bit 句柄）。
* 各组件表（`transform`, `health`, `locomotion`, `combat`, `gatherer`, `builder`, `production`, `garrison`, `resourceNode`, `vision`, `construction`）按需挂载，支持任意组合（例如：城镇中心同时拥有 `health`、`dropOff`、`production`、`garrison`、`combat`、`vision`、`population`）。
* 通行域采用位掩码：`LAND = 1 << 0`、`SHALLOW = 1 << 1`、`WATER = 1 << 2`、`AIR = 1 << 3`，天然预留海战船只与涉水地形。

### 2.3 指令流、录像回放与联机预留
* 指令传输抽象为 `ICommandTransport`：
  * `LocalTransport`（当前默认）：本地单机零延迟投递；
  * `ReplayTransport`：按 tick 回放历史指令日志；
  * `LockstepTransport`（M5 预留）：汇总所有联机玩家 tick 指令并比对 `stateHash`。
* 录像文件仅需记录 `{ formatVersion, seed, mapConfig, players, packs, commandsByTick, checkpoints }`，单局体积 < 100 KB。

**批量 AI 正式对局。** 客户端的 `SimEngine.step()` 与 `SimEngine.forSettlement(...).runUntilVictory()` 使用同一个 `TickPipeline`。引擎先用迷雾视野收集 AI 指令，再依次推进经济、生产、战斗、移动、视野与判胜。每局拥有自己的实体索引、导航缓存和系统上下文。结算模式在每步结束时释放显示事件，按需计算状态哈希；录像模式额外保存指令和定期校验点。跨机器并行以一场完整对局为最小工作单位，赛果按种子和全局场次编号汇总。运行示例见[工具手册](./DEV_TOOLKIT.md)。

### 2.4 战役与模式触发器（`TriggerEngine`）
* 统一采用 `Event -> Condition[] -> Action[]` 图结构，挂接在 `SimEngine` 的 tick 尾阶段执行。
* 标准遭遇战的征服胜利、圣物倒计时、奇观倒计时也以内置 Trigger 规则实现，确保未来地图编辑器与剧情战役 100% 复用同一套内核。

### 2.5 渲染与 GPU 战争迷雾（`packages/client`）
* **相机**：Three.js `OrthographicCamera`，默认等距方位角 `45°`、俯角 `38°`（兼顾经典 2.5D 透视感与建筑后方单位可见度），支持平滑缩放、边缘滚屏、WASD/方向键、中键拖拽、小地图点击/拖动。
* **地形**：分块高度场网格，顶点插值或 Splatmap 混合草地/泥路/沙地/岩石坡/浅滩/深水，实时定向太阳光 + PCF 柔和阴影。
* **双层战争迷雾**：
  * 逻辑层输出 `Uint8Array`（`0=未探索`, `1=已探索迷雾`, `2=实时视野`）；
  * 客户端上传至 GPU `DataTexture (RedFormat)`，在地形与建筑/单位着色器中配合时间插值 + 双线性采样柔化边缘；
  * 敌方建筑离开视野时，客户端保留其最后一次目击的**探索幽灵快照**。
* **阵营染色（Team Color）**：加载 `.glb` 时自动识别材质名 `MAT_TEAM_COLOR`，替换为按玩家索引缓存的 PBR 阵营材质，后续批量单位升级为 `InstancedMesh + instanceColor`。

### 2.6 存储与桌面跨端抽象（`IStorageAdapter`）
* 客户端保存录像、设置、自定义地图与 Mod 包均调用 `IStorageAdapter`，浏览器端默认 `IndexedDBStorageAdapter`，未来套入 `apps/desktop`（Tauri）无缝切换原生文件系统，一键输出 Windows `.exe`。
