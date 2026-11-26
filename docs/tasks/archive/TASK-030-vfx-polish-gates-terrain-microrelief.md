# TASK-030: 3D 视觉精修（告别方块粒子 · 城门开合动画 · 信号灯光柱 · 地形微法线凹凸 · 4 方小地图）

- **负责线程**：Codex 4（Three.js 渲染与 VFX 首席技术美术）
- **前置协同**：M4A 的 PMREM IBL + Bloom + 云影 + 3D 草浪 + 融地贴花惊艳全场（211 FPS）！现在把最后几处细微“出戏点”和 M4 新机制的 3D 视觉反馈全部打磨到位，让整屏画质达到 100% 统一的高级质感！
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/client/src/render/vfx-system.ts`, `packages/client/src/render/world-renderer.ts`, `packages/client/src/render/building-lifecycle-fx.ts`, `packages/client/src/render/terrain-builder.ts`, `packages/client/src/render/minimap.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/**`, `packages/assets-gen/**`, `packages/client/src/ui/**`, `packages/client/src/app/**`, `packages/client/src/audio/**`

---

## 1. 五大精准视觉精修

1. **升级 `vfx-system.ts`——彻底告别粗糙大红方块粒子！**
   - 把采集与战斗飞溅的单一 `BoxGeometry(0.14)` 升级为**按场景匹配精致形态的轻量共享几何**：
     - 伐木 (`wood`)：细长暖棕木屑条（`0.16 × 0.03 × 0.04`）+ 少量青绿飘叶；
     - 采矿/打铁 (`mine`)：纤细亮金/暖白火花微粒（触发 Bloom 微妙闪烁！）+ 暗灰小石粒；
     - 食物/农耕 (`food`)：把原先刺眼的亮洋红大块 (`0xe11d48`) 改为**温柔金黄麦穗碎屑 / 柔和暗红浆果小粒**（体积缩小一半，与电影级写实光影完美融合！）；
     - 建造/修理 (`build` / `repair`)：暖木屑 + 柔和土黄微尘；
     - 新增 **`spawnMapFlare(wx, wy, wz, colorHex)`**：在地图信号位置生成扩散发光圆环 + 竖直淡雅光柱（持续 4 秒渐隐），高可读性又极具史诗感；
     - 新增 **`spawnTradeCoins(wx, wy, wz)`**：贸易马车交货/进贡时飘起几片细小闪烁金箔。
2. **城门 3D 开关与锁定表现（`building-lifecycle-fx.ts` / `world-renderer.ts`）**：
   - 监听 `entity.gateOpen` 与 `entity.gateLocked`：
     - 当 `gateOpen === true` 且未锁定时，给城门节点施加平滑直观的开启反馈（例如城门核心/门栅平滑上提或侧滑微抬 + 柔和通行微光）；
     - 当 `gateLocked === true` 时，在城门上方呈现清晰克制的深铜/铁锁态微标，一眼看清已上锁。
3. **城镇警钟 & 村民修理反馈（`world-renderer.ts` / `building-lifecycle-fx.ts`）**：
   - 当 `town_center` 的 `entity.townBellActive === true` 时，城镇中心底座周期性脉冲柔和金红警报光环；
   - 当村民处于 `action === 'repairing'` 时，播放 `build` 敲打动画并定期冒出建造火花与木屑；
   - 当可见战斗中发生敌我掉血/投射物落地时，触发轻量音效回调或命中微火花（如 `onCombatHitFeedback?: (kind: 'sword' | 'arrow' | 'siege') => void`，供音频系统联动）。
4. **地形微浮雕细节增强（`terrain-builder.ts`）**：
   - 在地表 Fragment Shader 中利用程序化噪声梯度做极轻量的**伪微法线扰动（Micro-Bump Perturbation）**，增强泥路边缘石子、高坡岩石陡坎与草坡起伏的光照微立体感，使地面质感与新 PBR 建筑/金矿完全齐平！
5. **小地图 M4 升级（`minimap.ts`）**：
   - 支持 **4 方及多势力阵营色**清晰绘制；
   - 将地图上的 **`neutral_market`（中立古商驿）** 绘制为醒目的**暖金小菱形**，方便玩家找商路；
   - 新增 `addFlare(worldX, worldZ, color)` 方法，收到 `map_flare` 事件时在小地图上同步播放 4 秒扩散警示脉冲圈！

## 2. Non-Goals（严格禁止过度工程）

- **严禁**引入任何第三方库或重写 `post-fx.ts` / `atmosphere-fx.ts` / `battle-lighting.ts`。
- **严禁**让 `world-renderer.ts` 超过 `750` 行（保持全仓大文件告警 `0`！）。
- 保持 `qa:visual` **8/8 PASS · 0 报错 · 平均 FPS ≥ 120**。

## 3. 最小验收命令（跑通即交付）

```bash
pnpm verify:fast
pnpm squad:status
pnpm qa:visual --extra-scenarios eco_stress,siege_battle,slope_march
```
