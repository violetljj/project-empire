# TASK-214 · HUD 图标重绘（Glyph v2 · 实心剪影）

状态：**`generated-icon-assets.ts` 五套全部重绘完成**：建筑 56、单位 53、控件 66、身份 32、科技 165，共 372 个源稿，导出 390 个 PNG。两批均已通过用户审片，已验收归档。负责人：主代理（Codex 第一轮试样退回后改由主代理直接绘制）。风格规范见 [ASSET_PIPELINE §6](../../ASSET_PIPELINE.md#6-hud-图标规范glyph-v2--实心剪影)，样板见 `tools/icon-review/reference/`（6 件）。

## 进展

- Codex 第一轮试样中，四件照抄样板，自画的靶场与弓手不合规范，已退回。两件改由主代理重画并入样板。
- 源稿位于 `packages/assets-gen/glyphs/{buildings,units,controls,identity,technology}`。导出命令为 `node packages/assets-gen/export-glyphs.mjs`（需本机 Chrome）。审片图为 `tools/icon-review/out/task214-*.png`（第一批）和 `batch2-*.png`（第二批）。
- 第二批约定如下：
  - 兵种升级类科技复用兵种字形，左上角加 1–3 道军衔折线。
  - 时代科技复用地标建筑。
  - 身份集里与控件同义的图标（关闭、骰子、设置等）直接复用同一份源稿。
  - 八个文明徽记按纹章处理：盾十字、展翅鹰、新月星、狼首、铁砧、日轮、马首、龙首。
- 骑兵统一用马头侧像加一件标志物（侦察：燕尾枪旗；骑士：盔羽和颈甲；骑射：反曲弓）；攻城器械与船只用侧视剪影。
- `pnpm verify:fast` 与 `pnpm qa:visual` 均通过（6/6）。

## 背景

HUD 已改为上下暗影构图（`ca764d5`），图标是 CSS 蒙版，只读 alpha 通道。现有细线稿在 19–26px 发糊，在亮地形上会消失，是当前界面最大的短板。程序化"线稿转实心"已经试过，效果更差，必须逐个重绘。

## 目标

- **第一步 · 试样（先做，做完停下等确认）**：`house`、`barracks`、`castle`、`archery_range`、`villager`、`archer` 六个，附审片图。**主代理或用户确认后才能批量**。
- **第二步 · 第一批**（按 §6 规范重绘，覆盖原路径同名文件）：
  - `ui/generated/buildings`（24）：town_center, house, farm, lumber_camp, mill, mining_camp, dock, granary, market, blacksmith, monastery, university, barracks, archery_range, stable, siege_workshop, castle, outpost, watch_tower, keep_tower, palisade_wall, palisade_gate, stone_wall, stone_gate
  - `ui/generated/units`（15）：villager, villager_female, militia, spearman, archer, skirmisher, scout_cavalry, knight, cavalry_archer, monk, mangonel, battering_ram, trade_cart, fishing_boat, war_galley
  - `ui/generated/controls`（16）：food, wood, gold, stone, pop, idle, sword, move, attackMove, stop, patrol, garrison, rally, bell, defend, research
  - `hud/command`（12）与 `hud/selection`（6）：同一题材，用同一份 SVG 源稿导出 160px 版本，不另画。
- 第二批（其余文明特色建筑、兵种、科技）等第一批验收后另行派发。

## 核心约定

- 源稿为几何 SVG：`packages/assets-gen/glyphs/<set>/<id>.svg`，附一个导出脚本（SVG → 白色透明 PNG），可重复运行。
- 严格使用 §6.2 的零件尺寸（拱门 7、方窗 5×5、箭孔 3×7、垛口 2.8×3、接缝 3）。三个建筑样板就是零件的标准件。
- 文生图只用于构思轮廓；交付必须是描摹后的干净几何，不得交付位图描边结果，不得出现线框画法。
- 每画完一组，先在审片图里和样板并排看：19px 认不出、亮地形上糊掉、墨量明显偏重或偏轻的，自己先返工，再交付。

## 文件边界

- Allowed：`packages/assets-gen/glyphs/**`、`packages/assets-gen/` 下新增的导出脚本、上述 PNG 路径（只覆盖名单内文件）、`tools/icon-review/`（只可增加辅助参数，不改样板）、本工单。
- Forbidden：`packages/client/src/**`（含 `generated-icon-assets.ts` 名单）、`tools/icon-review/reference/`、HUD 样式、模拟核与其他资产目录、TASK-213 的文件边界。

## 验收

- `node tools/icon-review/cli.mjs --set buildings`、`--set units`、`--set controls` 三张审片图随交付附上，逐条满足 §6.2 和 §6.3 的退回清单。
- `pnpm verify:fast` 与 `pnpm qa:visual` 通过；在实机里截选中村民、城镇中心、骑士三个状态的指令区。
- 最终视觉以用户审片为准。通过后移入 `docs/tasks/archive/` 并更新总控看板。
