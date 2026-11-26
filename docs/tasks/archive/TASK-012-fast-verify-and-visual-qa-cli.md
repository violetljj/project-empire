# TASK-012：极速分层验收 (`verify:fast`) 与一键自动化视觉巡检工具 (`qa:visual`)

- **指派方向**：Codex 3（自动化测试与效能工程师 — 线程 `01a21814-10d9-7ca3-9106-00db19fa29c4`）
- **文件写权限边界（严格零冲突）**：
  - 允许修改：`tools/qa-visual/**`（新建）、`tools/sim-arena/**`、`package.json`（仅增量添加 `verify:fast` 与 `qa:visual` 脚本，严禁改动或删除任何现有脚本）。
  - 严禁修改：`packages/contracts/**`、`packages/sim/**`、`packages/client/**`、`packages/assets-gen/**`。

## 1. 目标：将每次改动的反馈周期从“数分钟手工点击 + 慢速重测”缩短为“3~15 秒自动化断言 + 总览审片图”

### A. 根仓库 `pnpm verify:fast`（目标 ≤ 5 秒）
在根 `package.json` 新增：
- `"verify:fast"`: 执行 `pnpm typecheck` + 仅跑轻量高速单测（例如通过 `vitest run` 排除耗时最长的 100 种子 128² RMS 压测与 15 分钟长局 AI 压测，或按测试名 `-t` / 独立快测命令组合），让日常改代码在 **3~6 秒内**获得完整编译与核心回归反馈。
- **注意**：原有 `pnpm test`、`pnpm sim:arena`、`pnpm verify` 必须保持 100% 完整不变，作为里程碑合并前硬门槛。

### B. 一键自动化多分辨率视觉与零报错巡检 (`tools/qa-visual/`, `pnpm qa:visual`)
在 `tools/qa-visual/` 下构建零侵入、高可靠的前端自动化实机巡检 CLI（支持 `pnpm qa:visual` 以及可选参数 `--url http://127.0.0.1:5173`、`--out tools/qa-visual/out`、`--scenarios default,lobby,techtree`）：
1. **自动环境适配（Windows 友好）**：
   - 自动探测本地可用浏览器引擎（优先已安装的 `playwright` / `playwright-core` 或直接驱动本机 Chrome / Edge 的 `--headless=new` / CDP，必要时使用已存在依赖，避免无谓重下载几百 MB 浏览器内核；请先探测本机已有 Chromium/Edge/Playwright 环境再选最稳方案！）。
   - 若 `--url`（默认 `http://127.0.0.1:5173`）已经在线，直接连接复用；若未运行，则自动在临时端口拉起 `vite` 开发服、巡检完毕后优雅退出。
2. **核心自动化断言（任意一条失败即非零退出并打印清晰定位）**：
   - **0 个未捕获 `pageerror`**；
   - **0 个 `console.error`**（包含 WebGL Shader 编译错误）；
   - **0 个失败网络请求**（`status >= 400` 或请求失败）；
   - **多分辨率布局零溢出检查**：同时实测 **`1280×800`** 与 **`1024×768`**，检查 `#top-bar` 及其子按钮不超出视口右边界（`rect.right <= window.innerWidth + 1`）、不出现非预期横向滚动条、Canvas 有效非黑帧且持续渲染。
3. **自动截图与拼图总览**：
   - 自动捕获以下关键状态截图到 `tools/qa-visual/out/`（添加 `.gitignore` 忽略输出目录，避免污染 git）：
     1. `01_main_1280x800.png`（默认开局主界面）
     2. `02_villager_1280x800.png`（点击闲民按钮选中村民后的 HUD 与建造栏）
     3. `03_narrow_1024x768.png`（`1024×768` 窄屏验收）
     4. `04_lobby.png`（打开开局大厅）
     5. `05_techtree.png`（按 `T` 打开 8 文明科技树）
   - 若 URL 支持 `?scenario=...`（配合 `TASK-010` 上线后），支持传入 `--extra-scenarios civ_parade,slope_march` 自动追加截屏！
   - 输出简洁清晰的 JSON + 终端表格报告（含每项耗时、分辨率溢出像素、FPS、Console/Network 计数与截图路径）。

## 2. 验收标准
1. 跑通 `pnpm verify:fast` 并实测总耗时显著短于全量 `pnpm verify`。
2. 针对当前运行中的 `http://127.0.0.1:5173/` 跑通一次 `pnpm qa:visual`（若 Codex 4 恰好正在修改客户端导致短暂波动，可捕获清晰报告），确保脚本自身 0 语法/类型/运行错误且能稳定输出 5 张验收图与结构化巡检报告。
