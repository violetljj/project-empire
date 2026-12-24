# TASK-237 · 共享实拍材质库

> **2026-12-19 核对**：[第二轮审片](../art/civs/REVIEW.md#第二轮审片艺术总设计师2026-12-01)已通过材质返修和西欧木作，石作四条当时未过。后续应核对这四项对应的成品及签收记录，不能把首轮三项材质返修重新派发。
>
> 以下保留原派发与阶段记录。后续制作按[桌面美术预算](../ASSET_PIPELINE.md#桌面美术预算)验收，旧面数和分辨率仅为原批次参考，不限制新资产。

状态：首批已审（见文末审片结论）；材质 3 项修改与装饰带重做进行中。负责人：Codex（资产管线）。审片：主代理（艺术总设计师）。依据：[ART_DIRECTION](../ART_DIRECTION.md) 第 6、11 节。

## 目标

为新画风建立全部资产共用的材质库，取代旧的 512px 笔刷图集。质量的上限主要由这一步决定。

1. **精选约 30 种 CC0 实拍 PBR 材质**，来源只用 Poly Haven、ambientCG 这类明确 CC0 的站点；每种在 `materials/LICENSES.md` 记录来源 URL、作者和许可。覆盖：
   - 石料 4 种：粗石、方整石、河卵石、石灰岩；
   - 灰泥与夯土 3 种；
   - 木材 4 种：原木、刨光木、旧木板、木瓦；
   - 茅草 2 种；
   - 瓦 3 种：红陶瓦、青灰瓦、石板瓦；
   - 金属 2 种：铁、铜；
   - 布料与毡 3 种；
   - 地表 6 种：草地、泥土路、碎石、沙、雪、悬崖岩面；
   - 苔藓与脏污叠加层各 1 种。
2. **统一处理**：
   - 色调统一到风格圣经的写实程度（以北极星图为准），去掉过饱和与偏色；
   - 统一真实尺度：每种材质写明一个平铺对应多少瓦片；
   - 贴图规格：底色、法线、ORM（环境光遮蔽、粗糙度、金属度），2048²，导出 PNG；KTX2 版本等主代理确定格式后再加。
3. **装饰带贴图（trim sheet）**：8 种建筑风格各做一张 2048² 的装饰带贴图，内容是檐口、门窗框、梁、雕饰条带，对应 `west_europe`、`steppe_nomad`、`east_asia`、`desert_oasis`、`nordic_viking`、`byzantine_med`、`meso_sun`、`ironforge_guild`。先做 `west_europe` 和 `steppe_nomad`，审过之后再做其余 6 种。
4. **材质球预览**：每种材质渲染一张球体加平面的预览图，统一用黄金时刻光照，拼成一张总览图交审。
5. **Blender 接入**：在 `packages/assets-gen` 里提供材质库加载函数，生成器按名称引用材质，例如 `material("stone_rough")`；同时支持顶点色磨损遮罩和环境光遮蔽与曲率叠加。

## 文件边界

- Allowed：`packages/assets-gen/materials/**`（新建）、`packages/assets-gen/blender/material_library.py`（新建）、本工单。
- Forbidden：现有生成器与已发布的 GLB（旧资产只当占位，不改）、`crates/**`。

## 验收

材质总览图、两张装饰带贴图和许可记录交主代理审片。通过后按工单格式提交并推送。

## 审片结论（艺术总设计师，2026-12-01）

详见 `docs/art/civs/REVIEW.md` 末尾。概要：
- TASK-238 两页设定通过，按四条修改：文明强调色不进阵营色槽，文明身份改用纹章形状表达；圣盾王国拉开明度层次，板岩用中性灰；苍穹汗国给每座建筑加深色结构锚点；罩袍和盾面面积要足够。
- TASK-237 材质库通过，修 3 项：`metal_copper` 去掉塑料感；`tile_slate` 和 `tile_blue_gray` 改为中性灰；单张照片近似出的 PBR 标为待替换。
- TASK-237 装饰带：西欧部分不通过，草原部分通过。9 条要改为"先建模、再烘焙"的标准做法重做，保留 6 条。
- TASK-239 可以开工，装饰带重做与它并行。

## 桌面同步与 KTX2 实测

`tools/desktop-assets` 将共享材质、八套装饰带和新版 GLB 的 PBR 贴图同步到桌面资产目录。底色与自发光使用 sRGB，法线、ORM、遮罩和高度使用线性格式。每张 PNG 有完整 mip 链的 BC7 + Zstd KTX2 对应项。桌面 `materials/catalogue.json` 和 `texture-formats.json` 同时记录两种路径。VAT 保留 16 位无损编码，供着色器逐点读取。

材质单独同步用 `pnpm --filter @empire/desktop-assets convert --materials-only`。Windows 首次编码会下载校验和固定的 DirectXTex 和 Khronos SDK 到本地缓存。`--validate` 只读验证已生成的模型。BC7 KTX2 以桌面贴图形式登记，GLB 中仍带普通 PNG，便于现有加载路径继续读取。

Bevy 0.20.1 和 RTX 5060 Laptop 上加载同一组 12 张 2048² 地表图。先预热，再每组启动三次，以「发起加载至 GPU 完成」的中位数为准。KTX2 实测上传 12 层 mip，PNG 使用默认加载器的单层回退路径。

| 后端 | KTX2 / PNG 加载中位数 | KTX2 / PNG wgpu 活跃分配 |
| --- | ---: | ---: |
| DX12 | 213.28 / 358.12 ms | 64.50 / 192.00 MiB |
| Vulkan | 218.31 / 512.51 ms | 64.03 / 192.00 MiB |

同组文件在磁盘上为 KTX2 55.17 MiB、PNG 102.85 MiB。WDDM 进程新增专用显存预留在 KTX2 两组均为 0，说明纹理装进了已有堆。PNG 在 DX12 和 Vulkan 分别新预留 256.00 与 322.26 MiB。 [原始采样](../../tools/desktop-assets/bench/ktx2-bevy-0.20.1.json)

```powershell
cargo build -p empire-client --features desktop-dev --example ktx2-probe --jobs 6
node tools/desktop-assets/src/measure-bevy.mjs target/debug/examples/ktx2-probe.exe crates/empire-client/assets 3
```
