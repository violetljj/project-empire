# TASK-016：补齐巨型配重投石机 (`trebuchet`) — 达成全仓 100% 3D 模型与图标覆盖

- **指派方向**：Codex 2（3D 建模与美术总监 — 线程 `01a217ea-a142-78b1-853c-c0870f0b5b4c`）
- **文件写权限边界（严格零冲突）**：
  - 允许修改：`packages/assets-gen/**`、`packages/client/public/assets/**`。
  - 严禁修改：`packages/sim/**`、`packages/data/**`、`packages/client/src/**`、`tools/**`。

## 1. 背景与目标
`pnpm data:lint` 显示目前全仓 40 个非资源实体已有 39 个拥有高质量 Blender 5.3 模型与图标（覆盖率 `97.5%`），**唯一缺口就是帝王时代攻城巨兽 `trebuchet`（巨型配重投石机）**！
同时正好实战演练你刚打造的极速增量管线（`--only trebuchet` + `assets:inspect`）！

## 2. 交付清单（延续 `TASK-006` 顶级复古手绘水准）
1. **模型 `packages/client/public/assets/models/units/trebuchet.glb`**：
   - 注册到 `packages/assets-gen/src/asset-catalogue.ts`（`logicalKey: 'trebuchet'`, `category: 'cavalry_siege'`, `footprintTiles: [1.5, 1.5]`, `expectsTeamColor: true`, `expectedAnimations: ['idle', 'walk', 'attack', 'death']`，可选附加 `pack`/`unpack` 动作）；
   - 高辨识度剪影：重型三角形斜撑橡木框架、悬挂式巨型装石铁箍配重箱、长抛出臂与抛石兜、绞盘滚筒与轮架、带有 `MAT_TEAM_COLOR` 的王室攻城旗帜与盾纹；
   - 严格合规：三角面 `≤ 2,400`、`minY = 0.000 ± 0.05`、手绘复古质感与 `mangonel` / `battering_ram` 完全统一。
2. **128×128 HUD 图标**：`packages/client/public/assets/icons/trebuchet.png` 并同步更新 `manifest.json`（总计 **68** 模型、**68** 图标）。
3. **预览审片图**：
   - 更新 `packages/assets-gen/previews/siege_monks.png`（将 `trebuchet` 加入攻城合辑，填满右下角空位！）；
   - 运行 `pnpm assets:inspect --id trebuchet` 生成并自检 `packages/assets-gen/previews/inspect_trebuchet.png`（记得将其加入 `packages/assets-gen/.gitignore` 白名单或保持干净无临时文件残留）。

## 3. 验收标准
```powershell
pnpm assets:build --only trebuchet --skip-previews; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm assets:inspect --id trebuchet; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm assets:validate; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; pnpm data:lint --strict
```
必须实现 **`assets:validate` 68/68 PASS** 且 **`data:lint --strict` 达成 40/40 (100%)、0 Error、0 Warning**！
