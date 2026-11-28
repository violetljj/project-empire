# 《代号：帝国 (Project Empire)》美术与 Blender 5.3.0 资产管线合同（M15 版）

## 1. 整体美术基调
* **风格定位**：**写实历史微缩史诗 PBR**（Realistic Historical Diorama PBR — *帝国时代 IV × 纪元 1800* 风格锚点）。
* **核心特征**：
  * **拒绝廉价塑料感**：所有金属、砌石、砖瓦、橡木、毛皮、织锦、锁子甲与札甲均通过 **22 种 1024×1024 实拍级无缝 PBR 材质库**（`packages/assets-gen/textures/materials/*.png`）经由 `pbr_craft.py` 自动派生多尺度切线法线（Scharr）、深层腔体 AO（`0.38–1.0`）与微粗糙度/金属度分层；
  * **光影融合一致**：统一写实橄榄草皮大地色域 + 影棚云带 HDR 天空 IBL + `PCFSoftShadowMap`（默认 `3072px`）冷天光投影 + WebGL2 深度图 SSAO 接地软影，杜绝建筑浮空、高饱和荧光阵营色与死白塑料高光；
  * **阵营辨识克制而醒目**：旗帜、盾面、罩袍、马衣饰带、门旗绑定独立材质槽 **`MAT_TEAM_COLOR`**（带织布微法线与低饱和度物理着色，严禁整片屋顶纯色涂满）。

---

## 2. 3D 资产刚性技术合同（Blender 5.3.0 → glTF 2.0 `.glb` + WebP）

| 规范项 | 强制标准 | 校验方式 |
| :--- | :--- | :--- |
| **世界尺度** | `1.0 Blender Meter = 1.0 逻辑瓦片` | `asset-validator` 包围盒校验 |
| **坐标系** | 导出 glTF 标准右手系 **`+Y` 向上、`+Z` 朝前**（`export_yup=True`） | `asset-validator` 检查 |
| **原点 Pivot** | 严格位于模型**底面中心 `(0, 0, 0)`**，最小 `Y` 容差 `[-0.08, +0.05]` | `asset-validator` 检查 |
| **贴图格式与体积** | `common_utils.py` 启用 Blender 5.3 内置 **WebP 贴图压缩**导出 GLB（单奇观 `10–17 MB`、城堡 `4.7–8.5 MB`、单位 `1.8–4.8 MB`） | `assets:build` + 体积抽检 |
| **建筑占位贴合** | 占 `W×H` 瓦片的建筑实体墙脚紧贴占格边界（内收 `0.08 ~ 0.18 m`），兼顾相邻摆放防穿模与近战贴墙攻城视觉真实感 | `asset-validator` + 实机检查 |
| **阵营色材质槽** | 所有可随玩家阵营染色部件统一使用精确材质名 **`MAT_TEAM_COLOR`**（禁止 `flatShading`） | `asset-validator` 材质名扫描 |
| **动画剪辑名** | 常规单位：`idle`, `walk`, `attack`, `death`；村民加 `gather`, `build`；投石车/巨型投石机加 `pack`, `unpack`, `fire`；风车磨坊：`idle` | `asset-validator` 动画轨检查 |

### 分级多边形预算金字塔（M15 现行标准，与 `@empire/contracts` `ASSET_TRI_BUDGETS` 严格同步）

| 资产分级（`AssetBudgetCategory`） | 典型资产范围 | 目标面数（Tris） | 上限硬红线 | 贴图分辨率建议 |
| :--- | :--- | :---: | :---: | :---: |
| `resource`（高频重复自然与小道具） | 树林 / 矿脉 / 农田 / 浆果 / 羊鹿 / 地图道具 | 2,800 | **4,500** | 512–1024px |
| `infantry`（量产步兵与村民） | 村民（男/女）/ 民兵 / 长矛 / 弓手 / 投矛 / 重盾 / 重戟 / 火枪 | 9,000 | **15,000** | 512–1024px |
| `cavalry_siege`（骑兵 / 骆驼 / 攻城器 / 战舰） | 斥候 / 骑士 / 骑射 / 翼骑 / 骆驼 / 冲车 / 投石车 / 弩炮 / 风琴炮 | 16,000 | **28,000** | 1024px |
| `hero_elite`（文明精锐 / 英雄 / 重型旗舰） | 圣殿重骑 / 苍狼弓骑 / 玄甲连弩 / 狂战士 / 甲胄骑 / 重驼 / 投石机 / 重炮 | 22,000 | **36,000** | 1024px |
| `building_standard`（常规生产、民居与城防） | 民居 / 兵营 / 靶场 / 马厩 / 铁匠铺 / 市场 / 修道院 / 城门 / 箭塔（城墙保持 `8k–15k` 兼顾实例化性能） | 26,000 | **45,000** | 1024px |
| `building_landmark`（5×5 城堡 / 城镇中心 / 文明专属地标） | **8 文明专属 5×5 城堡**、黑暗~城堡城镇中心、8 文明特色建筑、升代地标 | 48,000 | **80,000** | 1024–2048px |
| `building_monument`（7×7 文明奇观与帝王首都中枢） | **8 文明专属 7×7 帝国奇观**、帝王城镇中心、帝王地标 | 80,000 | **130,000** | 2048px |

---

## 3. 22 种实拍级无缝 PBR 材质库（`packages/assets-gen/textures/materials/`）

