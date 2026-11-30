# 共享实拍材质库

TASK-237 首批审片。石、灰泥、木、茅草、瓦、金属、布、地表和叠加层共 30 种。在 Blender 5.3 的同一组黄金时刻光照下，所有材质按游戏瓦片尺度同时铺到球体和方板上。

已核验 98 张 PNG 的尺寸和数据通道、两张装饰带的 U 向接缝，以及 Blender 5.3 导出的粗砌石和两套装饰带。三个 glTF 材质均包含底色、法线与共用 ORM，粗砌石另带正确的纹理重复倍率。顶点色磨损、烘焙 AO、曲率和叠加层在 Blender 节点中已一并接通。

| 送审件 | 查看与制作入口 |
| --- | --- |
| 共享材质 | [30 种材质球总览](previews/overview.jpg) · [材质名称、色调与平铺尺度](catalogue.json) · [逐条许可](LICENSES.md) |
| 圣盾王国装饰带 | [黄金时刻预览](previews/trim_west_europe_bands.jpg) · [底色](trims/west_europe/basecolor.png) · [法线](trims/west_europe/normal.png) · [ORM](trims/west_europe/orm.png) · [条带尺寸与 UV](trims/west_europe/layout.json) |
| 苍穹汗国装饰带 | [黄金时刻预览](previews/trim_steppe_nomad_bands.jpg) · [底色](trims/steppe_nomad/basecolor.png) · [法线](trims/steppe_nomad/normal.png) · [ORM](trims/steppe_nomad/orm.png) · [条带尺寸与 UV](trims/steppe_nomad/layout.json) |
| 文明设定 | [两页设定和制作要点](../../../docs/art/civs/REVIEW.md) |

## 纹理合同

- `shared/<id>/` 提供 2048 × 2048 RGB PNG。`basecolor.png` 以 sRGB 读，`normal.png` 采用切线空间 OpenGL `+Y`，`orm.png` 以线性色读，红、绿、蓝依次为 AO、粗糙度、金属度。苔藓和泥垢另有线性灰度 `mask.png`。
- `catalogue.json` 的 `repeat_tiles` 为一次平铺在 U、V 上各占的瓦片数，1 瓦片对应 1 Blender 米。Poly Haven 条目沿用源实测幅面，四项单张照片条目按纹理可见尺度设定平铺大小。源图和输出尺度可在许可表逐项核对。
- 色彩以单个材质的中位色和通用冷暖光照分开处理。只调整底色的曝光及色偏，并为刨光木等表面压低现代涂饰的高光。阴影色由灯光产生。
- 每张装饰带有八条水平条带。相邻条带各有 16 像素扩边。沿 U 重复，V 取 `layout.json` 指定区段。条带实际宽高分别取 `repeat_u_tiles` 和 `height_tiles`。`rect_px_top_left` 的右、下边界为开区间。用 Blender UV 时直接取 `uv_v_range_blender_bottom_up`。
- 石檐、四叶浅刻、木札、绳扎与织纹是项目自身图案。三张图共用同一套条带版式，形状落在法线里，AO 和粗糙度跟随材料变化。两张装饰带用于建筑装潢，单位罩袍、盾面与队旗在建模时走单独的 `MAT_TEAM_COLOR`。

## Blender 用法

在仓库根目录运行新生成器时，把本库 `blender/` 加入 Python 搜索路径。铺共享材质时给网格写瓦片单位的 UV，加载器用 `repeat_tiles` 换算。装饰带直接使用上述区间。

```python
from pathlib import Path
import sys

sys.path.insert(0, str(Path("packages/assets-gen/materials/blender").resolve()))
from material_library import material

wall.data.materials.append(material("stone_rough"))
cornice.data.materials.append(material("west_europe"))
```

预览或烘焙时可用 `wear_attribute="wear"` 指定顶点色。R 为边缘磨损，G 为积土，B 为叠加层覆盖。`overlay="overlay_moss"` 或 `overlay="overlay_grime"` 使用库里的实拍叠加层。`baked_ao` 和 `baked_curvature` 接收灰度图路径，曲率以 0.5 为平面，`bake_uv_name` 指定模型自己的烘焙 UV。先把这些混合层烘成底色和数据贴图，再用标准 PBR 材质导出 glTF。

## 重建

在仓库根目录运行。`prepare.py` 核对源图校验和，可追加材质 ID 只处理指定项。装饰带读取处理完成的贴图。Blender 预览占两条 CPU 线程，排在有余量的时段运行。

```powershell
uv run --with Pillow --with numpy python packages/assets-gen/materials/prepare.py
uv run --with Pillow --with numpy python packages/assets-gen/materials/build_trims.py
& 'F:/SteamLibrary/steamapps/common/Blender/blender.exe' --background --factory-startup -t 2 --python-exit-code 1 --python packages/assets-gen/materials/blender/render_previews.py
& 'F:/SteamLibrary/steamapps/common/Blender/blender.exe' --background --factory-startup -t 2 --python-exit-code 1 --python packages/assets-gen/materials/blender/render_previews.py -- --trims --samples 24
uv run --with Pillow python packages/assets-gen/materials/review_board.py
```
