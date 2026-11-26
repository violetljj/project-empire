# TASK-037: 8 大文明规则级差异化配置 · 神圣遗址布点 · 磨坊自动吸附农田 · 分权 AI 副官 UI（M6）

- **负责线程**：Codex 3（文明数据、地图布点、AI 适配 & 前端交互闭环）
- **前置契约**：
  - `@empire/contracts` 与 `packages/sim/src/types.ts` 已落齐 `AutopilotMode` (`full | economy | military`)、`sacred_site` 实体（已写入 `nature.ts`）、`activeGatherers/maxGatherers/influenceBonusPct/activeCivBuff`、`civ_bonus_triggered`、`sacred_site_captured`；
  - Codex 1 正在同步实现通用的 `civ-hooks.ts` 执行器、`influence.ts` 协同光环与一田一农强制校验，与你严格零文件重叠！
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/data/src/packs/base/civilizations.ts`, `packages/sim/src/mapgen/resources.ts`, `packages/sim/src/ai/economy-manager.ts`, `packages/client/src/app/{hud-controller,session-controller,command-panel,battlefield-orders,input-controller,game-state}.ts`, `packages/client/src/ui/{skirmish-lobby.ts,tech-tree-modal.ts,hud-topbar.css,campaign-dialogs.css}`
  - **严禁修改**：`packages/contracts/**`, `packages/data/src/packs/base/entities/**`, `packages/sim/src/{engine.ts,engine/**,systems/**,nav/**}`, `packages/assets-gen/**`, `packages/client/src/{render/**,audio/**}`

---

## 1. 五大高质感核心交付

### 交付 1：为全部 8 大文明配置真正改写玩法的声明式 `hooks`（`packages/data/src/packs/base/civilizations.ts`）
严格匹配 Codex 1 `civ-hooks.ts` 支持的通用参数协议（确保每个文明都有醒目独特的 `tagline` 与玩法机制）：
1. **圣盾王国 (`aegis_kingdom`)**：
   - `onMatchStart`: `{ influenceMultiplier: 1.6, chargeBonusPct: 20 }`（烽火防御网攻速加成强化 + 骑士冲锋额外破甲）
   - `onBuildingComplete`: `{ tagFilter: 'farm', flatWoodRefund: 15 }`（皇家农庄：建成农田返还 15 木！）
2. **苍穹汗国 (`steppe_khanate`)**：
   - `onMatchStart`: `{ bonusSheep: 2 }`（开局自带 2 只牧群绵羊）
   - `onKill`: `{ victimKind: 'building', food: 75, gold: 75 }`（游牧掠夺：摧毁敌方建筑立刻缴获 75 食 + 75 金！）
3. **玄曜皇朝 (`xuanyao_dynasty`)**：
   - `onAgeUp`: `{ feudal: 0.9, castle: 0.85, imperial: 0.8, ageUpGoldBonus: 120 }`（科技递增折扣 + 升时代朝廷赐金 120）
   - `onBuildingComplete`: `{ refundPercent: 10 }`（官仓督造：每建完建筑返还 10% 资源！）
4. **新月商邦 (`crescent_sultanate`)**：
   - `onMatchStart`: `{ marketFeePercent: 5, tradeBonusGoldPct: 30, tradeBonusFood: 20 }`（5% 极低市场费 + 商车单趟额外 +30% 金并捎带 +20 食物！）
5. **霜狼公国 (`frostwolf_jarldom`)**：
   - `onKill`: `{ victimKind: 'unit', gold: 15 }`（劫掠战利品：每击杀 1 名敌兵缴获 15 金！）
   - `periodicAura`: `{ intervalTicks: 40, targetKind: 'unit', tagFilter: 'infantry', healAmount: 2, outOfCombatOnly: true }`（步兵脱战自愈！）
6. **紫宸拜占庭 (`aurelian_empire`)**：
   - `periodicAura`: `{ intervalTicks: 40, targetKind: 'building', healAmount: 6 }`（帝都筑城术：己方受损建筑缓慢自动修复！）
   - `onMatchStart`: `{ influenceMultiplier: 1.4 }`（城防协同强化）
7. **曦阳神国 (`solaris_dominion`)**：
   - `onKill`: `{ everyNKills: 4, gold: 25, attackBuffPct: 20, buffTicks: 200, buffLabel: '烈阳赐福' }`（太阳战魂：每击杀 4 敌触发全军 10 秒 +20% 攻并获 25 金！）
8. **赤铁工坊邦 (`ironforge_guild`)**：
   - `onMatchStart`: `{ influenceMultiplier: 1.75 }`（工业齿轮：邻接协同加速最高 +35%！）
   - `onUnitSpawn`: `{ tagFilter: 'siege', woodRefund: 30 }`（标准化流水线：每次训练攻城器械返还 30 木！）

### 交付 2：随机地图中路对称生成 2 处神圣遗址 + AI 严格遵守一田一农
- `packages/sim/src/mapgen/resources.ts`：在公平随机地图中路对称安全空地上放置 **2 处 Gaia `sacred_site`**（绝不遮挡出生点/主矿，确保 `rms.test.ts` 与 `new-maps.test.ts` 100% 通过！）。
- `packages/sim/src/ai/economy-manager.ts`：AI 分配农民到农田时，检查每块农田最多仅派 1 名农民，避免 AI 自己扎堆踩空。

### 交付 3：大厅、科技树与局内清晰呈现「8 文明独门规则」
- `skirmish-lobby.ts` 与 `tech-tree-modal.ts`：在文明档案卡与科技树顶部把该文明的**独门规则机制（从 `civ.hooks` + `civ.modifiers` 自动翻译生成简洁中文要点，零硬编码！）**用清晰徽章条展现出来，让玩家选文明时一眼感受到天壤之别！
- `session-controller.ts`：监听 `civ_bonus_triggered` 与 `sacred_site_captured`，推入右上角战况播报流（点击可跳镜头）并触发轻快音效！
- `hud-controller.ts`：当 `p0.activeCivBuff` 生效时（如「烈阳赐福 8s」），在顶部资源栏下方优雅亮起限时鎏金状态胶囊；选中农田时显示 `耕作中 (1/1)` 或 `空闲农田 (0/1)`；选中受协同加成的农田/军营/市场时显示 `协同加成 +15% / +20%`！

### 交付 4：磨坊自动吸附农田圈（Auto-Farm Ring，超爽现代减负！）
- 在 `input-controller.ts` 与 `battlefield-orders.ts` 中，当玩家正在摆放 `farm`（3×3）且鼠标指针距离任意己方完整 `mill` 或 `town_center` `≤ 4.5` 格时，自动在围绕该磨坊/TC 的紧贴环绕候选中**吸附到最近的一个合法空闲 3×3 格**（按住 `Shift` 或移远则自由摆放），让整齐对称的磨坊农田圈一秒成型！

### 交付 5：分权 AI 副官（升级现有 `F6` AI 托管条）
- 在 `hud-controller.ts` 的 `AI 托管中` 状态条上，在原有的难度下拉旁新增一个极简模式切换下拉/分段按钮：
  - **`全权托管`** (`full`) / **`只托内政（手打团战）`** (`economy`) / **`只托军团（安心种田）`** (`military`)，切换立即发送 `set_player_autopilot`！
- 严格保持 `1024×768` 与 `1280×800` `0px` 溢出！

## 2. Non-Goals（严格禁止过度工程）

- **不改** `packages/sim/src/systems/**`、`packages/client/src/render/**` 或 `packages/client/src/audio/**`。
- 保持 `skirmish-lobby`、`tech-tree` 与 `hud-topbar` 零溢出、多主题样式完美统一。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm vitest run packages/sim/tests/rms.test.ts packages/sim/tests/new-maps.test.ts packages/data/tests/registry.test.ts
pnpm data:lint
pnpm verify:fast
pnpm qa:visual --extra-scenarios eco_stress,siege_battle
```
