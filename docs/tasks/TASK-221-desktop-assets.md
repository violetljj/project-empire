# TASK-221 · 桌面资产流水线

状态：待派发，可立即开工。负责人：Codex（资产管线）。依据：[ARCHITECTURE §3.2](../ARCHITECTURE.md)。

## 背景

浏览器版 GLB 为了缩小下载体积，用了 Draco 压缩、顶点量化和 WebP 贴图，而 Bevy 的 glTF 加载器不支持这三项。主代理已经写了 `tools/desktop-assets`：它把每个模型转成桌面版副本，再读回校验包围盒、骨骼、动画、材质、UV 和透明模式有没有变化。首次全量转换中，229 个模型通过，`battering_ram` 的包围盒发生了变化。

## 目标

1. **查清并修复 `battering_ram`**：搞清楚包围盒为什么会变，可能原因有去量化、动画姿态或节点矩阵。如果是转换工具的问题，修工具；如果是源模型本身的问题，就记录下来交给主代理。
2. **接入构建流程**：`pnpm assets:build` 之后自动刷新对应模型的桌面副本，只转换本次重建的模型；`pnpm assets:validate` 同时校验桌面副本，要求无 Web 专用扩展，且和源模型的指纹一致。
3. **贴图格式**：评估把 PNG 换成 KTX2（BasisU 或 BC7）。显存占用、加载速度和画质三项都要给数据，再给出建议，结论写进本工单。Bevy 需要开启 `ktx2` 和 `zstd` 特性，由主代理决定是否采用。
4. **增量与缓存**：源 GLB 的哈希不变就跳过；整个资产库重转一遍要在 2 分钟以内。
5. **报告**：每次转换后在终端输出一张汇总表，列出模型数、总体积、贴图总像素数，以及失败清单。

## 文件边界

- Allowed：`tools/desktop-assets/**`；`packages/assets-gen/src/build-assets.ts` 和 `publish-assets.ts` 中调用桌面转换的那一处挂钩；`tools/asset-validator` 中新增的桌面副本校验；本工单。
- Forbidden：`packages/assets-gen/blender/**`（TASK-215 正在改）、`crates/**`。

## 验收

- 全量转换 0 失败，并重复跑两次，确认结果可复现。
- `pnpm assets:validate` 通过；按工单格式提交并推送。
