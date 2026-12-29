# 单位顶点动画贴图预研

## 桌面人物：西欧村民双人版

[作者入口](../blender/v2/authoring/sources/field-workers/build.py) 将造型、工种、负重分开。男版从高密度曲面提炼轮廓和法线；女版以已提炼的 `linen.npz` 和对应桌面作者 GLB 的材质为输入，不从运行目录反推。两版共享腕部握点、步幅时钟和动作语义，不要求肩宽、衣摆或腿形相同。实例按实体 ID 稳定选型，缺少配对文件时保留原单位。不是新增两种模拟单位。

```powershell
$source = 'packages/assets-gen/blender/v2/authoring/sources/field-workers'
python -B "$source/build.py" --check  # 临时重建并逐件比对，不发布
python -B "$source/build.py"          # 更新作者源；仅动作变化且已有造型中间件时可加 --motion-only
$ids = 'v2_villager_west_europe_man,v2_villager_west_europe_woman'
pnpm assets:build --only $ids
pnpm assets:validate --only $ids
```

工具：Python（NumPy、SciPy、Pillow）与 Blender 5.3.1（可用 `--blender` 指定）。`--only man` / `--only woman` 单件制作，`--studio` 另存可编辑男版母模和审片图。中间件默认在 `tmp/field-workers`，可用 `EMPIRE_WORKER_STAGE` 隔离。同一工种变更应重烘两版。

GLB 为单面绑定网格；实际动作直接在顶点上创作，不在 GLB 伪造骨骼轨道。校验器对照作者侧的逐帧量化前包围盒、分块前顶点摘要、法线文件和背部挂点。每人 8 段、546 帧；步行按位移推进，采集按当前工种选斧、镐或空手，建造用锤。背负按实际资源和容量分三档，挂点来自胸背表面的刚体拟合。验收应看空手出发、首次采集、加量、返程、交货、空手再出发，不能只看单帧摆拍。

## 早期实验

Blender 5.3.0 以 30 fps 采样桌面 GLB 的原始动画。每个单位目录包含位置贴图、八面体法线贴图、`vat.json` 和审片卡。卡片每个动作有三个时间点，左图是 Blender 原骨骼姿势，右图是从磁盘读取 PNG 后插值出的姿势，机位、材质和尺度一致。

| 单位 | GLB 顶点 | 帧数 | 贴图尺寸 | 两张 PNG | GPU 纹素数据 | 烘焙帧最大位置误差 | 采样区间中点最大位置误差 |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| [村民](results/villager/review.png) | 24,298 | 280 | 4096 × 1680 | 35.82 MB | 78.75 MiB | 0.0111 mm | 43.57 mm |
| [长矛兵](results/spearman/review.png) | 22,580 | 205 | 4096 × 1230 | 24.57 MB | 57.66 MiB | 0.0128 mm | 19.68 mm |
| [骑士](results/knight/review.png) | 46,637 | 215 | 4096 × 2580 | 36.11 MB | 120.94 MiB | 0.0259 mm | 43.94 mm |

村民有 `idle`、`walk`、`gather`、`build`、`attack`、`death`。长矛兵和骑士的 GLB 各有 `idle`、`walk`、`attack`、`death`。GPU 体积按 `Rgba16Uint` 位置加 `Rg16Uint` 法线的纹素字节数计，三单位合计 257.34 MiB。

烘焙帧逐点验证了 PNG 回读，三个单位的最大法线误差均小于 0.0038°。表中位置误差另外检查了每个相邻采样区间的中点，覆盖时间插值。村民和长矛兵在中点分别有 291/6,657,652、86/4,538,580 个顶点–时间样本的法线偏差超过 90°。两者最坏样本对应三角形面积分别约 0.000684 和 0.000444 mm²。骑士的中点最大法线偏差为 39.62°，9/9,840,407 个样本超过 10°。完整分布计数、顶点 ID、时间和三角形面积见各单位 `vat.json`。

村民复测 60 fps 后，区间中点最大位置误差从 43.57 mm 降到 27.82 mm，两张 PNG 从 35.82 MB 增至 63.85 MB。最坏中点法线偏差仍有 177.14°。归档贴图采用 30 fps。

默认循环轨的源姿势首末顶点完全重合。硬切 `idle` 终点到 `walk` 起点会让最远顶点移位 343、351、219 mm，分别对应村民、长矛兵、骑士。`walk` 终点硬切 `attack` 起点最大移位 344、352、219 mm。`death` 单次播放并保持片尾。原轨之间的差值记录在 `transitionSnapFromEndToStart`，切换时使用当前姿势到目标动作的交叉淡入。

## 重现

在仓库根目录执行。先复用桌面资产转换生成保留原始索引顺序的 GLB，再让 Blender 烘焙和出卡。

