# 《代号：帝国 (Project Empire)》极速开发、测试与调试工具手册

> 本手册面向开发者与所有协作 AI（**Antigravity** + **Codex**），汇总仓库内置的全部可复用提效工具、URL 沙盒直达入口与标准调试工作流。

---

## 1. 游戏内神模式调试台（`F9`）与 5 大一键沙盒场景

在开发服 `http://127.0.0.1:5173/` 中，**平时界面 100% 保持纯净**；按键盘 **`F9`** 或在 URL 添加 **`?dev=1`** 即可展开右上角「神模式极速调试台」：

### 一键直达 URL（推荐贴在浏览器书签或传入 `qa:visual`）
| 场景 | 直达 URL | 核心用途 |
| :--- | :--- | :--- |
| **八文明大阅兵** | `http://127.0.0.1:5173/?scenario=civ_parade&dev=1` | 同屏检阅全部 8 个文明的阵营色、城镇中心、民居、城堡、大学、奇观、攻城器与 8 种专属精锐 |
| **高低坡与浅滩行军** | `http://127.0.0.1:5173/?scenario=slope_march&dev=1` | 4 级高程阶梯坡 + 河道双木桥浅滩，6 种兵来回巡逻，专验贴地、斜坡选区圈、坡度俯仰、平滑转向与射线点击精度 |
| **城堡攻防战** | `http://127.0.0.1:5173/?scenario=siege_battle&dev=1` | 冲车、投石车、骑士、弓手、僧侣进攻山堡与双塔，专验溅射伤害、最小射程、抛射物、治疗、圣物抢夺与团战 FPS |
| **采集微操压测** | `http://127.0.0.1:5173/?scenario=eco_stress&dev=1` | 8 名村民开局同时伐木/采矿/浆果/建房/种田，专验采集循环与飘字反馈 |
| **上帝视角 AI 观战** | `http://127.0.0.1:5173/?scenario=ai_watch&dev=1` | 全图亮视野高倍速观看 `grandmaster` vs `hard` AI 完整运营与团战 |

### `F9` 调试台能力清单
- **资源与时代**：一键 `+1000` / `+5000` 全资源，秒切黑暗/封建/城堡/帝王时代（实时触发建筑外观演进）。
- **规则开关**：`秒建秒训 (Aegis)`、迷雾切换（`正常迷雾` / `已探索` / `全图视野`）、清除当前选中目标。
- **时间与录像**：`暂停 / 1× / 4× / 8× / 16×` 倍速、`+1 Tick` / `+20 Tick` 逐帧单步、**一键导出确定性录像 JSON**（可直接丢给 `pnpm replay:doctor`）。
- **点地刷兵/建筑笔刷**：任选注册表内任意单位/建筑/圣物 + 选我方/敌方/自然，左键战场瞬间刷出，右键或 `Esc` 退出。
- **3D 调试叠加层**：按需勾选 `寻路折线 (Waypoints)`、`射程与最小射程圈`、`阻挡/浅滩/高程格 (E0~E5)`、`鼠标三维射线坐标 (wx, wy, wz)`。

---

## 2. 命令行极速工具大全

### A. 日常快测与视觉巡检
```powershell
# 1. 日常快测：全仓类型检查、核心回归，以及完整 M8B 文明与 M9 AI 测试
pnpm verify:fast

# 2. 多线工程体检（0.2 秒：分区文件改动、冲突检测、资产计数、最近视觉巡检得分）
pnpm squad:status
pnpm squad:status --fast

# 3. 自动化无头 Chrome 多分辨率视觉巡检（1280x800 + 1024x768 + 0 报错/0 溢出断言 + 拼图）
pnpm qa:visual
pnpm qa:visual --extra-scenarios civ_parade,slope_march
pnpm qa:visual --only main,siege_battle           # 仅检查 1280×800 主界面和攻城战
pnpm qa:visual --only main,villager --no-overview # 保留逐场 PNG 与报告，跳过拼图
```

`--only` 可选 `main`、`villager`、`narrow`（1024×768）、`lobby`、`techtree` 和上表五个沙盒 ID。每次运行的截图清单、FPS、溢出和错误数见 `tools/qa-visual/out/report.json`。其中 `drawCallsPerFrame` 与 `peakDrawCalls` 是游戏画布在采样窗口内每个完整显示帧的 WebGL 绘制调用均值和峰值，缺少样本时为 `null`。默认另生成 `overview.png`。

### B. 数据体检、数值平衡与内容脚手架
```powershell
# 1. <1 秒静态扫描内容包：引用完整性、科技 DAG 环检测、文明禁用死链、manifest 模型/图标缺口
pnpm data:lint
pnpm data:lint --strict

# 2. 查特攻泄露、兵种性价比、封建／城堡对位、破拆时间与经济回本
pnpm balance:lab --mode audit --budget 1000
pnpm balance:lab --mode matchups --budget 1000
pnpm balance:lab --mode matchups --budget 600 --units militia,spearman,archer,skirmisher,knight,imperial_camel

# 八文明同图发育，比较闲置率、繁荣档位、政策与实际升代时间
pnpm balance:lab --mode civ-economy --ticks 1800
pnpm balance:lab --mode civ-economy --ticks 7200 --workers 8 --difficulty grandmaster --json "$env:TEMP/empire-economy.json"
pnpm balance:lab --mode all

# 3. Zod 校验通过的新单位/建筑/科技/地标声明脚手架
pnpm pack:scaffold --kind unit --id royal_halberdier --name 皇家戟兵 --age castle
pnpm pack:scaffold --kind building --id frontier_outpost --name 边疆哨所 --age feudal
pnpm pack:scaffold --kind tech --id steel_stirrups --name 精钢马镫 --age castle
```

