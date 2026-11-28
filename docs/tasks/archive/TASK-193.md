# TASK-193 — M21 性能根治、消除中后期断崖式掉帧与 1% Low FPS 稳帧工程

- **负责线程**：Codex 1
- **目标**：彻底解决实机对局“开局 200+ FPS、中后期明显下滑且频繁断崖式跳水到个位数（1–9 FPS）”的痛点，建立高稳态 1% Low FPS 渲染与快照管线。

---

## 一、已查明的核心性能炸弹（必须逐项根治）

1. **无快照背压与帧间合并（Snapshot Pile-Up）**：
   - `packages/client/src/worker/sim.worker.ts` 每 `50ms` 无条件 `postMessage` 全量快照（8 人中后期 `1400+` 实体），`packages/client/src/app/session-controller.ts` 在 `worker.onmessage` 收到就同步执行 `applySnapshot()`。一旦发生单帧长顿挫或玩家切 2×/4× 速，积压的多份快照会在单帧内连续同步跑完，直接打穿主线程跌至 1–5 FPS。
   - **要求**：
     - 在主线程实现**最新快照帧合并（Coalescing）**：同一动画帧内只消费最新一份状态快照（注意：快照中的 `events`、`artilleryImpacts`、`muzzleFlashes`、`detonatedIds` 必须安全合并保留不丢事件！），将 `applySnapshot` 与 `requestAnimationFrame` 节奏对齐；
     - 在 Worker 侧与快照同步侧做**静态资源/未变实体增量或跳过优化**（95% 静态树/矿/完整静止建筑无需每 50ms 重复深度同步字段）。
2. **中后期战斗/建造期同步 `renderer.compile()` 与高模 CPU 逐面扫描卡顿**：
   - `packages/client/src/render/entity-death-fx.ts` 首次单位/树桩死亡调用 `surface.prepareFade(root => post.compileBeauty(root))` → 同步 `renderer.compile()`，导致首次团战连卡数百毫秒。改为异步/预热或无同步编译抖动方案（例如复用已预热的透明淡出变体 / 利用 `KHR_parallel_shader_compile` 在就绪前安全延迟淡出，绝不阻塞主线程）。
   - `packages/client/src/render/faction-pennants.ts` (`roofAnchor` 对大建筑逐三角扫描 + 5次射线检测)、`packages/client/src/render/building-lifecycle-fx.ts` (`measureFoot` 全顶点遍历)、`packages/client/src/render/living-ambience.ts` (`outletOf` / `capOf`) **必须按原型模型 ID / BufferGeometry 级缓存**，严禁每实例化一座建筑都在主线程重扫几万个顶点/三角面！
   - `packages/client/src/render/foundation-sediment.ts` 避免新建筑首建时造成同步着色器编译长卡顿（可预热或共享统一材质变体）。
   - `packages/client/src/assets/asset-manager.ts` 晚期时代模型流式加载时严格限制每帧解码/贴图上传预算，防止多国同时升本时触发连续数百毫秒掉帧。
3. **20Hz 强制同步布局重排与高频对象深拷贝**：
   - `packages/client/src/app/hud-controller.ts` 移除每 50ms 资源变化时触发的 `void resPopEl.offsetWidth` 强制同步回流（改用 RAF 节流或 CSS 动画类名交替 / Web Animations API，零同步布局读取）；
   - `packages/client/src/app/selection-panel.ts` 缓存 `registry.resolveEntityDef(...)` 结果（按 `defId + ownerId + age + researchedTechIds.length + branches + policy + doctrine` 失效），禁止每秒 20 次 `structuredClone`！同时**顺手把村民携带负重显示升级为 `当前携带 / 上限`（如 `8 / 10 木材`）及满载视觉提示**（读取 `resolvedDef.gatherer.carryCapacity`）。
4. **水面倒影 O(N) 全图遍历 & 阴影 Pass 过载**：
   - `packages/client/src/render/river-reflections.ts`：用空间桶/仅跟踪近水对象替代每 0.125s 遍历全图 `this.candidates`；高压降级时直接暂停倒影渲染并清零强度。
   - `packages/client/src/render/shadow-proxy.ts`：将建筑阴影代理门槛从 `> 6000` 三角面降至 `> 1200` 三角面，让所有中大型建筑统一用超轻包围壳投影；
   - `packages/client/src/render/world-renderer.ts` & `packages/client/src/render/battle-lighting.ts`：对移动单位的 `invalidateShadows()` 做防抖/节流，且远距离或大规模团战时更积极切换单位为接触阴影（`contactOnly`），大幅削减中后期 Draw Calls 与阴影 Pass 耗时。
5. **铁腕 `PerfGovernor` 真正止损**：
   - `packages/client/src/render/perf-governor.ts`：不要把长帧 `dt` 盲目截断在 `120ms` 而掩盖真实尖峰；对单帧 >50ms 或持续 <40 FPS 快速触发降级阶梯（Tier 1 关 Bloom/SSAO/减草、Tier 2 关水面倒影 + 降渲染缩放 + 扩大阴影刷新间隔至 350ms + 单位全接触阴影），并保留平滑回升防抖避免来回震荡。
6. **团战可读性优化 + F9 实时帧时间/1% Low 诊断条**：
   - 大规模团战时优化血条与 VFX 粒子密度，避免百人混战一团糊；
   - 在 `packages/client/src/ui/dev-drawer.ts` 内增加轻量实时性能读数（平均 FPS、1% Low FPS、最近尖峰 ms、DrawCalls、Triangles、Snapshot 耗时），方便一键实机验收。

---

## 二、独占写入边界（严禁越界）

- **允许写入**：
  - `packages/client/src/worker/sim.worker.ts`
  - `packages/client/src/app/session-controller.ts`
  - `packages/client/src/app/hud-controller.ts`
  - `packages/client/src/app/selection-panel.ts`
  - `packages/client/src/assets/asset-manager.ts`（仅流式帧预算控制）
  - `packages/client/src/render/world-renderer.ts`
  - `packages/client/src/render/perf-governor.ts`
  - `packages/client/src/render/post-fx.ts`
  - `packages/client/src/render/entity-death-fx.ts`
  - `packages/client/src/render/faction-pennants.ts`
  - `packages/client/src/render/building-lifecycle-fx.ts`
  - `packages/client/src/render/living-ambience.ts`
  - `packages/client/src/render/river-reflections.ts`
  - `packages/client/src/render/shadow-proxy.ts`
  - `packages/client/src/render/battle-lighting.ts`
  - `packages/client/src/render/foundation-sediment.ts`
  - `packages/client/src/render/entity-frame.ts`
  - `packages/client/src/ui/dev-drawer.ts`
  - 新增前端性能单测（如 `packages/client/src/render/__tests__/m21-perf-stability.test.ts`）
- **禁止触碰**：`packages/contracts/`、`packages/data/`、`packages/sim/`、`packages/assets-gen/`、`packages/client/src/render/map-scenery.ts`、`packages/client/src/render/terrain-builder.ts`、`packages/client/src/ui/diplomacy-modal.ts`、`packages/client/src/ui/flare-wheel.ts`。

---

## 三、验收命令

```bash
pnpm --filter @empire/client typecheck
pnpm --filter @empire/client test
pnpm --filter @empire/client build
pnpm qa:visual --extra-scenarios siege_battle,civ_parade
```
完成后简洁汇报改动文件、消除的尖峰根因、实机对比指标与测试结果。
