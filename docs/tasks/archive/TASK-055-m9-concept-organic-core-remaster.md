# TASK-055: M9 概念驱动有机生物与核心角色精雕重制 A（村民 · 绵羊 · 梅花鹿 · 弓箭手 · 僧侣）

## 目标
严格执行 `docs/ASSET_PIPELINE.md` 第 3 节新规——**「2D 概念三视图先行 → Blender 5.3.0 细分雕塑级重制 → `pnpm assets:inspect` 双图自检」**，彻底告别旧版“大头方块脸、积木大鞋、棱角球体羊身”的粗糙感，将开局最高频的 **5 个有机生物与核心单位** 拉升到商业 RTS 旗舰水准！

## 覆盖资产（5 件）
1. `villager`（村民，`units/villager.glb`，≤ 3,000 tris，动画 `idle, walk, attack, death, gather, build`）
   - **已就绪 2D 概念基准**：直接打开并严格对照 [packages/assets-gen/concepts/villager_turnaround.jpg](../../../packages/assets-gen/concepts/villager_turnaround.jpg)！
2. `sheep`（绵羊，`nature/sheep.glb`，≤ 2,400 tris，动画 `idle, walk`）
   - **已就绪 2D 概念基准**：直接打开并严格对照 [packages/assets-gen/concepts/sheep_turnaround.jpg](../../../packages/assets-gen/concepts/sheep_turnaround.jpg)！
3. `deer`（梅花鹿/林地雄鹿，`nature/deer.glb`，≤ 2,400 tris，动画 `idle, walk`）
   - **必须先用 Codex 内置文生图**生成统一画风 16:9 四视角概念三视图存至 `packages/assets-gen/concepts/deer_concept.png`！
4. `archer`（弓箭手，`units/archer.glb`，≤ 3,000 tris，动画 `idle, walk, attack, death`）
   - **必须先用 Codex 内置文生图**生成四视角概念三视图存至 `packages/assets-gen/concepts/archer_concept.png`！
5. `monk`（僧侣，`units/monk.glb`，≤ 3,000 tris，动画 `idle, walk, attack, death`）
   - **必须先用 Codex 内置文生图**生成四视角概念三视图存至 `packages/assets-gen/concepts/monk_concept.png`！

## 文件边界（严格零重叠）
- **允许写**：
  - `packages/assets-gen/concepts/{deer,archer,monk}_concept.*`
  - `packages/assets-gen/blender/gen_m9_organic_core.py`（新建，如需拆分雕塑辅助函数可建 `m9_organic_helpers.py`，单文件 `< 750` 行）
  - 覆盖导出上述 5 个 `.glb`：`packages/client/public/assets/models/units/{villager,archer,monk}.glb` 与 `packages/client/public/assets/models/nature/{sheep,deer}.glb`
- **严禁写**：`asset-catalogue.ts`、`build-assets.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、Codex 2/3 的任何 `.glb`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 精雕工艺硬红线
1. **彻底重构人体与动物比例**：
   - 人形严格对齐 `villager_turnaround.jpg` 的 **1:5.5–1:6 英雄写实比例**（肩宽舒展、头部自然小巧、修长收腰躯干、贴脚精悍皮靴），绝不允许再出现头占身高 1/3 的大头畸形或平面方块五官！
   - 绵羊严格还原 `sheep_turnaround.jpg`：蓬松饱满的多层卷曲羊毛雕塑绒团（平滑法线 + 体积层级，非粗糙尖刺或圆球）、优雅黑棕羊脸与垂耳、纤细有膝踝关节与分趾蹄的四肢、颈间红麻绳与小黄铜牧铃！
2. **有机平滑着色 + 顶部受光手绘质感**：
   - 有机躯体、面部、披风、羊毛、鹿身统一采用光滑流线拓扑与 `pbr_craft.py` 手绘质感材质，赋予清晰的**底暗顶亮（Bottom-to-Top Gradient）**与强辨识度 `MAT_TEAM_COLOR`（村民帽带+颈巾+腰带三重阵营色，弓手披风/箭袋饰带，僧侣圣带/长袍饰边）。
3. **强制双图视觉自检闭环（绝不盲交！）**：
   - 每完成一批导出后，运行 `pnpm assets:inspect --id <id>` 并**亲眼打开读取** `packages/assets-gen/previews/inspect_<id>.png` 与对应的 2D 概念三视图并排对比；
   - 确认剪影、比例、材质明暗、蓝红阵营色与动画轨全部达标后才算完成！

## 验收命令
```powershell
pnpm assets:inspect --id villager
pnpm assets:inspect --id sheep
pnpm assets:inspect --id deer
pnpm assets:inspect --id archer
pnpm assets:inspect --id monk
pnpm assets:validate
```
