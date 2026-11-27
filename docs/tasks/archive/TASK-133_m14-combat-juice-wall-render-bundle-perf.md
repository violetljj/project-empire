# TASK-133: M14 战场打击感、3D 拖拽展阵预览、墙头登兵渲染 + 前端拆包与 Draw Call 压降

- **优先级**: P0（M14 视觉史诗冲击力 + 首屏体积与大地图帧率优化）
- **指派**: Codex 2 (`packages/client/src/render/**` + `packages/client/vite.config.ts`)

> 前置说明：Antigravity 已在 `@empire/contracts` 定义 `EntityRenderState.mountedOnWallId` 与 `tactical_callout` 事件，并在 `world-renderer.ts` 预留 `updateFormationPreview(start?, end?, count?)` 公开方法签名供 Codex 4（`input-controller.ts`）直接调用。本工单严禁触碰 `ui/**` / `app/**` / `worker/**` / `net/**` / `sim/**`。

---

## 独占文件写入边界（严禁越界修改）
仅允许修改或新增：
- `packages/client/src/render/**`（建议新增独立模块化文件：`combat-juice.ts`、`formation-preview.ts`；**严格保持 `world-renderer.ts <= 760` 行**！）
- `packages/client/vite.config.ts`

> **严禁触碰**：`packages/client/src/{ui,app,worker,storage,net,audio}/**`、`packages/client/tests/**`、`packages/sim/**`、`packages/data/**`、`packages/contracts/**`。

---

## 必做清单

### 1. 战场打击感升级（独立模块 `packages/client/src/render/combat-juice.ts`）
- **炮弹焦黑弹坑贴花池（Crater Pool）**：
  - 复用一个固定上限（如 `32` 个槽位，零每帧分配）的环形 `InstancedMesh` 贴地焦黑弹坑贴花，在 `artilleryImpacts`（加农炮/投石车命中）及 `wall_breach` 瞬间落印并随 25 秒缓慢淡出回收；
- **克制的微幅镜头震屏（Camera Micro-Shake）**：
  - 在屏幕视口内发生 `wall_breach`、`charge` 重骑冲锋碰撞或重炮落地时，触发极克制、快速阻尼衰减（`140–220ms`，幅度 `0.06–0.14` 格）的镜头震动；**若用户开启「减弱动效」（`document.documentElement.dataset.reducedMotion === 'true'` 或 `prefers-reduced-motion`），自动完全禁用震屏！**
- **轻量战术高光浮字（Tactical Callouts）**：
  - 监听可见区域内的 `tactical_callout` 事件，复用现有 `vfx.spawnFloatingText`（短小醒目、不遮屏）：
    - `ambush` → `伏击!`（翠金）
    - `charge` → `冲锋!`（烈焰橙）
    - `brace` → `拒马!`（冷铁蓝）
    - `stakes` → `反骑!`（琥珀）
    - `wall_breach` → `城墙破口!`（赤红 + 砖石碎屑爆发粒子！）

### 2. 3D 右键拖拽展阵预览（独立模块 `packages/client/src/render/formation-preview.ts`）
- 在 `WorldRenderer.updateFormationPreview(start?, end?, count?)` 中实现实时 3D 地面预览：
  - 当传入 `start`、`end`、`count > 0` 时，在贴合地形高度的位置用单个复用的 `InstancedMesh` 渲染至多 `64` 个发光暖金站位点圆环（沿 `start → end` 展开成 1–3 排），并在阵列中点前方渲染一个清晰的**黄金朝向箭头**指向垂直正前方；
  - 当参数为空时瞬间隐藏（零几何新建/销毁）。

### 3. 石墙墙头弓手真 3D 站位渲染
- 在 `entity-frame.ts` / `world-renderer.ts` 中，当 `entity.mountedOnWallId !== undefined` 时：
  - 正常显示该单位 3D 模型与攻击动画，并将其 `Y` 高度精准抬升至对应石墙城垛顶端（优先读取宿主石墙的 `modelHeight` 或回退 `+1.55m`），隐藏其地面接触阴影（避免黑圆悬浮墙头），让成排弓手站在石墙垛口居高临下拉弓齐射！

### 4. 前端首屏拆包 & 主场景 Draw Call 压降（性能优化重点！）
1. **Vite 构建代码分割（`packages/client/vite.config.ts`）**：
   - 配置 `build.rollupOptions.output.manualChunks`，将 `three`（独立 `vendor-three` chunk）、`@empire/data` + `@empire/contracts` + `@empire/math`（`empire-core`）、以及非首屏重型弹窗/图表独立拆包，消除 `> 500 kB` 巨型单一主 JS 包（主入口 chunk 显著瘦身）！
2. **主场景 Draw Call 压降**：
   - 审视 `qa:visual` 中 `main` 场景当前 `395 draws/frame` 的主要来源（如树/矿/道具/草/围墙/选框/阴影合批），在不降低任何视觉质量的前提下，优化冗余网格合批或材质合并（例如静止建筑阴影/小道具合批或减少多余独立辅助网格 draw call），力争把 `main` 场景 `draws/frame` 从 `~395` 压低并保持 `qa:visual >= 210 FPS`、`0` 报错！

---

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm qa:visual --extra-scenarios siege_battle
pnpm squad:status --fast
```
- 要求：生产构建输出清晰拆分的 `vendor-three` 等多 chunk、0 报错、`world-renderer.ts <= 760` 行、`qa:visual` 全绿且 `>= 210 FPS`、`大文件告警: 0`！
