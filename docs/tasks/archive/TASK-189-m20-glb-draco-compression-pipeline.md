# TASK-189: M20 全库 205 模型 Draco 几何压缩瘦身管线（801 MB → <200 MB，-75%+ 极速加载）

- **负责线程**：Codex 2 (`01a217ea-a142-78b1-853c-c0870f0b5b4c`)
- **阶段**：M20（性能终极大优化 + Draco 瘦身 + 新经济 AI 平衡 + 微操/引导 + 3 文化军事建筑 + 桌面封装）
- **状态**：进行中

---

## 1. 背景与目标

`pnpm assets:audit` 实测 `packages/client/public/assets/models` 总占用高达 **`801.03 MB`**，其中**未压缩几何顶点数据独占 `623.29 MB`（`Draco/Meshopt: 0/205`）**！而前端 `AssetManager` 已配置好 `DRACOLoader` 且 `packages/client/public/assets/draco/` 下已内置完整 `draco_decoder.wasm` + `draco_wasm_wrapper.js`，Blender 5.3.0 也原生内置 Draco 压缩导出。

本工单要彻底打通 **Draco 几何压缩全链路**：一键将现有全部 205 个 `.glb` 压缩瘦身（预计 `801 MB → ~180–240 MB`，降幅 `≥ 70%`，几何部分降幅 `≥ 85%`），并将 Draco 默认写入资产导出标准，同时确保 `assets:validate`、骨骼动画、顶点色、WebP 贴图、Socket 挂点与浏览器 Three.js 渲染 **100% 无损兼容**！

## 2. 核心改造目标

1. **先做 1 个静模 + 1 个带骨骼动画单位的 Draco 无损冒烟验证**：
   - 验证 Blender 5.3.0 导入既有 `.glb` → 开启 `export_draco_mesh_compression_enable=True`（推荐 `level=6`, `position=14`, `normal=10`, `texcoord=12`, `color=10`, `generic=12`）+ `export_image_format='WEBP'` + `export_image_quality=85` + `export_animations=True` + `export_skins=True` 重新导出后：
     - `check-output.ts` 与 `tools/asset-validator/src/cli.ts` 能否继续仅读 20B 头+JSON Chunk 精准校验（确认 `KHR_draco_mesh_compression` 模式下 `accessor.count`/`min`/`max` 和 `bufferViews` 校验 100% 通过；如有差异则小修 `check-output.ts` 和 `asset-validator/src/cli.ts` 兼容 Draco 扩展，保持 0.3s 极速校验）；
     - 骨骼蒙皮单位（如 `knight.glb`、`villager.glb`、`desert_lion.glb`）的 4 套动画轨、`MAT_TEAM_COLOR`、顶点色、WebP 贴图与原点/尺寸 **零破坏**；
     - `tools/asset-audit/src/cli.ts` 正确识别并统计 `Draco/Meshopt 205/205`。
2. **编写并行批量 Draco 压缩工具与默认管线升级**：
   - 新建 `packages/assets-gen/blender/compress_glb_draco.py`（`≤ 220` 行）与多进程调度器 `packages/assets-gen/src/compress-draco.ts`（`≤ 220` 行，支持 `--only`、`--jobs`、`--dry-run`、跳过已含 `KHR_draco_mesh_compression` 的模型、失败自动回滚不损原文件）。
   - 在 `packages/assets-gen/blender/common_utils.py` 的 `export_glb()` 默认参数中开启 Draco 压缩（保留通过 `**export_options` 关闭的能力），保证未来所有新模型自动享受 Draco 瘦身。
3. **批量压缩全库既有 205 个 `.glb` 并严格校验**：
   - 对全库既有 205 个 `.glb` 执行无损 Draco 压缩（**跳过任何由其他并发线程新建的非 205 名单文件，如 `*_east_asia_feudal`/`*_desert_oasis_feudal`/`*_nordic_viking_feudal`/`*_steppe_nomad_feudal` 军事建筑，绝不修改 `manifest.json` 或 `asset-catalogue.ts`！**）。
   - 跑 `pnpm assets:validate`（100% PASS）、`pnpm assets:audit`（确认 `Draco 205/205`、`PNG 0`、总体积暴降）、并抽检 `assets:inspect --id knight` 与 `assets:inspect --id town_center_east_asia_castle` 确认骨骼/贴图/外观零失真！

## 3. 严格文件边界

- **仅可写入**：
  - `packages/assets-gen/blender/common_utils.py`
  - `packages/assets-gen/blender/compress_glb_draco.py`（新建，`≤ 220` 行）
  - `packages/assets-gen/src/compress-draco.ts`（新建，`≤ 220` 行）
  - `packages/assets-gen/src/check-output.ts`
  - `tools/asset-validator/src/cli.ts`
  - `tools/asset-audit/src/cli.ts`
  - `packages/client/public/assets/models/**/*.glb`（仅原地压缩既有 205 个 `.glb`）
- **禁止修改**：`package.json`、`asset-catalogue.ts`、`manifest.json`、`packages/client/src/**` 等其他线程文件。

## 4. 验收命令

```powershell
pnpm assets:validate
pnpm assets:audit
pnpm assets:inspect --id knight
pnpm assets:inspect --id town_center_east_asia_castle
pnpm squad:status --fast
```

要求 `assets:validate` 100% PASS、`assets:audit` 显示 Draco 覆盖 `205/205` 且总体积大幅下降、无任何 WebP/动画/骨骼/颜色异常，完成后简洁汇报压缩前后总体积与对比数据。
