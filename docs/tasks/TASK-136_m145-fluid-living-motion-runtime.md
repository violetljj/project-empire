# TASK-136: M14.5 前端动作运行时重构（告别慢动作攻击、滑冰步频与木桩转身）

- **指派**：Codex 4（Client 渲染动画运行时）
- **优先级**：P0（M14.5 动作流畅度升级 · 与 TASK-137 Blender 底层动作库并行零冲突）
- **前置已就绪**：
  - `packages/contracts/src/snapshot.ts` 已新增可选只读字段 `EntityRenderState.attackCooldownTicks?: number`；
  - `packages/sim/src/engine/snapshot-builder.ts` 已在 `e.attackCooldownTicks > 0` 时透传该字段（当单位真实出手/射击那一 tick，该值会从 `0` 或较低值骤增至 `reloadTicks`）。

---

## 1. 严格文件边界（禁止越界）

- **仅允许读写**：
  - `packages/client/src/render/living-motion.ts`（主力改动，建议 `≤ 450` 行）
  - `packages/client/src/render/world-renderer.ts`（薄壳接线：透传 `attackCooldownTicks` 触发出招、`hp < previous.hp` 触发 `flinch()`；**严禁超过 `760` 行**）
  - `packages/client/src/render/entity-frame.ts`（如需要微调动作更新节奏）
  - `packages/client/tests/living-motion.test.ts`（新建：快速确定性单测，验证 5 大核心行为）
- **严禁触碰**：`packages/assets-gen/**`、`packages/client/public/assets/**`、`packages/sim/**`、`packages/contracts/**`、`packages/data/**`、其他 UI 模块。
- **严禁执行**：`git commit` / `git push`（由 Antigravity 统一汇总验收后提交）。

---

## 2. 六大必须落地的核心改进

### 2.1 解耦攻击动作速度与冷却（彻底根治 2–5 秒「水下慢动作挥砍」）
- **现状问题**：`living-motion.ts:254` 直接写 `next.setDuration(this.reload)` 且默认 `LoopRepeat`，导致长矛兵（2.5s）、掷矛手（2.7s）、连弩手（2.6s）、火枪手（3.0s）、攻城器（4–5s）把 `~1.13s` 的攻击动画线性拖成 2–5 秒慢放循环，且与真实出招完全脱节。
- **改造要求**：
  1. **凌厉单次爆发（One-Shot Attack Burst）**：
     - 攻击剪辑（若存在 `fire` 且为单位是 `siege`/攻城器如 `trebuchet`、`mangonel`，优先选 `fire`，其次 `attack`）改为 `THREE.LoopOnce`（`clampWhenFinished = false` 或播完后自动在 `0.10–0.14s` 内平滑淡出回到战斗戒备姿态）。
     - **绝不把慢速冷却直接拉长动画**：自然播放时长控制在 **`min(clip.duration, max(0.55, this.reload * 0.85))`**（或原速 `1.0x`～轻微加速 `1.25x`），确保每一剑/每一枪/每一箭都干净利落有爆发力！
  2. **对齐真实出招瞬间**：
     - 在 `LivingMotion.sync(e, ...)` 检测 `attackCooldownTicks` 上升沿（`curCooldown > prevCooldown`，即本 tick 刚刚真实出招/开火），或收到 `strike()`（火药枪口闪光/劳作敲击）时，立即触发一次新鲜的攻击爆发播放（`triggerAttack()`）。
     - 首次进入 `action === 'attacking'` 且当前尚未播放攻击时，允许启动起手动作；两次攻击之间的冷却空档，平滑回到 `idle` 剪辑并叠加**战斗警戒姿态（Combat Guard）**：身体微微前倾压低、胸肩微转戒备、呼吸节奏略加快（`1.35×`），不再像坏掉的节拍器一样循环慢放挥砍！
  3. **劳作动作（`gather` / `build` / `repairing`）**：保持干脆节奏（`~0.82–1.05s`），与 `workFxTimer` 的 `strike()` 节拍自然契合。

### 2.2 物理步幅贴地步频（根治「脚底滑冰」）
- **现状问题**：`living-motion.ts:297, 305` 用 `speed = smoothedSpeed / nominalSpeed`，导致满速步兵（2.0 t/s）与满速重骑/怯薛（2.96 t/s）永远按 `1.0x` 播 `1.04s` 慢走，每步滑行 2–3 格。
- **改造要求**：
  - 按单位原型标定物理步幅 `strideLength`（单位：tiles / 完整步态周期）：
    - 步兵/村民/弓手/僧侣：`~1.15` 格/周期（`1.9 t/s` 时约 `1.65x`  brisk run，脚步踩实）；
    - 骑兵/骆驼：`~2.05` 格/周期（`2.8 t/s` 时约 `1.37x` 轻快奔跑，`chargeReady` 时再提速至 `~1.55x` 冲锋）；
    - 攻城器/商车：`~1.40` 格/周期；
    - 野生动物/猛兽：`~1.05` 格/周期（狼/狮略快，熊略沉重）。
  - `walkClip.setEffectiveTimeScale(clamp((this.smoothedSpeed / strideLength) * clip.duration * this.tempoJitter, 0.72, 2.15))`（注意用 `clip.duration` 换算周期速率，让 1 个剪辑周期恰好走完 `strideLength` 格！）。
  - 缩短停步滞后：停止判定时间从 `0.12s` 缩至 `0.06s`，起跑判定 `0.04s`，彻底消除停下来还原地踏步两拍的拖沓感。

