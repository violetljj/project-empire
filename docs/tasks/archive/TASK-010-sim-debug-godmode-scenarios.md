# TASK-010：仿真内核神模式调试指令 + 5 大内置沙盒测试场景

- **指派方向**：Codex 1（核心仿真工程师 — 线程 `01a217e0-0d74-7543-925c-6d2e389b1f05`）
- **文件写权限边界（严格零冲突）**：
  - 允许修改：`packages/contracts/src/commands.ts`、`packages/contracts/src/snapshot.ts`、`packages/sim/src/engine.ts`、`packages/sim/src/scenarios/sandbox-scenarios.ts`（新建）、`packages/sim/src/index.ts`、`packages/sim/tests/sandbox.test.ts`（新建）。
  - 严禁修改：`packages/sim/src/ai/**`、`packages/client/**`、`packages/assets-gen/**`、`tools/**`、`package.json`。

## 1. 目标：将中后期玩法、高低坡走位、8 文明美术检阅与攻城测试从“15 分钟手动发育”压缩到“1 秒一键直达”

### A. 契约层扩展（向后 100% 兼容）
1. 在 `packages/contracts/src/commands.ts` 的 `SimCommandSchema` 中新增开发调试指令（全部保持确定性、可重放）：
   - `debug_grant_resources`: `{ type: 'debug_grant_resources', playerId, resources: ResourceBundle }`
   - `debug_set_age`: `{ type: 'debug_set_age', playerId, age: AgeId }`（立即切换时代、刷新 `resolvedDefs`、触发 `age_advanced` 事件与人口重算）
   - `debug_spawn_entity`: `{ type: 'debug_spawn_entity', playerId, ownerId, defId, tileX, tileY, complete?: boolean }`（在指定或最近可行走格刷出任意单位/建筑/圣物/资源）
   - `debug_set_flags`: `{ type: 'debug_set_flags', playerId, instantBuild?: boolean, revealMode?: 'normal' | 'explored' | 'visible' }`
   - `debug_kill_entities`: `{ type: 'debug_kill_entities', playerId, entityIds: EntityId[] }`
2. 在 `packages/contracts/src/snapshot.ts` 的 `RenderSnapshotSchema` 中新增可选字段：
   - `debugFlags?: { instantBuild: boolean; revealMode: 'normal' | 'explored' | 'visible' }`（默认可选，不影响现有任何消费方）。
   - 同时确认 `EntityRenderState` 是否能附带可选 `waypoints?: Array<{ x: number; y: number }>`（仅当开启调试或可选输出，用于前端叠加寻路折线可视化，避免影响正常包体积，建议仅在 `revealMode !== 'normal' || includeDebugOverlays` 时填充或提供轻量方法）。

### B. `SimEngine` 实现（严守确定性红线）
1. 在 `SimEngine` 维护 `debugFlags: { instantBuild: boolean; revealMode: 'normal' | 'explored' | 'visible' }`（默认 `{ instantBuild: false, revealMode: 'normal' }`，默认对局行为 100% 不变）。
2. 当 `instantBuild === true` 时：
   - `build` 放下的建筑立即完工（或 1 tick 完工）；
   - 生产队列中的单位训练、科技研发、升时代仅需 `1` tick 完成。
3. 当 `revealMode === 'visible'` 时，`getRenderSnapshot(viewerPlayerId)` 返回全 `FogState.VISIBLE (2)` 迷雾网格并显示所有敌方单位；`revealMode === 'explored'` 时返回至少 `EXPLORED (1)` 迷雾网格。（注意：AI 仍读取正常迷雾 `getPlayerView`，保持 AI 不作弊红线！）
4. 完整处理 `debug_grant_resources`、`debug_set_age`、`debug_spawn_entity`、`debug_set_flags`、`debug_kill_entities`。

### C. 内置 5 大一键沙盒场景（`packages/sim/src/scenarios/sandbox-scenarios.ts`）
导出类型 `SandboxScenarioId = 'civ_parade' | 'slope_march' | 'siege_battle' | 'eco_stress' | 'ai_watch'`、元数据列表 `SANDBOX_SCENARIOS` 与工厂函数 `createSandboxScenario(scenarioId, registry, seed)`（返回 `{ map, players, initialDebugFlags, setup(engine) }`）：
1. **`civ_parade`（8 文明建筑与精锐大阅兵）**：
   - `64×64` 平坦花园草坪，全图亮视野 (`revealMode: 'visible'`)；
   - 将全部 8 个文明的城镇中心、民居、城堡以及各自的 `uniqueUnitId`、还有大学/奇观/铁匠铺/修道院/器械工坊/冲车/投石车/僧侣/圣物整齐列阵排开，方便 1 秒检阅全部 3D 模型、纹理与阵营色！
2. **`slope_march`（高低坡与浅滩行军专场）**：
   - `48×48` 专制阶梯地形（清晰包含 `0~4` 级高程斜坡 + 横穿中央的 `shallow_water` 河道浅滩与木桥位置），全图亮视野；
   - 刷出步兵、村民、骑士、弓箭手、冲车、投石车小队，并预先发好跨山坡与涉浅滩的巡逻移动指令，1 秒专验高低差贴地、法线选区圈、坡度俯仰、转向平滑与点击精度！
3. **`siege_battle`（攻城与团战专场）**：
   - `64×64` 对垒高地与平地，双方开局处于 `castle` / `imperial` 时代、高资源、全图亮视野；
   - 我方拥有骑士、弓手、长矛兵、冲车×3、投石车×3、僧侣×2 + 己方修道院与中立圣物×2；敌方拥有城堡、箭塔×2、石墙防线与守军，开局即刻爆发攻城战与圣物争夺！
4. **`eco_stress`（采集微操压测场）**：
   - `48×48` 围绕我方城镇中心紧凑布置斜角松树/橡树林、浆果丛、金矿、石矿、鹿群、羊群与 8 名村民，1 秒测试所有采集/建房/农田交资源循环。
5. **`ai_watch`（上帝视角 AI 观战场）**：
   - `64×64` 标准公平随机地图（调用 `generateFairMap`），两位玩家均为 `isAI: true`（`grandmaster` vs `hard`），`revealMode: 'visible'`，方便高倍速观察两家 AI 完整运营与团战！

## 2. 验收标准
1. 在 `packages/sim/tests/sandbox.test.ts` 中覆盖全部 5 个沙盒场景初始化 + 前 60 ticks 步进无异常、所有 `debug_*` 指令生效且双次同种子重放 `stateHash` 100% 一致。
2. 跑通：
```powershell
pnpm typecheck; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm test
```
