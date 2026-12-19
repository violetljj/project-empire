# TASK-151: M15-PBR 真实材质母库 A（8 张 1024×1024 无缝建筑石木瓦泥原图）

## 目标
彻底终结 [pbr_craft.py](../../../packages/assets-gen/blender/pbr_craft.py) 里「数学正弦波糊状白噪点」导致的建筑塑料感！由你使用 **Codex 内置文生图** 制作 **8 张真正电影级、写实手绘风（AoE IV / Manor Lords 质感）的 `1024×1024` 无缝平铺（Seamless Tileable）PBR 材质母图**，让全仓建筑与奇观一键获得真实石砖色差、凿痕风化、木纹与瓦片层次。

## 独占文件边界（严禁修改范围外文件）
- 仅新增：
  - `packages/assets-gen/textures/materials/masonry.png`
  - `packages/assets-gen/textures/materials/stone.png`
  - `packages/assets-gen/textures/materials/granite.png`
  - `packages/assets-gen/textures/materials/marble.png`
  - `packages/assets-gen/textures/materials/porphyry.png`
  - `packages/assets-gen/textures/materials/plaster.png`
  - `packages/assets-gen/textures/materials/wood.png`
  - `packages/assets-gen/textures/materials/shingle.png`
- **严禁**修改 `pbr_craft.py`、`common_utils.py`、任何 `.glb` 或其他线程文件；不要 `git commit`。

## 8 张材质工艺规格（全部 `1024×1024` PNG，正交平拍、均匀漫反射棚光、无方向投影、无缝平铺）
**极关键的着色说明**：因为 `pbr_craft.py` 会把这些图与模型顶点色 `Pigment` 相乘染色，所以每张图必须**保持自然明亮中性基调（避免整体死黑，但砖缝/裂缝/木缝必须有清晰深色对比，且保留丰富的局部微色差如冷暖石块、微苔、灰浆与风化斑驳）**！
1. **`masonry.png`**：中世纪风化砍削灰白/暖灰条石砌墙（每块条石有微妙暖灰/冷灰/微赭色差、手工凿痕、细碎崩角、深色凹陷石灰砂浆缝、极淡雨渍与微小苔痕，严禁卡通泡沫圆角砖！）。
2. **`stone.png`**：天然粗粝石灰岩/城防块石表面（自然节理裂纹、岩石晶粒、风化坑点与冷暖矿物色差）。
3. **`granite.png`**：厚重粗凿花岗岩/寒岩城基石材（深浅矿物颗粒、锐利凿面、裂隙与微弱湿气风化）。
4. **`marble.png`**：帝王象牙白脉纹大理石砌板（柔和金灰石脉、细腻抛光感、精细板缝与微弱古老包浆）。
5. **`porphyry.png`**：拜占庭/罗马帝王紫斑岩板（中性偏浅紫灰底便于染色、细腻白色矿物斑晶与天然石脉）。
6. **`plaster.png`**：中世纪风化抹灰白墙（手工泥刀起伏痕、细密干裂纹、局部微弱暖土风化与剥落感）。
7. **`wood.png`**：砍削风化古橡木梁与木板拼接（丰富木纹年轮纤维、木节、板缝暗影与自然陈年包浆，偏浅暖木色便于叠加各文明木色）。
8. **`shingle.png`**：手工劈裂中世纪交错叠置木瓦/石板瓦（每片瓦有清晰木纹/石纹、微妙深浅色差、瓦底深暗叠压阴影与细微绿苔）。

## 无缝平铺后处理与肉眼自检（必须执行）
- 每张图生成后用 Python/PIL（或 numpy）缩放到精确 **`1024×1024` RGB PNG**，若边缘有轻微接缝，用四向偏移（offset 50%）+ 柔羽化混合修复确保 **100% 无缝平铺零接缝**（可拼 2×2 临时检查并删除临时文件）。
- 肉眼查看 8 张成图确认锐利写实、无透视畸变、无大块明暗阴影、无文字水印，完成后简洁汇报 8 张尺寸与质感验收结果。
