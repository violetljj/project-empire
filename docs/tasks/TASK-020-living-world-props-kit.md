# TASK-020: 活体世界轻量 3D 道具包（树桩、脚手架与 4 类村民携物，M3.8）

- **负责线程**：Codex 2（Blender 5.3.0 资产管线）
- **严格文件边界（零重叠）**：
  - 允许修改/新增：`packages/assets-gen/**`, `packages/client/public/assets/**`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/**`, `packages/client/src/**`

---

## 1. 核心目标

用现有 Blender 5.3.0 增量管线（`pnpm assets:build --only ... --skip-previews`）极速补充 **6 个轻量高辨识度生态/作业道具 GLB**，让树木倒下有树桩、建筑开工有真实木质脚手架、村民背货回城有真实木捆/矿袋/石块/粮筐，全面提升画面的立体感与生活气息。

## 2. 必须交付的 6 个精确资产 ID（供前端 `AssetManager.createPropVisual(id)` 直接调用）

所有 6 个道具导出至 `packages/client/public/assets/models/props/<id>.glb`，注册于 `packages/assets-gen/src/asset-catalogue.ts`（`category: 'resource'`, `expectsTeamColor: false`, `expectedAnimations: []`）：

| # | 资产 ID (`id` & `logicalKey`) | 视觉设计要点（与现有温暖手绘低模风格统一） | 包络 `footprintTiles` | 推荐面数上限 |
| :-: | :--- | :--- | :---: | :---: |
| 1 | `prop_tree_stump` | 带切面年轮、斜斧砍痕、根须与几片散落木屑的截断树桩 | `[1, 1]` | `≤ 350` tris |
| 2 | `prop_scaffold_frame` | 四角立木杆 + 交叉斜撑 + 横向绳结木板栈道的开放式工地脚手架框架（中空，能套在建设中建筑外围；`1.8 × 1.8 × 1.6m`，前端按建筑占地缩放） | `[2, 2]` | `≤ 650` tris |
| 3 | `prop_carry_wood` | 麻绳扎紧的 3 根带树皮与切面原木捆（横置约 `0.42m` 宽，贴底 `minY=0`） | `[0.6, 0.6]` | `≤ 220` tris |
| 4 | `prop_carry_gold` | 鼓鼓的皮质/粗布束口矿袋，袋口探出数块闪烁暖金矿石（约 `0.34m`） | `[0.6, 0.6]` | `≤ 220` tris |
| 5 | `prop_carry_stone` | 绳索绑扎的 2–3 块灰白粗凿石块堆（约 `0.36m`） | `[0.6, 0.6]` | `≤ 220` tris |
| 6 | `prop_carry_food` | 编织草筐/木筐，盛满金黄麦穗与红熟浆果（约 `0.38m`） | `[0.6, 0.6]` | `≤ 260` tris |

### 统一硬标准
- 严格遵循 Blender 5.3.0 API 规范（`AGENTS.md` 第 3 节）：底面居中于 `(0,0,0)`、`minY` 贴近 `0.000`、开启 `export_yup=True`、硬边风格化切面 + 手绘暖色调材质。
- 放在新建的轻量脚本 `packages/assets-gen/blender/gen_living_props.py` 中（单文件 `≤ 350` 行，逻辑清晰干净），并在 `asset-catalogue.ts` 中绑定到该生成器。
- 为 6 个道具生成对应 manifest 条目（图标按现有道具惯例处理或复用简化小图标，确保 `data:lint --strict` 零警告）。

## 3. Non-Goals（严格禁止过度工程）

- **严禁**重导全库 68 个旧模型！只使用 `--only prop_tree_stump,prop_scaffold_frame,prop_carry_wood,prop_carry_gold,prop_carry_stone,prop_carry_food --skip-previews` 增量构建（几秒完成）。
- **严禁**再写任何临时镜像基准测试或生成临时目录（如 `.task*-benchmark`）。
- **不改**现有村民或建筑的 `.glb` 骨骼/动画。
- 只需要抽检 2 张审片卡（`prop_scaffold_frame` 与 `prop_tree_stump`）确认造型美观，无需生成大合集大图。

## 4. 最小验收命令（跑通即交付）

```bash
pnpm assets:build --only prop_tree_stump,prop_scaffold_frame,prop_carry_wood,prop_carry_gold,prop_carry_stone,prop_carry_food --skip-previews
pnpm assets:inspect --id prop_scaffold_frame
pnpm assets:inspect --id prop_tree_stump
pnpm assets:validate
pnpm data:lint --strict
```
