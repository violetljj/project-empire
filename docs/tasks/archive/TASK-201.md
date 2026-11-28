# TASK-201 — M22 路线 A（4 线）：400 单位极限同屏 1% Low FPS 稳帧优化 · 3 个超 800 行文件微拆 · `qa:visual` 1% Low 压测升级

## 背景与目标

虽然 M20/M21 已把常规场景提至 200+ FPS，但我们在代码体检与架构审计中发现 3 项关键收口需求：
1. **缺少真实 `1% Low FPS` 与 `P99 帧耗时 (ms)` 实测门禁**：`tools/qa-visual` 目前只报平均 FPS，看不出团战中是否出现瞬间跌至个位数帧率的单帧毛刺（1% Low / P99 frame time）。
2. **极限 350–400 单位同屏混战渲染韧性**：
   - 在大后期同屏 300+ 骨骼单位 + 60+ 高模建筑 + 投射物交战时，`EntityFrame` / `WorldRenderer` / `RenderBudget` / `PerfGovernor` 仍需进一步削减每帧 CPU 遍历、视锥外/远距骨骼动画同步频率与高频动态阴影开销，确保即使在 350–400 人混战下也不会出现掉到个位数的断崖顿挫。
3. **清零 `squad:status` 的 3 项大文件告警（目前刚越过 800 行 1–17 行）**：
   - `packages/client/src/assets/asset-manager.ts`（817 行 → 拆薄至 ≤ 720 行）
   - `packages/client/src/app/session-controller.ts`（802 行 → 拆薄至 ≤ 720 行）
   - `packages/client/src/render/world-renderer.ts`（801 行 → 拆薄至 ≤ 720 行）

## 具体任务要求

1. **升级 `tools/qa-visual/` 帧稳定性遥测**：
   - 在帧采集探针中记录逐帧 `dt` 样本，自动计算并输出 **`1% Low FPS`** 与 **`P99 ms`**（以及最大单帧尖刺 `maxFrameMs`）到终端汇总表与 `report.json`；
   - 保持现有全部 `qa:visual` 断言与场景完全兼容（支持 `--extra-scenarios siege_battle,civ_parade,epic_late_war`）。
2. **400 单位极限团战渲染与 `PerfGovernor` 深度优化**：
   - **视锥剔除 + 远距/大团战骨骼降频**：在 `entity-frame.ts` 与 `render-budget.ts` 中，对视锥外单位跳过昂贵的骨骼姿态与附属件更新；当同屏活跃单位数超过高负载阈值（如 > 120 / > 240）时，平滑分级降频非选中远距单位的动画更新步频，静止/倒地实体零重复矩阵计算，严禁产生额外 GC 分配。
   - **`PerfGovernor` 顺滑无顿挫保底**：在 1% Low 持续吃紧或单位密度极高时，温和降级动态阴影更新频次/远处单位阴影投射/后处理开销，且绝不触发 WebGL RenderTarget 销毁重建或 Shader 重编译。**强制红线（用户实机已上报并已紧急热修）**：`resolveQualityProfile` 必须始终保持 `renderScale: 1`（绝不可因临时帧尖刺自动把分辨率降到 0.74 导致画面突然变模糊再恢复），并平滑放宽单帧尖刺升级阈值防止偶发顿挫误升档！
   - **严格接口契约**：不得修改 `vfx-system.ts`、`building-lifecycle-fx.ts`、`map-scenery.ts`、`scenery-grounding.ts`、`river-reflections.ts`、`atmosphere-fx.ts`（这些文件由 5 线并行精修），也不要改变它们被 `world-renderer.ts` 调用的既有公共接口签名。
3. **干净拆薄 3 个超 800 行文件（零功能回退）**：
   - 分别从 `asset-manager.ts`、`session-controller.ts`、`world-renderer.ts` 抽出职责单一、内聚的辅助子模块（如纹理/流式预热辅助、存档/复盘或状态装配辅助、渲染子系统初始化/查询辅助），确保三文件均降至 **≤ 720 行**，且 `squad:status` 大文件告警清零（0）。
4. **新增专项单测**：
   - 新增 `packages/client/tests/m22-render-scale-perf.test.ts`：覆盖 400 单位同屏帧预算降频、视锥外跳过、PerfGovernor 无顿挫平滑降档及 1% Low 计算函数单测。

## 严格文件写入边界（零重叠）

**仅允许修改 / 新增以下文件**：
- `packages/client/src/assets/asset-manager.ts` 及新拆出的同目录子模块
- `packages/client/src/app/session-controller.ts` 及新拆出的同目录子模块
- `packages/client/src/render/world-renderer.ts` 及新拆出的同目录子模块
- `packages/client/src/render/entity-frame.ts`
- `packages/client/src/render/perf-governor.ts`
- `packages/client/src/render/render-budget.ts`
- `tools/qa-visual/**`
- `packages/client/tests/m22-render-scale-perf.test.ts`

**严禁修改**：`packages/client/src/render/{vfx-system,building-lifecycle-fx,map-scenery,scenery-grounding,river-reflections,atmosphere-fx}.ts`、`packages/sim/**`、`packages/data/**`、`packages/math/**`。

## 验收命令

1. `pnpm verify:fast`
2. `pnpm vitest run packages/client/tests/m22-render-scale-perf.test.ts packages/client/tests/m21-perf-stability.test.ts packages/client/tests/perf-governor.test.ts packages/client/tests/asset-manager-perf.test.ts`
3. `pnpm squad:status`（确认 `asset-manager.ts` / `session-controller.ts` / `world-renderer.ts` 均 ≤ 720 行）
4. `pnpm qa:visual --extra-scenarios siege_battle,civ_parade`（确认输出 `1% Low FPS` 与 `P99 ms` 且 100% PASS，0 报错）

完成后请简洁回报：3 个大文件拆薄后行数、极限团战优化点、以及 `qa:visual` 实测平均 FPS / 1% Low FPS / P99 ms 数据。
