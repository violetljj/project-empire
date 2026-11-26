# TASK-032: 3D 资产 Wave 3 — 主城日常建筑与基础步骑 10 件次世代 PBR 全面升维

- **负责线程**：Codex 2（Blender 5.3.0 首席 3D 技术美术）
- **前置基础**：Wave 1（8 大王牌）与 Wave 2（6 个 M4 专属高模 + 石墙/箭塔/石矿/长矛兵）已经将画质拉升至商业级博物馆水准！本轮继续沿用你成熟的 **`pbr_craft.py`**（Albedo + Normal + Roughness/Metallic + AO + Smooth/Bevel + 暖光自发光窗），完成 **Wave 3（10 件主城日常最高频建筑与开局基础兵种）**，让玩家建起的整座城镇每一栋房子、兵营、磨坊、营地都 100% 达到次世代统一画质！
- **严格文件边界（零重叠）**：
  - 允许修改/新增：`packages/assets-gen/**`, `packages/client/public/assets/**`
  - **严禁修改**：`packages/contracts/**`, `packages/data/**`, `packages/sim/**`, `packages/client/src/**`

---

## 1. Wave 3 精准 10 件精雕清单（严格用 `--only` 增量构建）

| # | 资产 ID | 类型 / 预算 | 精雕升级要点（与新城镇中心、新城堡、新石墙风格 100% 统一！） |
| :-: | :--- | :---: | :--- |
| 1 | `house_west_europe_dark` | `building_standard` (`[2,2]`) | 温暖欧式木石农舍：立体原木框架、法线茅草/木瓦坡顶、**暖黄自发光小窗**、门口木柴堆与 `MAT_TEAM_COLOR` 小屋檐布旗（约 3,000–4,500 面） |
| 2 | `house_west_europe_feudal` | `building_standard` (`[2,2]`) | 精致半木结构二层市民宅：石砌底层 + 挑出木桁架白灰上层 + 蓝灰瓦顶 + 暖光格窗与烟囱（约 3,500–5,200 面） |
| 3 | `lumber_camp_dark` | `building_standard` (`[2,2]`) | 写实木作伐木棚：斜木屋棚 + 锯木马架 + 整齐堆叠带年轮原木垛 + 金属大锯与斧墩（约 2,600–3,800 面） |
| 4 | `mining_camp_dark` | `building_standard` (`[2,2]`) | 写实采矿工棚：木撑矿口架 + 小型木轮矿车与闪光矿石堆 + 铁镐桶与暖光矿灯（约 2,600–3,800 面） |
| 5 | `mill_dark` | `building_standard` (`[2,2]`, **严格保留 `idle` 风车旋转动画轨！**) | 浪漫木石风车磨坊：石砌八角底座 + 立体帆布木骨架大风车翼 + 满载麻袋粮堆 + 暖光窗（约 3,200–4,600 面） |
| 6 | `barracks_west_europe_dark` | `building_standard` (`[3,3]`) | 坚实欧式兵营：厚重木石主厅 + 门口兵器架（钢矛/盾牌）+ 训练木桩 + 暖光门灯与 `MAT_TEAM_COLOR` 大战旗（约 4,500–6,500 面） |
| 7 | `archery_range_west_europe_feudal` | `building_standard` (`[3,3]`) | 生动靶场营地：带彩条顶棚的射击长廊 + 2 座带红心箭靶草垛 + 箭桶与木栅围栏 + `MAT_TEAM_COLOR` 旗帜（约 4,000–5,800 面） |
| 8 | `stable_west_europe_feudal` | `building_standard` (`[3,3]`) | 精致皇家马厩：木石拱门马棚 + 干草垛/饮水槽/木围栏 + 门廊挂鞍具与暖光马灯 + `MAT_TEAM_COLOR` 旌旗（约 4,200–6,000 面） |
| 9 | `militia` | `infantry` (**保留 `idle/walk/attack/death`**) | 与新村民/长矛兵/弓手同级比例！皮甲罩衫 + 铁钉圆木盾 + 抛光单手铁剑 + 阵营披肩（约 1,600–2,300 面） |
| 10 | `scout_cavalry` | `cavalry_siege` (**保留 `idle/walk/attack/death`**) | 轻快侦察轻骑！复用你新骑士级流线战马比例（轻鞍无重甲）+ 轻皮甲兜帽骑手 + 亮钢弯刀/侦察号角 + 阵营色披风（约 3,400–4,600 面） |

> 同步为这 10 件刷新 128×128 图标，确保 `minY ≈ 0.000`、`footprintTiles` 与原合同完全匹配、`MAT_TEAM_COLOR` 与动画轨 100% 保留。

## 2. Non-Goals（严格禁止过度工程）

- **严禁**重导 Wave 1 / Wave 2 或其他未列出的旧模型！仅用 `--only` 增量构建上述 10 个 ID。
- **严禁**建任何临时压测目录，只出 5 张代表审片卡（`house_west_europe_feudal`, `mill_dark`, `barracks_west_europe_dark`, `stable_west_europe_feudal`, `scout_cavalry`）。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm assets:build --only house_west_europe_dark,house_west_europe_feudal,lumber_camp_dark,mining_camp_dark,mill_dark,barracks_west_europe_dark,archery_range_west_europe_feudal,stable_west_europe_feudal,militia,scout_cavalry --skip-previews
pnpm assets:inspect --id house_west_europe_feudal
pnpm assets:inspect --id mill_dark
pnpm assets:inspect --id barracks_west_europe_dark
pnpm assets:inspect --id stable_west_europe_feudal
pnpm assets:inspect --id scout_cavalry
pnpm assets:validate
pnpm data:lint --strict
```
