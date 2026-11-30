# TASK-228 · 单位顶点动画贴图烘焙（技术预研）

状态：待派发，可立即开工。负责人：Codex（资产管线）。主代理在 TASK-218 的 2000 单位测试会决定最终是否采用；但预研本身不依赖那个结果。

## 背景

RTS 同屏动辄上千个单位在播放动画。骨骼动画的采样、混合和层级变换主要在 CPU 上，GPU 蒙皮解决不了这部分开销。业界常用顶点动画贴图（VAT）：把每一帧的顶点位置和法线烘焙进贴图，在顶点着色器里采样，CPU 每个单位只需要传一个"动画编号 + 时间"。

## 目标

1. **烘焙**：新建 `packages/assets-gen/blender/vat_bake.py`。对单位 GLB 的每个动作（idle、walk、gather、build、attack、death）逐帧烘焙顶点位置和法线，存成 EXR 或 16 位 PNG，另附一份元数据 JSON（帧数、帧率、包围盒、编码范围）。
2. **规格**：默认 30 fps；贴图宽度等于顶点数（超过 4096 时换行排布）；位置使用包围盒归一化的 16 位编码，法线用八面体编码。
3. **先烘三个单位**：`villager`、一个步兵、一个骑兵。在 `assets:inspect` 风格的审片卡上，把逐帧回放效果和原骨骼动画并排放在一起对比。
4. **体积与精度报告**：每个单位的贴图体积；最大顶点误差（毫米）；动作衔接处会不会跳变。
5. **着色器约定**：写一段 WGSL 参考实现，作为主代理接入 Bevy 时的约定，放在 `packages/assets-gen/vat/README.md`。

## 文件边界

- Allowed：`packages/assets-gen/blender/vat_bake.py`、`packages/assets-gen/vat/**`、本工单。可以只读地调用现有生成器和 GLB。
- Forbidden：`packages/assets-gen/blender/` 下的其他已有文件（TASK-215 正在改）、`crates/**`。

## 验收

三个单位的烘焙结果、审片卡和报告交给主代理。按工单格式提交并推送。
