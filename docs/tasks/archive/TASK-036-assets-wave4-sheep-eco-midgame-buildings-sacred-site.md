# TASK-036: 3D 资产 Wave 4 — 绵羊/鹿/浆果/棕榈/农田 + 中盘四大核心建筑 + 神圣遗址次世代 PBR 精雕

- **负责线程**：Codex 2（Blender 5.3.0 首席 3D 技术美术）
- **玩家点名反馈**：玩家对 Wave 1–3 的新模型赞不绝口，同时特别指出**绵羊 (`sheep`) 和部分未升级建筑还显得粗糙**。本轮沿用你已经臻于化境的 `pbr_craft.py`（Albedo + Normal + Roughness/Metallic + AO + Smooth/Bevel + 暖光自发光），完成 **Wave 4 精准 10 件精雕**（补齐生态动物农田 + 铁匠铺/市场/修道院/攻城武器厂 + 全新 `sacred_site` 神圣遗址高模），彻底消灭最后一块显眼短板！
- **严格文件边界（零重叠）**：
  - 允许修改/新增：`packages/assets-gen/**`, `packages/client/public/assets/**`
  - **严禁修改**：`packages/contracts/**`, `packages/data/**`, `packages/sim/**`, `packages/client/src/**`

---

## 1. Wave 4 精准 10 件精雕清单（严格用 `--only` 增量构建）

| # | 资产 ID | 类别 / 动画 | 精雕升级重点 |
| :-: | :--- | :---: | :--- |
| 1 | `sheep` | `resource` (**保留 `idle/walk`**) | **玩家重点点名！** 彻底重做告别多面体白球：用光滑多簇蓬松卷羊毛雕出肥美柔软轮廓 + 精致黑棕色温润脸部、垂耳、明亮眼神与细腿偶蹄 + 细腻毛绒法线与暖色 AO（约 1,300–1,900 面） |
| 2 | `deer` | `resource` (**保留 `idle/walk`**) | 优雅纤细的野生梅花鹿：流线躯干与修长四肢 + 精致分叉鹿角 + 暖棕白斑皮毛纹理（约 1,400–2,000 面） |
| 3 | `berry_bush` | `resource` | 告别球堆！盘错深棕木灌木枝 + 多层手绘透光绿叶簇 + 晶莹饱满的成串深红浆果 + 落叶底座（约 1,300–1,800 面） |
| 4 | `palm_tree` | `resource` | 让《丝路绿洲》美到窒息！优雅弯曲带环纹的沙漠椰棕干 + 辐射舒展下垂的锯齿羽状棕榈大叶 + 树冠椰果簇（约 1,400–2,000 面） |
| 5 | `farm` | `building_standard` (`[3,3]`, `expectsTeamColor: false`) | 真正有食欲的立体农田：深棕起伏犁沟黑沃土 + 四角原木围桩 + 丰盈起伏波浪形金黄麦穗列 + 边角稻草捆与木筐（约 3,200–4,600 面） |
| 6 | `blacksmith_west_europe_feudal` | `building_standard` (`[3,3]`) | 炉火熊熊的中世纪铁匠铺：石砌鼓风炉与**暖红自发光炽热炭火** + 铁砧铁锤 + 悬挂亮钢胸甲与兵器架 + 厚石烟囱 + `MAT_TEAM_COLOR` 旗帜（约 4,800–6,500 面） |
| 7 | `market_west_europe_feudal` | `building_standard` (`[3,3]`) | 热闹市集广场：多彩条纹布篷摊位 + 满载货箱/酒桶/谷袋/铜秤 + 暖光提灯 + `MAT_TEAM_COLOR` 旗篷（约 5,000–6,800 面） |
| 8 | `monastery_west_europe_castle` | `building_standard` (`[3,3]`) | 庄严哥特修道院：石砌拱廊与飞扶壁 + 蓝灰尖顶钟楼金十字/星徽 + **暖金自发光玫瑰彩色花窗** + `MAT_TEAM_COLOR` 帷幔（约 5,500–7,500 面） |
| 9 | `siege_workshop_west_europe_castle` | `building_standard` (`[3,3]`) | 重工业攻城工坊：粗原木悬臂木吊机 + 倚墙巨型铁箍木轮 + 抛石滚石堆与攻城锤梁架 + 暖光工坊灯 + `MAT_TEAM_COLOR` 战旗（约 4,800–6,500 面） |
| 10 | `sacred_site` | `resource` (`[1.6, 1.6]`, `expectsTeamColor: false`, `models/nature/sacred_site.glb`) | **全新 M6 战略奇观！** 古老雕文灰石环祭坛 + 三根残破立柱与苔藓台阶 + 中央悬浮/供奉的**暖金自发光圣火石盆**（与 Bloom 完美共振，地图中路一眼震撼！约 1,500–2,200 面） |

> 同步刷新这 10 件的 128×128 图标（`nature.ts` 中 `sacred_site` 的 `visualAssetKey` 已就位为 `'sacred_site'`，无需修改 `packages/data/`）。确保 `minY ≈ 0.000`、`footprintTiles` 严守合同、`MAT_TEAM_COLOR` 与动画轨完整！

## 2. Non-Goals（严格禁止过度工程）

- **严禁**重导 Wave 1–3 或其余未列出的旧模型！仅 `--only` 增量构建这 10 件。
- **严禁**新建任何临时压测目录；只出 5 张核心审片卡（`sheep`, `farm`, `blacksmith_west_europe_feudal`, `monastery_west_europe_castle`, `sacred_site`）。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm assets:build --only sheep,deer,berry_bush,palm_tree,farm,blacksmith_west_europe_feudal,market_west_europe_feudal,monastery_west_europe_castle,siege_workshop_west_europe_castle,sacred_site --skip-previews
pnpm assets:inspect --id sheep
pnpm assets:inspect --id farm
pnpm assets:inspect --id blacksmith_west_europe_feudal
pnpm assets:inspect --id monastery_west_europe_castle
pnpm assets:inspect --id sacred_site
pnpm assets:validate
pnpm data:lint --strict
```
