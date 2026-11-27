# TASK-104 — `sim:arena` 正式胜局/超时分离战报 · `assets:inspect` 实机镜头红蓝对照

> **负责线**：Codex 2（完成 TASK-099 后无缝接棒）  
> **文件写入边界（严格零重叠）**：
> - `tools/sim-arena/src/{report.ts,compare.ts,cli.ts}`
> - `tools/sim-arena/tests/**`（如有/新建单测）
> - `packages/assets-gen/blender/inspect_asset.py`
> - 严禁修改 `packages/sim/**`、`packages/client/**` 或 `tools/qa-visual/**`。

---

## 1. 背景与评审洞察

1. **`sim:arena` 混淆「正式胜局」与「到时积分领先」**：当前 `report.ts:37` 和 `compare.ts:83` 把 `decisive.wins`（征服/奇观/圣物/圣地正式终结比赛）和 `timed.wins`（打满时间未分胜负仅靠积分领先）混算成单一 `winPct`，极易掩盖“只会囤资源但不会赢”的 AI 退化；
2. **`assets:inspect` 缺少「实机正常游戏镜头比例」蓝红对照**：放大看模型细节很漂亮，但缩小到真实 RTS 镜头距离放到草地/石墙旁时，红蓝阵营辨识度是否够清晰，靠放大三视图和面数校验根本看不出来！

---

## 2. 详细改造要求

### A. `sim:arena` 首页战报与 `--compare` 清晰拆账（`report.ts`, `compare.ts`, `cli.ts`）
1. **在 `report.ts` 与终端首页汇总表中显式拆分**：
   - `decisiveWinPct`（**正式胜率 %**：征服/奇观/圣物/圣地真正终结对局）
   - `timedLeadPct`（**超时积分领先 %**：到时未决）
   - 保留原有 `winPct`（总计）以向下兼容旧字段，同时在 `standingsTable` 首页表格中把 **`decisive`（正式胜-负-平）**、**`timed`（超时领先-落后-平）**、**`decisive %`**、**`feudal` / `castle` 升代均值时间与达成率** 清清楚楚摆在首屏！
   - 终端全局汇总直接打印：**正式胜局（按胜利方式分组如 conquest / sacred_sites / wonder / relics）**、**到时未结束局及积分领先方**、**双方平均升代时间**。
2. **在 `compare.ts`（`--compare` A/B 对比）中同步拆分**：
   - 首屏同时给出 `A decisive win % (before→now, Δ pp)` 与 `A timed lead % (before→now, Δ pp)`，并在文明对照表中区分 `Decisive Δ pp` 与 `Timed Δ pp`，避免任何“只囤分不终结”的假提升蒙混过关！
   - 保持对旧版基准 JSON 的兼容（旧 JSON 已有 `decisive` 和 `timed` 对象，可直接算出 `decisiveWinPct`！）。

### B. `assets:inspect` 实机镜头尺度红蓝对照栏（`packages/assets-gen/blender/inspect_asset.py`）
1. 在现有审片卡（三视图 + 轮廓 + 蓝红特写）上，**补充两幅「正常 RTS 游戏镜头缩小比例」的情景对照图（蓝方 vs 红方）**：
   - 把被审模型放到模拟游戏草地（及建筑旁简洁石墙参照物）上，以接近真实游戏正交等距俯角（约 `37°` 俯仰、`45°` 方位，视野拉远至实战缩放比例）并排渲染 **蓝方 vs 红方**；
   - 让美工与评审在 **3 秒内一眼判断“拉远后红蓝归属清不清楚、要不要加强旗帜/披风/屋檐阵营色”**！
   - 保证原有 `pnpm assets:inspect --id <id>` 命令接口完全不变、依然极速（单模型 ~3–5 秒）。

---

## 3. 验收标准

1. `pnpm --filter @empire/sim-arena exec tsc --noEmit`（或根目录 `pnpm typecheck`）0 报错；
2. `pnpm sim:arena --matches 2 --ticks 600` 正常输出新首屏分列战报且 100% 确定性通过；
3. `pnpm assets:inspect --id town_center_east_asia_castle` 成功输出包含「实机镜头蓝红对照」的新版审片卡（无 Blender 报错）。
