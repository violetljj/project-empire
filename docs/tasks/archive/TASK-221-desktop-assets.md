# TASK-221 · 桌面资产流水线

状态：待派发，可立即开工。负责人：Codex（资产管线）。依据：[ARCHITECTURE §3.2](../../ARCHITECTURE.md)。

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

## 转换记录

- 攻城槌的 Z 轴下界由 `-0.689500019873` 变为 `-0.689499974315` 瓦片。去量化在内存中保留包围盒。GLB 重新写入时把近似单位缩放 `1.000000119` 规整为 `1`，约 46 纳米的变化跨过原毫米取整边界。现逐分量比较 `1e-5` 瓦片容差，并核对去量化后的顶点、UV、皮肤与动画访问器和贴图字节。
- `pnpm assets:build` 先完成浏览器资产发布，按同一目录选择器仅刷新此次重建的模型。`assets:validate` 会验证桌面副本。空缓存首次验证会补建缺失副本。缓存同时核对源 GLB、桌面 GLB 的 SHA-256 和指纹版本。需要重新生成时可用 `pnpm --filter @empire/desktop-assets convert --force`。
- 全量转换按模型分给最多 4 个 Node worker。固定 4 个 P 核的两次强制转换分别耗时 71.14 s、64.09 s，230/230 成功，两次的源和目标 SHA-256 均一致。桌面 GLB 合计 1,968.30 MiB，内嵌贴图 762,574,336 像素。`pnpm assets:validate` 按正式清单校验 229/229 个源模型和桌面副本。
- PNG 仍是发布格式。KTX2 可从外置地形贴图试起。用 `node --import tsx tools/desktop-assets/src/measure-ktx.mjs <libktx.cjs>` 复测，使用 Khronos KTX-Software 4.4.2 的 Web libktx 与同目录的 `libktx.wasm`，把原 `libktx.js` 复制为 `.cjs` 供 Node 加载。 [Khronos 工具](https://github.com/KhronosGroup/KTX-Software/releases/tag/v4.4.2)

| 1024² 地形底色 | PNG 解码 | UASTC + Zstd 读入转 BC7 | 直接读 BC7 | UASTC 解码 RGB PSNR |
| --- | ---: | ---: | ---: | ---: |
| grass | 23.316 ms | 16.384 ms | 0.294 ms | 45.63 dB |
| dirt_path | 24.336 ms | 16.901 ms | 0.103 ms | 44.87 dB |
| cliff_rock | 53.970 ms | 18.314 ms | 0.142 ms | 43.49 dB |
| meadow_flowers | 29.107 ms | 14.245 ms | 0.091 ms | 44.32 dB |

每项预热 5 次，测 25 次取中位数。输入已读入内存，计时覆盖 CPU 解码或转码，不含 Bevy 资产调度与 GPU 上传。单级 GPU 纹理数据由 RGBA8 的 4 MiB 降到 BC7 的 1 MiB。磁盘上 PNG 1.82–1.92 MB，UASTC + Zstd 0.98–1.00 MB，直存 BC7 1.05 MB。花地纹理的最大单通道差为 78/255，需针对细花纹和带透明材质再审片。色差以 UASTC 解到 RGBA32 计算。

Bevy 0.20.1 的 GLB Loader 仍缺 `KHR_texture_basisu` 接线。若主代理采用 BC7，先在独立地形纹理上测 DX12、Vulkan 的真实加载和上传，按设备压缩能力回落 PNG。GLB 保持当前格式，等加载器能正确处理 KTX2 引用再复测。 [Bevy glTF 扩展说明](https://github.com/bevyengine/bevy/blob/v0.20.1/crates/bevy_gltf/src/lib.rs)
