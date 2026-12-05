# TASK-269 · 军队换到底模上

状态：2026-12-06 派发。负责人：Codex 资产线程，接在 TASK-264 收尾和 TASK-268 A 之后。主代理审片。

## 为什么

试玩反馈"单位动作僵硬"。渲染端已经补上转身平滑和动作过渡（`f8d791fe`），但病根在资产上：

- 竖切片的核心兵种仍由旧程序生成器拼成（`units_build.py` 的 `ROSTER`，身体来自 `units_geometry.human`），躯干和四肢都是几何块，动作是程序关键帧。
- 村民和 TASK-264 的工兵走的是人物底模管线（`villagers/body`），比例和动作明显更自然。
- 士兵服装库 12-01 就已做好（`bf1345ee`，`authoring/desktop/soldier-workwear.blend`），一直没换到单位身上。

用户定的规则：**我们有各种底模，就要利用好。** 人形用 `human-base-male/female`，坐骑用 `horse-base`，武器用 `authoring/sources/` 里的剑、盾、弓、弯刀、长矛。

## 要做的

1. **盘点**（先交）：列出 `authoring/desktop/` 里所有人形和骑乘单位，标明各自的身体来源（人物底模，还是 `units_geometry`）、武器来源和动作来源，写进 `tmp/task-269/audit.md`，交主代理定批次。
2. **样片一批**：先做圣盾长矛兵、苍穹弓手、圣盾骑士三件，各出审片卡。
   - 身体：`human-base-male` 加本国 `soldier-workwear` 服装。
   - 武器：取 `sources/` 里的底模，不另行拼造。
   - 骑士：`horse-base`。
   - 卡上与现役旧版并排，外加 24 px 轮廓对照，都按共同比例。
3. 样片通过后，按盘点表分批展开，每批不超过 6 件。

## 核心约定

- **比例**：以村民为基准，盔顶高约 0.70–0.80 格，同国同类兵种身高一致。
- **动作**：六条约定动作不变（idle、walk、gather、build、attack、death），另有 brace、charge、recoil 的兵种照旧保留。
  - 动作在底模骨架上做；能从现有动作源重定向的就重定向。
  - walk 的步幅要和兵种移动速度匹配，审片卡上写出每个循环前进多少格。
  - idle 要有呼吸和重心起伏，不能完全静止。
- **预算**：面数 ≤ 6000，VAT 30 fps，`MAT_TEAM_COLOR` 与单网格团队色遮罩照旧。
- **兼容**：ID 和动作名不变，替换后客户端不改代码。

## 文件边界

- Allowed：`packages/assets-gen/blender/v2/**`、`crates/empire-client/assets/vat/**`、`packages/assets-gen/blender/v2/authoring/desktop/**`、`tmp/task-269/**`
- Forbidden：`crates/**/src/**`、`packages/sim/**`、`authoring/` 下的底模源文件（只读）

## 验收

- 定向 `pnpm assets:validate --only <ids>` 通过，`pnpm verify:fast` 通过。
- 审片卡与 24 px 对照图交主代理，通过后才推送。
