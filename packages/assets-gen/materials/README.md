# 共享实拍材质库

TASK-237 首批审片。石、灰泥、木、茅草、瓦、金属、布、地表和叠加层共 30 种。在 Blender 5.3 的同一组黄金时刻光照下，所有材质按游戏瓦片尺度同时铺到球体和方板上。

已核验 98 张 PNG 的尺寸和数据通道、两张装饰带的 U 向接缝，以及 Blender 5.3 导出的粗砌石和两套装饰带。三个 glTF 材质均包含底色、法线与共用 ORM，粗砌石另带正确的纹理重复倍率。顶点色磨损、烘焙 AO、曲率和叠加层在 Blender 节点中已一并接通。

| 送审件 | 查看与制作入口 |
| --- | --- |
| 共享材质 | [30 种材质球总览](previews/overview.jpg) · [材质名称、色调与平铺尺度](catalogue.json) · [逐条许可](LICENSES.md) |
| 圣盾王国装饰带 | [24° 侧光母版审片](previews/trim_west_europe_bands.jpg) · [底色](trims/west_europe/basecolor.png) · [法线](trims/west_europe/normal.png) · [ORM](trims/west_europe/orm.png) · [条带尺寸与 UV](trims/west_europe/layout.json) |
| 苍穹汗国装饰带 | [24° 侧光母版审片](previews/trim_steppe_nomad_bands.jpg) · [底色](trims/steppe_nomad/basecolor.png) · [法线](trims/steppe_nomad/normal.png) · [ORM](trims/steppe_nomad/orm.png) · [条带尺寸与 UV](trims/steppe_nomad/layout.json) |
| 九条重做装饰带 | [Blender 雕刻母版](trims/relief_masters.blend) · [圣盾高度](trims/west_europe/height.png) · [苍穹高度](trims/steppe_nomad/height.png) |
| 文明设定 | [两页设定和制作要点](../../../docs/art/civs/REVIEW.md) |

## 纹理合同

以下尺寸描述现有共享库，不限制雕刻、扫描、源图和试烘精度。换运行规格时按[桌面美术预算](../../../docs/ASSET_PIPELINE.md#桌面美术预算)复核设备、显存、加载与实机效果。

- `shared/<id>/` 提供 2048 × 2048 RGB PNG。`basecolor.png` 以 sRGB 读，`normal.png` 采用切线空间 OpenGL `+Y`，`orm.png` 以线性色读，红、绿、蓝依次为 AO、粗糙度、金属度。苔藓和泥垢另有线性灰度 `mask.png`。
- `catalogue.json` 的 `repeat_tiles` 为一次平铺在 U、V 上各占的瓦片数，1 瓦片对应 1 Blender 米。Poly Haven 条目沿用源实测幅面，四项单张照片条目按纹理可见尺度设定平铺大小。源图和输出尺度可在许可表逐项核对。
- 色彩以单个材质的中位色和通用冷暖光照分开处理，阴影色由灯光产生。两种灰瓦的底色逐像素为中性灰。旧铜的裸露与铜绿区域分别使用不同粗糙度和金属度。
- 每张装饰带有八条水平条带。相邻条带各有 16 像素扩边。沿 U 重复，V 取 `layout.json` 指定区段。条带实际宽高分别取 `repeat_u_tiles` 和 `height_tiles`。`rect_px_top_left` 的右、下边界为开区间。用 Blender UV 时直接取 `uv_v_range_blender_bottom_up`。
- 按审片名单重做西欧 5 条和草原 4 条。先在 Blender 雕刻真实截面、托齿、隅石、绳股及缝线，再用 Cycles 从雕刻体投射到平面。切线法线保留几何，再覆盖实拍微纹理。真实 AO 写入 ORM 红通道，`height.png` 写入雕刻高度。每条的高度解码范围见 `height_range_tiles`，保留条带的高度区域为零。
- 西欧四条石作用半米宽的方整石作底，弱化底色起伏与细碎法线，给浮雕留出明暗层次。草原四条按同一灯位审视绳股、卷毡、门带和梁绳扎。审片卡以 24° 侧光渲染母版，读得到实际遮挡和投影。
- 建筑装饰带承载文明强调色。单位罩袍、盾面与队旗用独立 `MAT_TEAM_COLOR` 区域，文明图案单独做贴花。

第二轮自检中，西欧石作底色三通道平均值的 P95–P05 从 82.3 降到 20.7（满量程 255），四条实烘峰值为 4.89–5.70 cm。草原四条实烘峰值为 3.62–4.49 cm。两组 ORM 红通道的 P1 为 0.15–0.42。毡门带加宽折肩后，切线法线 R/G 偏离中性超过 12（满量程 255）的像素比例从 6.1% 增至 26.6%。 [毡门带同光位前后对照](previews/trim_steppe_nomad_refinement.jpg)

卷毡将两端封盖与圆弧表面的平滑法线分开，并融合实拍底纹的循环边。重烤后卷毡 U 首末列的切线法线一致。用 `render_trim_review.py -- --light-from-right` 可以从反向 24° 侧光复核实体投影。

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
& 'F:/SteamLibrary/steamapps/common/Blender/blender.exe' --background --factory-startup -t 2 --python-exit-code 1 --python packages/assets-gen/materials/blender/bake_trims.py -- --masters "$PWD/packages/assets-gen/materials/trims/relief_masters.blend"
uv run --with Pillow --with numpy python packages/assets-gen/materials/build_trims.py west_europe steppe_nomad
& 'F:/SteamLibrary/steamapps/common/Blender/blender.exe' --background --factory-startup -t 2 --python-exit-code 1 --python packages/assets-gen/materials/blender/render_previews.py
& 'F:/SteamLibrary/steamapps/common/Blender/blender.exe' --background --factory-startup -t 2 --python-exit-code 1 --python packages/assets-gen/materials/blender/render_trim_review.py -- --threads 2 west_europe steppe_nomad
uv run --with Pillow python packages/assets-gen/materials/review_board.py
```

带 `trims/<archStyle>/recipe.json` 的文明可用 `bake_trims.py -- --expansion <archStyle>` 烘焙整张贴图，再把同一文明 ID 传给 `build_trims.py` 与 `render_trim_review.py`。
