# TASK-140: M14.5 猛兽全骨骼动画解封 · 多人联机非 0 号位穿帮清零 · 舰炮后坐接线

- **指派**：Codex 4（紧接 TASK-136 在同一线程顺序执行，独占 `living-motion.ts` / `world-renderer.ts` / `entity-frame.ts`，与 TASK-137/138/139 100% 零冲突）
- **优先级**：P0（修复刚揪出的 3 个实锤实机 Bug）

---

## 1. 严格文件边界（禁止越界）

- **仅允许读写**：
  - `packages/client/src/render/living-motion.ts`
  - `packages/client/src/render/world-renderer.ts`（**严守 `≤ 760` 行**，绝不突破 800 行大文件红线）
  - `packages/client/src/render/entity-frame.ts`
  - `packages/client/tests/living-motion.test.ts`（追加猛兽与非 0 号位回归单测）
- **严禁触碰**：`packages/assets-gen/**`、`packages/sim/**`、`packages/contracts/**`、TASK-139 独占文件（`battlefield-picking.ts` / `projectile-visuals.ts` / `entity-death-fx.ts` / `naval-visuals.ts` / `building-lifecycle-fx.ts` 等）。
- **严禁执行**：`git commit` / `git push`。

---

## 2. 三大实锤 Bug 修复需求

### 2.1 解封灰狼 / 棕熊 / 荒漠雄狮 / 狂暴野猪的全骨骼动画与死亡演出
- **根因**：`gray_wolf` / `brown_bear` / `desert_lion` 的 `kind` 为 `'gaia'`，标签为 `['gaia', 'predator', ..., 'wildlife']`，此前 `LivingMotion` 只认 `herdable` / `huntable` 导致三只 21 骨猛兽 `this.animal = false`、`this.mobile = false`，全程卡死在 `idle` 滑行咬人且死亡直接凭空消失。
- **修复**：
  1. `living-motion.ts`：
     - 将 `this.animal` 扩展为 `tags.includes('herdable') || tags.includes('huntable') || tags.includes('predator') || tags.includes('wildlife')`（暴露只读 `readonly isAnimal: boolean` 或 `get isAnimal()` 供 `entity-frame.ts` 使用）；
     - 猛兽攻击时（`action === 'attacking'`）按 `e.facingMilliDeg` 平滑转向猎物，正常触发 13 骨 `attack` 扑咬爆发与 `attackCooldownTicks` 上升沿重播，正常播放 18 骨 `walk` 与受击 `flinch`，不触发绵羊/鹿的吃草低头逻辑（猛兽已有自带 `idle` 骨骼动画）；
  2. `entity-frame.ts`：
     - `canWalkOnIce` 判定纳入 `motion.isAnimal`（而不仅仅是 `node.resource?.isAnimal === true`），让灰狼/棕熊/雄狮/野猪在霜冬冰河上也能贴冰奔跑而不沉水；
  3. `world-renderer.ts`：
     - 扣血受击逻辑放宽对可战斗野兽（含 `wild_boar`、`gray_wolf`、`brown_bear`、`desert_lion`，即 `e.kind === 'unit' || e.kind === 'gaia' || (e.kind === 'resource' && e.wildlifeEnraged !== undefined)` 或 `node.motion.isAnimal` 且 `!e.resourceFelled`）的受击白闪、`flinch()` 与近战火花/音效支持；
     - 实体移除时（`reason === 'entity_died'`）：只要 `node.entity.kind === 'unit' || (node.motion.isAnimal && node.motion.deathClip)`，均走 `this.deaths.startUnit(...)` 完整播放 19 骨倒地动画后再淡出，不再凭空蒸发！

### 2.2 彻底清零 `world-renderer.ts` 残留的 3 处硬编码 `ownerId === 0`（修复联机 2–8 号位与观战穿帮）
- **`world-renderer.ts` 交付飘字与音效**（原 `L311`：`e.ownerId === 0`）：改为 `e.ownerId === this.viewerPlayerId`；
- **`world-renderer.ts` 干活音效**（原 `L670`：`if (ownerId === 0)`）：改为 `if (ownerId === this.viewerPlayerId)`；
- **`world-renderer.ts` 悬停底环三色**（原 `L547`：`entity.ownerId === 0 ? '#e8cc83' : '#e8a58d'`）：
  - 改为依据 `this.viewerPlayerId` 与 `this.index.players` 外交关系/队伍动态着色：**中立/自然 `#c4d0b0` · 己方 `#e8cc83`（鎏金） · 盟友 `#67d4c8`（苍青） · 敌方 `#e8a58d`（朱红）**！
  - 注：因为新建实体时 `viewerPlayerId` 可能在观战切换后变动，确保在渲染/悬停或 `sync()` 更新实体时悬停环颜色保持与当前 `this.viewerPlayerId` 一致（可用 `setHoveredEntity` 时刷新悬停环颜色，轻量 0 开销）。
- **透传 `viewerPlayerId` 给 `building.sync`**（向后兼容，可写成 `(node.building as { sync(e: EntityRenderState, v: boolean, viewer?: number): boolean }).sync(e, visible, this.viewerPlayerId)` 或若 `TASK-139` 已更新签名则直接传第 3 参，确保 `pnpm typecheck` 无论合并顺序先后皆 0 报错）。

### 2.3 舰炮齐射后坐可选接线（安全兼容并行开发）
- 在 `world-renderer.ts` 处理 `snapshot.muzzleFlashes` 时，若 `flash.kind === 'ship'` 且 `source`，以类型安全的可选方式触发舰船后坐横摇（例如 `(this.naval as { recoil?: (r: THREE.Group, n?: number) => void }).recoil?.(source.root, Math.min(1.4, 0.7 + flash.rounds * 0.2))`），保证与并行中的 `TASK-139` 完美无缝对接。

---

## 3. 验收标准与验证命令

1. 在 `packages/client/tests/living-motion.test.ts` 新增单测：
   - 构造 `gray_wolf`（`kind: 'gaia'`, `tags: ['gaia', 'predator', 'wolf', 'wildlife']`），验证 `motion.isAnimal === true`、`motion.animated === true`、移动时播放 `walk`、进入 `attacking` 时面向目标并触发 `attack` 爆发、`flinch()` 生效。
2. 必跑验证命令（全部退出码 0）：
   - `npx vitest run packages/client/tests/living-motion.test.ts`
   - `pnpm typecheck`
   - `pnpm --filter @empire/client build`
   - `pnpm qa:visual --extra-scenarios siege_battle`（0 报错、0px 溢出）
   - `pnpm squad:status --fast`（0 大文件告警、`world-renderer.ts ≤ 760` 行）
