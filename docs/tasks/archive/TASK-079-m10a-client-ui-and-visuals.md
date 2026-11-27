# TASK-079 — M10A 客户端 UI 与战场视觉呈现：经济政策、繁荣度、地标选址升代、帝国信条、互斥科技、商道驿站与三星王牌光环

- **负责人**：Codex 4
- **所属阶段**：M10A（前端 HUD / 弹窗 / 交互 / Three.js 场景视觉）
- **前置契约（已全部落地 `@empire/contracts` 与 `@empire/data`）**：
  - `PlayerHudState` 新增：`economicPolicyId`、`policyCooldownTicks`、`doctrineId`、`prosperityScore`、`prosperityTier`
  - `EntityRenderState` 新增：`waystationOwnerId`、`waystationCaptureProgress`、`tradeCargoResource`、`landmarkAgeTarget`、`landmarkBranchId`、`veteranRank`（最高 `3`）
  - `SimCommand` 新增：`set_economic_policy`、`adopt_doctrine`、`set_trade_cargo`、`advance_age` 可选 `landmarkTile` & `builderIds`
  - `registry.{economicPolicies, doctrines, prosperityTiers}` 与 `TechDef.exclusiveGroup`、`AgeBranchDef.landmarkBuildingId`

---

## 0. 严禁越界声明（零冲突多线协作）

- **仅允许修改 `packages/client/**`**。
- **绝对禁止修改 `packages/sim/**`、`packages/contracts/**`、`packages/data/**`、`packages/assets-gen/**`**（Codex 1/2/3/5 正在并行执行）。
- **反上帝文件红线**：
  - 严禁继续往 `hud-controller.ts`、`command-panel.ts`、`world-renderer.ts` 塞大段 UI/特效代码！
  - 新增独立模块：**`packages/client/src/ui/imperial-policy-panel.ts`（≤ 320 行，负责顶栏繁荣度徽章、经济政策切换弹层、帝国信条选卡弹窗）**，旧文件只做薄壳接入与事件派发。
- **零溢出硬性约束**：`1280×800` 与 `1024×768` 双分辨率下，顶栏与底栏所有元素严禁横向溢出（`0px overflow`），保持中世纪羊皮纸/深铜金优雅视觉质感，不要把顶栏塞爆！
- **严禁执行 `git commit`**。

---

## 1. 核心交付内容（7 项高可读交互与视觉反馈）

### 1.1 顶栏精简「国策 & 繁荣度」状态胶囊（`hud-topbar`）
- 在顶栏右侧按钮群中增加一个**紧凑的复合按钮胶囊**（宽度自适应，≤ 140px，1024×768 下可缩略为图标+档位数字，绝不换行或溢出）：
  - 显示当前**经济政策简称**（重农 / 兴商 / 战备）+ **繁荣度星档**（如 `✦2`）+ 若城堡时代尚未选定帝国信条且威望 ≥ 60 时显示金色呼吸脉冲红点！
  - 点击展开/打开 **`imperial-policy-panel.ts` 国政面板**：
    1. **三态经济政策卡片**（`registry.economicPolicies` 驱动，零硬编码）：高亮当前政策，展示优缺点说明，点击发送 `set_economic_policy`；冷却中显示剩余秒数倒计时；
    2. **城镇繁荣度进度条**：展示 `prosperityScore`、当前档位名（兴旺集镇 / 繁华都邑 / 帝国明珠）及已享红利（周期税赋 / 练农加速 / TC 火力），提示玩家在城镇中心 9 格内布局民居、磨坊、粮仓、市场、行会、大学、文明地标建筑可提升繁荣度；
    3. **帝国信条 3 选 1 宪章区**（`registry.doctrines` 驱动）：城堡时代解锁，耗费 60 威望永久采纳（重装骑兵宪章 / 要塞工兵条令 / 商业同盟宪章），点击发送 `adopt_doctrine`，已采纳后展示金色徽记锁定状态。

