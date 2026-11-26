# TASK-034: 根治建筑不平地形穿模（石砌挡土台基）· M5 战法演出 · 雪原/沙漠渲染增强

- **负责线程**：Codex 4（Three.js 渲染与场景技术美术）
- **前置协同**：
  - Codex 1 正在 `NavGrid` 禁止 2 级以上陡崖建房；你负责在渲染层彻底根治 **1 级缓坡与高低过渡地形上建筑一角穿模、一角悬空**的视觉 bug！
  - Codex 3 正在新增《霜脊高地》（雪峰）与《丝路绿洲》（黄金大漠+中心碧湖）两张史诗新图，以及招降/老兵/冲锋/拒马状态字段！
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/client/src/render/building-lifecycle-fx.ts`, `packages/client/src/render/world-renderer.ts`, `packages/client/src/render/vfx-system.ts`, `packages/client/src/render/terrain-builder.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/**`, `packages/assets-gen/**`, `packages/client/src/ui/**`, `packages/client/src/app/**`, `packages/client/src/audio/**`

---

## 1. 四大核心 3D 升级

### 升级 1：彻底根治不平地形建筑穿模与悬空（`building-lifecycle-fx.ts` + `world-renderer.ts`）
1. **自适应石砌挡土台基（Retaining Stone Foundation Plinth）**：
   - 对所有非农田建筑（`kind === 'building' && defId !== 'farm'`），基于其实际占地 `footprintTilesX × footprintTilesY`，采样中心 + 四角 + 四边中点（共 9 点）的 `terrain.getHeightAtWorld(x, z)`，求得 `minY` 与 `maxY`：
     - 将建筑节点垂直基准抬升至 **`y = maxY - 0.03`**（彻底消除任何墙角扎进上坡土里穿模！）；
     - 只要坡差 `maxY - minY > 0.06`，自动在建筑底面生成/贴合一座**风化灰石砌挡土台基裙座**（略宽于建筑底框 `+0.10m`，顶面齐平建筑底，向下深埋至 `minY - 0.40m`，带顶部暖石压顶边线与真实粗糙石材材质，复用共享材质/几何体，零内存泄漏，同步接入 `SceneryFog`！），让山坡城堡、高地箭塔与坡地民居宛如真实中世纪筑基建筑，**零悬空、零穿模**！
   - 建筑的 `groundMarks`（选择圈/融地贴花）同样与台基位置协调贴合，不再斜切穿透建筑主体。
2. **农田柔和贴坡（`defId === 'farm'`）**：
   - 农田占地 3×3，改用 3×3 平滑地形法线轻微倾斜贴合地面坡度（限制最大倾角 `±0.28 rad`）并取均值高度 `+0.03m`，彻底告别麦田一侧埋土、一侧悬空！
3. **建造预览框同步贴坡**：
   - `updateBuildGhost` 同步按占地 4 角最高高度对齐，并保留红/绿合法校验色。

### 升级 2：M5 战法视觉反馈（`world-renderer.ts` + `vfx-system.ts`）
1. **僧侣招降金色圣光吟唱**：当 `entity.convertingTargetId` 存在时，在僧侣与目标之间渲染一条柔和脉动的**暖金圣光连线/上升光晕**；收到 `unit_converted` 事件时在目标脚下爆发神圣金环与金色光粒！
2. **百战老兵金星勋章**：当单位 `entity.veteranRank` 为 `1` 或 `2` 时，在 `renderWorldOverlay` 血条/头顶旁绘制清晰雅致的 **`★` / `★★`** 暖金星标！
3. **骑兵冲锋蓄满与长矛拒马**：
   - `entity.chargeReady === true` 且移动中：脚下高频扬起轻盈暖尘尾迹，彰显冲锋势能；
   - `entity.bracing === true`：单位底环泛起极克制的冷钢蓝防守微光，清晰提示“拒马已架好”。

### 升级 3：雪原与沙漠地形视觉增强（`terrain-builder.ts`）
- 优化 `snow` 与 `sand` 瓦片在地表 Shader 中的光照质感：
  - **雪地 (`snow`)**：带冷蓝阴影调 + 温和阳光晶体微闪，高坡与 `rock` 灰岩自然衔接，让《霜脊高地》雪峰宛如油画！
  - **沙漠 (`sand`)**：带细腻沙丘微浪波纹高光，与碧蓝绿洲湖形成极致冷暖对比，让《丝路绿洲》一眼惊艳！

## 2. Non-Goals（严格禁止过度工程）

- **严禁**修改 `ui/**`、`app/**`、`audio/**` 或 `sim/**`。
- **严禁**让 `world-renderer.ts` 超过 `760` 行（保持全仓大文件告警 `0`！）。
- **严禁**显著拉低帧率（`qa:visual` 平均保持 `≥ 120 FPS`、`0` 报错）。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm verify:fast
pnpm squad:status
pnpm qa:visual --extra-scenarios eco_stress,siege_battle,slope_march
```
