# TASK-176：M18 全库剩余旧资产一键真 PBR 材质增强 + WebP 轻量化大一统管线

> **负责线**：Codex 5（接续 `TASK-171` 之后执行）  
> **所属里程碑**：M18（繁荣帝国数值重塑 · 跨时代建筑演化 · 全库真 PBR/WebP 翻新）  
> **核心目标**：目前 `pnpm assets:audit` 显示全库仍有 **138/195 件旧模型**使用未压缩 PNG 程序化塑料材质、且有 43 件超体积预算。本工单打造一套**可复用、确定性的 Blender 5.3 批量真 PBR 材质升级 + WebP 轻量化工具**，一键把除 `TASK-173/174/175` 精雕件之外的全部剩余旧 PNG 资产（异域主城/民居、6 座时代地标、16 座文明特色建筑、城防工事、29 件自然生态树矿动物、23 件文化/场景道具）全部升级接入 **22 套 1024px 真实 PBR 材质球（含法线/粗糙度微反差/腔体 AO）+ WebP 内嵌贴图**，一举让全库真 PBR + WebP 覆盖率冲刺 **100%** 并显著瘦身包体！

---

## 1. 严格文件写入边界（零重叠红线）

仅允许新增 / 修改以下独立工具脚本，**严禁触碰 `asset-catalogue.ts`、`TASK-173/174/175` 专属的生成器脚本或任何前端/模拟源码**；对 GLB 产物仅原地升级**尚未转为 WebP 的旧 PNG GLB**（自动跳过已含 WebP 贴图的模型，确保与 `TASK-173/174/175` 绝对零冲突！）：

- **新增**：
  - `packages/assets-gen/blender/upgrade_legacy_pbr_webp.py`（`≤ 420` 行：Blender 5.3.0 批量 GLB 导入 → 按材质语义自动映射 22 套 1024px 真写实 PBR 材质球、补法线/粗糙度微变化与顶点腔体 AO → 原位无损保留 `MAT_TEAM_COLOR`/骨骼/动作/包络 → WebP 贴图压缩导出！）
  - `packages/assets-gen/src/upgrade-legacy-pbr.ts`（`≤ 220` 行：Node 并发调度器，扫描 `manifest.json` 筛选所有仍含 `image/png` 贴图的旧 GLB，支持 `--only`、`--dry-run`、`--jobs <N>`、`--skip-folders`，经 `withAssetLock` 安全原地升级并验证每个输出 GLB 的面数/原点/包络/动画轨零退化！）

---

## 2. 技术实现核心要求

1. **安全跳过规则（零冲突保障）**：
   - 运行时通过读取 GLB JSON chunk 的 `images[].mimeType` 自动识别：**凡已经使用 `image/webp` 的 GLB 一律跳过不碰**（因此绝不会覆盖 M15-W1、M15-W2 以及 `TASK-173/174/175` 的高精手工重制成果！）；
   - 同时支持 `--exclude-ids` 跳过 `TASK-174/175` 正在精雕重制的 ID 列表（若并发执行时传入），做到绝对安全隔离。
2. **真正改善建模视觉质感的 PBR 材质升维（而非简单 PNG→WebP 转码！）**：
   - 在 `upgrade_legacy_pbr_webp.py` 中：
     - 导入旧 GLB，**100% 保留原有 Armature 骨架、所有 Slotted Action 动画轨、Mesh 顶点数与精确底面原点 `(0,0,0)`**；
     - 保留 `MAT_TEAM_COLOR` 独立材质槽（升级其表面粗糙度织布微法线，严禁改名或合并！）；
     - 对其余旧程序化材质，根据材质名 + 原 `Base Color` 色相/明度/金属度 + 模型目录类别（`buildings`/`nature`/`props`），智能匹配 `packages/assets-gen/textures/materials/` 下最贴切的 22 套 1024px 真实 PBR 材质球（如 `masonry`/`stone`/`granite`/`marble`/`wood`/`thatch`/`shingle`/`glazed_tile`/`plaster`/`steel`/`cast_iron`/`gilt_bronze`/`gold`/`bark`/`fur`/`cloth`/`leather`/`obsidian`），通过 `pbr_craft.py` 注入真实高分反照率调色融合 + 法线细节 + 粗糙度反差 + 凹陷腔体 AO，彻底消除旧资产的“塑料块/纯色平涂感”！
     - 导出 GLB 时启用 Blender 5.3.0 原生 `export_image_format='WEBP'` + `export_image_quality=82`（自然/道具用合理贴图分辨率 `512px–1024px` 防止包体膨胀），并同步执行基础校验（非 0 三角面、接地 `minY` 不漂移、动画轨数量一致、包体缩小）。
3. **分层精准覆盘（面数达标资产材质渲染升维 + 剩余旧建筑先行 PBR/WebP 止血，并产出下一波重做清单）**：
   - **① 面数已达标资产（45 件 `nature/` + `props/`，1k–2.4k / 目标 2.8k）**：全面接入 22 套 1024px 真写实 PBR 材质球（树皮/岩石/金石矿晶体高光反差/动物皮毛/石桥与牌坊石雕纹理 + 腔体 AO + WebP 压缩），让这 45 件一步到位毕业！
   - **② 剩余待下一波高精重塑的旧建筑（异域主城/民居、6 时代地标、16 文明特色建筑、城防/港口等）**：本轮先通过本管线**批量升级真 PBR 材质球 + 法线/粗糙度反差 + WebP 压缩**，立刻消除游戏里所有塑料感平涂块并大幅瘦身 GLB 体积；同时在脚本末尾打印一份 `under_budget_remodel_queue.json`（仅输出至控制台汇总，绝不污染工作区临时文件！）列出下一波（M18-W2）需要按 26k–80k 面数重塑建模的剩余地标与异域建筑清单！
   - **顺带优化 `pbr_craft.py` 材质反差与导出参数（如需微调，先读现有 `pbr_craft.py` 确保零破坏现有 M15 脚本）**：确保法线强度、金属度/粗糙度分离与 WebP 质量在 Three.js 黄金时刻光照下呈现真实立体层次。

---

## 3. 验收命令与汇报要求

```powershell
pnpm exec tsx packages/assets-gen/src/upgrade-legacy-pbr.ts --jobs 3
pnpm assets:inspect --id sun_pyramid,steam_foundry,town_center_east_asia_castle,gold_mine,oak_tree,sheep
pnpm assets:validate --quiet
pnpm assets:audit
pnpm squad:status
```
完成后汇报：升级前后 WebP/PNG 数量对比、GLB 总体积变化（原 `577.74 MB`）、代表模型审片质感对比、`assets:validate` 全绿与大文件告警为 0。