```powershell
pnpm exec tsx tools/desktop-assets/src/convert.ts --only villager,spearman,knight
$vatBlender = $env:BLENDER_BIN
if (!$vatBlender) { $vatBlender = 'F:\SteamLibrary\steamapps\common\Blender\blender.exe' }
foreach ($model in 'villager', 'spearman', 'knight') {
    & $vatBlender --background --factory-startup --threads 4 --python-exit-code 1 `
        --python packages/assets-gen/blender/vat_bake.py -- `
        "crates/empire-client/assets/models/units/$model.glb" `
        --output "packages/assets-gen/vat/results/$model"
    if ($LASTEXITCODE) { throw "VAT bake failed for $model" }
}
```

临时 GLB 给每个源 primitive 顶点附一个精确 ID。Blender 导入时关闭顶点合并，烘焙前检查所有源 ID 各出现一次，再用 ID 回填 atlas。这一步同时保留不同材质 primitive 之间的顶点重复。`sourceSha256` 绑定这份顶点顺序，`primitives` 记录原 GLB 的 node、mesh、primitive、position accessor 和顶点偏移。

## Bevy 着色器约定

- 将 VAT primitive 挂在单位实体根节点下，保留匹配 GLB primitive 的索引、UV 和材质。把 `vertexOffset + primitiveLocalIndex` 写成一条 `Uint32` 顶点属性，跟随任何网格重排。着色器从该属性读取 ID，合批后的 `@builtin(vertex_index)` 含网格分配偏移。VAT 已经处于资产根空间（+Y 朝上、+Z 朝前），采样后应用单位实体到世界的变换。
- PNG 是逐通道线性 16 位整数。位置的 RGB 三通道按 `bounds.min + (encoded / 65535) * (bounds.max - bounds.min)` 还原。法线从 Gray/Alpha 取两通道并按八面体解码，上传时保留两路整数原值。禁用色彩转换和预乘。每个顶点 ID 的 texel 是 `x = vertexId % width`、`y = floor(vertexId / width) * totalFrames + atlasFrame`，同一列组的帧相邻，有利于文件压缩。
- `clips[].firstFrame` 和 `frameCount` 对应 atlas 的逻辑帧。样本时间从 0 秒起，最后一个样本固定在源动作真实结束时间，所以最后一个采样间隔可能短于 `1/fps`。逐帧解码端点法线，再对三维向量插值和归一化。普通播放每顶点 4 次 `textureLoad`，两个动作混合期间最多 8 次。
- 随 VAT 使用原 GLB 法线贴图时，可逐帧烘焙切线，或在片元阶段从变形位置与 UV 的导数重建切线空间。裁剪与视锥剔除使用 `bounds` 覆盖所有动作。单个高细节骑士共有 46,637 顶点，2,000 个同模实例为约 9,327 万顶点，GPU 预算还取决于 LOD 和可见实例数。

完整 WGSL 在 [vat.wgsl](vat.wgsl)，包含尾段采样、循环和切换。对单个顶点读取一帧的位置与法线如下，主绘制和阴影流程可复用同一姿势。

```wgsl
fn vat_read(vertex_id: u32, frame: u32) -> VatPose {
    let x = vertex_id % vat_atlas.width;
    let y = (vertex_id / vat_atlas.width) * vat_atlas.total_frames + frame;
    let texel = vec2<i32>(i32(x), i32(y));
    let xyz = vec3<f32>(textureLoad(vat_position, texel, 0).xyz) / 65535.0;
    let normal = vat_oct_decode(textureLoad(vat_normal, texel, 0).xy);
    return VatPose(vat_atlas.position_min + xyz * vat_atlas.position_span, normal);
}
```

已用 Chrome WebGPU 编译参考着色器并运行一次整数纹理采样。两帧位置在 0 和 1 之间插值后 GPU 读回 X 为 0.5，解码归一化法线后 Z 为 1。Bevy 的 2,000 单位材质、绘制和动画吞吐还需由 TASK-218 实测。

## 桌面单网格 VAT

桌面 VAT 单位按原 primitive 和顶点顺序拼接索引，保留蒙皮和动作。单面材质下只为原标记为双面的三角形追加反绕序几何。背面的蒙皮权重和贴图坐标与正面一致，法线反向并翻转切线手性。

底色、法线和 ORM 共用图集布局，默认最高保留原纹素密度的 75%，每块留 16 纹素采样边。使用第二套 UV 的烘焙 AO 另有紧凑图集。底色 Alpha 保留纹章和鬃毛的裁切，ORM 的 Alpha 承载 glTF 高光强度。

`MAT_VAT_ATLAS` 的 `COLOR_0.r` 为阵营色遮罩。原 `MAT_TEAM_COLOR` 的三角形为 `1`，其余为 `0`。VAT 的唯一绑定将 `teamColorAttribute` 设为 `COLOR_0.r`，`vertexOffset` 设为 `0`。

转烘时，源目录需包含 `vat/<id>/vat.json`。已有 VAT 贴图齐全且原 GLB 哈希相同的情况下，脚本可以直接展开背面采样并复用原正面采样。审片对比使用相同动作时刻、镜头、光照和阵营色。

```powershell
blender -b -t 3 --python-exit-code 1 --python packages/assets-gen/vat/single_mesh.py -- --source "<原目录>" --output "<产物目录>" v2_villager_west_europe
blender -b -t 5 --python-exit-code 1 --python packages/assets-gen/vat/review_single_mesh.py -- --before "<原目录>" --after "<产物目录>" --output "<审片目录>" v2_villager_west_europe
```

## 编队动作

`regiment_clips.py` 在单网格单位的原骨架上追加动作。`--models` 指向还未加入编队动作且含匹配 VAT 的单网格目录。`--references` 指向合图前的装备 GLB，脚本用它定位枪杆，并从苍穹轻骑旗手取旗面与纹章来制作苍穹长枪、重骑的旗手。

```powershell
blender -b -t 3 --python-exit-code 1 --python packages/assets-gen/blender/v2/regiment_clips.py -- --models "<单网格输入>" --references "<原装备 GLB>" --output "<产物目录>" v2_spearman_west_europe v2_knight_west_europe
blender -b -t 4 --python-exit-code 1 --python packages/assets-gen/blender/v2/regiment_review.py -- --models "<产物目录>" --output "<审片目录>" brace charge recoil
```

已有 VAT 的单位只重采样新增动作，并按新的全动作包络重新编码旧位置帧。新旗手会烘焙全部动作。审片卡直接从产出的 VAT 贴图解码。
