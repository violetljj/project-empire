# TASK-152: M15-PBR 真实材质母库 B（8 张 1024×1024 无缝琉璃/金属/甲胄/布革原图）

## 目标
彻底消除兵种铠甲、金属屋顶、琉璃瓦、衣袍皮革的“模糊正弦噪点与塑料感”！由你使用 **Codex 内置文生图** 打造 **8 张电影级写实手绘风（AoE IV 质感）`1024×1024` 无缝平铺 PBR 材质母图**，用于升级 `pbr_craft.py` 全库金属、铠甲、琉璃与布革质感。

## 独占文件边界（严禁修改范围外文件）
- 仅新增：
  - `packages/assets-gen/textures/materials/glazed_tile.png`
  - `packages/assets-gen/textures/materials/cast_iron.png`
  - `packages/assets-gen/textures/materials/steel.png`
  - `packages/assets-gen/textures/materials/gilt_bronze.png`
  - `packages/assets-gen/textures/materials/mail.png`
  - `packages/assets-gen/textures/materials/lamellar.png`
  - `packages/assets-gen/textures/materials/cloth.png`
  - `packages/assets-gen/textures/materials/leather.png`
- **严禁**修改 `pbr_craft.py`、`common_utils.py`、任何 `.glb` 或其他线程文件；不要 `git commit`。

## 8 张材质工艺规格（全部 `1024×1024` PNG，正交平拍、均匀漫反射棚光、无方向投影、无缝平铺）
**极关键的着色说明**：`pbr_craft.py` 会把这些贴图与模型顶点色 `Pigment` 相乘，因此每张图须保持**干净明亮中性底色（局部暗缝/沟槽深邃清晰，金属/布料保留细微真实冷暖微色差与风化细节，整体不要死黑）**！
1. **`glazed_tile.png`**：东方/地中海经典筒瓦琉璃屋面（柔和中性浅灰白釉面便于染蓝/绿/红/金、清晰凹凸瓦陇与瓦当叠压线、釉面细微冰裂开片与瓦沟微尘）。
2. **`cast_iron.png`**：中世纪工业铆接锻铁钢板（锤打微坑纹理、整齐圆形铆钉排与拼接铁板缝、边缘微磨损亮痕、缝隙微弱暖锈包浆）。
3. **`steel.png`**：骑士战甲拉丝锤锻钢板（精致金属细拉丝、细微战损划痕与锤印、轻度油润变化与亮边质感）。
4. **`gilt_bronze.png`**：古典錾刻浮雕鎏金青铜装饰面（精致古典卷草/几何浮雕压花、凹陷处深色氧化包浆与极淡微铜绿、凸面柔和金属亮泽，偏浅金白中性底）。
5. **`mail.png`**：极清写实中世纪铆接锁子甲（立体交错金属铁环、每个铁环清晰有亮脊与环间深黑镂空暗影，彻底取代模糊白波点！）。
6. **`lamellar.png`**：东方式/拜占庭叠片札甲（紧密交叠的矩形圆角金属甲片、甲片边缘高光与叠压暗影、精致丝绦穿绳编结孔洞细节）。
7. **`cloth.png`**：中世纪厚重粗织亚麻/斜纹毛呢布料（清晰细密经纬织线、自然纤维粗细变化与极柔和织物肌理，偏浅米白中性底便于染任何布色）。
8. **`leather.png`**：古旧战具压花鞍革（自然皮革粒面毛孔、轻微折痕磨损浅边、细腻缝线与皮质厚重感，偏浅暖褐中性底便于染深棕/黑/红革）。

## 无缝平铺后处理与肉眼自检（必须执行）
- 每张图生成后用 Python/PIL（或 numpy）确保精确 **`1024×1024` RGB PNG** 且 **100% 四向无缝平铺零接缝**（offset 50% 检查并柔化接缝，不留临时文件）。
- 肉眼审阅 8 张成图确认锐利、无透视畸变、无大面积阴影、无文字水印，简洁回报 8 张成图验收结果。