### 1.2 物理地标选址升代流程（`age-branch-modal.ts` + `battlefield-orders.ts`）
- 在 `age-branch-modal.ts` 时代分支选择卡片上：
  - 展示该分支对应的地标建筑名与光环说明（读取 `branch.landmarkBuildingId` 对应的 `EntityDef`）；
  - 每张分支卡提供清晰主行动按钮：**「选址兴建地标升代」**（进入地标建筑蓝图放置模式！复用已有 `buildGhost` 选址预览与合法格绿/红高亮，左键落地时把当前选中的村民或附近空闲村民自动作为 `builderIds` 连同 `landmarkTile` 一起发送 `advance_age` 指令！），同时保留一个次要小按钮**「快速在城镇中心升代」**（发送无 `landmarkTile` 的旧路径指令，兼顾速节奏与向后兼容）。

### 1.3 科技树互斥专精视觉标识（`tech-tree-modal.ts` + `command-panel.ts`）
- 在科技树弹窗与建筑生产面板中，读取 `tech.exclusiveGroup`：
  - 带有 `exclusiveGroup` 的科技卡片渲染金色「二选一专精」角标；
  - 若同 `exclusiveGroup` 的另一项科技已被研发或正在队列中，将对立项自动置灰并标记「已互斥锁定」，禁用点击并给出悬浮说明。

### 1.4 贸易马车选货按钮（`command-panel.ts`）
- 选中 `trade_cart`（含 `trade` 标签单位）时，在指令面板展示紧凑的 **4 选 1 运载货物按钮组**：`黄金(100%)` / `木材(100%)` / `食物(100%)` / `石料(75%)`，高亮当前 `entity.tradeCargoResource ?? 'gold'`，点击发送 `set_trade_cargo` 指令！
- 同时在选中单位信息卡展示商车当前货种与满载状态提示。

### 1.5 战略节点与商道驿站战场视觉（`world-renderer.ts` / `entity-presentation.ts`）
- **`trade_waystation` 古商道驿站**：
  - 在世界空间中为驿站绘制醒目的**占领进度圆环与归属旗帜阵营色光晕**（类似 `sacred_site` 的优雅地面阵营圈，当 `waystationCaptureProgress` 在 1–99 时显示争夺进度扇形/弧线，满 100 时切换归属方阵营色！）；
  - 选中信息卡明确显示「古商道驿站 · 归属方 / 占领进度 / 商路 +25% 收益与每 3 秒过路税」。
- **`rich_gold_mine` / `rich_stone_mine` 富矿**：
  - 选中信息卡显示「⚡ 180% 极速采集 · 富矿脉」高亮标签（并可在世界空间叠加极克制的微弱金/白光泽点缀，不损帧率）。

### 1.6 三星王牌老兵金色徽章与指挥官光环（`world-renderer.ts` / 血条/头顶徽记）
- 当单位 `veteranRank === 3` 时：
  - 渲染醒目的 **三星皇家近卫金冠/三金星徽记** 与脚下克制的淡金色 **4 格指挥官光环微环**（或选中时放大显示 4 格光环虚线圈），让战场上打出 10 杀的传奇老兵一眼可见！

### 1.7 防御性优雅降级（Asset Decoupling）
- 此时 Codex 1/2 正在并行渲染 6 座升代地标与 `rich_gold_mine` / `rich_stone_mine` / `trade_waystation` 的 3D `.glb`，因此代码必须确保：即使 `manifest.json` 尚未同步这些模型，客户端依然通过 `AssetManager` 的优雅降级顺畅渲染，零报错、零未捕获异常！

---

## 2. 验证与交付标准（必须全部通过）

1. 运行类型检查与生产构建：
   ```bash
   pnpm --filter @empire/client exec tsc --noEmit
   pnpm --filter @empire/client build
   ```
2. 运行快速自动化浏览器巡检（验证 `1280×800` 与 `1024×768` 零报错、零横向溢出、FPS 保持高水准）：
   ```bash
   pnpm qa:visual --only main
   ```
3. 回复时简要汇总改动文件、新增行数与 `qa:visual` 实测结果，严禁 `git commit`。
