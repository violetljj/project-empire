# TASK-143: M14.6 四层动态空间声景 · WaveShaper 冲击质感 · 20+ 缺失高光拟音大补齐

- **指派**：Codex 3（Web Audio 物理拟音引擎与四层环境声床专家）
- **优先级**：P0（与 TASK-142、TASK-144、浏览器产曲四线全并行，严格零文件重叠）

---

## 1. 严格文件边界（禁止越界）

- **仅允许读写**：
  - `packages/client/src/audio/foley-voices.ts`
  - `packages/client/src/audio/building-foley.ts`
  - `packages/client/src/audio/ambience-bed.ts`
  - `packages/client/src/audio/foley-synth.ts`
  - `packages/client/tests/m146-soundscape-foley.test.ts`（新建无头单测）
- **严禁触碰**：`sound-engine.ts`、`snapshot-audio.ts`、`medieval-music.ts`、`streamed-ost.ts`、`packages/client/src/app/**`、`packages/client/src/render/**`、`packages/sim/**`。
- **严禁执行**：`git commit` / `git push`。

---

## 2. 四大声学升级交付需求

### 2.1 `foley-voices.ts`：加入 WaveShaper 物理冲击塑形原语
- 在 `FoleyVoices` 中预生成一条轻量柔和饱和曲线（`Float32Array`，`tanh`-like 软削波），提供一个复用辅助原语（如 `impact(time, hz, endHz, life, level, drive?)` 或在重击/破木/坍塌/金属格挡中叠加柔和饱和层），大幅提升刀剑撞击、石墙崩塌、重锤、火枪击发的瞬间瞬态冲击力（同时严控增益绝不削波破音）；
- 保持原有全部公开方法签名（`tone`, `modes`, `friction`, `timber`, `pluck`, `horn`）100% 向后兼容。

### 2.2 `building-foley.ts`：修复选战舰是拨弦声 Bug + 补全兵种与建筑选定拟音
- **修复 `unitFoley`**：
  - 新增 `'ship'` 分支：木质船体低频嘎吱 + 帆布鼓风（低通滤波噪）+ 移动时双拍划桨拍水声（彻底修掉现在点船响拨弦 `pluck` 的穿帮！）；
  - 新增 `'gunpowder'` 分支：清脆铁制火绳机簧上膛声 + 金属枪管轻碰；
  - 新增 `'hero'` / `'king'` 分支：庄严短铜管启音 + 精钢甲胄铿锵。
- **补全 `workshops`（`buildingFoley`）**：
  - 新增 `dock` / `harbor_fort`（船坞拍水+缆绳木桩声）、`university` / `imperial_academy` / `madrasa_dome`（清脆羊皮纸翻页+钟鸣）、`stone_wall` / `stone_gate` / `stone_bastion` / `watch_tower` / `keep_tower`（厚重砌石沉响+铁栅声）。

### 2.3 `ambience-bed.ts`：升级为四层动态空间环境声床
- 导出接口 `export interface SceneAmbienceMix { water: number; town: number; fire: number; battle: number }`，新增公开方法 `setSceneAmbience(mix: SceneAmbienceMix): void`（各维度钳位 `[0, 1]`，平滑 `setTargetAtTime` 过渡，无爆音无重启）：
  1. **自然风、四季天气与多样鸟鸣**：保留原有风声与春/秋/冬天气，将单一鸟鸣扩展为 3 种音色变体（清脆短啾、双音林鸟、远山孤鸣）；
  2. **水域浪涛 / 溪流层（`water`）**：当镜头靠近海洋或未结冰河流时浮现——低频缓慢涌浪调制粉红噪声 + 轻柔岸边水花高频，冬季结冰（或 `water === 0`）平滑静音；
  3. **城镇烟火层（`town`）**：镜头俯瞰密集己方/盟友建筑时淡淡浮现极柔和的远景木作/低语集市底噪（克制耐听，绝不喧宾夺主）；
  4. **火场噼啪（`fire`）与远景混战声浪（`battle`）**：受损燃烧建筑增多时浮现噼啪燃烧火舌；大规模混战（`battle > 0.30`）时，不再让环境声死寂，而是淡淡托起低沉的远景铁蹄/刀剑混响声浪增强史诗临场感！
- `stop()` 时完整停止并断开所有新增节点，零泄漏。

### 2.4 `foley-synth.ts`：补齐全部 10 类高光/缺失事件拟音 + 空间参数支持
严格实现以下公开方法签名（供 TASK-144 无缝接线）：
1. `playCombatHit(kind: 'sword' | 'arrow' | 'siege', pan?: number, gain?: number): void`（保留原参数，新增可选 `pan, gain` 传给 `this.cue`；用新冲击原语增强钢刃与攻城质感）
2. `playUnitFall(heavy = false, pan?: number, gain?: number): void`（新增可选 `pan, gain`）
3. `playTacticalCallout(kind: 'charge' | 'brace' | 'stakes' | 'wall_breach' | 'ambush', pan?: number, gain?: number): void`：
   - `charge`：激昂冲锋短号 + 重骑踏地隆隆；
   - `brace`：齐整长矛顿地 + 金属锁甲铿锵；
   - `stakes`：木桩破甲刺穿 + 马匹惊嘶低频；
   - `wall_breach`：石墙轰然崩塌 + 大块碎石连续滚落；
   - `ambush`：疾风破空 + 利刃出鞘寒鸣。
4. `playAbility(abilityId: string): void`（按 ID/关键词区分盾墙铁盾齐撞、急行军三连急战鼓、齐射短哨+齐拉弓弦，默认干脆战技号令声）；
5. `playFormationDeploy(): void`（右键拖拽展阵：齐整重甲靴双拍踏地 + 轻刃归位）；
6. `playWallMount(mounted: boolean): void`（弓手登墙/下墙：木梯石阶短促脚步 + 箭囊轻响）；
7. `playTreeFall(pan?: number, gain?: number): void`（大树干脆折裂嘎吱 + 树冠倒地扫叶闷响）；
8. `playBuildingCollapse(pan?: number, gain?: number): void`（巨构坍塌低频轰鸣 + 木梁折断 + 砖石余震）；
9. `playMonkChant(pan?: number, gain?: number): void`（经典中世纪神秘五度双声部人声共振峰吟唱，`~1.8s` 节流，空灵辨识度高）；
10. `playRelicChime(): void`（圣物拾取/入寺神圣三音大教堂钟鸣和弦）。

---

## 3. 验收标准与验证命令

1. 新建 `packages/client/tests/m146-soundscape-foley.test.ts`：
   - 使用轻量 mock `AudioContext` 验证 `FoleySynth` 全部 10 类新方法、`unitFoley` 对 `ship`/`gunpowder`/`hero` 分支、`buildingFoley` 对 `dock`/`university`/`stone_wall` 分支、`AmbienceBed.setSceneAmbience` 四层动态权重与 `stop()` 清理均正常执行、零异常；
   - 验证节流冷却（如 `playMonkChant`、`playTacticalCallout`）防炸耳生效。
2. 必跑验证命令（全部退出码 `0`）：
   - `npx vitest run packages/client/tests/m146-soundscape-foley.test.ts`
   - `pnpm typecheck`
   - `pnpm --filter @empire/client build`
   - `pnpm squad:status --fast`
