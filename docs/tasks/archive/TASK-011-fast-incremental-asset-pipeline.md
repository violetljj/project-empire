# TASK-011：Blender 资产管线极速增量构建 (`--only`) 与单体秒级审片工具

- **指派方向**：Codex 2（3D 资产与管线总监 — 线程 `01a217ea-a142-78b1-853c-c0870f0b5b4c`）
- **文件写权限边界（严格零冲突）**：
  - 允许修改：`packages/assets-gen/**`（严禁触碰 `packages/sim/**`、`packages/contracts/**`、`packages/client/src/**`、`tools/**`、`package.json`）。

## 1. 背景与目标
刚刚完成的 `TASK-006` 美术品质非常惊艳（`new_civs.png`、`siege_monks.png`、`unique_units.png` 与重制后的 `ecology.png` 堪称精品独立水准！）。目前模型总数已达到 65+ 个，如果以后只微调 1~2 个模型却全量重跑 `pnpm assets:build`，耗时太久影响迭代节奏。

请为 `packages/assets-gen` 打造**秒级增量构建与单体快审工具**：

### A. `build-assets.ts` 增量定向构建支持
1. 支持命令行参数：
   - `--only <id1,id2,...>`：仅运行包含这些模型 / 贴图 ID 的对应 Blender 生成脚本，只刷新相关 `.glb` 与 `128×128` 图标（支持按逻辑名如 `mangonel`、`stone_mine` 或完整 ID 如 `town_center_nordic_viking_dark` 匹配，也支持分组名如 `group:nature`、`group:siege`、`group:civs`）。
   - `--skip-previews`：跳过大张预览合辑图渲染，极速出包。
   - `--list`：快速打印所有可定向构建的资产 ID 与所属生成模块（不启动 Blender）。
2. **安全增量合并 `manifest.json`**：
   - 使用 `--only` 时，必须读取并保留现有 `packages/client/public/assets/manifest.json` 中其他未触碰资产的条目，仅校验并更新本次生成的条目与时间戳，绝不清空其他资产！
3. 保持无参数 `pnpm assets:build`（全量构建）100% 原样兼容。

### B. 单体 360° / 三视图秒级审片器 (`packages/assets-gen/src/inspect-asset.ts` + Blender 轻量脚本)
1. 在 `packages/assets-gen/package.json` 新增脚本 `"inspect": "tsx src/inspect-asset.ts"`（支持 `pnpm --filter @empire/assets-gen inspect -- --id <modelId>`）。
2. 功能：给定任意已有 `.glb` 的 ID（如 `mangonel`、`wonder_west_europe_imperial`、`jaguar_warrior`），调用 Blender 5.3.0 在 **~3 秒内**输出一张高质感审片卡片到 `packages/assets-gen/previews/inspect_<id>.png`（包含：等距前视 3/4 + 背面 3/4 + 侧面剪影 + 蓝/红两套 `MAT_TEAM_COLOR` 预览 + 三角面数/尺度/原点/动画轨清单文字），并在终端打印结构化合约检查摘要！

## 2. 验收标准
1. 测试以下三条命令均 0 报错且显著提速：
   - `pnpm --filter @empire/assets-gen build -- --list`（< 1s）
   - `pnpm --filter @empire/assets-gen build -- --only stone_mine --skip-previews`（秒级完成，且 `manifest.json` 中全部 65+ 资产条目完整无损）
   - `pnpm --filter @empire/assets-gen inspect -- --id mangonel`（生成 `packages/assets-gen/previews/inspect_mangonel.png`）
2. 执行 `pnpm assets:validate && pnpm --filter @empire/assets-gen typecheck` 100% 通过。
