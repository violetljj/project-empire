# TASK-085 — 史诗分级美术升级：放宽面数与占地约束的首批 `building_monument`（`5×5` 帝国奇观）与 4 位 `hero_elite` 文明王牌精锐重塑

- **负责人**：Codex 1
- **所属阶段**：M10 分级美术与建筑尺度差异化专项
- **背景与新合同（已由 Antigravity 写入 `packages/contracts/src/assets.ts` 与 `docs/ASSET_PIPELINE.md`）**：
  - **`building_monument`**：目标 `16,000` 面，硬上限 **`26,000` 面**，支持 **`5×5` 史诗巨型占地**（全图仅 1–2 座，极低 GPU 开销换极致首都震撼感！）；
  - **`hero_elite`**：目标 `6,500` 面，硬上限 **`10,000` 面**（覆盖 8 文明特色精锐兵、国王、巨投、加农炮，告别原先 3,000–5,800 面的捉襟见肘！）。

---

## 0. 严禁越界声明（零冲突多线协作）

- **仅允许修改 `packages/assets-gen/**` 与 `packages/client/public/assets/**`**（绝对禁止修改 `packages/contracts/**`、`packages/data/**`、`packages/sim/**`、`packages/client/src/**`、`tools/**`！注：奇观的数据表 `footprint` 升至 `5×5` 会在后续 `TASK-080` 统一切换；本次 `wonder_west_europe_imperial` 在 `asset-catalogue.ts` 同步更新为 `footprintTiles: [5, 5]` 即可通过 `checkModelOutput` 校验，或在导出宽度做到 `4.75m` 并更新 `asset-catalogue.ts` 为 `[5, 5]`！）。
- **必须严格遵守 `docs/ASSET_PIPELINE.md` 第 3 节铁律**：
  1. **2D 概念三视图先行**（保存至 `packages/assets-gen/concepts/`）；
  2. **绝禁 1:3 旧积木矮胖骨架**（全部精锐单位必须基于 M9 1:6 英雄写实比例骨架 + 平滑细分曲面 PBR）；
  3. 导出后用批量 `pnpm assets:inspect --id <ids>` **双图对照自检**；
  4. **严禁执行 `git commit`**。

---

## 1. 首批 5 个旗舰资产重塑目标（把新放宽的预算真正用在刀刃上！）

### 1.1 `wonder_west_europe_imperial`（帝国奇观 · `building_monument` · **`5×5`** · 目标 `14,000–22,000` 面，上限 `26,000`）
- **占地突破**：从 `4×4` 升级为 **`5×5` 史诗尺度（外框 `4.72m × 4.72m`，高 `~4.6m`）**，在 `asset-catalogue.ts` 中同步设 `footprintTiles: [5, 5]`！
- **建筑语言**：哥特×文艺复兴皇家大教堂群——阶梯式大理石基座与前庭广场、双飞扶壁与彩色花窗玫瑰窗、高耸八角镀金穹顶主塔 + 四角钟楼尖顶、拱廊翼楼、鲜明悬挂 **`MAT_TEAM_COLOR`** 皇家垂幅旗帜与屋脊金饰！俯视角一看就是镇场之宝！

### 1.2 四位首批 `hero_elite` 文明王牌精锐重塑（目标 `6,000–8,800` 面，上限 `10,000`，1:6 写实骨架 + 完整 `idle/walk/attack/death` 流体动画！）
1. **`templar_paladin`（圣殿重骑）**：重型巴洛克板甲骑手 + 飘逸十字披风与马衣（`MAT_TEAM_COLOR` 高对比）+ 羽饰桶盔 + 雕纹骑枪与菱形大盾 + 全甲重战马（马面甲+胸甲+马镫流苏）；
2. **`cataphract`（紫宸甲胄骑兵）**：拜占庭鱼鳞重甲 + 全覆链鳞马铠（Clibanarii 质感！）+ 紫金头盔高耸马尾翎 + 长矛圆盾，与圣殿重骑一眼区分；
3. **`steppe_mangudai`（苍狼弓骑）**：精雕蒙古札甲与狼皮肩披 + 尖顶护颈铁盔与红缨 + 双曲反曲角弓 + 腰挂雕花箭囊与弯刀 + 矫健草原战马（全套流畅 3 拍驰骋动画！）；
4. **`repeater_crossbowman`（玄甲连弩兵）**：东亚明光山文甲 + 凤翅兜鍪 + 分层机械木匣连弩（清晰箭匣与扳机结构）+ 背负竹木箭筒 + 鲜明 `MAT_TEAM_COLOR` 战袍下摆与披帛。

---

## 2. 验证与交付标准（必须全部通过）

1. 先跑批量审片卡并亲眼对照概念图打磨至精品：
   ```bash
   pnpm assets:inspect --id wonder_west_europe_imperial,templar_paladin,cataphract,steppe_mangudai,repeater_crossbowman
   ```
2. 同步重绘这 5 个模型的 HUD 头像并全量校验 125 个 GLB：
   ```bash
   pnpm assets:sync --portraits wonder_west_europe_imperial,templar_paladin,cataphract,steppe_mangudai,repeater_crossbowman
   pnpm assets:validate
   ```
3. 回复时汇报 5 个资产的新面数、尺寸包络、动画轨校验结果与视觉亮点，严禁 `git commit`。
