# TASK-249 · 竖切片的画面与 HUD

状态：随 TASK-244 至 TASK-248 分段进行。第 1 段 2026-12-03：城市 HUD（`a83a5e47`）与住宅分级换模型（`eaee0804`）已在 city_life 实机审过；工位调节随宿主 `85af13ee` 接通，交用户试玩。第 2 段 2026-12-03（`dab85f8a`）：编队选择框、枪阵/冲锋/冲锋受阻提示、拖线队形预览、交战预判浮签，已在 regiment_clash 实机审过，交用户试玩。第 3 段 2026-12-04：顶栏「列国」面板（各国关系、厌战、国力对峙，交战时可提议和、索取称臣、劝降、请降；地区列表可点击定位），条款来书卡（来使国徽外圈是 30 秒倒计时，割让与纳贡按地区列出），地区告急与占领提示条，小地图上的地区边界、归属底色与占领进度环，地面上沿地区边界内侧、随归属变色的色带（受迷雾遮蔽）。宿主在 `empire-host/src/hud/diplomacy.rs` 组装列国数据（沿称霸面板的先例），已在 border_war 与黑林开局实机审过，交用户试玩。负责人：主代理（渲染与 HUD）。依据 [GDD §0](../GDD.md#0-桌面版核心玩法-v12026-12-03-定) 与 [ART_DIRECTION](../ART_DIRECTION.md)。

## 分段

1. **城市活起来**（跟 TASK-244）：居民上工、搬运、避难的动作与流动；住宅三级外观切换；建筑的工位占用显示与调节；顾问按需求缺口给下一步；繁荣度。
2. **编队**（跟 TASK-245）：编队选择框与队形预览；克制的画面表达（冲锋被阻等）；交战预判的悬停提示。
3. **地区**（跟 TASK-246）：地区边界与归属在地面和小地图上的表达；占领进度；以地区为筹码的条款卡。
4. **文明与 AI**（跟 TASK-247、TASK-248）：时代进度及来源；两国机制的 HUD 与画面状态；模块托管开关。

## 约定

- 每段在对应模拟工单的宿主场景里审片，截图存 `tmp/`，每批交用户最多 5 张。
- HUD 以浏览器版为质量下限，沿用现有视觉规范（GDD §7）。
- 每段完成后，用户在桌面版里试玩一次，再进入下一段。
- 帧时间（从 TASK-242 转入）：2v2 后期在空闲机器上 P99 ≤ 16.6 ms，第 2 段结束前测一次，之后每段复测。

## 文件边界

- Allowed：`crates/empire-render/**`、`crates/empire-hud/**` 的界面与样式、`docs/`。
- Forbidden：`crates/empire-sim/**`、`crates/empire-host/**`（缺视图字段时向对应工单提出）。

## 第 1 段补单：只规划建筑

- `desktop_v1` 空选或只选己方建筑时，HUD 沿用村民建造清单与价格判断。走现有 `HudAction::Build`，确认放置时发送空的 `builderIds`。
- 自派工优先用待命居民。待命无人时，从当前优先级最低的工位抽调，保留岗位，完工后回岗。手动建造优先占用地基名额。
- **已批准配置**：`desktop/content.json` 的 `resident_economy.params.maxBuildersPerFoundation`，正整数，默认 `3`。旧桌面内容缺省时由 `ResidentRules` 补 `3`。复用既有 `SimCommand::Build.builderIds` 与 `TriggerAction.params`，无需增加跨包字段。
- **补单文件边界**：HUD 卡片、宿主放置、居民模拟和上述配置。另已批准小改 `crates/empire-sim/src/economy/city.rs`，让现有 `Build` 在桌面规则下接受空 `builderIds` 并沿用落点、扣费和地基生成。无规则集时继续要求有效建造者。
- 验收：`city_life` 空选 `build/house` 并放置，居民在若干 tick 内建成。运行 sim 与 host 单测和严格 clippy，以及固定指令旧规则哈希回归。
- **完成**：随 `c92a69a7` 合入（同提交含交互补单 2 与 TASK-224 滚轮缩放），HUD 侧见 `7d656b84`、`8ce176fe`。

## 第 1 段补单 3：出生速度与工位软挂钩（2026-12-03 审定，Codex）

试玩中 27 名居民有 21 人闲着。出生仍由住宅驱动，只在城里富余人手多时放慢，新开岗位或战后恢复时立即回到原速。

- 富余人数 = 可上工的待命居民 − 已开放但没人上岗的工位。
- 富余 ≤ `reserve`，或城里有空岗，或在战后恢复（人口低于最近 2 分钟的最高值）：按各级住宅原有出生间隔。
- 和平且富余达到某档，并持续 `calmTicks`：出生间隔乘以该档倍率。住宅已经积累的出生进度保留。
- **已批准配置**：`resident_economy.params.birthPacing = { reserve: 3, calmTicks: 400, slowdowns: [{ surplus: 4, factorPermille: 2000 }, { surplus: 7, factorPermille: 3000 }] }`。缺省时不放慢，旧桌面内容行为不变。不新增跨包字段。
- 文件边界：`crates/empire-sim/src/economy/residents/**`、`packages/data/src/packs/desktop/content.json`、`crates/empire-host/src/scenarios/city_life/**`（只改测试）。
- 验收：同一盘 `city_life` 对比改前改后三项，即第 4 分钟待命人数（目标 ≤ 6）、新开工位填满耗时（≤ 30 秒）、遇袭后人口恢复耗时（不比改前慢）；sim 单测与严格 clippy；旧规则固定回放不回退；`city_life` 两次回放哈希一致。

