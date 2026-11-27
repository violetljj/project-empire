# TASK-095 — Blender 5.3.0 地图叙事地标道具包（5 件轻量精品）

> **负责线**：Codex 3  
> **文件写入边界（严格零重叠）**：
> - `packages/assets-gen/blender/gen_m10_map_landmarks.py`（新建）
> - `packages/assets-gen/src/**`（注册 5 件新 prop 资产）
> - `packages/client/public/assets/models/props/*.glb`
> - `packages/client/public/assets/icons/props/*.png`
> - `packages/client/public/assets/manifest.json`
> - 严禁修改 `packages/sim/**` 或 `packages/client/src/**`。

---

## 1. 背景与目标

为了让大地图告别“空旷草坪 + 随机单调贴图”，具备《帝国时代 IV》级别的历史山河叙事感与高辨识度微生态，需要用本地 **Blender 5.3.0** (`F:\SteamLibrary\steamapps\common\Blender\blender.exe`) 批量精雕 **5 件超轻量、风格统一的地图叙事环境道具**，供前端 `InstancedMesh` 合批铺设在古驿道、神圣遗址、高地崖边、林缘过渡带和跨河渡口。

---

## 2. 5 件新资产规格清单（严格低面预算 + 风格化 PBR 切面）

所有模型严格遵循 `AGENTS.md` 第 3 节 Blender 5.x API 规范（底面几何中心 `(0, 0, 0)`、`export_yup=True`、Principled BSDF 5.x 端口名、无 `use_auto_smooth`、`category: 'prop'`、环境道具可不含 `MAT_TEAM_COLOR`），并且控制低三角面数以支持 `224×224` 大图千级实例合批：

| 资产 ID | 中文名 | 预算上限 | 尺寸参考 (m) | 美术造型与叙事细节 |
| :--- | :--- | :---: | :---: | :--- |
| `prop_waystone_milestone` | 古道石碑路标 | ≤ 900 tris | `0.42 × 1.15 × 0.42` | 风化粗凿方尖石碑 + 石质阶座 + 顶部微斜防雨石帽 + 碑面浅刻方向符纹与青苔底座，沿古驿道与岔路口矗立，辨识度极高 |
| `prop_ancient_ruins` | 古迹断柱残垣 | ≤ 1,600 tris | `1.35 × 1.35 × 1.15` | 2 根高低错落的凹槽石柱（1 根齐腰折断、1 根残留柱头横梁）+ 倾倒石鼓 + 底座散落碎石与藤蔓绿苔，环绕神圣遗址与王座高台营造千年古国沧桑感 |
| `prop_cliff_outcrop` | 高地崖岩露头 | ≤ 1,100 tris | `1.45 × 1.05 × 1.10` | 多层斜叠的风格化风化岩块（硬朗折面 + 暖灰/褐铁岩层色差 + 顶部薄苔），贴合高程陡坡与山脊线，彻底打破网格地形生硬感 |
| `prop_hedgerow_bush` | 林缘倒木灌木丛 | ≤ 1,200 tris | `1.25 × 0.65 × 0.95` | 蓬松多簇深浅层次风格化灌木丛 + 半埋苔藓枯树干 + 零星野花/红果点缀，铺在森林边缘与草原过渡带，自然柔和林缘轮廓 |
| `prop_stone_arch_bridge` | 古石拱桥 | ≤ 2,200 tris | `2.60 × 0.95 × 1.65` | 中世纪单拱石砌拱桥（楔形拱券石、石砌护栏矮墙、两端石阶引道、铺石桥面、桥墩微湿苔痕），架设在古驿道跨越浅滩渡口处，史诗感远超简陋木桥 |

---

## 3. 制作与验收流程（极速精准，达标即交付）

1. 复用 `packages/assets-gen/blender/common_utils.py` / `pbr_craft.py` 风格化 PBR 材质工艺，确保色温、饱和度与粗糙度和现有 M9/M10 地形及建筑浑然一体（不要塑料感或过暗死黑）。
2. 在 `packages/assets-gen/src/asset-catalogue.ts`（或相应注册表）中注册这 5 个 `prop_*` ID，然后运行增量构建与批量审片：
   - `pnpm assets:build --only prop_waystone_milestone,prop_ancient_ruins,prop_cliff_outcrop,prop_hedgerow_bush,prop_stone_arch_bridge --skip-previews`
   - `pnpm assets:inspect --id prop_waystone_milestone,prop_ancient_ruins,prop_cliff_outcrop,prop_hedgerow_bush,prop_stone_arch_bridge`
3. 审片自查（确认接地严密、轮廓剪影锐利清晰、材质立体通透、无浮空/翻转），若个别不满意精修一次即可。
4. 必跑验收全绿：
   - `pnpm assets:validate`（全部 `138/138` GLB 100% PASS）
   - `pnpm data:lint --strict`
   - `pnpm --filter @empire/assets-gen exec tsc --noEmit`
