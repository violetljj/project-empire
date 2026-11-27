# TASK-081 — 升级 `pnpm balance:lab` 为全维定量数值审计实验室（`--mode audit`）

- **负责人**：Codex 2
- **所属阶段**：M10-Balance（数值工程与非对称平衡基础设施）
- **目标**：打造全自动、秒级运行的定量数值体检引擎，为接下来 `TASK-080`（修复护甲类泄露 + 紧凑经典节奏 + 鲜明非对称克制链数值标定）提供 100% 客观数据依据。

---

## 0. 严禁越界声明（零冲突多线协作）

- **仅允许修改 `tools/balance-lab/**`**。
- **绝对禁止修改 `packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`packages/client/**`、`packages/assets-gen/**`**（Codex 1/3/4/5 正在并行作业）。
- **单文件复杂度红线**：新增逻辑拆分为独立模块（如 `tools/balance-lab/src/audit.ts`，≤ 380 行），不要把 `matchups.ts` 或 `cli.ts` 撑爆。
- **严禁执行 `git commit`**。

---

## 1. 核心交付内容：`pnpm balance:lab --mode audit`

在 `tools/balance-lab/src/cli.ts` 新增 `--mode audit`（同时保留已有 `--mode matchups` 与 `--mode civ-economy` 100% 向后兼容），单次执行在 `< 6s` 内输出一份结构清晰、可直接用于平衡决策的 Markdown 定量报告，包含 **5 大核心面板**：

### 1.1 护甲类特攻泄露检测器（Armor-Class Leakage Audit）
- 遍历 `BASE_CONTENT_PACK` 全部单位与防御建筑的武器 `damageByClass`（跳过基础物理通道 `melee` / `pierce`），检查对每一个非同类目标调用 `computeArmorClassDamage` 是否发生了**意外特攻伤害泄露**（例如 `spearman` 的 `cavalry`/`camel` 伤害打在 `villager`、`frost_berserker`、`castle` 上；`skirmisher` 的 `archer` 伤害打在 `spearman`/`knight` 上；`scout_cavalry` 的 `monk` 伤害打在非僧侣单位上；`jaguar_warrior`/`cataphract`/`hand_cannoneer` 的 `infantry` 伤害打在非步兵上）。
- 以表格列出泄露条目数、代表案列与单发多算伤害值；修复后必须自动显示 `✅ 0 处特攻护甲泄露`。

### 1.2 全兵种基础面板、DPS / EHP / 性价比总览表
- 覆盖全部可训练陆战兵种（基础兵 + 拓展兵 + 8 文明特色兵 + 攻城器械），按时代（黑暗/封建/城堡/帝王）分组输出：
  - 总造价（及黄金占比%）、训练秒数、HP、近/远甲、移速（格/秒）、射程（格）、基础 DPS、对主克目标 DPS、**单位造价有效血量（HP/100res）**、**单位造价 DPS（DPS/100res）**。
- 自动标出异常告警（如：低时代兵种基础 DPS 接近或超过高时代同类金兵；同级兵种性价比偏离均值 > 45%）。

### 1.3 分时代等预算兵种对位克制矩阵（`--budget 1000`）
- 复用 `matchups.ts` 的无头平地对撞引擎，自动跑两张高价值矩阵：
  1. **封建主力矩阵**：`militia`、`spearman`、`archer`、`skirmisher`、`scout_cavalry`、`camel_rider`、`eagle_scout`、`nomad_horse_archer`；
  2. **城堡主力与特色兵矩阵**：`knight`、`heavy_crossbowman`、`templar_paladin`、`steppe_mangudai`、`repeater_crossbowman`、`imperial_camel`、`frost_berserker`、`cataphract`、`jaguar_warrior`、`hand_cannoneer_guard`。
- 自动检测并告警：
  - 任何反制标签（`anti_cavalry` / `anti_archer` / `anti_heavy`）等预算对位反输；
  - 任何兵种在同时代矩阵总胜率 `> 78%`（过强）或 `< 18%`（过弱/废兵）。

### 1.4 攻城器 vs 城防建筑破拆 TTK 矩阵
- 纯数学计算（瞬间完成，毫秒级）：计算 `battering_ram`、`mangonel`、`springald`、`trebuchet`、`bombard_cannon`、`petard` 与 `militia`/`knight` 拆除 `palisade_wall`、`stone_wall`、`watch_tower`、`keep_tower`、`town_center`、`castle` 所需的**击打次数、拆除秒数（TTK）与单位石料/木材换血比**，直观暴露石墙/箭塔/城堡性价比失衡点。

### 1.5 经济与节奏回本模型（Compact-Classic 20–30 分钟标尺）
- 基于 `villager` 采集率、背负上限、建筑 `buildTicks`、农田食/木比、各时代 `advanceCost` / `advanceTicks`、以及 8 文明开局资源/村民数，计算并输出：
  - 各类食物源理论采集率（食/秒）与农田每木产出粮比；
  - 单村民回本秒数（`50 Food / gather_rate`）；
  - 黑暗→封建、封建→城堡、城堡→帝王的理论最快升代窗口（对比目标标尺：封建 `4–5 min`、城堡 `10–12 min`、帝王 `18–22 min`）；
  - 8 文明被动经济加成的定量对比摘要。

---

## 2. 验证与交付标准

1. 确保 `tools/balance-lab` 类型检查通过且新增单测/命令实测绿灯：
   ```bash
   pnpm --filter @empire/balance-lab exec tsc --noEmit 2>$null ; pnpm exec tsc --noEmit -p tools/balance-lab/tsconfig.json 2>$null
   pnpm balance:lab --mode audit
   ```
   （若 `tools/balance-lab` 无独立 `tsconfig.json`，执行 `pnpm typecheck` 中相关检查或 `npx tsc --noEmit` 确认零类型报错，**不要碰 `packages/**`**。）
2. 回复时贴出 `pnpm balance:lab --mode audit` 实测发现的关键异常摘要与运行耗时，严禁 `git commit`。
