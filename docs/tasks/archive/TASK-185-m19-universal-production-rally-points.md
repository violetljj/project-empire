# TASK-185: M19 全生产建筑集结点完整闭环（按钮入口 · 智能集结行为 · 3D 语义旗线）

- **负责线程**：Codex 3 (`01a21814-10d9-7ca3-9106-00db19fa29c4`)
- **阶段**：M19（流畅度根治 + RTS 操控与存读档完善）
- **状态**：进行中

---

## 1. 背景与痛点

玩家实机反馈「很多生产单位没有设置聚集点的功能」：
1. 选中兵营、靶场、马厩、攻城厂、码头、修道院、市场、城堡、各文明专属兵营/工坊（`chapter_house`/`ovoo_pasture`/`caravanserai_palace`/`mead_hall`/`sun_pyramid`/`steam_foundry`/`war_camp`/`arsenal`/`jousting_arena`/`khan_ger_fort`/`madrasa_dome`/`obsidian_forge` 等）时，指令栏里**完全没有「设置集结点」直观按钮**，新老玩家既看不到入口也不知道支持集结点！
2. `rally-visuals.ts:85` 仅判断 `production.trainableIds.length`，且后端 `production-phase.ts:105-125` 只对「采集资源」处理了 `rallyTargetEntityId`，对以下常见集结目标全部缺失：
   - 城镇中心集结到**未完工工地** → 村民出生后应自动前去协助建造；集结到**受损建筑** → 自动修理；
   - 市场 / 商队行宫集结到**中立商驿/盟友市场/国内商贸枢纽** → 商队出生后应自动开启贸易；
   - 兵营/靶场/马厩/城堡/攻城厂/码头集结到**敌方单位或建筑** → 新兵出生后应自动进攻/攻击移动；集结到**己方运输船/冲车/石墙城垛** → 符合条件的新兵出生后自动登船/进驻/登墙；集结到**己方部队** → 自动前往汇合；
   - 生产建筑**完工时无默认集结点** → 应自动在建筑正前方设置合理默认集结点（或支持玩家一键清除/重设），让出兵自然散开不堵门。

## 2. 核心改造目标

1. **模拟核全生产建筑集结智能执行（`packages/sim/src/engine/command-dispatcher.ts` + `production-phase.ts`）**：
   - `set_rally` 指令校验：允许任何具备生产能力的己方建筑（`production.trainableIds.length > 0` 或 `tags.includes('castle')`）设置集结点；支持设置到坐标（空地/水面）、资源节点、工地/受损友军建筑、商驿/市场、可进驻载体（石墙/冲车/运输船）、友军单位或敌方目标（保持 100% 确定性，零 `Math.random`）。
   - `production-phase.ts` `spawnTrainedUnit` 扩展 `rallyTargetEntityId` 智能分派：
     - 资源节点（且单位能采）→ `gather`（含渔船捕鱼、村民伐木采矿种田猎物）；
     - 己方未完工工地（且单位是村民）→ `gather`（协助建造）；
     - 己方/盟友受损建筑或攻城器（且单位是村民）→ `repair`；
     - 合法贸易目标（且单位带 `trade` 标签）→ `trade`；
     - 己方可进驻载体（石墙/冲车/运输船，未满员且单位符合 `allowedTags`）→ `garrison`；
     - 敌方存活单位/建筑 → `attack_target`（若目标已死则退回向 `rallyPoint` `attack_move`）；
     - 己方/盟友存活单位 → `move` 到目标当前坐标汇合；
     - 其余普通坐标 → `move` 到 `rallyPoint`（军用单位若目标在敌区或无目标则正常行军至集结点）。
   - 保持 `sim:arena` 确定性哈希 100% 一致，禁止硬编码特定文明/兵种 ID（全部通过标签 `tags`、`resourceNode`、`garrison`、`buildingAura` 等声明式数据驱动）。
2. **指令栏直观「设置集结点」按钮（`packages/client/src/app/command-panel.ts`）**：
   - 对**所有**可训练单位的己方已完成建筑（含单选与多选联合训练！判断 `def.production?.trainableIds.length > 0 || def.tags.includes('castle')`），添加一个醒目的「**设置集结点**」指令按钮（快捷键 **`G`**，使用已有共享契约 `setAttackOrder(game.attackOrder === 'set_rally' ? null : 'set_rally')`）：
     - 选中该按钮进入集结点点选模式，状态显示 `选择目标`（已设集结点则显示 `已设集结` 或默认 `右键直设`）；
     - Tooltip 清晰提示：`左键指定集结点（或直接右键地图/资源/目标快速设置）`；
     - 注意不要破坏 `command-panel.test.ts` 中对 `town_center` 四项开局按钮及 `barracks` 单训练按钮的既有断言（可以仅对非开局单卡片布局或在 `addCivicCommands` 中合理放置，确保现有 `command-panel.test.ts` 全部通过并补充新单测！具体检查 `command-panel.test.ts` 第 193–202 行与 242–257 行：TC 开局期望 `['训练村民', '研发织布机', '晋升封建时代', '警钟避难']` 且 `barracks` 期望有训练卡；注意 `expect.arrayContaining` 允许额外按钮，但 `#orders-dock.production-orders:has(#command-grid > [data-product-kind="unit"]:only-child)` 样式不会因无 `data-product-kind` 的按钮而破坏，仍需确认 `command-panel.test.ts` 全部绿灯！）。
3. **3D 语义集结旗与连线升级（`packages/client/src/render/rally-visuals.ts`）**：
   - 修复 `rally-visuals.ts:85`：支持 `production.trainableIds.length > 0 || tags.includes('castle')` 全部生产建筑显示集结旗和虚线。
   - 增加更多语义连线色：空地 = 金色、资源/工地/修理 = 翠绿、敌方目标 = 绯红进攻线、友军汇合/登船进驻/贸易 = 天蓝/琥珀。
4. **单测验收（`packages/sim/tests/rally-point.test.ts`）**：
   - 覆盖兵营/马厩/攻城厂/城堡/码头/市场/文明专属兵营全部可设集结点；覆盖出生后自动采集、自动助建、自动贸易、自动攻击敌方、自动汇合友军与确定性验证。

## 3. 严格文件边界

- **仅可写入**：
  - `packages/sim/src/engine/production-phase.ts`
  - `packages/sim/src/engine/command-dispatcher.ts`（仅 `set_rally` 区块）
  - `packages/client/src/app/command-panel.ts`
  - `packages/client/src/render/rally-visuals.ts`
  - `packages/sim/tests/rally-point.test.ts`（新建）
- **禁止修改**：`game-state.ts`（`'set_rally'` 契约已由 Antigravity 预先写好）、`input-controller.ts`、`battlefield-orders.ts`、`battlefield-picking.ts` 等其他线程文件。

## 4. 验收命令

```powershell
pnpm --filter @empire/sim exec vitest run tests/rally-point.test.ts
pnpm --filter @empire/client exec vitest run tests/command-panel.test.ts
pnpm verify:fast
```

要求单测与 `verify:fast` 全绿，完成后简洁回报改动与结果。