经济实验默认使用 `standard`，可选 `casual`、`standard`、`hard`、`grandmaster`。闲置率按全程闲置农工 tick 除以存活农工 tick 计算。升代列记录实际到达的游戏秒数，尚未到达时 JSON 为 `null`。用 `--workers 1` 串行复查，Markdown 和 JSON 均按文明 ID 排序，运行耗时输出到 stderr。

### C. 确定性录像诊断与多文明 AI 竞技场
```powershell
# 1. 从 F9 或竞技场录像查玩家命令频次、APM、最长空窗及政策／升代／信条指令
pnpm replay:doctor --file path/to/empire-replay.json --summary

# 重放校验；有参考录像时，定位首个分叉 tick 的玩家与实体字段
pnpm replay:doctor --self-test
pnpm replay:doctor --file path/to/empire-replay.json
pnpm replay:doctor --compare replayA.json replayB.json
# 一键把 bug 录像转成 Vitest 永久回归单测：
pnpm replay:doctor --file path/to/bug-replay.json --emit-test packages/sim/tests/bug-repro.test.ts

# 2. 无头确定性 AI 对战与 8 文明交叉基准
pnpm sim:arena --matches 2 --ticks 600
pnpm sim:arena --civA xuanyao_dynasty --civB solaris_dominion --matches 2 --ticks 3600
pnpm sim:arena --round-robin --ticks 2400

# 用同一赛程比较改动前后，分开保存两次报告
pnpm sim:arena --round-robin --ticks 2400 --fast --workers 12 --profile --json "$env:TEMP/arena-before.json"
pnpm sim:arena --round-robin --ticks 2400 --fast --workers 12 --profile --json "$env:TEMP/arena-after.json" --compare "$env:TEMP/arena-before.json"
```

`--summary` 直接读命令日志，时间轴记录下令时刻。APM 和最长无指令时段按录像覆盖的游戏时间计算。排查 M10A 状态分叉时，用 `--compare` 对照政策冷却、信条、繁荣度、驿站争夺、贸易货物、地标目标时代及老兵等级。

竞技场 `--fast` 默认单次实跑，胜负已定时结束。`--verify-replay first` 可追加首场重放校验，`--dump-replay <目录>` 可保存录像。`--json` 写对局数据，配套的 `.timing.json` 记录性能；A/B 两次保持种子、文明席位、地图和测试参数一致。

### D. Blender 5.3.0 增量构建与批量审片
```powershell
# 1. 列出全部可定向构建的资产 ID 与生成器映射
pnpm assets:build --list

# 2. 增量只重导修改过的 1~3 个模型（安全合并 manifest.json，不清空其余模型）
pnpm assets:build --only stone_mine,mangonel --skip-previews

# 3. 直接导出 GLB 后同步清单、补齐缺失头像并校验；--portraits 可指定要重画的头像
pnpm assets:sync
pnpm assets:sync --portraits villager,knight

# 4. 审片卡写入 packages/assets-gen/previews/inspect_<id>.png
pnpm assets:inspect --id mangonel
pnpm assets:inspect --id farm,gold_mine          # 一次启动 Blender，每个模型单独出卡
pnpm assets:inspect --id farm --id gold_mine     # 等价写法，重复 ID 只处理一次

# 5. 全量重建与合同硬校验
pnpm assets:build
pnpm assets:validate
```

---

## 3. 推荐标准工作流（AI 与人通用）

1. **改仿真/玩法逻辑**：
   - `pnpm verify:fast` → 涉及数值变动跑 `pnpm data:lint` + `pnpm balance:lab` → 提交前跑 `pnpm verify`。
2. **改前端 UI / Three.js 光影 / 移动动画**：
   - 浏览器打开 `?scenario=slope_march&dev=1` 或 `?scenario=civ_parade&dev=1` 实时热更新调试 → 跑 `pnpm qa:visual --extra-scenarios civ_parade,slope_march` 看 `overview.png` 确认 0 报错/0 溢出/高 FPS。
3. **改或新增 3D 资产**：
   - 概念参考图 → Blender 5.3 脚本 → `pnpm assets:build --only <id> --skip-previews` → `pnpm assets:inspect --id <id>` 读图自检 → `pnpm assets:validate`。
4. **定位诡异战斗/寻路/同步 Bug**：
   - 浏览器 `F9` 点「导录像」保存 `replay.json` → `pnpm replay:doctor --file ... --emit-test ...` 秒级锁定根因并固化永久回归测试！
