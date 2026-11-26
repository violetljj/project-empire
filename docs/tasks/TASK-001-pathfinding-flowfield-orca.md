# TASK-001：确定性 HPA* 分层寻路 + 集群流场 + ORCA 避障与阵型系统

- **指派方向**：Codex（硬核算法专家）
- **目标包**：`packages/sim`（仅允许依赖 `@empire/contracts`, `@empire/math`, `@empire/data`）
- **前置阅读**：`AGENTS.md`, `docs/ARCHITECTURE.md`, `packages/contracts/src/commands.ts`, `packages/sim/src/systems/movement.ts`

## 1. 任务目标
将当前 M0 版本的轻量直线/简单网格移动升级为**商业 RTS 级确定性导航与军团移动引擎**，满足 200+ 单位穿越狭窄城门、桥梁与森林通道时不卡死、不原地鬼畜抽搐，并支持经典 AoE2 阵型系统。

## 2. 核心功能与接口要求
1. **动态通行网格（`NavGrid`）**：
   * 支持 `128×128` 至 `256×256` 瓦片地图；
   * 区分通行域位掩码：`LAND | SHALLOW | WATER | AIR`；
   * 动态障碍更新（建筑建造/摧毁、树木被砍伐、城门对友军开放/对敌军关闭）必须支持 **$O(\text{Chunk})$ 局部增量更新**，禁止全图重建。
2. **HPA\* 分层寻路器（`HpaPathfinder`）**：
   * 按 `16×16` Chunk 构建抽象边界门（Portal）图与预计算内部距离；
   * 支持在 `1000` 毫瓦片定点坐标系下返回平滑路径点（带确定性视线拉直 / String Pulling）；
   * 性能目标：`256×256` 地图单次跨域查询平均耗时 `< 0.5 ms`。
3. **集群流场（`FlowFieldCache`）**：
   * 当同批次 `move` / `attack_move` 指令包含 $\ge 12$ 个同通行域单位指向同一目标区时，自动生成并 LRU 缓存局部/全局 Dijkstra 积分流场，避免 50 个单位重复跑 50 次 A*。
4. **确定性局部避障（`OrcaSolver` / 速度障碍）**：
   * 使用 `@empire/math` 空间哈希网格查询邻近单位；
   * 全程使用整型/受控定点运算，杜绝浮点非确定性；
   * 内置 **Stuck Detector（卡死检测与退避重算）** 与到达目标半径后的柔和收拢停驻（避免单位围着目标点永动转圈）。
5. **阵型编排器（`FormationPlanner`）**：
   * 支持 `box`（方阵）、`staggered`（散阵，间距拉大防投石车溅射）、`flank`（左右分翼阵）、`line`（线阵）；
   * 槽位分配自动按单位 `formationRank`（前排肉盾/长枪 → 中排骑兵/步兵 → 后排弓手/攻城/僧侣）排布，尽量减少行军交叉路径。

## 3. 刚性红线
* **严禁使用 `Math.random()` 或任何非确定性依赖**。
* 不得修改 `packages/contracts` 已有字段语义（如需扩展内部状态字段须保持向后兼容）。

## 4. 验收标准与必写测试
在 `packages/sim/tests/navigation.test.ts` 中编写并跑通以下测试：
1. **迷宫与狭口测试**：40 个单位从起点经宽 2 格的城门通道移动到终点，全部在规定 tick 内到达且无单位永久卡死或穿透墙体。
2. **动态砍树开路测试**：最初被森林封闭的区域，在移除 2 格树木障碍后，增量更新 `NavGrid` 能立即规划出穿越新缺口的路径。
3. **阵型排布验证**：混合 6 步兵 + 6 弓手执行 `box` 阵型移动后，步兵位于朝向行进方向的前排、弓手位于后排；切换 `staggered` 后单位间距显著增大。
4. **确定性验证**：`pnpm typecheck && pnpm test && pnpm sim:arena --matches 2 --ticks 600` 全部通过且双次运行 `stateHash` 100% 一致。
