# TASK-153: M15-PBR 核心贴图引擎升级（`pbr_craft.py` 接入真实材质母库 + `common_utils.py` WebP 瘦身）

## 目标
把整个仓库 195 个 3D 资产的底层贴图引擎 [pbr_craft.py](../../../packages/assets-gen/blender/pbr_craft.py) 从「模糊正弦波数学噪点」全面升级为 **「真实 1024×1024 PBR 材质母库驱动 + 多尺度高精法线/深腔 AO/强反差粗糙度与金属度提取」**，同时在 [common_utils.py](../../../packages/assets-gen/blender/common_utils.py) 启用 Blender 5.3.0 原生 WebP 贴图压缩，把奇观/城堡 GLB 体积从 10–24 MB 压缩至 ~2–4 MB 并保持更高画质！

## 独占文件边界（严禁修改范围外文件）
- 仅允许编辑：
  - `packages/assets-gen/blender/pbr_craft.py`
  - `packages/assets-gen/blender/common_utils.py`（仅调整 `export_glb` 图像压缩选项，严禁破坏既有参数签名）
- **严禁**修改 `packages/assets-gen/textures/materials/*.png`（由 Codex 1/2/5 并行生产）、`asset-catalogue.ts`、客户端代码或主动 `git commit`。

## 技术设计要求
1. **在 `pbr_craft.py` 中实现真实材质母库加载器（优先读取硬盘母库，缺失时优雅降级到增强程序化纹样）**：
   - 母库目录：`Path(__file__).resolve().parent.parent / "textures" / "materials"`；
   - 建立 `REAL_SWATCH_MAP`：直接映射 `masonry, stone, granite, marble, porphyry, plaster, wood, shingle, glazed_tile, cast_iron, steel, gilt_bronze, mail, lamellar, cloth, leather, thatch, bark, fur, obsidian, gold, silk` 到对应 `<name>.png`，并为衍生别名提供智能复用（如 `armour -> steel`、`bronze -> gilt_bronze`、`quilt -> cloth`、`endgrain/rope -> wood`、`earth -> stone`、`fleece -> fur`、`hair -> fur`）；
   - 读取方式：使用 `bpy.data.images.load(..., check_existing=True)`（或 `PIL` 若 Blender 内置 Python 有，注意 Blender 5.3.0 自带 `numpy` 与 `bpy.data.images`，务必用 Blender 自带 API 确保零外部依赖！）读取像素为 float32 `(H, W, 3)`，双线性/块平均缩放到目标图集格尺寸 `interior × interior`（加 `@functools.lru_cache` 缓存，批量导出零重复 IO）。
2. **极关键的「色彩与明暗保留算法」（彻底告别灰白单调塑料感！）**：
   - **亮度归一化（Luminance Normalization）**：计算原图感知亮度 `L`，把平均亮度归一化到约 **`0.86`**（防止与模型顶点色 `Pigment` 相乘后发黑），同时**拉大真实局部对比**（砖缝/甲缝/裂隙下探到 **`0.36`**，高光棱脊可达 **`1.0`**）；
   - **保留真实微色差（Chromatic Variation）**：**严禁把原图转成纯灰度！** 提取原图相对于其平均色的真实色度偏移（例如条石块间的暖赭/冷灰变化、砖缝微苔、铜绿、铁锈、木纹暖调），柔和归一化后保留进 Albedo（与 `Pigment` 相乘后既尊重各文明配色，又拥有真石/真木/真铁的丰富色阶！）。
3. **从真实 1024px 材质原图提取高精 Normal + 高反差 glTF ORM**：
   - **多尺度 Tangent Normal Map**：对原图亮度结合高频（1px）+ 中频（3px 高斯/均值平滑）梯度计算 Scharr/Sobel 法线，按每种材质的物理 `relief` 强度合成清晰锐利的切线空间法线（彻底消灭糊感，砖缝、凿痕、铁环、织线在阳光下立体感拉满！）；
   - **深层腔体 AO（ORM Red 通道）**：利用原图局部暗沟深度生成 `0.38–1.0` 的真实腔体遮蔽（砖缝、瓦沟、锁甲环缝真正暗下去）；
   - **强反差粗糙度（ORM Green 通道）**：根据表面高点 vs 凹缝生成明显的粗糙度反差（例如：`masonry`/`stone` 砖面 `0.68–0.78`、灰浆缝 `0.94`；`glazed_tile` 釉面瓦脊 `0.22–0.32`、瓦沟积灰 `0.78`；`steel`/`cast_iron`/`gilt_bronze` 亮脊 `0.18–0.34`、凹槽氧化处 `0.62–0.75`；`cloth`/`fur` 保持自然哑光 `0.78–0.92`）；
   - **真实金属度掩膜（ORM Blue 通道）**：金属类材质在氧化/缝隙暗处适度降低金属度（例如亮面 `0.90` → 缝隙氧化 `0.38`），彻底消除纯金属块的“电镀塑料玩具感”！
4. **验证 Blender 5.3.0 WebP GLB 导出（`common_utils.py`）**：
   - 实测 Blender 5.3.0 `bpy.ops.export_scene.gltf` 是否原生支持 `export_image_format='WEBP'` + `export_image_quality=88`（或 `'AUTO'`/`'JPEG'`），确认：
     1）导出的 `.glb` 能被 `pnpm assets:validate` 与 Three.js `qa:visual` 零报错加载；
     2）奇观/城堡体积较未压缩 PNG 下降 60%–85%！
   - 若 WebP 遇到任何 Three.js 或 Blender 5.3 参数兼容问题，优雅降级为最优兼容选项并实测报告。

## 验收测试（不要 git commit）
- 用一个既有模型做单模型增量验证（例如 `pnpm assets:build --only castle_west_europe_castle --skip-previews` + `pnpm assets:inspect --id castle_west_europe_castle` + `pnpm assets:validate`），检查：
  1）`pbr_craft.py` 在有/无硬盘母图时都 100% 稳定零报错；
  2）导出 GLB 体积变化、审片卡质感与 `assets:validate` 全部通过。
完成后简洁汇报实现要点、GLB 体积对比与验证结果。