`pbr_craft.py` 自动从 `packages/assets-gen/textures/materials/` 加载 22 张 `1024×1024` 可无缝平铺基础材质（缺失时自动降级到程序噪声），并按材质类别自动生成亮度归一化色差 Albedo、多尺度 Scharr 切线法线、深度凹缝 AO 与金属氧化粗糙度通道：

- **石材与墙体（6）**：`masonry.png`、`stone.png`、`granite.png`、`marble.png`、`porphyry.png`、`plaster.png`
- **木材与屋面（4）**：`wood.png`、`shingle.png`、`glazed_tile.png`、`thatch.png`
- **金属与甲胄（6）**：`steel.png`、`cast_iron.png`、`gilt_bronze.png`、`gold.png`、`mail.png`、`lamellar.png`
- **织物与有机（6）**：`cloth.png`、`silk.png`、`leather.png`、`fur.png`、`bark.png`、`obsidian.png`

---

## 4. Codex 全自主「制作级 2D 三视图 → Blender 5.3.0 高精建模 → 双图自检」闭环（强制）

所有新增或重制 3D 资产均由 **Codex 全闭环独立完成**，同时充分释放其建筑结构与文明纹样想象力：

1. **Step 1 · 制作级 2D 标准三视图/四视图先行（Codex 内置文生图）**：
   * 存入 `packages/assets-gen/concepts/<wave>/<asset_id>.*`；
   * 必须为**纯色干净底、无强透视畸变、无氛围厚涂插画笔触**的制作级正交参考图：单位包含正/侧/背 + 3/4 视图，建筑包含正立面 + 侧立面 + 等轴 3/4 鸟瞰。
2. **Step 2 · 成年英雄比例与面部扬长避短铁律（严防大头娃娃）**：
   * 所有写实历史人形单位必须严格采用 **`1:6.8 – 1:7.4` 真实成年英雄头身比**（**严禁**旧版 `1:4.5–1:5.5` Q 版大头骨架）；
   * 作战兵种优先采用**闭面盔 / 护面鼻甲 / 护颊锁甲领 / 深阴影兜帽 / 沙漠面巾 / 浓须**扬长避短，平民单位采用干净柔和的面部块面 + 帽檐/头巾投影，**严禁**堆出突兀几何眼球与僵硬五官；
   * 单位关节必须采用柔和蒙皮（Smooth Skinning）与 Blender 5.x Slotted Actions 兼容关键帧（参考 `m15_humanoid_craft.py` / `m15_humanoid_motion.py`）。
3. **Step 3 · 审片卡肉眼双图对照验收**：
   * 使用 `pnpm assets:build --only <ids> --skip-previews` 增量构建（内置文件锁与 `manifest.json` 原子合并，多线并行安全）；
   * 使用 `pnpm assets:inspect --id <id>` 输出三视图 + 轮廓 + 蓝红阵营色 + 实机等距镜头审片卡，肉眼对照 2D 设计稿迭代至达标。
4. **Step 4 · 合同门禁与源码洁净**：
   * 运行 `pnpm assets:validate` 保证全库 **100% PASS**；
   * 新增 Blender 脚本原则上控制单文件 `≤ 750` 行（触达 `800` 行红线须拆分共享部件库模块）。

---

## 5. 2D 视觉、原声音乐与三语配音资产规范
* **地表无缝贴图**：6 张 `1024×1024`（`grass`、`dirt_path`、`cliff_rock`、`shallow_sand`、`meadow_flowers`、`snow`），配合连续旋转反平铺与三平面岩壁着色器。
* **启动页 & 加载幕布主视觉**：16:9 黄金时刻帝国全景油画 `packages/client/public/assets/ui/boot-backdrop.jpg`。
* **HUD 图标与文明纹章**：全量 `195` 张 Blender 统一打光透明 PNG 头像 + 多色鎏金珐琅矢量图标（`svg-icons.ts`）。
* **音频资产库**：**27 首** Flow Music `Lyria 3.5` `-16 LUFS` 交响原声（`public/assets/music/manifest.json`，8 文明各 3 首 + 主页/交战/决战）与 **330 条**中/英/日男女分轨古装正剧语音（`public/assets/voices/manifest.json`）。

---

## 7. 资产防浪费治理与体积门禁（`pnpm assets:audit`）

* **分类体积预算（WebP + Draco 后目标）**：`resource ≤ 1.5 MB`、`infantry ≤ 2.5 MB`、`cavalry_siege ≤ 3.5 MB`、`hero_elite ≤ 4.0 MB`、`building_standard ≤ 4.5 MB`、`building_landmark ≤ 6.5 MB`、`building_monument ≤ 9.0 MB`。
* **运行时按局按需加载**：`AssetManager.init()` 仅拉取清单与 6 张地表贴图；进入主页/遭遇战/联机前由 `ensureArchStylesLoaded(archStyles)` **仅按当前对局出场的文明建筑风格加载对应 GLB**，避免 1v1 浪费下载与解码其余 6 个未出场文明的奇观/城堡。
* **离线 Draco 解码器就绪**：前端已内置 `/assets/draco/` 本地 WASM 解码器（`DRACOLoader`），后续 Blender 导出开启 `KHR_draco_mesh_compression` 可将 `323 MB` 原始几何压缩 ~80%。
* **一键治理审计**：`pnpm assets:audit`（`< 0.5s`）扫描全仓目录占用、PNG/WebP/Draco 覆盖率、跨模型重复内嵌贴图、孤儿资产、Git 误跟踪 `previews/` 与 `qa-visual/out/` 缓存膨胀（支持 `--clean-caches` 一键清理）。
