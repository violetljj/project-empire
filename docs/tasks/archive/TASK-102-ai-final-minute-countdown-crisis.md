# TASK-102 — AI 决胜时刻：「最后一分钟孤注一掷反扑」与死守机制

> **负责线**：Codex 5（完成 TASK-097 后无缝接棒）  
> **文件写入边界（严格零重叠）**：
> - `packages/sim/src/ai/**`
> - `packages/sim/tests/ai-countdown-crisis.test.ts`（新建专项单测）
> - 严禁修改 `packages/contracts/**`、`packages/sim/src/engine/**`、`packages/sim/src/nav/**`、`packages/sim/src/mapgen/**` 或 `packages/client/**`。

---

## 1. 背景与契约就绪

独立评审精准抓住了 AI 现阶段最缺戏剧张力的一块短板：
- 以往 `PlayerView` 没有暴露全球公开的胜利倒计时（`victoryCountdown`），导致 AI 明明会抢圣地，却在敌人圣地/奇观倒计时还剩 30 秒赢下比赛时依然慢悠悠种田！
- Antigravity 已在契约层完成先行接入（100% 遵守迷雾诚实，全图玩家均可看到的公开信息）：
  - `PlayerView.victoryCountdown?: VictoryCountdown`（`kind: 'wonder' | 'relics' | 'sacred_sites'`, `ownerPlayerId`, `ownerTeam`, `remainingTicks`, `totalTicks`）
  - `PlayerView.playerTeam?: number`
  - `VisibleEntityView.sacredOwnerId?: PlayerId` & `sacredCaptureProgress?: number`（神圣遗址状态）

---

## 2. 核心设计要求（塑造“刚才那局差一点就没守住”的史诗瞬间！）

1. **敌方胜利倒计时 → 孤注一掷反扑（Desperate Counter-Attack）**：
   - 当 `view.victoryCountdown` 存在且 `ownerTeam !== view.playerTeam`（敌方正在读秒冲刺胜利）：
     - **预警期（剩余 ≤ 180 秒 / 3600 ticks）**：立刻提高军力与攻城优先级，暂缓非紧急经济大基建（如额外 TC/奇观），优先锁定目标：
       - `sacred_sites`：优先集结主力 + 僧侣（若有）直扑距离最近或守备相对薄弱的敌方占领圣地（`visibleObjectives` 中 `sacredOwnerId === countdown.ownerPlayerId` 或已知圣地）并夺回/打断占领；
       - `wonder`：集结主力 + 攻城器（冲车/投石机/加农炮）直扑已知敌方奇观或敌方主城区域强拆；
       - `relics`：集结主力 + 攻城器直扑敌方修道院/主城；
     - **决胜危机期（剩余 ≤ 75 秒 / 1500 ticks）**：解除常规 `attackSize` 慢吞吞集结门槛，立即将全部可用战斗部队（连同预备队）投入总攻，若威望充足立刻颁布战斗类帝国敕令（如征召/强攻/加速），开启主动战技全力冲锋抢断倒计时！
2. **己方/盟友胜利倒计时 → 死守决胜阵线（Hold The Line）**：
   - 当 `view.victoryCountdown` 属于己方阵营（`ownerTeam === view.playerTeam`）且剩余 ≤ 150 秒时：
     - 停止无谓分散送兵与远距离孤军袭扰；
     - 将主力部队回防部署在己方奇观 / 关键神圣遗址 / 主城防线周围，并优先修补受损城防与塔堡，利用兵种协同与战技死守到最后一秒！
3. **100% 确定性与零作弊**：
   - 仅读取 `PlayerView` 中合法公开字段，绝不穿透未探索迷雾读取敌方隐藏实体。

---

## 3. 验收标准

1. 新建 `packages/sim/tests/ai-countdown-crisis.test.ts`，验证：
   - 敌方触发 `sacred_sites` 倒计时剩余 45 秒时，AI 立刻取消消极发育/回撤，集中全部可用战斗部队向敌占圣地发起总攻反扑；
   - 敌方触发 `wonder` 倒计时时，AI 优先集火/推进奇观并调动攻城力量；
   - 己方触发倒计时时，AI 将主力回防并守卫关键目标；
   - 全程 100% 确定性。
2. 必跑验证全绿：
   - `pnpm --filter @empire/sim exec tsc --noEmit`
   - `pnpm exec vitest run packages/sim/tests/ai-countdown-crisis.test.ts packages/sim/tests/ai.test.ts packages/sim/tests/ai-grandmaster-macro.test.ts`
   - `pnpm sim:arena --matches 2 --ticks 600`
