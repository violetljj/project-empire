# TASK-130: M13.5 沉浸音频闭环 + 3D 集结点语义线与冰封困船视觉

- **优先级**: P0（让 M13 四季、停战、炮塔、伏击真正“听得着、看得清”）
- **指派**: Codex 2 (`packages/client/src/audio/**` + `packages/client/src/render/**`)

> 前置说明：Antigravity 已在 `@empire/contracts/src/snapshot.ts` 补充 `EntityRenderState.rallyTargetEntityId` 与 `EntityRenderState.frozenLocked`；M13 的 `season_changed`、`treaty_ended`、`turret_upgraded` 事件与 `season`/`waterFrozen`/`treatyRemainingTicks`/`stealthed` 字段已在 `RenderSnapshot` 中就绪。本工单纯读 `RenderSnapshot`，严禁触碰 `ui/**` / `app/**` / `worker/**` / `sim/**`。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/client/src/audio/**`
- `packages/client/src/render/**`（严禁使 `world-renderer.ts` 超过 780 行！）

> **严禁触碰**：`packages/client/src/{ui,app,worker,storage}/**`（Codex 4）、`packages/client/tests/**`、`packages/sim/**`（Codex 1）、`packages/data/**`、`packages/contracts/**`。

---

## 必做清单

### 1. M13 四大关键时刻音频闭环（`packages/client/src/audio/**`）
沿用现有 Web Audio 零外部音频文件合成管线（`FoleySynth` + `AmbienceBed` + `SoundEngine` + `SnapshotAudio`），保证未解锁 `AudioContext` 或静音时零报错、零定时器泄露：
1. **四季环境音层（`ambience-bed.ts` + `sound-engine.ts`）**：
   - 新增 `setSeasonAmbience(season?: SeasonId, waterFrozen?: boolean)`：
     - `spring`：轻柔滤波粉红噪细雨质感（极低音量不喧宾夺主）；
     - `autumn`：温润微风沙沙感；
     - `winter`：清冷北风呼啸底噪（`waterFrozen` 瞬间播放一声清脆的**冰层封冻裂纹音**，解冻时轻柔融冰水声）；
     - `undefined` / `summer`：无缝回归默认自然环境底噪。
2. **停战倒计时与开战号角（`snapshot-audio.ts` + `foley-synth.ts`）**：
   - 当 `treatyRemainingTicks` 进入最后 10 秒（每秒 1 次，防倍速重复刷屏）播放轻脆提示滴答音；
   - 收到 `treaty_ended` 事件时吹响浑厚激昂的**停战解除总攻战号**！
3. **炮塔完工与伏击显形音效（`snapshot-audio.ts` + `foley-synth.ts`）**：
   - 收到己方或可见区域 `turret_upgraded` 事件时按 `turretId` 播放差异化完工音效（`boiling_oil` 滚油沸腾嘶鸣 / `springald` 绞盘上弦脆响 / `cannon` 低沉试炮炮鸣）；
   - 在 `SnapshotAudio.update()` 中检测到可见单位从 `old.stealthed === true` 转为 `entity.stealthed !== true` 且发生交战（`entity.action === 'attacking'` 或伴随受伤）时，播放利落的**密林伏击突袭斩击音**！

### 2. 3D 集结点语义连线（`packages/client/src/render/world-renderer.ts` 或独立小模块 `rally-visuals.ts`）
- 当玩家选中单个或多个拥有 `rallyX`/`rallyY` 的己方生产建筑时：
  - 除了原有黄色集结旗帜，新增一条贴合地形起伏的轻柔半透明虚线/弧线从建筑中心指向集结点：
    - 若 `entity.rallyTargetEntityId` 指向一个**资源节点**（树/矿/农田/浆果/羊/鱼）→ 渲染**翡翠绿采集指示线** + 目标微绿圈，一眼确认“新村民出厂就会自动去采这片资源”；
    - 若指向一个**友方单位/运输船** → 渲染**天蓝金汇合指示线**；
    - 普通地面集结点 → 柔和暖金色短引线。
  - 复用单条几何缓冲区（零每帧 `new BufferGeometry` 分配！）。

### 3. 霜冬冰封困船视觉反馈（`packages/client/src/render/naval-visuals.ts` 或 `season-visuals.ts`）
- 当舰船 `entity.frozenLocked === true` 时：
  - 暂停船体前后航行尾迹波浪，在船身吃水线周围显示一圈轻盈的冰青色冻冰环（复用共享几何/材质，解冻瞬间隐藏并恢复正常水波）。

### 4. 性能与代码洁净红线
- 保持 `world-renderer.ts <= 780` 行（新渲染细节尽量放 `rally-visuals.ts` / `season-visuals.ts`），所有音频/渲染热路径零 GC 分配，保持 `qa:visual` `>= 200 FPS` 且 `0` 报错！

---

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm qa:visual --only main,villager
pnpm squad:status --fast
```
- 要求：`0` TS 报错、`0` 控制台/WebGL 报错、`大文件告警: 0`！
