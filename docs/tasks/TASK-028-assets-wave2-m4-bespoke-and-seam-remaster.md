# TASK-028: 3D 资产 Wave 2 — 6 个 M4 专属次世代 PBR 高模 + 4 个同屏高反差旧资产重制

- **负责线程**：Codex 2（Blender 5.3.0 首席 3D 技术美术）
- **前置基础**：你在 M4A 打造的 `pbr_craft.py` + 8 大王牌资产（金矿、城堡、城镇中心、骑士、老橡树）效果极其惊艳！本轮沿用完全相同的次世代 PBR 标准（Albedo + Normal + Roughness/Metallic + AO + Smooth/Bevel + 暖光自发光），推进 **3D 资产全面升级 Wave 2**，彻底消除城堡/采集场同屏“新旧资产断层”，并给 M4 新实体换上专属高模！
- **严格文件边界（零重叠）**：
  - 允许修改/新增：`packages/assets-gen/**`, `packages/client/public/assets/**`, 以及仅更新 `packages/data/src/packs/base/entities/{eco-buildings,mil-buildings,siege-and-support}.ts` 中以下 6 个新实体的 `visualAssetKey`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/**`, `packages/client/src/**`

---

## 1. Wave 2 精准 10 件交付清单（全部用 `pbr_craft.py` 次世代 PBR 水准）

### 第一组：6 个 M4 全新专属次世代模型（替换占位 `visualAssetKey`）
| # | 资产 ID (`id` & `logicalKey`) | 目录 / 预算类 | 精雕要点 |
| :-: | :--- | :---: | :--- |
| 1 | `stone_gate` | `buildings/` (`building_standard`, `[1,1]` 或 `[2,1]` 贴合数据 `footprint`) | 与新 `castle_west_europe_castle` 同款灰石法线浮雕拱门、**黑色锻铁吊闸门栅**、顶部垛口、两侧提灯暖光与 `MAT_TEAM_COLOR` 旗徽！ |
| 2 | `palisade_gate` | `buildings/` (`building_standard`) | 粗原木斜撑门框、双扇厚重钉铁木门板、顶部瞭望横木与 `MAT_TEAM_COLOR` 小旗 |
| 3 | `trade_cart` | `units/` (`cavalry_siege`, 含 `idle/walk/attack/death` 骨骼动画) | 中世纪双轮拱顶帆布马车 + 车厢木桶/金袋货箱 + 健壮挽马（复用你新骑士战马级解剖弧度！）+ `MAT_TEAM_COLOR` 车篷条纹！ |
| 4 | `neutral_market` | `buildings/` (`building_landmark`, `expectsTeamColor: false`) | 极具异域与商路气息的**中立古商驿**：条纹织布凉棚、石柱拱廊、丝绸香料货摊、悬挂暖光灯笼与高耸商队风旗！ |
| 5 | `outpost` | `buildings/` (`building_standard`, `[1,1]`) | 细高修长的木石侦察瞭望哨塔 + 顶层铁制**暖光烽火盆**（自发光触发 Bloom！）+ 爬梯与 `MAT_TEAM_COLOR` 风向旗 |
| 6 | `king` | `units/` (`infantry`, 含 `idle/walk/attack/death` 骨骼动画) | 威严中世纪君王：闪耀纯金皇冠（高金属度）、拖地绯红镶金绒披风、雕花黄金权杖与礼仪佩剑 + `MAT_TEAM_COLOR` 皇室罩袍！ |

> **关键检查**：请先核对 `packages/data/src/packs/base/entities/` 里这 6 个实体的 `footprint.tilesX / tilesY`，确保新建 GLB 的 `footprintTiles` 与尺寸完全匹配（不超出 `asset-validator` 包络，且 `minY ≈ 0.000`），并同步把它们的 `visualAssetKey` 改为各自的专属 ID（`stone_gate`, `palisade_gate`, `trade_cart`, `neutral_market`, `outpost`, `king`）！

### 第二组：4 个同屏反差最刺眼的旧资产次世代 PBR 重制（彻底消灭“白积木墙配博物馆城堡”）
| # | 资产 ID | 精雕要点 |
| :-: | :--- | :--- |
| 7 | `stone_wall` | **最急需！** 完美匹配新 `castle_west_europe_castle` 同色系风化灰石块 + Normal 砖缝浮雕 + 墙脚苔藓 AO + 精细箭垛 + `MAT_TEAM_COLOR` 盾徽（约 1,600–2,400 面） |
| 8 | `watch_tower_feudal` | 匹配新城堡的精致石砌箭塔 + 蓝灰瓦顶/木挑台 + 暖光箭窗灯笼 + `MAT_TEAM_COLOR` 战旗（约 3,200–4,800 面） |
| 9 | `stone_mine` | 与新 `gold_mine` 同级水准！层状灰白大理石/花岗岩采石岩体 + 凿石木架 + 铁楔碎石堆（约 1,200–1,800 面） |
| 10 | `spearman` | 与新 `knight`/`archer`/`villager` 统一人体雕塑比例！链甲与抛光钢盔 + 阵营木盾 + 寒光钢头长矛，**严格保留** `idle/walk/attack/death` 与 `MAT_TEAM_COLOR`（约 1,600–2,400 面） |

## 2. Non-Goals（严格禁止过度工程）

- **严禁**重导未列出的其他旧模型！仅用 `--only` 增量构建这 10 个 ID 及刷新它们的 128×128 图标。
- **严禁**建临时压测目录或大合集图，只出 5 张核心审片卡（`stone_gate`, `trade_cart`, `neutral_market`, `stone_wall`, `spearman`）。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm assets:build --only stone_gate,palisade_gate,trade_cart,neutral_market,outpost,king,stone_wall,watch_tower_feudal,stone_mine,spearman --skip-previews
pnpm assets:inspect --id stone_gate
pnpm assets:inspect --id trade_cart
pnpm assets:inspect --id neutral_market
pnpm assets:inspect --id stone_wall
pnpm assets:inspect --id spearman
pnpm assets:validate
pnpm data:lint --strict
```
