# TASK-101 — 战场 0.5 秒阵营可读性大升级（高辨识旗帜/材质/微光底圈）

> **负责线**：Codex 4（完成 TASK-096 后无缝接棒）  
> **文件写入边界（严格零重叠）**：
> - `packages/client/src/render/**`（建议新建独立模块 `faction-readability.ts`，保持 `world-renderer.ts` `< 790` 行！）
> - `packages/client/src/assets/asset-manager.ts`
> - 严禁修改 `packages/sim/**`、`packages/client/src/ui/**` 或 `packages/client/src/audio/**`。

---

## 1. 背景与评审洞察

独立评审在检视攻城战实景（`07_siege_battle.png`）与主城审片卡时一针见血指出：
- 近看微缩历史沙盘味道极佳，但**一进入混战与远景俯瞰，蓝灰石砌屋顶过于抢眼、小红旗太小，导致蓝方与红方单位和建筑在半秒内难以瞬间分清敌我！**
- 尤其即将开放 **4v4 / 8 国大混战**，在 8 种皇家阵营色同屏交战时，「**0.5 秒内分清谁在打谁、哪座城属于哪边**」比任何微观细节都更有实战价值！

---

## 2. 艺术级可读性升级方案（兼顾沙盘质感，拒绝花哨廉价塑料风！）

1. **`MAT_TEAM_COLOR` 阵营色材质鲜度与阴影提亮 (`asset-manager.ts`)**：
   - 适度提升 `MAT_TEAM_COLOR` 材质的色度鲜活度（温和增强饱和度 + 极克制的 `emissiveIntensity ~0.16–0.22` 同色微自发光，防止阵营旗帜/盾牌/披风/屋檐饰带落入阴影后发黑变灰）；
   - 确保 8 种 `TEAM_COLORS`（宝蓝/猩红/森绿/御金/青碧/皇紫/铁灰/焰橙）在黄金时刻暖光与阴影中均保持极高区分度。
2. **军事与关键单位的「克制阵营脚底微环」(`faction-readability.ts`)**：
   - 为所有非中立**单位**（尤其是军事兵种与攻城器）提供极轻量、合批渲染或共享材质的**柔和阵营色基底小环 / 底部弧光**（细而清晰、紧贴地面防 Z-fighting、亮度克制，选中时无缝让位于亮金选中环！）；
   - 如此在攻城墙根大混战或拉远战略镜头下，一眼扫过便能 0.5 秒看清敌我战线分布，而近看依然保持精致微缩历史沙盘美感！
3. **高价值建筑「飘扬阵营战旗（Team Pennant）」挂件 (`faction-readability.ts`)**：
   - 为城镇中心、城堡、哨塔、兵营/马厩/靶场/攻城厂、时代地标与已占领的神圣遗址/贸易驿站，在屋顶或门楼上方优雅挂接一面**随风微摆的清晰阵营色布旗（燕尾旗/竖幡，复用共享几何体 + `AtmosphereFx` 或轻量着色器微风摆动）**；
   - 彻底解决“蓝红主城/城堡缩小后屋顶几乎一模一样”的视觉短板，即使从高空战略视角俯瞰 8 国版图，每座城池归属一目了然！
4. **2D 战况覆盖层血条与敌我徽标 (`world-renderer.ts` / `vfx-system.ts`)**：
   - 当单位处于交火/受伤状态显示血条时，在血条左侧叠加一小块高对比**阵营色盾点/色标**，混战集火残血一目了然。

---

## 3. 验收标准

- 严守文件长度红线（`world-renderer.ts` `< 790` 行，大文件告警 `0`）；
- `pnpm --filter @empire/client exec tsc --noEmit` 0 报错；
- `pnpm --filter @empire/client build` 成功通过；
- `pnpm qa:visual --only main,siege_battle,age_evolution --extra-scenarios age_evolution` 全部 PASS、0 报错、0 溢出且保持高帧率。
