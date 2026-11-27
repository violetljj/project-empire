# TASK-132: M14 模拟核——右键拖拽排阵与朝向、石墙城垛登兵与破墙缺口、战斗高光事件与盟友协同信号通道

- **优先级**: P0（M14 立体攻城与战场微操核心底座）
- **指派**: Codex 1 (`packages/sim/src/{engine.ts,types.ts,engine/**,systems/**,nav/**}` + `packages/data/src/packs/base/entities/mil-buildings.ts`)

> 前置说明：Antigravity 已在 `@empire/contracts` 定义并编译好 M14 全部共享契约：
> - `SimCommand`：`move`/`attack_move` 新增可选 `lineEnd?: Vec2i` 与 `facingMilliDeg?: number`；`map_flare` 新增可选 `intent?: 'ping' | 'attack' | 'defend' | 'resources'` 与 `note?: string`；
> - `EntityRenderState`：新增 `mountedOnWallId?: number`；
> - `SimEvent`：`map_flare` 透出 `intent`/`note`；新增 `tactical_callout`（`ambush | charge | brace | stakes | wall_breach`）；
> - `PlayerView`：新增 `alliedFlares?: readonly AlliedFlareView[]`。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/data/src/packs/base/entities/mil-buildings.ts`（仅给 `stone_wall` 增加 `garrison` 城垛配额，勿改其他实体）
- `packages/sim/src/engine.ts`
- `packages/sim/src/types.ts`
- `packages/sim/src/engine/**`
- `packages/sim/src/systems/**`
- `packages/sim/src/nav/**`
- `packages/sim/tests/m14-wall-flank-callout-flares.test.ts`（新增全面单测）

> **严禁触碰**：`packages/sim/src/ai/**`（Codex 5）、`packages/contracts/**`、`packages/client/**`（Codex 2 / Codex 4）、`tools/**`。

---

## 必做清单

### 1. 右键拖拽线阵与精确朝向（Draw-to-Flank）
- 当 `move` 或 `attack_move` 携带 `lineEnd`（且与 `target` 间距 `>= 1000` 毫瓦片）时：
  - 在 `nav/march.ts` / `nav/deployment.ts`（或独立小模块 `nav/line-deploy.ts`）按确定性整型插值，将选中单位按 `formationRank`（前排肉盾/长枪、后排远程）有序沿 `target → lineEnd` 线段均匀展开成排；
  - 所有单位到位后自动对齐指定朝向 `facingMilliDeg`（未传时默认垂直于 `target → lineEnd` 线段向右前方朝向，保证长矛兵到位后自动面向来敌进入 `bracing` 拒马态！）；
  - 100% 确定性（写入 `MarchOrder` / `hashEntity`），不影响未传 `lineEnd` 的传统点击移动。

### 2. 石墙城垛登兵与攻城破墙（Wall-Top Archers & Breach）
- **数据声明**：在 `packages/data/src/packs/base/entities/mil-buildings.ts` 为 `stone_wall` 配置：
  `garrison: { capacity: 2, allowedTags: ['archer'], extraArrowsPerUnit: 0, speedBonusPerUnitPercent: 0 }`（确保 `data:lint --strict` 零警告，且非骑射手的步弓/连弩/长弓/投矛均可登墙，排除 `cavalry` / `camel` / `siege`！）。
- **墙头作战规则**：
  - 驻守在 `stone_wall` 上的弓手保持 `garrisonedInId = wall.id` 且不再被视为隐藏不可见——在 `combat.ts` 中允许**墙头驻守单位使用自身主武器直接开火**，并享有：
    - 射程 `+1000` 毫瓦片（`+1` 格城墙高度优势）；
    - 攻击按高地海拔 `+1` 结算（`+25%` 对平地增伤）；
    - 自身获得 `+3` 远程护甲掩体（可通过敌方远程/攻城溅射还击受伤，不再无敌！）；
  - 在 `snapshot-builder.ts` 中，对驻守在 `stone_wall` 上的单位**正常输出进 `snapshot.entities`**（位置贴合城墙中心、高度 `z` 抬升至墙顶 `+1400` 毫瓦片），并附带 `mountedOnWallId: wall.id`，让 3D 渲染层把真弓手立在墙头拉弓齐射！
  - 在 `entity-lifecycle.ts` 中，当 `stone_wall` 被摧毁时：
    - 推送 `{ type: 'tactical_callout', tick, kind: 'wall_breach', x: wall.x, y: wall.y }` 事件；
    - 墙头弓手安全坠落至原格陆地（`garrisonedInId = undefined`），承受 `25% maxHp`（至少留 `1 HP` 不直接秒杀）摔落伤，且原石墙格立刻释放可行走通行，骑兵可直接从缺口涌入！

### 3. 战斗高光事件流（`tactical_callout`）
- 在 `combat.ts` / `tactics-m10b.ts` 中，仅在 `retainHistory === true`（前端实时游玩与录像，批跑 `--fast` 零开销！）时推送轻量节流（同类同区域 `40` tick 内不刷屏）的 `tactical_callout` 事件：
  - `ambush`：密林隐蔽单位显形触发 `+25%` 伏击首击；
  - `charge`：骑兵满速冲锋首击命中；
  - `brace`：长矛/反骑兵成功拒马反杀冲锋骑兵；
  - `stakes`：敌方骑兵撞上 `field_stakes` 触发拒马伤害与打断冲锋；
  - `wall_breach`：石墙被击毁打开缺口。

### 4. 盟友信号协同状态与 `PlayerView.alliedFlares` 透出
- 在 `systems/diplomacy.ts` 中处理 `map_flare` 时：
  - 将 `intent`（默认 `'ping'`）与可选 `note` 一并写入 `map_flare` `SimEvent`；
  - 在 `EngineState` 保存最近 `1200` tick（60 秒）内发出的 `map_flare` 记录（清理过期记录，并写入 `computeStateHash` 保证确定性！）；
  - 在 `player-view.ts` 构建 `PlayerView` 时，过滤出**与当前玩家互为盟友（含自己同队盟友，不含自己发给自己的重复回环）**的近期信号，写入 `view.alliedFlares`（零作弊、完全尊重外交关系！）。

---

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/data build
pnpm --filter @empire/sim build
pnpm data:lint --strict
pnpm vitest run packages/sim/tests/m14-wall-flank-callout-flares.test.ts packages/sim/tests/m13-tactics-seasons-rules.test.ts
pnpm test:fast
```
- 要求：`m14-wall-flank-callout-flares.test.ts` 完整覆盖拖拽线阵朝向、石墙弓手登墙开火/受击/破墙安全坠落、`tactical_callout` 五类事件与 `alliedFlares` 外交隔离，且 `pnpm test:fast` 全绿、确定性重放哈希一致！
