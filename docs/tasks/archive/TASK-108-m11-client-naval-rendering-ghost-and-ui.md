# TASK-108: M11-Wave 1 前端渲染与交互 — 贴岸建造预览 · 战舰水波尾迹 · 希腊火特效 · 巨构与海战 UI

- **负责线程**：Codex 4
- **独占文件边界（严禁越界）**：
  - `packages/client/src/**`（`render/**`, `app/**`, `ui/**`, `audio/**`）
- **禁止修改**：`packages/contracts/**`、`packages/data/**`、`packages/sim/**`、`packages/assets-gen/**`、`tools/**`。

---

## 一、目标

把 M11-Wave 1 的**海战、贴岸造码头、运输船跨海登陆、希腊火与爆破海战特效、凶猛野兽红环警示、5×5 城堡 / 7×7 奇观巨构表现以及 3 张大胆新图地貌色温**在 Three.js 渲染与前端操盘体验中做到 200 FPS 丝滑闭环！

---

## 二、具体实现要求

### 1. 贴岸建造全息预览（`render/building-footprint.ts` + `render/build-ghost.ts`）
- 镜像模拟核 `placementRule: 'land' | 'coastal' | 'shore_land'` 校验逻辑：
  - 当建造 `dock`（`placementRule === 'coastal'`）时，悬停在海岸线上（包含至少 1 格水/浅滩、紧邻陆地且周边有深水可出船、无阻挡）全息预览呈翡翠绿，放在纯内陆或纯深海呈警示红；
  - 当建造 `harbor_fort`（`placementRule === 'shore_land'`）时，仅在距水 ≤ 2 格的平坦陆地上呈绿；
  - `5×5` 城堡与 `7×7` 奇观预览框与格网完美贴合大占地，不穿模不裁切。

### 2. 战舰水面浮力、波浪晃动与白浪尾迹（新建独立模块 `render/naval-visuals.ts` 并薄壳接入 `world-renderer.ts`）
- 严禁把 `world-renderer.ts` 写超 `800` 行！抽取独立 `naval-visuals.ts`（`≤ 350` 行）：
  - 所有带 `'ship'` 标签的单位和带 `'fish'` 标签的水上资源，渲染 Y 坐标锚定在 `terrain.getWaterHeightAtWorld(x, z)`（绝不沉到海底！）；
  - 战舰随时间与航速产生优雅的纵倾/横摇波浪起伏；航行时在船尾绘制轻量合批的**白色 V 形水波尾迹与船首浪花**；
  - `shore_fish` / `deep_fish` 在水面轻微旋转游动并带柔和银白涟漪圈；
  - 对 `dock` 建筑基础台基处理：码头木桩自然探入水中（不用大块实心石底座把水面填平！）。

### 3. 海战与猛兽视听特效（`render/vfx-system.ts` + `render/faction-readability.ts` + `audio/`）
- **希腊火喷射流（`kind === 'fire_stream'`）**：在 `vfx-system.ts` 中将 `fire_stream` 弹道渲染为炽热橙红火焰流 + 火星碎屑 + 命中水面蒸汽白烟；
- **舰炮落水与爆破火船**：`cannonball` 命中水面/船只产生高耸水柱/火焰爆炸；`demolition_raft` 自爆产生震撼火球与环形冲击波；
- **猛兽激怒警示**：读取 `entity.wildlifeEnraged === true`，在狂暴野猪/追咬中的狼熊狮脚下渲染醒目暗红脉冲警戒圈，让玩家第一时间察觉农民遇袭或拉猪仇恨状态！
- **5×5 城堡 / 7×7 奇观台基与战旗**：确保 `building-lifecycle-fx.ts` 与 `faction-pennants.ts` 对 `5×5` 和 `7×7` 巨构自然适配，旗帜矗立在高塔顶部不插穿屋顶。

### 4. 海战交互、建造菜单、新图色温与沙盒入口（`app/input-controller.ts`, `ui/**`, `render/terrain-builder.ts`）
- **直观海战微操（`input-controller.ts`）**：
  - 选中陆军右键点击己方 `transport_ship` → 发送 `garrison` 登船指令；
  - 选中已载兵的 `transport_ship`，点击指令栏「抢滩登陆 / 卸载」按钮或直接对敌岸/友岸陆地右键（或在登陆模式下点击海岸）→ 发送 `ungarrison { buildingId, target }`，船自动驶向海岸卸兵！
  - 选中 `fishing_boat` 右键 `shore_fish` / `deep_fish` → 发送 `gather` 捕鱼指令；右键己方 `dock` 卸货。
- **建造分类栏与单位指令（`ui/hud-commands.ts`, `ui/hud-selection.ts`）**：
  - 村民建造栏中接入 `dock`（经济/海事）与 `harbor_fort`（防御），选中 `dock` 显示 6 艘舰船与 3 项海战科技，选中 `transport_ship` 显示当前载员数（如 `载员 6 / 12`）与卸载指令。
- **3 张大胆新图地貌视觉与大厅（`render/terrain-builder.ts`, `ui/skirmish-lobby.ts`, `ui/dev-drawer.ts`）**：
  - 为新 `biome: 'archipelago'`（清澈蔚蓝浅海/深海 + 暖白沙滩）与 `'mineral_crater'`（深褐火山玄武岩 + 赭金矿土色温）注入鲜明地表色板与水面色温；
  - `skirmish-lobby.ts` 自动流畅排布全部 11 张地图（含《碧海群岛》《幽邃黑林》《万矿天坑》），确保 1280×800 与 1024×768 零溢出；
  - `dev-drawer.ts` 新增「海战登陆 (`naval_clash`)」一键沙盒入口。

---

## 三、验证标准
1. `pnpm --filter @empire/client build` 0 报错、`pnpm typecheck` 0 报错；
2. 保证 `world-renderer.ts` 及全部新增/修改前端文件严格 `< 800` 行；
3. 缺失新 GLB 时优雅降级不抛错（可独立于 Codex 3 编译运行）。
