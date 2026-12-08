# TASK-278 · 机制外观进实体视图：俘虏可见，神殿与高炉对所有人生效

状态：2026-12-09 派发，排在 TASK-277 之后，规模小。负责人：Codex 模拟线程（宿主侧）。主代理做渲染侧并验收。 2026-12-09 合入：宿主侧 `13bd1102`（模拟线程），渲染侧由主代理接上，神殿层数与停炉改读 `look`，敌方与迷雾中的建筑同样生效；俘虏换成 `v2_captive`，按原主人染色，跪坐放 idle、押送放 walk。

## 为什么

TASK-274 第 4 段的三类机制资产已经合入：`vat/v2_captive`（跪坐 `idle`、缚手 `walk`）、`v2_sun_pyramid_meso_sun_stage1..4`、`v2_bellows_foundry_ironforge_guild_cold`。但目前有两处接不上：
- **俘虏看不见**。被俘单位的归属改为 -1，并驻扎在押送兵身上（`capture.rs` 的 `garrisoned_in_id = Some(source)`），送到神殿后驻扎进神殿。`render_visible` 对玩家视角隐藏驻扎单位，所以俘虏从被俘到献祭都不会出现在战场上。
- **神殿层数和停炉只对本方生效**。渲染端现在读 HUD 的 `mechanics`，它只带本席数据。敌方神殿长高、敌方高炉熄火，本该是看得见的战场信息。

## 做法

在 `EntityView`（`runner.rs`）加一个纯外观字段，由宿主对每个可见实体填写；权威状态不变，哈希不变：

```rust
pub look: ActorLook,   // 默认 Plain
pub enum ActorLook { Plain, Captive { kneeling: bool, former_owner: i32 }, Stage(u8), Cold }
```

1. **俘虏**：在可见实体投影之后，为每个俘虏补一个 `EntityView`：
   - 押送中：位置取押送兵身后 0.6 格（按押送兵朝向）；`activity` 跟随押送兵，`Move` 或 `Idle`；`kneeling: false`。
   - 在神殿中：在神殿正面按 0.7 格间距排成一行，跪坐，`kneeling: true`，朝向神殿。
   - 可见性跟随押送兵或神殿：观看者能看见它们，就能看见俘虏。双方玩家都看得见自己被俘的士兵被押走。
   - `owner_id` 填俘获方；`former_owner` 用于颈布颜色（主代理决定：颈布染原阵营色）。
2. **神殿**：`Stage(level + 1)`，所有可见的神殿都填，含敌方，也含迷雾里记忆中的建筑（`remembered` 记录最后一次看到的层数）。
3. **高炉**：缺矿或缺木炭时填 `Cold`，规则同上。
4. 不新增内容判断：神殿和高炉按机制状态表里登记的实体识别，不按 defId 特判。

## 文件边界

- **Allowed**：`crates/empire-host/src/{runner.rs,engine_runner.rs,actor_view.rs,last_seen.rs}` 及其测试；`crates/empire-sim/src/mechanics/{capture.rs,temple.rs,chain.rs}` 只允许新增只读访问器。
- **Forbidden**：`crates/empire-render/**`、HUD、任何规则逻辑与内容数值、`Cargo.toml`。

## 验收

- `cargo test -p empire-host -p empire-sim`，`cargo clippy -p empire-host -p empire-sim -- -D warnings`；
- 固定指令带 `tools/sim-parity` 与 `pnpm sim:arena --matches 2 --ticks 600` 哈希不变；
- 单测：押送中的俘虏在两名玩家视角下都出现、位置在押送兵身后；神殿中的俘虏跪成一行；敌方神殿二层在本方视角下为 `Stage(3)`。

渲染侧由主代理在合入后改成读 `look`，不读 `mechanics`。
