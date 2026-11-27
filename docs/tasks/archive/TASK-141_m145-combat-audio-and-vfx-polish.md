# TASK-141: M14.5 战场沉浸音效与打击粒子大升级（五路零冲突并行）

- **指派**：Codex 3（Web Audio 物理拟音 + Three.js 战斗粒子 VFX）
- **优先级**：P1（与 TASK-136/137/138/139/140 严格零文件重叠，五路 Codex 同步推进）

---

## 1. 严格文件边界（禁止越界）

- **仅允许读写**：
  - `packages/client/src/audio/foley-synth.ts`
  - `packages/client/src/audio/sound-engine.ts`
  - `packages/client/src/audio/snapshot-audio.ts`
  - `packages/client/src/render/vfx-system.ts`
  - `packages/client/tests/m145-audio-vfx.test.ts`（新建无头单测，覆盖全部新音效触发/节流与粒子池预算）
- **严禁触碰**（正由 Codex 1 / 2 / 4 / 5 独占）：
  - `packages/client/src/render/world-renderer.ts`、`living-motion.ts`、`entity-frame.ts`、`projectile-visuals.ts`、`entity-death-fx.ts`、`naval-visuals.ts`、`building-lifecycle-fx.ts`、`faction-pennants.ts`
  - `packages/client/src/app/**`、`packages/client/src/ui/**`、`packages/assets-gen/**`、`packages/sim/**`、`packages/contracts/**`、`tools/mp-server/**`
- **严禁执行**：`git commit` / `git push`。

---

## 2. 五大核心交付需求

### 2.1 远程武器放弦与投掷破风音效（`foley-synth.ts` · `sound-engine.ts` · `snapshot-audio.ts`）
- 新增 `playProjectileRelease(kind: 'arrow' | 'bolt' | 'spear')`：
  - `arrow`：清脆弓弦绷弹（`pluck` + 轻木共振）+ 短促羽箭破风，节流 `~0.14s`；
  - `bolt`：机械弩机扳机脆响 + 高张力短弦弹射，节流 `~0.16s`；
  - `spear`：沉厚标枪挥臂破空嘶鸣，节流 `~0.18s`。
- 在 `snapshot-audio.ts` 检测到新发射的可见 `arrow` / `bolt` / `spear` 抛射物时自动触发（跳过 `matchlock` / `cannonball` / `fire_stream`，它们已有火药专属音效），且遵循 `playing === true` 与防炸耳节流。

### 2.2 猛兽咆哮与野猪冲撞音效（配合 TASK-140 猛兽动画解封）
- 新增 `playBeastSnarl(kind: 'wolf' | 'bear' | 'lion' | 'boar')`：
  - 结合已有 `FoleyVoices` 滤波噪声与低频调频振荡器合成辨识度高的自然野兽声线（狼低嚎、熊沉吼、狮咆哮、野猪短促哼嘶），带 `~1.2s` 冷却防嘈杂；
- 在 `snapshot-audio.ts` 检测到可见猛兽/野猪首次进入 `wildlifeEnraged === true` 或从非攻击切入 `action === 'attacking'` 时自动播放。

### 2.3 阵亡倒地护甲闷响（`playUnitFall`）
- 新增 `playUnitFall(heavy?: boolean)`：低频躯体落地闷响 + 轻甲/重甲金属短促撞击，带 `~0.26s` 节流；
- 在 `snapshot-audio.ts` 检测到可见单位 `entity_died` 事件时自动触发（结合实体是否骑兵/攻城器或 `maxHp >= 100` 判定 `heavy`）。

### 2.4 多人联机聊天与经典帝国嘲讽音效 API（`playChatChime`）
- 在 `FoleySynth` 与 `SoundEngine` 暴露 `playChatChime(code?: string)`：
  - 默认：温润羊皮纸/木铃轻提示音；
  - `'11'`：经典欢快 3 拍节奏轻笑合成音；
  - `'14'`：干脆催促双音短号；
  - `'21'`：总攻战鼓连击；
  - `'30'`：紧急求援双响警铃。
- API 干净自洽、无音频上下文时安全静默空操作（后续由集成层 1 行挂接到聊天条）。

### 2.5 战斗打击火花、重骑冲锋扬尘与格挡尘雾（`vfx-system.ts`）
- 严守粒子池上限（`particles.length < 200`）与零 draw call 爆炸、零内存泄漏：
  1. **近战交锋升级（`spawnCombatHit(..., 'sword')`）**：从 3 颗单一火花升级为 **金白双色钢刃火花（4 枚）+ 1 缕低空短促战尘**，让刀剑格挡一眼更有冲击力；
  2. **箭矢命中精修（`spawnCombatHit(..., 'arrow')`）**：保留木屑并增加 1 枚极短促亮色受击闪粒；
  3. **重骑冲锋与满载冲车扬尘（`spawnFootstep(..., heavy)`）**：当 `heavy === true` 时生成更有层次感的马蹄尘雾与细土碎粒（陆地暖土尘、涉水更明显水花），让骑兵冲锋纵队压迫感飙升。

---

## 3. 验收标准与验证命令

1. 新建 `packages/client/tests/m145-audio-vfx.test.ts`（Node 无头环境可跑，使用轻量 mock `SoundEngine`）：
   - 验证新出现可见 `arrow` / `bolt` / `spear` 抛射物时 `SnapshotAudio.update()` 准确触发对应 `playProjectileRelease`；
   - 验证可见猛兽进入 `wildlifeEnraged` 时触发对应 `playBeastSnarl`；
   - 验证可见单位 `entity_died` 触发 `playUnitFall`；
   - 验证 `SoundEngine.playChatChime` 在无 WebAudio 环境下对普通文本和 `'11'/'14'/'21'/'30'` 均安全无异常。
2. 必跑验证命令（全部退出码 `0`）：
   - `npx vitest run packages/client/tests/m145-audio-vfx.test.ts`
   - `pnpm typecheck`
   - `pnpm --filter @empire/client build`
   - `pnpm squad:status --fast`（0 大文件告警、0 临时目录告警）
