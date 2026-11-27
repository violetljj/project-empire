# TASK-107: M11-Wave 1 Blender 5.3.0 资产总厂 — 5×5 宏伟城堡 · 7×7 巨构奇观 · 4 猛兽 · 2 鱼群 · 8 海战建筑与战舰

- **负责线程**：Codex 3
- **独占文件边界（严禁越界）**：
  - `packages/assets-gen/**`（`blender/gen_royal.py`, `blender/gen_m10_wonder.py`, 新增 `blender/gen_m11_wildlife_fish.py`, 新增 `blender/gen_m11_naval.py`, `src/asset-catalogue.ts`, `blender/gen_portraits.py` 等）
  - `packages/client/public/assets/**`（生成的 `.glb`、2D 图标 `.png`、`manifest.json`）
- **禁止修改**：`packages/contracts/**`、`packages/data/**`、`packages/sim/**`、`packages/client/src/**`。

---

## 一、核心美术与工程规格（严格遵守 Blender 5.3.0 规范）

本轮一次性将资产库从 **138** 扩至 **152 件（含 2 件巨构彻底重塑 + 14 件全新高模与图标）**，每件均需通过 `pnpm assets:validate` 校验并保持与全库统一的「微缩历史手工沙盘 PBR 美术风格」：
- Principled BSDF 仅用 4.x/5.x 标准端口；禁用 `mesh.use_auto_smooth`；底面中心严格对齐 `(0, 0, 0)`，`export_yup=True`；
- 阵营变色槽统一命名为 **`MAT_TEAM_COLOR`**，且**醒目清晰**（战舰风帆、城堡大门旗帜与垛口挂旗、码头遮棚等在实机镜头下 0.5 秒可分蓝红！）；
- `@empire/contracts` 已将 `building_monument` 硬上限提升至 `34,000` 三角面（目标 ≤ `20,000`）。

---

## 二、全部 16 件资产清单与精确尺寸包络

### A. 建筑巨构体量重塑（2 件原地重制，同步更新 `asset-catalogue.ts` 的 `footprintTiles` 与 `MONUMENT_IDS`）
1. **`castle_west_europe_castle`**（`gen_royal.py` · `building_monument` · **`footprintTiles: [5, 5]`**）：
   - 尺寸目标：**`~4.82 × 5.55 × 4.82 m`**（远超 `4×4` 主城的 `3.82 × 3.61 m`，一眼震慑全场！）；
   - 结构：重型石砌外护城墙 + 四角圆形棱堡箭楼 + 正面双塔瓮城吊闸门楼 + 内庭阶梯 + 中央高耸双层王室主堡 + 醒目 `MAT_TEAM_COLOR` 屋檐徽盾、大门挂旗与顶塔大旗。
2. **`wonder_west_europe_imperial`**（`gen_m10_wonder.py` · `building_monument` · **`footprintTiles: [7, 7]`**）：
   - 尺寸目标：**`~6.75 × 8.20 × 6.75 m`**（半屏级史诗帝国圣殿奇观！）；
   - 结构：三层汉白玉宏大台基与宽阔御道台阶 + 四面飞扶壁与彩绘玫瑰花窗 + 巨型鎏金肋拱穹顶 + 四角对称钟楼尖塔 + 环廊立柱与醒目 `MAT_TEAM_COLOR` 皇家帷幔长幡。

### B. 凶猛生态与海上渔业（6 件，新建 `blender/gen_m11_wildlife_fish.py`）
- **4 种带骨骼动画的野生猛兽**（`category: 'infantry'` 或 `'resource'`，均需包含 `['idle', 'walk', 'attack', 'death']` 4 条骨骼动画，`expectsTeamColor: false`）：
  3. **`wild_boar`**（狂暴野猪，`footprintTiles: [0.95, 1.15]`，粗壮深棕鬃毛躯干、外翘白色獠牙、短尾奔突姿态）
  4. **`gray_wolf`**（灰狼，`footprintTiles: [0.85, 1.25]`，矫健灰白毛皮、立耳尖吻、俯身猎杀轮廓）
  5. **`brown_bear`**（棕熊，`footprintTiles: [1.25, 1.55]`，宽厚肩背、厚重棕毛、极具压迫感的猛兽剪影）
  6. **`desert_lion`**（荒漠雄狮，`footprintTiles: [1.05, 1.45]`，金黄沙毛、厚密深棕狮鬃、长尾流苏）
