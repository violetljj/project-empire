# TASK-266 · 苍穹机制的玩家操作

状态：**已完成并归档**（2026-12-05，主代理验收：契约 `d8632968`、指令盘 `3ff78e1d`、机制字段 `48a28e04`；two_civs 实机走通收拢、十格迁营、非法落点红框、合法展开后恢复生产、宰杀加食物）。原 2026-12-04 派发。负责人：Codex（宿主、输入与契约生成）。主代理在 [TASK-249](./TASK-249-slice-presentation.md) 第 4 段做显示，本单只做操作。依据 [CIVS §4.2](../CIVS.md#42-苍穹汗国steppe_nomad整个国家骑在马背上)。

## 为什么

苍穹的两个核心机制在模拟核里已经能跑（`mechanics/packable.rs`、`mechanics/herd.rs`），AI 和 `two_civs` 场景的指令带都在用。但玩家手里没有入口：指令盘里没有收拢、展开、宰杀这几个按钮。迁营是苍穹的招牌机制，玩家却用不了。

## 要做的

1. **收拢**：选中己方已建成、数据包里有收拢配方的建筑时，指令盘出现「收拢成车队」，发 `PackBuilding`。多选时每座各发一条。
2. **展开**：选中己方的营地车队时，指令盘出现「展开」，进入和摆放建筑相同的落点模式。
   - 落点框用该车队原建筑的占地尺寸。
   - 合法性与 `packable::fits` 一致：能放下，且离车队 3 格以内。
   - 确认后发 `UnpackBuilding`。
3. **宰杀**：选中己方的宰杀点时，指令盘出现「宰杀一头」和「宰杀五头」，取半径内离得最近的己方牲畜，发 `SlaughterHerd`；牲畜不够就按钮置灰。
4. **视图字段**：`DesktopEntityState` 增加可选字段 `camp`。我批准的结构如下，按契约先行，先改 Zod 再生成 Rust：

   ```
   camp?: { phase: 'packing' | 'packed' | 'unpacking', permille: number, buildingDefId: string }
   ```

   - 正在收拢的建筑带 `packing`，车队带 `packed`，正在展开的车队带 `unpacking`。
   - `permille` 是当前阶段的进度。
   - 主代理会用这个字段画收拢和展开的过程，并在选中车队时显示它原本是什么建筑。

5. **补充（2026-12-05）：本方文明机制字段。** 文明机制写在 `desktop_civilization_mechanics` 钩子的参数里，不在文明表的行上，所以 `WorldView.local_civilization.mechanics` 一直是空的，主代理画庄园半径环时拿不到数据。
   - 在 `mechanics/mod.rs` 加一个公开只读函数，返回某座位的 `CivMechanics`（克隆 `civilization_rules` 里的 `mechanics`）。
   - 在 `EngineRunner::new` 组装 `local_civilization` 时，若 `mechanics` 为空，就用这个函数补上。
   - 加一条单测：`two_civs` 圣盾座位的 `local_civilization.mechanics.estate.manor_def_id == "estate_manor"`。

## 核心约定

- 按钮文字和图标的风格由主代理定；你只需给出 action id 和中文 label。图标先借 `carry` 和 `food`。
- 零硬编码：配方、车队定义、宰杀半径全部从 `ContentPack` 读，不写 `steppe` 特判。
- 圣盾和旧规则不受影响，旧指令带 31/31 不回退。

## 文件边界

- Allowed：
  - `crates/empire-host/src/hud/**`
  - `crates/empire-client/src/input/**`
  - `crates/empire-host/src/engine_runner/**`，以及 `crates/empire-sim` 里组装视图的代码（`economy/residents/views.rs`；在 `mechanics/packable.rs` 与 `mechanics/mod.rs` 里各只许加一个只读查询函数），只为 `camp` 字段和第 5 条
  - `packages/contracts/**`，以及由 `tools/contract-gen` 生成的 `crates/empire-contracts/src/generated/**`
  - `tmp/task-266/**`
- Forbidden：`crates/empire-render/**`、`crates/empire-hud/**`、`packages/sim`、`mechanics/**` 的规则行为、`docs/`。

## 验收

- `two_civs` 苍穹一侧实机：选大帐，收拢，车队走 10 格，展开到合法落点，城镇中心恢复生产；选宰杀点宰一头，食物增加。
- 落点非法（太远、压到别的建筑）时落点框变红，不能确认。
- `cargo test -p empire-host`、`cargo clippy -p empire-client -- -D warnings`；编译 `--jobs 8`，套 job-lock。

## 主代理验收（2026-12-05）

功能全部按验收条走通。越界的两处改动都很小，而且是功能必需的，主代理接受：
- `empire-hud/src/webview/bridge.rs` 加了 11 行，用于派发 `Commands` 和 `UnpackCamp`；
- `empire-input/src/lib.rs` 加了 `start_unpacking`。

`mechanics/herd.rs` 和 `packable.rs` 新增的都只是只读查询，没有改规则行为。

画面上还没做的部分转入 TASK-249，由主代理负责：
- 收拢、宰杀按钮目前借用的是箭头图标；
- 选中车队时显示的是"单位 · 护甲 0/0"，应改为显示原建筑；
- 收拢和展开的过程表现；
- 车队模型在行进中的外观。
