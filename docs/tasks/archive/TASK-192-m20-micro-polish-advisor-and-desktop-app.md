# TASK-192: M20 RTS 微操终极补完 · 施工白模美化 · 5 分钟新手幕僚轻引导 · Windows 桌面一键封装

- **负责线程**：Codex 5 (`01a219ea-fd3d-7792-89ab-7e6b380adf0b`)
- **阶段**：M20（性能终极大优化 + Draco 瘦身 + 新经济 AI 平衡 + 微操/引导 + 3 文化军事建筑 + 桌面封装）
- **状态**：进行中

---

## 1. 背景与目标

本工单一口气收尾 P1 最后 3 块高频玩家体验拼图 + P2 桌面端一键封装：
1. **RTS 微操命令最后拼图**：模拟核已支持战斗姿态（`aggressive`/`defensive`/`stand_ground`/`no_attack`）、巡逻（`patrol`）与自毁解散（`delete`），但命令栏缺少直观按钮；编队条也缺少人数与代表兵种提示。
2. **施工工地视觉精修**：玩家截图中正在建造中的建筑呈现偏亮刺眼的白块感，缺乏真实工地的暖灰夯土与木脚手架阴影融合感。
3. **5 分钟可随时开关的新手幕僚轻引导**：游戏深度机制丰富（右键拖视角、集结点、石墙登兵、三选一炮塔、时代双地标、国策敕令等），需一个优雅不打扰的「帝国幕僚引导」帮助新玩家 5 分钟上手核心操作。
4. **Windows 桌面端一键封装与开黑打包器**：让玩家无需每次手敲 `pnpm dev` 打开浏览器标签页，实现一键以**原生独立桌面应用窗口**启动游戏（自动内置联机中继 `/mp` + 显示本机/局域网开黑邀请地址），并支持 `pnpm desktop:package` 一键打包便携目录发给朋友双击即玩！

## 2. 核心改造目标

1. **RTS 微操按钮补齐（`command-panel.ts` + `keyboard-input.ts`）**：
   - 在选中己方作战单位时，在指令栏补齐直观可点的：
     - **战斗姿态循环/状态钮**（`主动进攻` / `防御反击` / `坚守阵地` / `按兵不动`，点击切换并发送已有 `set_stance` 指令，显示当前姿态图标与高亮，悬停列出 4 态含义）；
     - **解散/拆除按钮**（快捷键 `Delete`，带安全提示或对非关键单位一键释放人口；确认底层 `SimCommand` 若已有 `delete`/`destroy` 则直接发，若无则在客户端仅接入已有存在的 `set_stance` / `patrol` 指令，绝不伪造假按钮！请先检查 `packages/contracts/src/commands.ts` 确认支持列表：已确认支持 `set_stance`、`patrol` 等！）；
     - **巡逻按钮**（快捷键 `P`，点击后进入轻量化巡逻目标选择或配合现有 `P` 键交互）。
   - 确保既有 `command-panel.test.ts` 全部通过并保持底栏双行干净不裁切！
2. **施工工地写实美化（`building-lifecycle-fx.ts` + `scenery-surface.ts`）**：
   - 排查并根治建造中建筑过白刺眼的问题：为 `progress < 1` 的施工中建筑应用温暖写实的**工地暗化夯土石料调色**（轻微压低亮度与饱和度，与木质脚手架、夯土底板和草地自然融为一体），完工瞬间平滑恢复原 PBR 饱满光泽并爆发金尘特效！
   - 强化 `constructionSite` 脚手架细节（加入斜撑木梁、木板踏台与石料堆砌过渡，消除生硬直切感）。