- **2 种海上鱼群资源**（`category: 'resource'`，放到 `models/nature/`，`expectsTeamColor: false`，`expectedAnimations: []`）：
  7. **`shore_fish`**（浅滩鱼群，`footprintTiles: [1.3, 1.3]`，5–6 条跃出水面的银蓝小鱼 + 半透明白色涟漪环，底面 `minY ≈ 0` 方便浮贴水面）
  8. **`deep_fish`**（深海鱼群，`footprintTiles: [1.5, 1.5]`，环游的大型青背金枪鱼群 + 明显白色浪花环）

### C. 海战建筑与 6 艘战舰（8 件，新建 `blender/gen_m11_naval.py`）
- **2 座沿海建筑**（`models/buildings/`，`expectsTeamColor: true`）：
  9. **`dock`**（码头，`building_landmark`，`footprintTiles: [3, 3]`，约 `2.84 × 2.35 × 2.84 m`：粗木打桩栈桥、栈房木屋、吊货木臂、系泊小艇、渔网木桶、醒目 `MAT_TEAM_COLOR` 栈房屋顶遮棚与桅旗）
  10. **`harbor_fort`**（海防炮台，`building_standard`，`footprintTiles: [2, 2]`，约 `1.86 × 3.25 × 1.86 m`：八角石砌海防堡、炮窗黄铜舰炮、顶部海事烽火灯笼塔与 `MAT_TEAM_COLOR` 大旗）
- **6 艘战舰**（`models/units/`，`expectsTeamColor: true`，统一包含 `['idle', 'walk', 'attack', 'death']` 骨骼/整船动画，船底轻平齐 `minY = 0` 方便贴水面渲染）：
  11. **`fishing_boat`**（渔船，`cavalry_siege`，`footprintTiles: [1.1, 1.5]`：弧形木舟、侧翼渔网架、竹筐与 `MAT_TEAM_COLOR` 三角帆）
  12. **`transport_ship`**（运输船，`cavalry_siege`，`footprintTiles: [1.4, 2.0]`：宽体柯克商船船身、宽敞登舰甲板、高桅大幅 `MAT_TEAM_COLOR` 纹章方帆与船舷盾牌）
  13. **`war_galley`**（战舰，`cavalry_siege`，`footprintTiles: [1.2, 2.2]`：修长双排桨战舰、青铜撞角船首、满排船舷圆盾、鼓风 `MAT_TEAM_COLOR` 大斜帆）
  14. **`fire_ship`**（喷火战船，`cavalry_siege`，`footprintTiles: [1.2, 2.1]`：包铁战船、船首青铜龙头喷火铜管与炭红火炉、`MAT_TEAM_COLOR` 战帆）
  15. **`demolition_raft`**（爆破火船，`cavalry_siege`，`footprintTiles: [1.15, 1.75]`：满载绑绳火药桶的突击木筏、船头引信火盆与醒目 `MAT_TEAM_COLOR` 突击旗）
  16. **`cannon_galleon`**（重炮盖伦，`hero_elite`，`footprintTiles: [1.65, 2.65]`：三桅高尾楼旗舰、两舷探出多门黄铜火炮、雕花尾楼灯笼与三面巨幅 `MAT_TEAM_COLOR` 皇家风帆！）

### D. 图标与清单同步
- 在 `asset-catalogue.ts` 中注册全部 14 件新资产并更新 `castle_west_europe_castle`（`[5, 5]`, `building_monument`）与 `wonder_west_europe_imperial`（`[7, 7]`）；
- 更新 `gen_portraits.py` / 图标构建，为全部 14 个新 ID 输出统一古绘本风格的 2D 图标并合并入 `manifest.json`。

---

## 三、验证标准
1. 使用增量构建命令 `pnpm assets:build --only castle_west_europe_castle,wonder_west_europe_imperial,wild_boar,gray_wolf,brown_bear,desert_lion,shore_fish,deep_fish,dock,harbor_fort,fishing_boat,transport_ship,war_galley,fire_ship,demolition_raft,cannon_galleon --skip-previews`；
2. 运行 `pnpm assets:validate` 保证 **152/152 GLB 全部 PASS**；
3. 运行 `pnpm assets:inspect --id castle_west_europe_castle,wonder_west_europe_imperial,cannon_galleon,dock,wild_boar` 生成审片卡确认几何无穿模、阵营色实机清晰！
