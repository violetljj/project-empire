# TASK-268 · 操作手感：指针与应答音

状态：**2026-12-06 验收归档**：A 部分指针和应答音（`5a785632`）、B 部分接线（`3db1a88a`）全部通过，HUD 点击音由主代理接上（`5a29be52`）。原 2026-12-06 派发。负责人：Codex。资产线程做 A，模拟线程做 B。主代理同日已在渲染端补上平滑转身、动作淡入淡出、选中圈收拢和按钮按下态。

## 为什么

试玩反馈"很多地方生硬，交互不够好"。问题有两处：

- **指针**：宿主早已判断出十几种指针（砍、挖、采、捕鱼、建造、修理、驻防、集结……），客户端却全部映射成系统的箭头、十字和手形。
- **声音**：选中单位、下命令、点按钮都没有声音。浏览器版有应答声，桌面版没有。

## A · 资产线程：指针图与应答音

1. **指针**：每种 32×32 和 48×48 两档 PNG，带热点坐标，放在 `crates/empire-client/assets/ui/cursors/`，另附 `cursors.json`（`{ name: { file32, file48, hotspot: [x, y] } }`）。
   - 名字和 `BattlefieldCursor` 的变体一致，用 snake_case。
   - 风格由主代理定：暖白描线 `#F3EFE6`，外圈加 1px 深墨描边 `#1E1A16`，在任何地表上都看得清；语言与 HUD 的取景框一致。
     - 默认：细箭头。
     - 攻击：取景框四角，中心一点红 `#E6543F`。
     - 采集类：箭头加一个小工具剪影（斧、镐、镰、网）。
     - 建造和修理：锤。驻防：拱门。集结：小旗。拖动：四向。非法：箭头加斜杠圆。
   - 出一张拼图交主代理审，放在 `tmp/task-268/`。
2. **应答音**：用 `tools/audio-gen` 出占位音，进 `assets/audio/manifest.json`，`bus` 用 `ui` 或 `voice`。
   - 选中：`select.villager`、`select.foot`、`select.mounted`、`select.siege`、`select.ship`、`select.building`。
   - 命令：`order.move`、`order.attack`。
   - 按钮：`ui.click`。
   - 不要人声。用短促的拟音：皮甲摩擦、脚步顿地、马打响鼻、木件吱呀、帆布一抖、拔刀出鞘、纸木轻叩。
   - 每条 ≤0.4 秒，响度比 `unit.hit` 低 3dB。

## B · 模拟线程：接线

1. `empire-input` 的 `system_cursor` 改成优先加载 A 的自定义指针（Bevy `CustomCursor::Image`，按窗口缩放选 32 或 48 那一档）；缺图时回退到现在的系统指针。
2. 应答音：
   - 选中集合变化、且新集合非空时，按集合里最多的一类播 `select.*`，冷却 250ms。
   - 出现新的 `OrderEcho` 时播 `order.move` 或 `order.attack`，冷却 150ms。
3. HUD 消息：HUD 发 `{"type":"cue","name":"ui.click"}` 时，宿主播放该事件，名字只认 `ui.` 前缀。前端那边由主代理接。

## 文件边界

- **Allowed**：
  - A：`crates/empire-client/assets/ui/cursors/**`、`assets/audio/**`、`tools/audio-gen/**`、`tmp/task-268/**`
  - B：`crates/empire-input/src/**`、`crates/empire-audio/src/**`，以及 `empire-hud` 里处理 HUD 消息的 Rust 代码（不含 `web/**`）
- **Forbidden**：`crates/empire-render/**`、`crates/empire-hud/src/webview/web/**`、`crates/empire-sim/**`

## 验收

- B：`cargo clippy -p empire-input -p empire-audio -- -D warnings`、`cargo test -p empire-input -p empire-audio`、`cargo clippy -p empire-client -- -D warnings`。
- 实机：框选农民听到应答；右键地面听到移动声；悬停树木时指针显示斧头；删掉指针图后回退系统指针，不报错。