3. **5 分钟轻量「帝国幕僚」新手引导（新建 `packages/client/src/ui/advisor-guide.ts` + `advisor-guide.css`，`≤ 320` 行）**：
   - 紧凑优雅的漆面鎏金折纸小卡（位于左上角威望吊牌下方或可折叠收纳成单枚小徽标，**绝不遮挡战场中央与底部操作栏，0px 溢出**），分 5 步真实监听战局快照自动打勾推进：
     1. **兴建帝国**：派遣村民采集资源 + 建造 1 座房屋/兵营（`右键资源 / 点选村民建造`）
     2. **统御视角与编队**：按住**鼠标右键拖动视角**，或用 `Ctrl+1` 编队、给生产建筑设**集结点 (`G`)**
     3. **时代跃迁**：点击城镇中心晋升**封建时代**，体验双路线地标抉择
     4. **战术攻防**：尝试右键拖拽展阵、切换部队阵形/姿态，或让弓手右键登上石墙城垛
     5. **决胜帝国**：探索神圣遗址、开启帝国敕令或集结军团摧毁敌阵！
   - 支持**一键跳过/关闭**（`localStorage` 记忆）与从顶栏 `?` 帮助弹窗随时重新打开；`qa:visual` 默认不干扰既有页面排版（仅在用户非自动化沙盒且未关闭时温和折叠显示或以紧凑折叠胶囊形态出现，确保 0 遮挡！）。
   - `session-controller.ts` 仅做 3–5 行薄壳挂载，**严格保持 `session-controller.ts <= 760` 行**！
4. **Windows 桌面端一键封装与开黑启动器（新建 `tools/desktop-launcher/` + `package.json` 脚本）**：
   - 新建 `tools/desktop-launcher/src/launcher.ts`（`≤ 280` 行）与 `tools/desktop-launcher/src/package-desktop.ts`（`≤ 220` 行）：
     - **`pnpm desktop:run`**：检测并按需构建 `packages/client/dist`，在同一本地端口（默认 `18787`，端口被占自动顺延）一键启动**内置静态服 + `/mp` 联机 WebSocket 中继**，在终端清晰打印本机地址与局域网开黑直连地址，并自动探测本机 Edge / Chrome 以**无地址栏原生独立桌面窗口（`--app=http://127.0.0.1:<port>/` + 独立用户数据目录防串配置）**拉起《代号：帝国》，关闭窗口或 `Ctrl+C` 时优雅停服！
     - **`pnpm desktop:package`**：将构建好的静态产物、零依赖合并打包后的 `launcher.mjs`（用仓库已有 `esbuild` 打成单文件 ESM！）与一键双击脚本 `启动《代号：帝国》.bat` 输出至 `.desktop-dist/`（纳入 `.gitignore` 不污染 Git），实现开箱双击即玩的独立桌面版！
     - 在根目录 `package.json` 补充 `"desktop:run"`、`"desktop:package"` 以及 `"assets:draco": "tsx packages/assets-gen/src/compress-draco.ts"` 脚本。
5. **单测验收（`packages/client/tests/m20-micro-advisor-and-desktop.test.ts`）**：
   - 覆盖战斗姿态按钮切换发送 `set_stance`、幕僚 5 步自动推进与关闭持久化、桌面启动器端口探测与静态+`/mp` 启动自检。

## 3. 严格文件边界

- **仅可写入**：
  - `packages/client/src/app/command-panel.ts`
  - `packages/client/src/app/keyboard-input.ts`
  - `packages/client/src/render/building-lifecycle-fx.ts`
  - `packages/client/src/render/scenery-surface.ts`
  - `packages/client/src/ui/advisor-guide.ts` & `advisor-guide.css`（新建，`≤ 320` 行）
  - `packages/client/src/app/session-controller.ts`（仅薄壳挂载，**严格 `≤ 760` 行**）
  - `tools/desktop-launcher/**`（新建）
  - `.gitignore`（仅追加 `.desktop-dist/`）
  - `package.json`（仅增 `desktop:run`、`desktop:package`、`assets:draco` 脚本）
  - `packages/client/tests/m20-micro-advisor-and-desktop.test.ts`（新建）
- **禁止修改**：`world-renderer.ts`、`asset-manager.ts`、`battle-lighting.ts`、`perf-governor.ts`、`post-fx.ts`、`packages/sim/**`、`packages/assets-gen/**`。

## 4. 验收命令

```powershell
pnpm exec vitest run packages/client/tests/m20-micro-advisor-and-desktop.test.ts packages/client/tests/command-panel.test.ts
pnpm verify:fast
pnpm squad:status --fast
```

要求单测与 `verify:fast` 全绿、`session-controller.ts <= 760` 行零大文件告警、`desktop-launcher` 启动自检通过，完成后简洁回报改动与体验效果。
