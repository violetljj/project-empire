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
