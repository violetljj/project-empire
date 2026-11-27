# TASK-112: M11-W2 Blender 5.3.0 文化生态与地标资产总厂（8 件 PBR 高模 + 图标 → 160/160 GLB）

- **负责人**：Codex 2（Blender 5.3.0 美术管线，本机路径 `F:\SteamLibrary\steamapps\common\Blender\blender.exe`）
- **前置契约（已落地并编译通过）**：
  - `packages/data/src/packs/base/entities/nature.ts` 已注册 `bamboo_grove`（翠竹林）与 `sakura_tree`（绯樱树）
- **严格文件写入边界（零重叠）**：
  - 仅允许修改/新增：
    - `packages/assets-gen/blender/gen_m11_cultural.py` + 拆分模块 `m11_flora.py`, `m11_cultural_props.py`（每文件 `≤ 450` 行）
    - `packages/assets-gen/src/{asset-catalogue.ts,build-assets.ts}`
    - `packages/client/public/assets/{models/**,icons/**,manifest.json}`
    - `packages/assets-gen/previews/**`
  - **严禁触碰**：`packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`packages/client/src/**`。

---

## 核心交付：8 件极具东方/欧陆/沙海/北欧辨识度的 Blender 5.3.0 精品资产

全部遵循 Blender 5.3.0 API（Principled BSDF 5.x 端口名、Apply Transform 底面中心在 `(0,0,0)`、`export_yup=True`、风格化 PBR 材质、配套 128×128 透明背景高清图标），全库从 **152 件安全增补至 160 件 GLB**：

### A. 2 种可采伐文化特色林木（`models/nature/`，分类 `resource`，面数 `≤ 2,400 tris`）
1. **`bamboo_grove`**（翠竹林，`models/nature/bamboo_grove.glb` + `icons/bamboo_grove.png`）
   - 7–9 根微弯挺拔的翠绿竹竿成簇而生，每根具清晰的竹节凸环与黄绿→青翠渐变，中上部错落舒展轻盈分层竹叶冠群，根部配青苔碎石土丘；游戏俯视镜头下极具江南水墨竹林辨识度。
   - **尺寸参考**：底盘 `~1.0×1.0m`，总高 `~3.2–3.6m`（与 `pine_tree`/`oak_tree` 体量协调）。
2. **`sakura_tree`**（绯樱树，`models/nature/sakura_tree.glb` + `icons/sakura_tree.png`）
   - 深褐苍劲微倾的古樱主干与分叉枝桠，顶冠为多层次蓬松云团状浅绯粉/樱白/暖桃红花簇，根部泥土点缀数瓣落樱花瓣；与绿色橡树/松树形成极致视觉反差。
   - **尺寸参考**：底盘 `~1.1×1.1m`，冠幅 `~2.1m`，总高 `~3.0–3.3m`。

### B. 6 件文化叙事地标道具（`models/props/`，分类 `resource`，供 `MapScenery` 合批散射）
3. **`prop_chinese_archway`**（江南石木牌坊，`models/props/prop_chinese_archway.glb` + icon，`≤ 2,400 tris`）
   - 四柱三间雕刻石础+朱漆梁枋+黛青筒瓦飞檐歇山顶，带镂空花窗与屋脊兽吻；尺寸约 `2.4 × 2.7 × 0.85m`。
4. **`prop_torii_gate`**（朱红明神鸟居，`models/props/prop_torii_gate.glb` + icon，`≤ 2,200 tris`）
   - 经典日式朱漆鸟居，双立柱带黑石龟腹底座、上翘黑色笠木顶梁、贯木与中央金字匾额；尺寸约 `2.1 × 2.4 × 0.65m`。
5. **`prop_stone_lantern`**（古社石灯笼，`models/props/prop_stone_lantern.glb` + icon，`≤ 1,200 tris`）
   - 六角青苔花岗岩台座、镂空火袋（内置温暖琥珀微发光核心 `Emission Strength ~1.4`）、翘角笠盖与宝珠顶；尺寸约 `0.65 × 1.45 × 0.65m`。
6. **`prop_desert_obelisk`**（沙海方尖碑，`models/props/prop_desert_obelisk.glb` + icon，`≤ 1,400 tris`）
   - 阶梯风化砂岩基座 + 细长锥形雕刻碑身 + 凹刻象形纹带 + 鎏金金字塔尖顶；尺寸约 `0.95 × 3.2 × 0.95m`。
7. **`prop_nordic_runestone`**（北欧符文石，`models/props/prop_nordic_runestone.glb` + icon，`≤ 1,400 tris`）
   - 厚重冰霜页岩直立石碑，刻有赭红/冰蓝双色盘蛇符文槽纹，碑肩覆积雪、脚下环绕苔藓冰岩；尺寸约 `0.95 × 2.3 × 0.55m`。
8. **`prop_bamboo_bridge`**（江南竹木拱桥，`models/props/prop_bamboo_bridge.glb` + icon，`≤ 2,200 tris`）
   - 典雅东亚单孔弧形竹木拱桥，桥面铺设横向竹木板，两侧设朱漆/翠竹雕栏与青石桥墩；**主跨严格沿 X 轴对齐**（与 `prop_stone_arch_bridge` 一致，方便 `MapScenery` 自动跨水拼桥），尺寸约 `2.8 × 1.15 × 1.35m`。

---

## 验收标准与必跑命令
1. 使用增量构建命令导出 8 件新资产并安全合并 `manifest.json`（不破坏原有 152 件）：
   ```bash
   pnpm assets:build --only bamboo_grove,sakura_tree,prop_chinese_archway,prop_torii_gate,prop_stone_lantern,prop_desert_obelisk,prop_nordic_runestone,prop_bamboo_bridge --skip-previews
   pnpm assets:validate
   pnpm data:lint --strict
   ```
   - 确认 `assets:validate` 全库 **160/160 GLB PASS**，`data:lint --strict` **0 Error · 0 Warning**（`bamboo_grove`、`sakura_tree` 模型与图标覆盖 100%）。
2. 生成至少 5 张审片卡（含实机镜头视角）：
   ```bash
   pnpm assets:inspect --id bamboo_grove
   pnpm assets:inspect --id sakura_tree
   pnpm assets:inspect --id prop_chinese_archway
   pnpm assets:inspect --id prop_torii_gate
   pnpm assets:inspect --id prop_nordic_runestone
   ```
3. 严守 `AGENTS.md` 红线：不修改其他模块代码、所有新增脚本 `≤ 450` 行、清理临时文件。
