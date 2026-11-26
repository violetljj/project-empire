# TASK-041: 时代双路线选择弹窗 · 帝国敕令威望条 · 单位主动战技 & 冲车进驻交互 · 炮鸣号角音效 · AI 适配（M7）

- **负责线程**：Codex 3（AI 策略适配、前端玩法交互闭环 & 音效扩展）
- **前置契约**：
  - `@empire/contracts` 与 `@empire/data` 已落齐 `AgeBranchDef`（每时代 2 选 1 战略路线）、`AbilityDef`（`shield_wall` / `forced_march` / `volley_salvo`）、`RoyalEdictDef`（`edict_levy_arms` / `edict_war_conscription` / `edict_golden_charter`）、`springald`（重型扭力弩炮）、`bombard_cannon`（重型加农炮）；
  - Codex 1 正在同步实现 `abilities-edicts.ts` 模拟核，Codex 2 正在打造 Wave 5 模型，与你严格零文件重叠！
- **严格文件边界（零重叠）**：
  - 允许新增：`packages/client/src/ui/age-branch-modal.ts`
  - 允许修改：`packages/sim/src/ai/{strategic-director,hierarchical-ai}.ts`, `packages/client/src/app/{hud-controller,command-panel,session-controller,input-controller,battlefield-orders}.ts`, `packages/client/src/ui/{hud-topbar.css,campaign-dialogs.css,tech-tree-modal.ts}`, `packages/client/src/audio/foley-synth.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/data/**`, `packages/sim/src/{engine.ts,engine/**,systems/**,mapgen/**}`, `packages/assets-gen/**`, `packages/client/src/render/**`

---

## 1. 五大核心交互与智能交付

### 交付 1：时代双路线抉择弹窗（新建 `packages/client/src/ui/age-branch-modal.ts`，`≤ 220` 行）
- 玩家选中城镇中心点击「晋升封建/城堡/帝王时代」时，如果目标时代配置了 `branches.length >= 2` 且资源与建筑数满足，弹出风格与现有多主题（朱漆鎏金 / 午夜蓝金）完全统一的优雅 **「时代晋升抉择」双卡弹窗**：
  - 左右并排展示 2 条战略路线（如「拓荒宪章 · 经济爆发」vs「战备议会 · 前期压制」），清楚列出永久加成与即时增援；
  - 点击任一卡片立即发送 `{ type: 'advance_age', playerId, buildingId, targetAge, branchId }` 并关闭弹窗（按 `Esc` 取消）。

### 交付 2：顶部帝国威望槽 & 3 大「帝国敕令」快捷交互（`hud-controller.ts` + `hud-topbar.css`）
- 在顶部 HUD 紧凑优雅地接入 **帝国威望 (`⚡ 65/100`)** 按钮胶囊：
  - 点击展开轻巧的悬浮敕令卡（或在顶栏直接显示小巧下拉面板，绝不把顶栏撑爆！严格保证 `1024×768` 和 `1280×800` `0px` 溢出！）；
  - 列出 3 项声明式帝国敕令（从 `registry.edicts` 读取，零硬编码），威望足够且无冷却时亮起可一键点击颁布 `{ type: 'enact_edict', playerId, edictId }`；
  - 敕令生效期间，在顶部状态胶囊区域醒目展示生效中敕令与剩余秒数（如 `👑 战时强征诏 34s`）。

### 交付 3：单位主动战技 `[F]` + 冲车步兵进驻微操闭环（`command-panel.ts` + `input-controller.ts` + `battlefield-orders.ts`）
1. **主动战技按钮 (`[F]`)**：
   - 当选中单位（步兵/骑兵/弓手）匹配 `registry.abilities` 中某项战技时，在底部指令面板自动渲染战技卡片（图标/名称/快捷键 `F`、生效中显示剩余秒数、冷却中置灰显示冷却秒数）；
   - 点击按钮或按快捷键 **`F`** 发送 `{ type: 'use_ability', playerId, entityIds, abilityId }`！
2. **冲车进驻与状态显示**：
   - 选中己方步兵/村民后，**右键点击己方冲车 (`battering_ram`)** 直接发送 `garrison` 指令登车（不再误判为跟随或无效右键）！
   - 选中冲车时，在详情区显示 `进驻 X/4（+X0%移速 / +X×20攻城）` 并提供一键「全体下车 (`ungarrison`)」按钮；
   - 选中攻城武器厂可正常训练 `springald`（重型扭力弩炮）与 `bombard_cannon`（重型加农炮），`tech-tree-modal.ts` 清晰展示它们。

### 交付 4：火药炮鸣与皇家敕令号角音效（`packages/client/src/audio/foley-synth.ts` + `session-controller.ts`）
- 在 `foley-synth.ts` 新增 2 组高质感 Web Audio 合成拟音：
  - `playCannonBlast()`：厚重低频冲击波 + 噪声明暗衰减炮鸣（当画面内出现 `cannonball` 发射或爆炸时播放，做好节流防爆音）；
  - `playRoyalEdictHorn()`：庄严铜管五度双音号角（收到 `edict_enacted` 事件时播放并推送右上角战况播报！）。

### 交付 5：智能 AI 全面驾驭 M7 新机制（`strategic-director.ts` + `hierarchical-ai.ts`）
- **时代双路线**：AI 发起 `advance_age` 时，按文明 `aiPreferredStrategy`（`boom_eco` → `economy`，其余 → `military`）显式传入 `branchId`；
- **反攻城与重炮**：AI 侦察到敌方 `siege` 器械时，提高 `springald` 的评分；进入帝王时代且面对敌方要塞时提高 `bombard_cannon` 评分；
- **帝国敕令**：当 `view.prestige >= 50` 且无生效敕令/冷却时，受威胁优先颁布 `edict_levy_arms`，大规模备战或威望满 `≥ 70` 时颁布 `edict_war_conscription` 或 `edict_golden_charter`！

## 2. Non-Goals（严格禁止过度工程）

- **不改** `packages/sim/src/{engine.ts,engine/**,systems/**}` 或 `packages/client/src/render/**`。
- 严守 `1024×768` 与 `1280×800` **0px 溢出**；不打破多主题配色与现有快捷键。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm vitest run packages/sim/tests/ai.test.ts -t "aegis_kingdom|solaris_dominion"
pnpm data:lint
pnpm verify:fast
pnpm qa:visual --extra-scenarios siege_battle,eco_stress
```
