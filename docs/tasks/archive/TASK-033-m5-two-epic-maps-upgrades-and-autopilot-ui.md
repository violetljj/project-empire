# TASK-033: 两张精心设计的史诗地图 · 跨时代兵种升级线 · 主控 AI 托管前端闭环（M5）

- **负责线程**：Codex 3（地图生成、内容数据 & 前端交互集成）
- **前置契约**：
  - `@empire/contracts` 已新增 `biome: 'alpine'`、`TechDef.displayNameOverrides`、`set_player_autopilot`、`attack_ground`、`unit_converted` 与快照字段 `autopilotEnabled/Difficulty/Status`、`veteranRank`；
  - `packages/data/src/registry.ts` 已自动应用 `displayNameOverrides`；
  - Codex 1 正在同步在模拟核落地 `set_player_autopilot`、`attack_ground`、陡崖禁建与招降逻辑，与你严格零文件重叠！
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/data/src/packs/base/{maps,techs}.ts`, `packages/sim/src/mapgen/{landscape,resources,starts}.ts`, `packages/client/src/app/{hud-controller,session-controller,command-panel,battlefield-orders,game-state,keyboard-input}.ts`, `packages/client/src/ui/{hud-topbar.css,skirmish-lobby.ts}`
  - 允许新增：`packages/sim/tests/new-maps.test.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/data/src/registry.ts`, `packages/sim/src/{engine,nav/**,systems/**}`, `packages/assets-gen/**`, `packages/client/src/{render/**,audio/**}`

---

## 1. 三大核心交付

### 交付 1：精心设计 2 张史诗主题新地图（`maps.ts` + `mapgen/{landscape,resources,starts}.ts`）
1. **《霜脊高地 (`frostspine_highlands`)》**（`biome: 'alpine'`, `elevationBands: 5`, `centerResourceCluster: true`）：
   - **视觉与战略**：四周低谷为温暖绿草/橡树出生地（`elevation = 1`），向中心阶梯抬升至 **4 级巍峨雪脊高台**（高处铺满 `snow`、陡坡过渡 `rock` 与冷峻 `pine_tree` 松林）；
   - 高台中央蕴藏丰厚金矿脉、石矿脉、圣物，并开设 **2–4 条对称宽阔登山隘口（保障连通性 100% 通过）**，让高地 `+25%` 增伤、守关与两翼迂回成为核心乐趣！
2. **《丝路绿洲 (`silk_road_oasis`)》**（`biome: 'desert'`, `waterCoveragePercent: 10`, `centerResourceCluster: true`）：
   - **视觉与战略**：辽阔金黄沙海（`sand` + 古商道 `dirt` + 零散 `palm_tree` 棕榈），地图正中央嵌入一片**清澈浅水碧湖 + 环湖青草花甸绿洲 + 渡口通道**；
   - 中央绿洲环绕着丰茂棕榈林、浆果、野鹿与黄金，地图外侧对称放置 **2 座中立古商驿 (`neutral_market`)**，把“争夺中心水源绿洲”与“外围黄金商道跑商”完美结合！
- 编写 `packages/sim/tests/new-maps.test.ts`（3 个秒级单测 `< 1s`）：验证两张新图在 2 人和 4 人模式下均 100% 确定性、100% 全员连通、且具备预期的雪地/沙漠/绿洲生态比例！

### 交付 2：9 项跨时代兵种升级演进线科技（`packages/data/src/packs/base/techs.ts`）
零硬编码、纯声明式接入现有科技树与军事建筑研发栏（使用 `modifiers` + `displayNameOverrides`）：
- **兵营 (`barracks`)**：
  1. `man_at_arms`（封建：武装剑士，`militia` HP +15, 攻 +2，改名 `武装剑士`）
  2. `long_swordsman`（城堡，前置 `man_at_arms`：`militia` HP +20, 攻 +3, 近防 +1，改名 `长剑士`）
  3. `champion`（帝王，前置 `long_swordsman`：`militia` HP +25, 攻 +4, 近远防 +1，改名 `冠军剑士`）
  4. `pikeman`（城堡：`spearman` HP +15, 对骑攻 +4，改名 `重装长枪兵`）
  5. `halberdier`（帝王，前置 `pikeman`：`spearman` HP +15, 对骑攻 +5, 攻 +2，改名 `帝国戟兵`）
- **靶场 (`archery_range`)**：
  6. `crossbowman`（城堡：`archer` HP +10, 穿刺攻 +2, 射程 +500，改名 `弩手`）
  7. `arbalester`（帝王，前置 `crossbowman`：`archer` HP +10, 穿刺攻 +2，改名 `劲弩手`）
- **马厩 (`stable`)**：
  8. `light_cavalry`（城堡：`scout_cavalry` HP +20, 攻 +2，改名 `轻骑兵`）
  9. `cavalier`（帝王：`knight` HP +25, 攻 +3, 近远防 +1，改名 `帝国圣骑`）
- 确保研发按钮在对应兵营/靶场/马厩选中时自然呈现，并在科技树弹窗中正确展示前置链，同时保持 `pnpm data:lint --strict` 0 警告！

### 交付 3：主控 AI 随时托管前端闭环 + 陡崖提示 + 招降播报
1. **顶部栏 `AI 托管 (F6)` 控件（`hud-controller.ts` + `session-controller.ts` + `hud-topbar.css` + `keyboard-input.ts`）**：
   - 在右上角功能胶囊区加入紧凑优雅的 **`AI 托管`** 按钮（快捷键 **`F6`**）；
   - 开启后按钮呈醒目鎏金高亮，并在顶部中下方浮现一条半透明状态胶囊：**`AI 托管中（宗师）· 正在：统筹采掘` + 难度快切下拉（`休闲/标准/困难/宗师`）+ `[一键接管 F6]` 按钮**；
   - 点击或按 `F6` 立刻发送 `set_player_autopilot` 指令，**随时无缝接管，随时无缝取消**！
   - 严保 `1024×768` 与 `1280×800` 顶部栏 `0px` 溢出！
2. **建筑不平地形前端预览同步（`game-state.ts` + `battlefield-orders.ts`）**：
   - `canPlaceBuildingPreview(tileX, tileY, w, h)` 同步加入 `maxElev - minElev > 1` 陡崖禁建校验（返回 `false` 使预览框变红，点击时 Toast 清晰提示 `'该处坡度过陡，无法建造'`）。
3. **招降与攻城轰地联动（`session-controller.ts` + `command-panel.ts`）**：
   - 监听 `unit_converted` 事件：推入战况播报流（如 `僧侣成功招降敌方骑士！`）+ 触发音频 `sound.playDiplomacyHorn('ally')`；
   - 投石车/巨投指令栏增加 **`轰击地面 (T)`** 按钮（左键指定地面发送 `attack_ground`）；
   - 选中老兵单位时在单位详情徽章上展示 `★ 老兵` / `★★ 百战统领`。

## 2. Non-Goals（严格禁止过度工程）

- **不改** `packages/sim/src/systems/**`、`packages/client/src/render/**` 或 `packages/client/src/audio/**`。
- **不破坏** `1024×768` 与 `1280×800` 的 `0px overflow` 断言。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm vitest run packages/sim/tests/new-maps.test.ts packages/sim/tests/rms.test.ts
pnpm data:lint --strict
pnpm verify:fast
pnpm qa:visual --extra-scenarios eco_stress,siege_battle
```