### 2.3 原地转身「头先转、垫步跟」（告别旋转木马棋子）
- **现状问题**：原地转向（如右键拖拽展阵到位调头、迎击侧翼）时双腿不动、全身刚性绕 Y 轴硬转。
- **改造要求**：
  - 当 `!this.isTranslating && !this.vehicle` 且剩余转向角 `|turnRemaining| > 0.14 rad` 时：
    - **视线先行（Head Lead）**：`Head` 提前向 `targetYaw` 偏转（最大 `±0.26 rad`），`Chest` 略微滞后随动扭转，形成自然的人体转头→带肩→转髋连锁感；
    - **原地垫步微弹（Pivot Shuffle）**：叠加快速轻柔的脚部垫步小起伏与微倾（随 `turnSpeed` 平滑衰减归零），让原地调头明显感觉「踩着步子转过去」。

### 2.4 物理受击后仰反馈（`flinch`）+ 战术姿态（冲锋压低 / 长矛拒马）
- **受击踉跄**：
  - 给 `LivingMotion` 增加 `flinch(intensity = 1): void`，在 `world-renderer.ts` 现有扣血点（`wasVisible && visible && e.kind !== 'resource' && e.hp < previous.hp && e.hp > 0`，紧挨 `node.surface.hit()`）直接调用（按 `damage / maxHp` 计算 `intensity` 落在 `0.45..1.15`，对攻城器/船只自动减幅）。
  - `flinch` 驱动一个 `~0.22s` 衰减的物理受击曲线：`Chest` 瞬间后仰并带微小侧扭、`Head` 轻微后甩、整体微幅后退颤动（绝不穿模、不干扰死亡平滑衔接）。
- **冲锋与拒马姿态**：
  - `e.chargeReady`（骑兵冲锋就绪）：叠加更深的骑手压低前倾 + 略快的步伐张力；
  - `e.bracing`（长矛兵原地拒马）：叠加沉稳的下盘微压低与持矛前顶戒备角，和普通散漫待机一眼区分！

### 2.5 破除「克隆人齐步走/同步呼吸」+ 远景动作保护
- 为每个实体基于 `e.id` 确定性生成 `tempoJitter ∈ [0.94, 1.06]` 与错开的呼吸/巡视相位，避免一整排同类单位动作完全同步像机器人。
- 保持 `LivingMotion` 零每帧临时对象分配（0 GC），复用的 `Quaternion` / `Vector3` 维持模块级静态实例；保持 `world-renderer.ts ≤ 760` 行。
- 确保 `trebuchet` / `mangonel` 等带 `fire` 剪辑的攻城器在真实开火时播放 `fire`（而不是把 `attack` 慢放 5 秒），并在移步时平滑过渡到 `walk`。

---

## 3. 验收标准与验证命令

1. 新建 `packages/client/tests/living-motion.test.ts`（不依赖真实 WebGL 上下文，构造轻量 `THREE.Group` + `AnimationClip` 验证）：
   - 长冷却武器（如 `reload = 2.5s`）进入攻击时，`attack` 剪辑不被拉长到 `2.5s` 慢放，而是以 `LoopOnce` 凌厉播完后切回 `idle`/警戒姿态，且在 `attackCooldownTicks` 上升沿能精准再次触发；
   - `trebuchet` 存在 `fire` 剪辑时，攻击优先触发 `fire`；
   - 步兵 `1.9 t/s` 与骑兵 `2.9 t/s` 的 `walk` `effectiveTimeScale` 显著大于 `1.0` 且匹配物理步幅，不滑冰；
   - `flinch()` 会产生非零受击后仰并在 `0.3s` 内完全衰减归零；
   - 原地大幅转向时 `Head` 提前朝目标偏转（头先于身）。
2. 必跑验证命令（全部退出码 `0`）：
   - `npx vitest run packages/client/tests/living-motion.test.ts`
   - `pnpm typecheck`
   - `pnpm --filter @empire/client build`
   - `pnpm qa:visual --extra-scenarios siege_battle`（0 报错、0px 溢出、主战 draw calls 与 FPS 不回退）
   - `pnpm squad:status --fast`（0 大文件告警、`world-renderer.ts ≤ 760` 行）
