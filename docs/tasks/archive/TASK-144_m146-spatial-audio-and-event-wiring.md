# TASK-144: M14.6 3D 屏幕空间声像定位 + 全事件音效总控接线

- **指派**：Codex 4（音效总控与全交互/事件空间接线）
- **优先级**：P0（与 TASK-142、TASK-143、浏览器产曲四线全并行，严格零文件重叠）

---

## 1. 严格文件边界（禁止越界）

- **仅允许读写**：
  - `packages/client/src/audio/sound-engine.ts`
  - `packages/client/src/audio/snapshot-audio.ts`
  - `packages/client/src/app/formation-drag.ts`
  - `packages/client/src/app/command-panel.ts`
  - `packages/client/src/app/battlefield-orders.ts`
  - `packages/client/tests/m146-spatial-audio-wiring.test.ts`（新建无头单测）
- **严禁触碰**：`medieval-music.ts`、`streamed-ost.ts`、`session-controller.ts`、`foley-voices.ts`、`foley-synth.ts`、`ambience-bed.ts`、`building-foley.ts`、`packages/client/src/render/**`、`packages/sim/**`、`packages/contracts/**`。
- **严禁执行**：`git commit` / `git push`。

---

## 2. 跨模块约定签名（与并行中的 TASK-142 / TASK-143 完全一致）

在 `sound-engine.ts` 中透传以下方法（注：若在你运行 `typecheck` 时并行工单尚未落盘对应底层方法，请等待几十秒或在实现中保持严格类型并与下方精确签名对齐）：
- `MedievalMusic`: `setHomeMode(home: boolean): void`
- `AmbienceBed`: `setSceneAmbience(mix: { water: number; town: number; fire: number; battle: number }): void`
- `FoleySynth`:
  - `playCombatHit(kind: 'sword' | 'arrow' | 'siege', pan?: number, gain?: number): void`
  - `playUnitFall(heavy?: boolean, pan?: number, gain?: number): void`
  - `playTacticalCallout(kind: 'charge' | 'brace' | 'stakes' | 'wall_breach' | 'ambush', pan?: number, gain?: number): void`
  - `playAbility(abilityId: string): void`
  - `playFormationDeploy(): void`
  - `playWallMount(mounted: boolean): void`
  - `playTreeFall(pan?: number, gain?: number): void`
  - `playBuildingCollapse(pan?: number, gain?: number): void`
  - `playMonkChant(pan?: number, gain?: number): void`
  - `playRelicChime(): void`

---

## 3. 核心交付需求

### 3.1 `sound-engine.ts`：完整透传所有 M14.6 新能力
- 新增状态字段 `private homeMode = true;` 与 `private sceneAmbience = { water: 0, town: 0, fire: 0, battle: 0 };`，在 `unlock()` 初始化后自动同步到 `music` 与 `ambience`；
- 暴露 `setHomeMode(home: boolean)`、`setSceneAmbience(mix)` 以及全部上述 10 个新 `play*` 方法（统一走 `this.sfx` 门卫，静音或后台自动静默）。

### 3.2 `snapshot-audio.ts`：屏幕 3D 空间声像器 + 全战场事件自动触发 + 四层声床实时采样
1. **可复用 3D 屏幕空间声像器 `spatialOf(camera, point)`**：
   - 将世界坐标投影到屏幕 NDC `[-1, 1]`，算出 `pan = clamp(ndc.x * 0.85, -0.85, 0.85)`；
   - 屏内按离屏幕中心距离及正交相机缩放（拉近镜头更饱满、拉远俯瞰略收柔）计算 `gain ∈ [0.35, 1.0]`；轻微出屏（`|x|,|y| <= 1.35`）平滑衰减至 `0.18..0.35`，远在屏幕外（`> 1.35`）返回 `null` 不再干扰耳朵！
   - 把 `playUnitFall`、`playTacticalCallout`、`playTreeFall`、`playBuildingCollapse`、`playMonkChant` 全部接入该空间声像器；
2. **全自动战场物理与战术事件检测**：
   - `snapshot.events` 中的 `tactical_callout`（`charge` / `brace` / `stakes` / `wall_breach` / `ambush`）在可见且新 tick 时 → 调用 `sound.playTacticalCallout(event.kind, pan, gain)`；
   - 可见树木首次 `resourceFelled: true`（`old.resourceFelled !== true && entity.resourceFelled === true`）→ `sound.playTreeFall(pan, gain)`；
   - 可见已完成建筑触发 `entity_died` → `sound.playBuildingCollapse(pan, gain)`；
   - 可见僧侣 `convertingTargetId !== undefined`（招降中）→ `sound.playMonkChant(pan, gain)`；
   - 观察者侧圣物被拾起（`carryingRelicId` 从无到有）或入寺（`relicCount` 增加）→ `sound.playRelicChime()`；
   - 己方弓手登墙/下墙（`mountedOnWallId` 变化且可见）→ `sound.playWallMount(entity.mountedOnWallId !== undefined)`；
3. **四层环境声床权重实时估算（零 GC、每快照轻扫）**：
   - 利用已有实体遍历统计屏内可见的：`town`（己方/盟友完整建筑密度归一化）、`fire`（屏内受损燃烧 `< 50% HP` 建筑数）、`water`（屏内可见舰船/鱼群/码头存在度，霜冬结冰 `snapshot.waterFrozen` 时强制 `0`）、`battle`（当前 `this.intensity`）→ 调用 `sound.setSceneAmbience({ water, town, fire, battle })`！
   - 在 `resetCombat()` 时将 `sceneAmbience` 归零。

### 3.3 玩家交互主动音效接线（薄壳 1 行级接入）
- `packages/client/src/app/formation-drag.ts`：成功下达右键拖拽拉线展阵指令时调用 `sound.playFormationDeploy()`；
- `packages/client/src/app/command-panel.ts`：下达 `activate_ability` 指令时调用 `sound.playAbility(abilityId)`；
- `packages/client/src/app/battlefield-orders.ts`：下达弓手登石墙指令时调用 `sound.playWallMount(true)`。

---

## 3. 验收标准与验证命令

1. 新建 `packages/client/tests/m146-spatial-audio-wiring.test.ts`：
   - 验证 `SnapshotAudio.update()` 在 `tactical_callout(wall_breach/charge)`、树木首次倒地、建筑倒塌、僧侣招降、圣物入寺、弓手登墙时分别准确触发对应 `SoundEngine` 方法；
   - 验证屏左/屏右目标产出对应负/正 `pan`，远离屏幕外事件被静音屏蔽；
   - 验证燃烧建筑与激战状态准确驱动 `setSceneAmbience({ fire, battle, ... })`，且 `waterFrozen: true` 时 `water` 归零。
2. 必跑验证命令（全部退出码 `0`）：
   - `npx vitest run packages/client/tests/m146-spatial-audio-wiring.test.ts`
   - `pnpm typecheck`
   - `pnpm --filter @empire/client build`
   - `pnpm squad:status --fast`
