# TASK-230 · 模拟核移植：寻路与移动

状态：第二批，TASK-217 接口设计合入后开工。负责人：Codex。通用规则见 [ARCHITECTURE §3.3](../ARCHITECTURE.md)。

## 范围（TS 源：`packages/sim/src/nav/`，22 个文件约 4.7k 行，加上 `systems/movement.ts`）

1. **网格与通行性**：`nav-grid`、`clearance`、`clearance-path`、`choke`、`disconnected-routes`、`winter-crossings`。
2. **寻路**：`hpa-pathfinder`、`flow-field`、`flow-buffers`、`march`。
3. **避障与接触**：`orca`、`contact`、`yield-motion`、`motion-recovery`。
4. **阵型与部署**：`formation`、`line-deploy`、`deployment`。
5. **停靠与泊位**：`building-approach`、`work-approach`、`parked-*`。

## 重点

- 这里几乎全是纯计算，最适合函数级对照，也最适合并行化：流场可以按区域分块，ORCA 可以按空间分块，最后按固定顺序归约。
- 按 TASK-219 的数据，如果移动与避障是最贵的阶段，就把多核并行列为本工单的必做项。

## 验收

- 函数级对照全部通过；`slope_march`、`siege_battle` 两个沙盒场景的单位轨迹与 TS 版逐 tick 一致。
- 2000 个单位同时移动时，4 倍速下每 tick 的移动加避障耗时报告。

## 阶段记录

- 坡地行军、攻城战分别在移动隔离和全阶段配置中通过 601 个边界对照。坐标、朝向、动作、路点和运动哈希一致。追击路点按目标实体 ID 同步坐标，保留 TS 在同一 tick 移动目标后的路点引用语义。
- 固定 TS 历史输入中，黑林 `[4840,5180)` 的 100–105 单位共验对 15,444 个 ORCA 意图，Rust 为 31,886.86 TPS、P99 0.0861 ms、最大 0.1389 ms，TS P99 0.4301 ms、最大 3.4890 ms。六国 `[4860,5200)` 的 124–127 单位验对 18,825 个意图，Rust 为 29,304.79 TPS、P99 0.1163 ms、最大 0.2804 ms，TS P99 0.3776 ms、最大 3.4167 ms。计时包含邻域索引及 ORCA 意图，另有客户端构建并行。
- 双通道两千单位测试使用同样的网格、速度和目标，包含索引、ORCA、地形裁剪与接触结算。60 tick 预热，320 tick 计时，两边轨迹校验值均为 `4088471912`。Ultra 7 251HX 上，首轮 Rust 为 201.59 TPS，P99 14.304 ms，最大值 15.959 ms，12 个 tick 超过 12.5 ms。TS 为 38.80 TPS，P99 79.678 ms，最大值 96.283 ms，251 个超限。两轮均有并行构建负载。
- TS 已复现一处桥栏杆判定差异。六国种子 `216001` 的边界 242 中，停驻避让给实体 881 生成了四段未通过常规扫掠校验的路点。停驻栅格对局部可通行格的快速判定没有测试栏杆。Rust 保留这段 TS 行为后，函数测试及边界 242 全状态通过，整局的首个差异后移到边界 1,212。
