# TASK-103 — `qa:visual` 语义级防假绿验收升级 + 启动超时隔离

> **负责线**：Codex 3（完成 TASK-098 后无缝接棒）  
> **文件写入边界（严格零重叠）**：
> - `tools/qa-visual/**`
> - `docs/DEV_TOOLKIT.md`（仅补充新断言与 `SKIP` 状态说明）
> - 严禁修改 `packages/sim/**`、`packages/client/**` 或 `packages/assets-gen/**`。

---

## 1. 背景与评审揪出的致命假绿案例

独立评审发现：`civ_parade`（八文明大阅兵）此前因 `00:00` 触发征服胜利弹窗把整张战场完全盖住，但 `qa:visual` 因为只查了 WebGL 绘制与控制台零报错，仍然标了 **PASS**！此外，浏览器启动超时时同一组的后 3 项会全部报红，误导排查。

---

## 2. 升级要求（让 `qa:visual` 真正验到玩家看到的画面！）

1. **通用「防遮挡」底线断言（所有战场/沙盒场景必检）**：
   - 在 `probes.mjs` 中为非主动弹窗检查（`main`, `narrow`, `villager` 及所有 `?scenario=...` 沙盒场景）强制断言：
     - `#boot-splash` 必须已隐藏/消失；
     - `#postmatch-modal[open]` 与非预期 `dialog[open]` 必须**未打开**（一旦战场被结算弹窗或意外弹窗遮挡，**必须 FAIL，并保留现场截图**！）。
2. **重点场景可执行语义断言**：
   - **`home`（主页）**：主页容器可见、3D 背景 WebGL 正常渲染、无溢出、无 `#boot-splash` 遮挡；
   - **`civ_parade`（八文明大阅兵）**：`#postmatch-modal` 未打开、`#boot-splash` 已消失、当前场景存在 **8 个文明**（可通过页面/小地图/调试态或 HUD 校验，确认无弹窗覆盖且实景像素正常）；
   - **`villager`（村民交互闭环）**：点击 `#btn-idle-vil` 选中闲置村民后，验证选中面板标题与建造分类栏 `#vil-build-tabs`、指令按钮均可见，并验证能点击一项建造按钮进入建造虚化预览态（再按 `Escape` 退出恢复干净，零报错）；
   - **`techtree` / `lobby`**：保持 8 文明全展示校验且零溢出。
3. **启动超时状态隔离（`cli.mjs`）**：
   - 若同组（`captureGroup`）第 0 步因浏览器启动/首屏加载超时失败（`startupError`），后续同组依赖该页面的步骤不再继续重复报错，而是在报告与控制台表格中清晰标为 **`SKIP`（`startup timeout; skipped`）**，不再产生误导性连锁假红，且总报告仍正确标为 FAIL。

---

## 3. 验收标准

- 必跑：`pnpm qa:visual --only home,main,villager,narrow,lobby,techtree,civ_parade,age_evolution --extra-scenarios civ_parade,age_evolution` 全部 **PASS**（0 报错、0 溢出、`civ_parade` 实景无任何结算弹窗遮挡！）；
- 验证逻辑自测：确认若 `#postmatch-modal` 处于 `[open]` 状态时 `measure()` 必然返回对应 failure 并保留截图。
