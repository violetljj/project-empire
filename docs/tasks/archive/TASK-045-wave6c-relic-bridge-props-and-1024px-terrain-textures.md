# TASK-045: 3D 资产 Wave 6C（全库大一统）— 圣物/木桥/巨岩/花草精雕 + 6 张 1024×1024 高清 PBR 无缝地表贴图

- **负责线程**：Codex 3（场景生态道具 & 1024px 风格化高清地表纹理专家）
- **目标**：消灭全库最后 4 件旧版圣物/环境道具模型，并将全部 **6 张地表贴图升级为超细腻 1024×1024 手绘风格化无缝纹理**（告别 512px 近景模糊与重复感），让整个战场的地面、桥梁、巨岩、花簇与圣物箱都达到与 Wave 1–5 建筑单位完全统一的顶级画质！
- **严格文件边界（零重叠，3 路并行绝不互相踩踏）**：
  - 允许新增：`packages/assets-gen/blender/gen_wave6_world_props.py`
  - 允许修改：`packages/assets-gen/blender/gen_terrain.py`
  - 允许覆写输出：
    - `packages/client/public/assets/models/nature/relic.glb`
    - `packages/client/public/assets/models/props/prop_bridge_wood.glb`
    - `packages/client/public/assets/models/props/prop_rock_cluster.glb`
    - `packages/client/public/assets/models/props/prop_flowers_grass.glb`
    - `packages/client/public/assets/textures/{grass,dirt_path,cliff_rock,shallow_sand,meadow_flowers,snow}.png`
  - **严禁修改**：`packages/assets-gen/src/**`, `packages/assets-gen/blender/pbr_craft.py`, `packages/assets-gen/blender/gen_portraits.py`, `packages/assets-gen/.gitignore`, `packages/client/public/assets/manifest.json`, `packages/client/public/assets/icons/**`, 其余任何模型/源码！

---

## 1. 四件环境与圣物模型精雕（`gen_wave6_world_props.py`，支持 `--only`）

> 注意：`relic.glb` 归属 `nature/`，其余 3 件归属 `props/`；请让脚本传入 `models` 根目录（如 `packages/client/public/assets/models`）时自动按子目录输出到 `nature/relic.glb` 与 `props/prop_*.glb`（与 `gen_landscape.py` 一致！）。

1. **`relic`**（`resource`, `[0.9, 0.9]`, `expectsTeamColor: false`, 约 1,600–2,200 面）：
   - 华丽中世纪镂空雕金圣龛箱：红绒石座 + 四角金柱哥特尖拱盖 + 内部**暖金自发光圣光核心**（与 Bloom 完美共振，地图上一眼夺目！）。
2. **`prop_bridge_wood`**（`building_standard`, `[2, 2]`, `expectsTeamColor: false`, 约 4,200–5,800 面）：
   - 精致微拱形渡口原木桥：两侧厚石砌桥墩 + 微弧拼接粗木桥面（带铆钉铁带与微缝阴影）+ 对称雕木护栏立柱与斜撑 + 桥头微亮暖色小灯笼！
3. **`prop_rock_cluster`**（`resource`, `[1.4, 1.4]`, `expectsTeamColor: false`, 约 1,400–2,000 面）：
   - 多块高低错落的天然风化层理巨岩 + 底部碎石坡与柔和苔藓覆面纹理。
4. **`prop_flowers_grass`**（`resource`, `[1.0, 1.0]`, `expectsTeamColor: false`, 约 900–1,400 面）：
   - 丰盈优雅的立体草叶束 + 多色野花（金黄/柔白/浅蓝）层次花簇。

---

## 2. 6 张 1024×1024 风格化高清无缝地表贴图（`gen_terrain.py`）

将 `packages/assets-gen/blender/gen_terrain.py` 的分辨率从 `512` 升级至 **`1024×1024`**（Antigravity 已放宽 `checkPng` 接受 `≥512` 正方形 PNG），保留 100% 四边无缝平铺（周期噪声/双周期叠加），同时显著提升艺术表现力（低高频柔和笔触、无刺眼颗粒噪点、与 `scene-palette.ts` 暖日青绿基调完美和谐）：
1. `grass.png`：温润油画感多层青翠草甸，带微妙干湿斑驳与纤细草叶肌理；
2. `dirt_path.png`：压实暖褐乡间土道，嵌入细腻小砾石、浅车辙纹与柔和边缘土尘；
3. `cliff_rock.png`：清晰手绘风化灰褐岩层断理、裂隙阴影与缝隙点苔；
4. `shallow_sand.png`：细腻浅金暖沙 + 柔和风蚀/水波涟漪纹理，让《丝路绿洲》和浅滩极具高级感；
5. `meadow_flowers.png`：丰茂绿草底色上点缀克制雅致的星点小花与三叶草丛；
6. `snow.png`：冰清玉洁的阿尔卑斯压雪，带微蓝冷影起伏雪纹与零星冻岩透底，让《霜脊高地》更震撼！

---

## 3. 直接导出与校验命令

```powershell
& "F:\SteamLibrary\steamapps\common\Blender\blender.exe" --background --python packages/assets-gen/blender/gen_wave6_world_props.py -- packages/client/public/assets/models
& "F:\SteamLibrary\steamapps\common\Blender\blender.exe" --background --python packages/assets-gen/blender/gen_terrain.py -- packages/client/public/assets/textures --skip-previews
pnpm assets:validate
```

## 4. Non-Goals

- 严禁修改 `asset-catalogue.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore` 或 `packages/client/src/**`；严禁自行 `git commit`。
- 跑通以上导出与 `pnpm assets:validate`（83/83 PASS）后汇报 4 件模型指标与 6 张 1024×1024 贴图生成结果即可！
