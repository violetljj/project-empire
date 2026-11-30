# TASK-218 · Bevy 渲染试点

状态：待开工。负责人：主代理（渲染与界面）。路线依据：[ARCHITECTURE §3](../ARCHITECTURE.md) 的 P1a 阶段，通过标准见 §3.4。

## 目标

用 Bevy 0.20 渲染黑林隘道的同一段场景，和 `empire-native` 的 Three.js 回放、wgpu 原型放进同一套测量与分屏对比工具，判断 Bevy 能否作为桌面版的渲染层。

1. 新建 crate `crates/empire-client`，读取 `empire-native` 导出的冻结场景，包括地表、建筑、植被和单位轨迹。
2. 加载现有 GLB：建筑、植被，以及带蒙皮动画的单位；用材质扩展实现 `MAT_TEAM_COLOR` 阵营色。
3. 灯光与画面：方向光加级联阴影、环境光遮蔽、色调映射、迷雾，尽量对齐现有画面风格。
4. 透明 WebView2 叠加一块真实 HUD 面板（顶栏加选择面板），验证点击分流和叠加开销。
5. 接入 `empire-native/measure.ps1` 和 `qa/` 的对比流程，产出与其他两个方案同口径的帧率数据和分屏视频。

## 文件边界

- Allowed：`crates/empire-client/**`、本工单。读取 `empire-native/local/` 下的场景导出。根 `Cargo.toml` 由 TASK-217 创建，成员用 `crates/*` 通配，本工单不改它；如果本工单先开工，就先在 `crates/empire-client` 里单独构建。
- Forbidden：`crates/empire-sim/**`（TASK-217）、`packages/sim/**`、`empire-native/src/**`。

## 验收

- 满足 ARCHITECTURE §3.4 的五条通过标准。
- 结论写进本工单：通过，或者不通过及原因；交给用户审片和拍板。
