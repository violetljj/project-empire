# TASK-246 · 地区与有限战争

状态：2026-12-03 验收通过。负责人：Codex（模拟、地图生成与宿主）。依据 [GDD §0.6–§0.7](../../GDD.md#06-地区与有限战争)，通用规则见 [ARCHITECTURE §3.9](../../ARCHITECTURE.md#39-竖切片工单通用规则task-244-至-task-250)。

## 目标

地图分成地区，战争为地区、商路和贡金而打，以条款收场。

1. **地区划分**：地图生成按 [MAPS.md](../../MAPS.md) 的骨架把地图切成若干地区，写进 `MapDocument`。竖切片的图分 4–5 个地区。
2. **地区三要素**：归属、价值（核心资源或要冲）、占领进度。军队驻守、周边无敌军时，占领进度上涨；有敌军时停止或倒退。占领后归属转移。
3. **条款以地区为筹码**：现有议和、称臣、投降、自立的结算加入"割让地区"和"按地区纳贡"。厌战度改为按丢失地区和兵力损失计算。
4. **公共焦点与开局活动**：数据可在地区上放中立名城、富矿、商路关口，以及野兽和山贼营地（击败后地区可占领）。
5. **胜利**：征服（对手投降或全部称臣）在本工单接通；经济称霸和外交称霸先给出判定接口和数据项，竖切片之后再调阈值。

## 文件边界

- Allowed：`crates/empire-sim/src/rules/**`、`crates/empire-sim/src/mapgen/**`、`crates/empire-host/**`、`packages/data/src/packs/desktop/**`、`packages/contracts`（只限本工单字段，单独提交）。
- Forbidden：`crates/empire-render/**`、`crates/empire-hud/**`、`crates/empire-sim/src/ai/**`、`packages/sim`。

## 验收

- 竖切片地图的 5 个种子都切出 4–5 个地区，每个地区至少有一项价值，每家起点各占一个地区。
- 场景 `EMPIRE_SCENARIO=border_war`：一方占领对方一个地区后，另一方按条款求和并割让该地区，对局继续。
- 重放两次哈希一致；旧内容包的固定指令对照与旧地图逐字段对照不回退。

## 契约审定（2026-12-03）

- **地图层** `MapDocument.territory?: { regions, tileRegionIndices }`。格网按行存地区数组下标，每格恰归一个地区，已有的出生格分配首任归属。每区提供稳定的 `id`、来自骨架数据的必填中文显示名 `name`、`captureTile { x, y }` 和至少一项 `values { kind, tile }[]`，坐标用整格。价值类型为 `core_resource | strategic_pass | rich_mine | trade_chokepoint | neutral_city | sacred_site`。
- **中立目标** 骨架站点可填 `regionValue?`、`regionBlocker?: 'wild_beasts' | 'bandit_camp'`。地区的 `blockers?: { kind, placementIndices }[]` 引用地图现有的中立实体摆放，供开局绑定到对应实体。
- **地区视图** `RenderSnapshot`、`DesktopHudState`、`PlayerView` 加可选 `regions`。每项含 `id, name, captureTile, values, controllerPlayerId?, ownerPlayerId?, capture?`。地区标签、占领提示和条款使用 `name`，引用和结算使用 `id`。军队占领改变实控，接受割让改变法理归属。空席位表示无主，未发现地区省略，迷雾内沿用已知情报。占领信息 `capture { playerId?, progressPermille, contested }` 只有观察条件满足时下发，进度为 0–1000 整数。
- **条款** 复用 `propose_terms`、`respond_terms` 和 `declare_independence`。模拟端拟定的 `DiplomaticOffer.regionalTerms?` 含 `cedeRegionIds?` 和 `tributeByRegion?: { regionId, gold, intervalTicks }[]`，同一地区只出现一次。贡金按期从缴纳方库存扣除。自立终止原宗藩的未到期地区贡金，已生效的割让继续有效。征服沿用现有对局结束事件。
- **称霸数据** `RenderSnapshot`、`DesktopHudState` 加本席的可选 `hegemonyProgress`。经济项为 `guardedTradeRoutes, wealth, heldTicks`，只计有驻军保护的跨地区商路。外交项为 `controlledRegions, totalRegions`，计入本国与藩属控制的地区。阈值走桌面内容数据，竖切片先提供判定接口与进度。
- **兼容** 地区层、地区视图和地区条款均可省略。地区条目存在时，`name` 必填。旧地图省略地区层，旧规则省略地区视图和地区条款，现有指令形状保持兼容。Rust 类型从 Zod 生成。

**文件边界通过**。按架构 §3.9 单独提交 `engine/{world,setup,hash,view}.rs` 的状态、初始化、哈希与迷雾视图薄接线。`nav/parity.rs`、`nav/parked/edges.rs`、`ai/fixtures/campaign_test.rs`、`ai/tests/tactics.rs` 和 `tools/sim-parity/nav-profile.rs` 的旧地图字面量各补 `territory: None`。AI 目录内的授权仅覆盖这两个字面量。

**审定记录**

- 契约 `3a81764f` 通过。审定要求 `MapRegion` 和 `RegionView` 加必填中文名，已在独立契约提交 `265dcd28` 补齐。

## 接入与验收记录

- 桌面包以骨架的地区 ID 和对称单元查中文名。占领半径为 6 格，无敌军或中立阻挡时驻守 120 tick 完成占领。失去实控加 20 点厌战。地区贡金为 30 金每 400 tick，由桌面内容配置。
- 经济进度统计四种库存资源总量和已经跑完一个单程的跨地区商路，经过的地区都须有本方驻军。外交进度按本国及藩属实控计数。两个称霸条件的启用阈值留给竖切片后续调数值。
- 黑林隘道种子 1000–1004 各生成 5 个地区。逐格索引有效，每区至少有一项价值，两家出生格分属两个地区。
- `EMPIRE_SCENARIO=border_war` 中，0 席先取得东岸关口实控，1 席保留法理归属。1 席提出议和，0 席接受后取得法理归属。两席停战且继续对局，宿主条款用中文地名。两次命令带回放均为 `3abfcfa6`。
- 旧地图 16 模板 × 5 个种子逐字段对照 80/80。旧固定指令带 31/31 通过，共 188,338 tick 和 188,369 个哈希边界。
- `empire-contracts`、`empire-sim`、`empire-host` 单测与严格 Clippy 通过。`verify:fast` 4/4 通过，竞技场两场回放一致。中文名通过 Zod 和 Rust serde 往返校验，缺名数据被拒绝。
- 地区、外交和宿主接入提交 `0bc4b90f`，引擎公共文件薄接线独立提交 `c9238c40`。
