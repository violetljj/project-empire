# TASK-164：M16.5 工具链提速 — `qa:visual` 3× 极速重塑（热身页签复用 + 动态窄屏缩放 + 并发抓拍）

> **负责线**：Codex 2  
> **所属里程碑**：M16.5（验收与自动化工具链极速化）  
> **状态**：待执行  
> **核心目标**：将 `pnpm qa:visual` 全套实机巡检从 **~45–55s 压缩至 ~15–20s**（`--extra-scenarios` 每场再省 ~10s），同时 100% 保持现有 WebGL / 0 报错 / 0px 溢出 / 村民交互语义验收精度不打折扣。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改以下文件，**严禁触碰边界外任何文件**（特别是 `tools/qa-visual/fast-vitest.config.mjs`、`tools/qa-visual/probes.mjs`、`tools/qa-visual/villager.mjs`、`package.json`、`packages/client/src/`）：

- `tools/qa-visual/cdp.mjs`
- `tools/qa-visual/capture-group.mjs`
- `tools/qa-visual/cli.mjs`
- `tools/qa-visual/overview.mjs`
- `tools/qa-visual/capture-group.test.mjs`

---

## 2. 实测卡点与具体提速改造方案

当前 `qa:visual` 慢在四个地方：
1. 测 `03_narrow_1024x768` 时新开一个标签页把 Three.js + WebGL + 贴图/GLB 整个冷启动第 3 遍（白烧 **13 秒**）；
2. 传 `--extra-scenarios siege_battle,slope_march` 时只在 `--only` 模式下复用页签，常规巡检下每个追加场景又冷启一遍（每场白烧 **12 秒**）；
3. `home` 与 `main` 两组独立标签页 **100% 串行排队**（16.5s + 13s = 29.5s）；
4. `overview.mjs` 拼图每张 PNG 串行往返 CDP。

### 改造要求
1. **CDP 动态视口缩放（`cdp.mjs` + `capture-group.mjs`）**：
   - 在 `cdp.mjs` 的 `createPage` 返回对象上新增 `async resize(width, height)` 方法：调用 `Emulation.setDeviceMetricsOverride({ width, height, deviceScaleFactor: 1, mobile: false })`，随后触发一次 `window.dispatchEvent(new Event('resize'))` 并等待 2 帧 `requestAnimationFrame` 让 Canvas/HUD 布局完全稳定。
   - 在 `capture-group.mjs` 中支持单步可选覆盖目标视口尺寸（例如 `[file, state, extra, { width: 1024, height: 768 }]`），执行前如尺寸变化则调用 `page.resize(w, h)`，执行后如需切回则恢复，并在 `row.width / row.height` 与视口断言中精确校验实际目标尺寸！
2. **消除 `03_narrow_1024x768` 冷启动（`cli.mjs`）**：
   - 在默认全量/standard 模式下，将 `03_narrow_1024x768` 并入已热身的 `widePage` 序列中（例如在 `main` 之后、打开弹窗之前，或关闭弹窗之后将视口 resize 到 `1024×768` 测 `narrow` 并截图，随后若还有后续 `1280×800` 步骤再 resize 回 `1280×800`），彻底省掉一整次 13 秒 WebGL 冷启！
   - 若用户通过 `--only narrow` 单独跑窄屏，依然直接以 `1024×768` 启动单页，不受影响。
3. **`--extra-scenarios` 默认复用热身游戏页签（`cli.mjs`）**：
   - 凡属于内置 `sandboxChecks` 的 `--extra-scenarios`（如 `siege_battle`、`slope_march`、`civ_parade`），只要已存在热身 `gamePage`（且确保关掉上一个模态弹窗），默认直接通过 `capture-group.mjs` 的 `#dev-drawer` `switchSandbox` 秒切，**不再每个场景重开冷启页签**！对于未知自定义场景 ID 仍保留直连 `?scenario=<id>` 兜底。
4. **`home` 与 `game` 双页签安全并发 + `--fast` / `--serial` 开关（`cli.mjs`）**：
   - 默认以 **最大并发 2**（`home` 页签与 `game` 页签同时启动，复用同一个 Vite 服务与同一个 Chromium 进程）跑独立页面组；提供 `--serial` 开关用于低内存/排障时退回串行；
   - 新增 `--fast` 开关（等同快速日常模式：默认跳过 `overview.png` 拼图编码，减少收尾耗时），默认无参运行仍生成 `overview.png` 保持向后兼容。
5. **拼图编码提速（`overview.mjs`）**：
   - 并行 `Promise.all` 从磁盘读取所有截图文件再传给拼图画布，减少串行 I/O 停顿。

---

## 3. 兼容性红线

- 必须保留全部原有输出文件名：`00_home_1280x800.png`、`01_main_1280x800.png`、`02_villager_1280x800.png`、`03_narrow_1024x768.png`、`04_lobby.png`、`05_techtree.png`、`06_<extra>.png`、`report.json`、`overview.png`。
- 必须保留 `probes.mjs` 全部语义断言（WebGL 真实出帧、0 报错、0px 溢出、村民建造预览与真实采资源）。
- 保证 `tools/qa-visual/*.test.mjs` 全绿，并补充覆盖动态 resize、热身复用与并发组的单测。

---

## 4. 验收命令与汇报要求

```powershell
pnpm vitest run tools/qa-visual/capture-group.test.mjs tools/qa-visual/probes.test.mjs tools/qa-visual/villager.test.mjs
pnpm qa:visual
pnpm qa:visual --extra-scenarios siege_battle --fast
```
完成后汇报修改文件、单测结果、以及提速前后 `pnpm qa:visual` 与 `--extra-scenarios siege_battle --fast` 的实测总耗时对比。
