# TASK-131: M13.5 实时全文明强度榜 + HUD 真实攻防/战术芯片 + 全局生产侧栏 + 拒马拖拽 + 快捷键/F1速查 + 自动存档与托管观战

- **优先级**: P0（用户明确要求的实时综合强度统计栏 + 全部 RTS 操控与信息细节收口）
- **指派**: Codex 4 (`packages/client/src/{ui,app,worker,storage}/**` + `packages/client/tests/**`)

> 前置说明：Antigravity 已在 `@empire/contracts/src/snapshot.ts` 定义好 `PlayerHudState.powerRating`（`{ total, economy, military, technology, expansion }`）与 `EntityRenderState.stakeSlowed` / `frozenLocked` / `rallyTargetEntityId`。本工单严禁触碰 `packages/client/src/render/**` 与 `packages/client/src/audio/**`（Codex 2）。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/client/src/ui/**`（建议新增独立模块化文件：`power-scoreboard.ts`、`power-scoreboard.css`、`production-strip.ts`、`hotkey-help-modal.ts`；单文件控制 `≤ 450` 行）
- `packages/client/src/app/**`
- `packages/client/src/worker/**`
- `packages/client/src/storage/**`
- `packages/client/src/styles.css`
- `packages/client/tests/**`

> **严禁触碰**：`packages/client/src/{render,assets,audio}/**`（Codex 2）、`packages/sim/**`（Codex 1）、`packages/data/**`、`packages/contracts/**`。

---

## 必做清单

### 1. 实时全文明综合强度统计栏（`ui/power-scoreboard.ts` + `power-scoreboard.css`）★ 用户重点需求
- **定位与排版**：固定在右下角小地图正上方（紧凑精致的半透明帝国羊皮纸/玄金卡片，**绝对不能与小地图、顶部栏、ObserverBar 或底部命令栏重叠，在 `1280×800` 与 `1024×768` 下 0px 溢出**），支持点击标题折叠/展开与快捷键 **`F4`** 一键显隐（普通对局默认展开紧凑态，不遮挡视野；`1024×768` 窄屏默认紧凑单行态）。
- **实时展示内容**（每 300ms 节流刷 DOM，零布局抖动）：
  - 按 `powerRating.total`（若兼容旧快照无 `powerRating` 则优雅回退到 `score`）**从高到低实时排序**所有在场文明；
  - 每行显示：**阵营色点 + 文明简称 + 队标（多队时）+ 时代罗马数字（I–IV）+ 加权综合强度点数 + 相对榜首微型横向比例条**（已淘汰势力灰显沉底）；
  - **鼠标悬浮任意一行**显示清晰 tooltip 分项拆解：`经济 XXX · 军事 XXX · 科技 XXX · 疆域 XXX`（如 `经济 420 · 军事 680 · 科技 340 · 疆域 210`）；
  - **多队团战模式（存在 2+ 队且某队人数 >= 2）**：底部额外展示一行轻巧的 **阵营总强度对比条**（例如 `第1队 3,420 vs 第2队 3,180` + 双色比例条），让 2v2 / 3v3 / 4v4 局势强弱一目了然！

### 2. 选中面板真实攻击力拆解 + 实时战术 Buff 芯片（`app/hud-controller.ts`）
- **修复攻击力误导显示**：不再把 `damageByClass` 所有护甲类粗暴求和！
  - 基础物理攻取 `melee` / `pierce` / `fire` 主值；把特攻加成（如 `cavalry`、`building`、`siege`、`archer`、`ship`）用清晰短标签附在旁边或悬浮提示（如 `3 (+13 对骑)`、`2 (+125 拆城)`），同时补充 **射程芯片**（远程/塔楼显示格数）与 **已装炮塔 / 升级进度徽记**！
- **实时战术状态芯片（让 M10B 与四季机制 100% 可见！）**：
  - 选中单个己方/可见单位或建筑时，基于当前 `snapshot` + `currentMap` 实时计算并展示紧凑彩色芯片（悬停有详细中文数值解释）：
    - `⛰ 高地`（海拔 `>= 2`，远程 `+1` 射程 / 向下 `+25%` 伤）；
    - `🌿 密林隐蔽`（`entity.stealthed === true`，首击伏击 `+25%`）；
    - `🌊 涉水`（非冰封 `shallow_water`，`-20%` 速 / `-1` 甲）；
    - `🪵 拒马减速`（`entity.stakeSlowed === true`，`-35%` 速）；
    - `🧊 冰封困船`（`entity.frozenLocked === true`）；
    - `🛡 阵型`（`box` +1甲/-8%速、`staggered` -35%溅射、`flank` +8%速/+10%侧背）；
    - `🍂 秋收 +20%` / `❄ 严寒`（季节生效时对应农田/远征单位）。

### 3. 全局生产与研发队列侧栏（`ui/production-strip.ts`）
- 左侧中部贴边极简竖排小图标条（有活跃队列时才显现，无队列时自动隐藏 0 占屏！）：
  - 汇总己方所有建筑正在进行的 **训练 / 科技研发 / 时代晋升 / 炮塔安装**，展示图标、进度环（SVG/conic-gradient）与堆叠数量（如同种兵 `×4` 合并或按建筑列）；
  - **左键点击**直接镜头居中并选中对应生产建筑；**250ms 节流刷新**，大后期零性能损耗。

### 4. 野战拒马桩支持拖拽拉线 & 步兵建造（`app/battlefield-orders.ts` + `app/input-controller.ts`）
- 将 `field_stakes` 纳入与城墙相同的拖拽拉线放置路径，并将 `placeWallLine` 的建造者筛选由硬编码 `tags.includes('villager')` 改为使用 `canBuildWith(e, def, civ)`——让玩家选中一队步兵或村民一拖就能铺出一整排反骑拒马阵！

### 5. RTS 快捷键补齐 + `F1` 快捷键速查弹窗（`app/keyboard-input.ts` + `ui/hotkey-help-modal.ts`）
- 新增高频快捷键（仅在非输入框、无弹窗时触发）：
  - `,`（`Comma`）：循环选中并聚焦**闲置军事单位**（与 `.` 闲置村民对称）；
  - `Shift + Digit1..9`：将当前选中单位**追加**进对应编队（去重）；
  - `KeyP` / `Pause`：快捷暂停 / 恢复游戏速度；
  - `Ctrl + KeyS`：一键快捷保存进度（`preventDefault()` 拦截浏览器保存网页，调用存档并 Toast 提示）；
  - `F4`：显隐实时全文明强度统计栏；
  - `F1`（并在顶部栏工具区加极简 `?` 图标按钮）：呼出精美的 **快捷键与进阶战术速查卡**（含微操、编队、队列、`Shift×5`、拉墙/拒马、`Tab` 遇袭、`F4` 强度榜、`F6` 副官分工、`F10` 存档与滚轮 360° 视角）。

### 6. 滚动自动存档 + AI 托管观战视角 + 关键事件横幅
- **5 分钟滚动自动存档**：正常对局每满 `6000` tick（5 分钟）静默向 IndexedDB 覆盖保存一份固定 key 的 `自动存档`（置顶显示于「存档与录像」弹窗，不阻塞渲染线程）；
- **AI 全权托管一键切上帝观战**：在 `sim.worker.ts` 的 `canObserve()` 中放行 `sim.players.get(0)?.autopilotEnabled === true`（允许托管观摩时切上帝全图视角或盟友视角；玩家按 `F6` 切回手动接管时自动还原回 `viewerId = 0` 正常战争迷雾！）；
- **M13 事件横幅与提示**：在 `session-controller.ts` 中对 `treaty_ended`（停战结束！全军开战）、`season_changed`（含 `waterFrozen` 霜冬河面结冰提醒）、`turret_upgraded`（炮塔完工）以及 `command_rejected` 的 `treaty_zone`（停战期间禁止在敌方 16 格内建造）提供清晰的 Toast / 横幅反馈。

---

## 验收命令
1. 在 `packages/client/tests/` 新增单测 `power-scoreboard.test.ts`（验证按 `powerRating.total` 实时排序、团战各队总分汇总与回退兼容）。
2. 全量验证命令：
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm vitest run packages/client/tests/
pnpm qa:visual
pnpm squad:status --fast
```
- 要求：`0` TS 报错、`0` 控制台报错、`1280×800` 与 `1024×768` 下实时强度榜与所有 HUD **0px 溢出、0 重叠**、`大文件告警: 0`！
